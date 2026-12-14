from __future__ import annotations

import re
import tomllib
from pathlib import Path

import yaml
from datus_superset_plugin.operations import OPERATIONS, READ_METHODS
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).parents[1]
PKG = ROOT / "datus_superset_plugin"


def _manifest():
    return yaml.safe_load((PKG / "datus-plugin.yml").read_text())


def test_distribution_contract_and_independence():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    points = project["project"]["entry-points"]["datus.plugins"]
    assert points == {"superset": "datus_superset_plugin"}
    assert all("datus" not in dep.lower() for dep in project["project"]["dependencies"])
    for path in PKG.glob("*.py"):
        text = path.read_text()
        assert not re.search(r"(?:from|import)\s+datus(?:\.|\s|$)", text)
        assert "datus_grafana_plugin" not in text


def test_manifest_prompt_and_bundled_skills():
    data = _manifest()
    assert data["manifest_version"] == 1
    assert data["cli"] == "datus_superset_plugin.cli:main"
    assert (PKG / data["system_prompt"]).is_file()
    skill_dirs = sorted((PKG / data["skills"]).iterdir())
    assert {p.name for p in skill_dirs} == {
        "superset",
        "superset-setup",
        "superset-dashboard-authoring",
        "superset-query-export",
    }
    for directory in skill_dirs:
        assert (directory / "SKILL.md").is_file()
        metadata = yaml.safe_load(
            (directory / "SKILL.md").read_text().split("---", 2)[1]
        )
        assert metadata["name"] == directory.name
        allowed = (
            {"SKILL.md", "references"}
            if directory.name == "superset-query-export"
            else {"SKILL.md"}
        )
        assert {p.name for p in directory.iterdir()} == allowed
    for markdown in (PKG / "skills").rglob("*.md"):
        for target in re.findall(
            r"\]\(([^)#]+\.md)(?:#[^)]+)?\)", markdown.read_text()
        ):
            assert (markdown.parent / target).is_file(), (markdown, target)
    assert (
        "requires_mutable_config: true"
        in (PKG / "skills/superset-setup/SKILL.md").read_text()
    )
    schema = data["config_schema"]
    assert schema["properties"]["password"]["x-secret"] is True
    assert schema["properties"]["access_token"]["x-secret"] is True

    env = Environment(loader=FileSystemLoader(PKG), undefined=StrictUndefined)
    template = env.get_template(data["system_prompt"])
    configured = template.render(
        plugin_name="superset",
        profiles={"prod": {"api_base_url": "https://bi", "auth_mode": "token"}},
        config_path=None,
        config_mutable=True,
    )
    assert "https://bi" in configured and "token" in configured
    assert "superset-setup" in template.render(
        plugin_name="superset", profiles={}, config_path=None, config_mutable=True
    )
    assert "superset-setup" not in template.render(
        plugin_name="superset", profiles={}, config_path=None, config_mutable=False
    )


def test_system_prompt_routes_dashboard_requests_by_output():
    template = Environment(
        loader=FileSystemLoader(PKG), undefined=StrictUndefined
    ).get_template(_manifest()["system_prompt"])
    prompt = " ".join(
        template.render(
            plugin_name="superset", profiles={}, config_path=None, config_mutable=False
        ).split()
    )
    assert (
        "first load `external-bi-dashboard-conversion` when available and authorized"
        in prompt
    )
    assert (
        "then load `superset-query-export` and read `references/datus-rebuild.md`"
        in prompt
    )
    assert "load `dashboard-bootstrap` first, then `superset-query-export`" in prompt
    assert "only if `external-bi-dashboard-conversion` is unavailable" in prompt
    assert (
        "confirm its instructions still include the visual-dashboard rebuild workflow"
        in prompt
    )
    assert "presence in `<available_skills>` alone is insufficient" in prompt
    assert (
        "If permission to load `external-bi-dashboard-conversion` is denied, "
        "report the permission gap and stop the conversion" in prompt
    )
    assert (
        "without verified legacy support, report the host capability gap and stop the conversion"
        in prompt
    )
    assert (
        "Inside `gen_visual_dashboard`, load `external-bi-dashboard-conversion` when "
        "available and authorized, and `superset-query-export` to register supporting-file roots"
        in prompt
    )
    assert "read only the references needed for the parent handoff" in prompt
    assert "Do not restart orchestration or author metrics" in prompt

    skills = PKG / _manifest()["skills"]
    export = " ".join((skills / "superset-query-export/SKILL.md").read_text().split())
    assert (
        "first loads `external-bi-dashboard-conversion`, then this skill and" in export
    )
    assert (
        "first load `dashboard-bootstrap`, then this skill for source export" in export
    )
    assert "[references/datus-rebuild.md](references/datus-rebuild.md)" in export
    assert (
        "use legacy `dashboard-bootstrap` only after verifying its visual-dashboard rebuild instructions"
        in export
    )
    assert "A denied load blocks conversion" in export


def test_permissions_cover_typed_operations_and_mutations_ask():
    permissions = _manifest()["permissions"]
    for profile in ("normal", "auto"):
        allow = permissions[profile].get("allow", [])
        ask = permissions[profile].get("ask", [])
        for group, operations in OPERATIONS.items():
            for command, operation in operations.items():
                prefix = f"{group} {command}:"
                rules = [
                    rule
                    for rule in allow + ask
                    if rule.startswith(prefix) or rule == f"{group}:*"
                ]
                assert rules, (profile, group, command)
                if operation.method not in READ_METHODS or operation.upload:
                    assert any(
                        rule.startswith(prefix) or rule == f"{group}:*" for rule in ask
                    ), (profile, group, command)
    assert "context export-dashboard:*" in permissions["normal"]["ask"]
    assert "api call:*" in permissions["auto"]["ask"]


def test_command_catalogue_matches_operation_registry():
    catalogue = {item["name"]: item for item in _manifest()["commands"]}
    for group, operations in OPERATIONS.items():
        assert {item["name"] for item in catalogue[group]["subcommands"]} == set(
            operations
        )
