#!/usr/bin/env python3
"""taskctl.py - tiny helper for OpenClaw background task runner.

This script provides deterministic file operations for the task system so the
LLM runner can call it via exec instead of hand-editing JSON/MD.

Commands:
  pick-task
  set-active --task <taskId|none>
  update-status --task <taskId> --status <queued|running|blocked|done|failed> [--note <text>] [--step <stepId>]
  append-runlog --task <taskId> --line <text>
  check-artifacts --task <taskId> --paths <p1,p2,...>

All paths are resolved under /Users/admin/.openclaw/workspace/tasks.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

WS = Path("/Users/admin/.openclaw/workspace")
TASKS_ROOT = WS / "tasks"
REG = TASKS_ROOT / "_registry"
TASKS_JSON = REG / "tasks.json"
ACTIVE_TASK = REG / "active-task.json"
MONITOR_ACTIVE = WS / "logs" / "task-monitor.active"


def now_str() -> str:
    return dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def task_dir(task_id: str) -> Path:
    return TASKS_ROOT / task_id


def cmd_pick_task(_args) -> int:
    reg = load_json(TASKS_JSON, {"tasks": {}})
    tasks = list(reg.get("tasks", {}).values())
    # pick newest active
    active = [t for t in tasks if t.get("status") in ("queued", "running", "blocked")]
    active.sort(key=lambda x: x.get("updatedAtMs") or x.get("createdAtMs") or 0, reverse=True)
    if not active:
        print("")
        return 0
    print(active[0].get("taskId", ""))
    return 0


def cmd_set_active(args) -> int:
    tid = None if args.task in ("none", "null", "") else args.task
    obj = {"taskId": tid, "note": f"set by taskctl at {now_str()}"}
    save_json(ACTIVE_TASK, obj)
    print("ok")
    return 0


def cmd_update_status(args) -> int:
    tid = args.task
    tdir = task_dir(tid)
    state_path = tdir / "state.json"
    state = load_json(state_path, {})
    ms = int(dt.datetime.now().timestamp() * 1000)
    state.setdefault("taskId", tid)
    state["status"] = args.status
    state["updatedAt"] = ms
    if state.get("createdAt") is None:
        state["createdAt"] = ms
    if args.note:
        state.setdefault("lastRun", {})
        state["lastRun"]["at"] = ms
        state["lastRun"]["note"] = args.note
    save_json(state_path, state)

    # registry update
    reg = load_json(TASKS_JSON, {"version": 1, "tasks": {}})
    reg.setdefault("tasks", {})
    reg.setdefault("version", 1)
    reg["updatedAt"] = ms
    entry = reg["tasks"].get(tid) or {"taskId": tid}
    entry["status"] = args.status
    entry["updatedAtMs"] = ms
    if "createdAtMs" not in entry:
        entry["createdAtMs"] = ms
    reg["tasks"][tid] = entry
    save_json(TASKS_JSON, reg)

    # monitor file
    MONITOR_ACTIVE.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"TASK_ID={tid}",
        f"STATUS={args.status}",
        f"STEP={args.step or ''}",
        f"NOTE={args.note or ''}",
        "",
    ]
    MONITOR_ACTIVE.write_text("\n".join(lines), encoding="utf-8")

    print("ok")
    return 0


def cmd_append_runlog(args) -> int:
    tid = args.task
    tdir = task_dir(tid)
    runlog = tdir / "runlog.md"
    tdir.mkdir(parents=True, exist_ok=True)
    prefix = f"[{now_str()}] "
    with runlog.open("a", encoding="utf-8") as f:
        f.write(prefix + args.line.strip() + "\n")
    print("ok")
    return 0


def cmd_check_artifacts(args) -> int:
    tid = args.task
    tdir = task_dir(tid)
    missing = []
    for rel in (args.paths or "").split(","):
        rel = rel.strip()
        if not rel:
            continue
        p = tdir / rel
        if not p.exists():
            missing.append(rel)
    if missing:
        print("missing:" + ",".join(missing))
        return 2
    print("ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("pick-task")

    p = sub.add_parser("set-active")
    p.add_argument("--task", required=True)

    p = sub.add_parser("update-status")
    p.add_argument("--task", required=True)
    p.add_argument("--status", required=True)
    p.add_argument("--note")
    p.add_argument("--step")

    p = sub.add_parser("append-runlog")
    p.add_argument("--task", required=True)
    p.add_argument("--line", required=True)

    p = sub.add_parser("check-artifacts")
    p.add_argument("--task", required=True)
    p.add_argument("--paths", required=True)

    args = ap.parse_args()

    if args.cmd == "pick-task":
        return cmd_pick_task(args)
    if args.cmd == "set-active":
        return cmd_set_active(args)
    if args.cmd == "update-status":
        return cmd_update_status(args)
    if args.cmd == "append-runlog":
        return cmd_append_runlog(args)
    if args.cmd == "check-artifacts":
        return cmd_check_artifacts(args)

    raise SystemExit("unknown cmd")


if __name__ == "__main__":
    raise SystemExit(main())
