#!/usr/bin/env bash
set -euo pipefail

# One-command bootstrap for a new long-running task.
# Usage:
#   TASK_NAME="My Task" TASK_GOAL="..." ./tasks/_registry/task-bootstrap.sh
# Optional:
#   TASK_ID=... (override)

WS="/Users/admin/.openclaw/workspace"
REG="$WS/tasks/_registry"
TASKS_JSON="$REG/tasks.json"
ACTIVE_TASK="$REG/active-task.json"

TASK_ID="${TASK_ID:-$(date '+%Y%m%d-%H%M%S')-task}"
TASK_DIR="$WS/tasks/$TASK_ID"

mkdir -p "$TASK_DIR/artifacts/sources" "$TASK_DIR/artifacts/interim" "$TASK_DIR/artifacts/final"

# Create plan/state/runlog from templates (simple sed replacement).
PLAN_TPL="$REG/templates/plan.template.json"
STATE_TPL="$REG/templates/state.template.json"
RUNLOG_TPL="$REG/templates/runlog.template.md"

sed "s/\"taskId\": \"\"/\"taskId\": \"$TASK_ID\"/" "$PLAN_TPL" > "$TASK_DIR/plan.json"
python3 - "$TASK_DIR/plan.json" <<'PY'
import json,sys
p=sys.argv[1]
with open(p,'r',encoding='utf-8') as f: d=json.load(f)
# Fill name/goal from env if present
import os
if os.environ.get('TASK_NAME'): d['name']=os.environ['TASK_NAME']
if os.environ.get('TASK_GOAL'): d['goal']=os.environ['TASK_GOAL']
# Default deliverables location
for x in d.get('deliverables',[]):
    if x.get('path','').startswith('artifacts/'):
        x['path']=x['path']
with open(p,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=2)
PY

sed "s/\"taskId\": \"\"/\"taskId\": \"$TASK_ID\"/" "$STATE_TPL" > "$TASK_DIR/state.json"
python3 - "$TASK_DIR/state.json" <<'PY'
import json,sys,time
p=sys.argv[1]
with open(p,'r',encoding='utf-8') as f: d=json.load(f)
now=int(time.time()*1000)
d['createdAt']=now
d['updatedAt']=now
d['status']='queued'
with open(p,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=2)
PY

cp "$RUNLOG_TPL" "$TASK_DIR/runlog.md"
python3 - "$TASK_DIR/runlog.md" <<'PY'
import sys,datetime
p=sys.argv[1]
now=datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
with open(p,'r',encoding='utf-8') as f: s=f.read()
s=s.replace('- taskId:', f'- taskId: {p.split("/")[-2]}')
s=s.replace('- createdAt:', f'- createdAt: {now}')
with open(p,'w',encoding='utf-8') as f: f.write(s)
PY

# Update registry tasks.json
python3 - "$TASKS_JSON" "$TASK_ID" <<'PY'
import json,sys,time
p,taskId=sys.argv[1],sys.argv[2]
with open(p,'r',encoding='utf-8') as f: d=json.load(f)
now=int(time.time()*1000)
d['updatedAt']=now
if 'tasks' not in d: d['tasks']={}
d['tasks'][taskId]={
  'taskId': taskId,
  'status': 'queued',
  'createdAtMs': now,
  'updatedAtMs': now,
  'runnerCronJobId': d.get('system',{}).get('runnerCronJobId'),
  'monitorCronJobId': d.get('system',{}).get('monitorCronJobId')
}
with open(p,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=2)
PY

# Set active-task pointer
cat > "$ACTIVE_TASK" <<EOF
{
  "taskId": "$TASK_ID",
  "note": "Active task selected by bootstrap"
}
EOF

# Turn on monitor by creating active flag file
cat > "$WS/logs/task-monitor.active" <<EOF
TASK_ID=$TASK_ID
STATUS=running
EOF

# Enable runner + monitor cron jobs
RUNNER_ID=$(python3 -c 'import json; d=json.load(open("'$TASKS_JSON'")); print(d.get("system",{}).get("runnerCronJobId",""))')
MON_ID=$(python3 -c 'import json; d=json.load(open("'$TASKS_JSON'")); print(d.get("system",{}).get("monitorCronJobId",""))')

openclaw cron edit "$RUNNER_ID" --enable
openclaw cron edit "$MON_ID" --enable

echo "task bootstrapped: $TASK_ID"
