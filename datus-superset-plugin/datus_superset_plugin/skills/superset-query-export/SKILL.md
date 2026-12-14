---
name: superset-query-export
description: Resolve Superset dashboard URLs and export chart SQL and source evidence for project context initialization or conversion into Datus visual dashboards
---

# Superset Query Export

For visual conversion, the main agent first loads
`external-bi-dashboard-conversion`, then this skill and
[references/datus-rebuild.md](references/datus-rebuild.md). The host conversion
workflow owns output scope, metric policy, task order and acceptance. If that
skill is unavailable, use legacy `dashboard-bootstrap` only after verifying its
visual-dashboard rebuild instructions. A denied load blocks conversion and must
be reported as a permission gap. Missing visual workflow support is a host
capability gap; use only documented commands and authorized tools.

For reference SQL or DOSI metric context initialization alone, first load
`dashboard-bootstrap`, then this skill for source export. For a source URL, use
the [URL resolution guidance](references/datus-rebuild.md#resolve-a-pasted-url-before-export).
Standalone source export remains available directly through this skill.

Inside `gen_visual_dashboard`, load the conversion skill when available and
authorized and load `superset-query-export` to register the supporting-file roots.
Use verified legacy guidance only on an authorized legacy handoff. Read only the
references needed for the parent handoff. Do not restart orchestration or author
metrics; return any permission gaps or missing required guidance to the parent.

Run after source selection and any execution gate of the active host workflow:

```bash
datus superset context export-dashboard <dashboard-id>
```

The default destination is `reference_sql/superset/<dashboard-slug>/`. It contains one compiled query per `.sql` file, redacted source JSON under `_source/`, and `manifest.json` with dashboard/chart identity, datasource, variables, checksum, and per-query status. Existing output is protected; use `--overwrite` only after reviewing the destination. Add `--include-hidden` when hidden charts are intentionally part of context.

After export, inspect `manifest.json`. A nonzero `failed` count means context is partial; report affected charts. SQL templates/macros are retained where Superset returns them. Never replace failed entries with guessed SQL. Use the files as project-level reference context, not as proof that queries are safe or executable against another database.
