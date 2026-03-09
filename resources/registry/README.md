# Tasks registry

This directory defines the standard structure for long-running / backgroundable tasks.

## Files
- `tasks.json`: global registry (taskId -> metadata, cron job ids, status)
- `templates/`: JSON/MD templates for plan/state/runlog/acceptance

## Per-task directory layout

```
tasks/<taskId>/
  plan.json
  state.json
  runlog.md
  artifacts/
    sources/
    interim/
    final/
```

Use cron isolated jobs for background execution; write progress to `runlog.md` and update `state.json`.
