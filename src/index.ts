import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { execFileSync } from "node:child_process";

function ensureDir(p: string) {
  fs.mkdirSync(p, { recursive: true });
}

function copyDir(src: string, dst: string) {
  ensureDir(dst);
  for (const ent of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, ent.name);
    const d = path.join(dst, ent.name);
    if (ent.isDirectory()) copyDir(s, d);
    else fs.copyFileSync(s, d);
  }
}

function readJson<T>(p: string, fallback: T): T {
  try {
    return JSON.parse(fs.readFileSync(p, "utf-8")) as T;
  } catch {
    return fallback;
  }
}

function writeJson(p: string, v: unknown) {
  ensureDir(path.dirname(p));
  fs.writeFileSync(p, JSON.stringify(v, null, 2) + "\n", "utf-8");
}

function sh(args: string[]) {
  return execFileSync(args[0]!, args.slice(1), { stdio: "pipe" }).toString("utf-8");
}

function cronAddIfMissing(name: string, addArgs: string[]): string {
  // Returns jobId.
  // `openclaw cron list` is paginated by default; use the on-disk store for a full view.
  const storePath = path.join(os.homedir(), ".openclaw", "cron", "jobs.json");
  let jobs: any[] = [];
  try {
    jobs = JSON.parse(fs.readFileSync(storePath, "utf-8"))?.jobs ?? [];
  } catch {
    jobs = [];
  }
  const existing = jobs.find((j) => j.name === name);
  if (existing?.id) return existing.id;
  const out = sh(["openclaw", "cron", "add", ...addArgs, "--json"]);
  const created = JSON.parse(out) as { id: string };
  return created.id;
}

export default function register(api: any) {
  const pluginRoot = api?.meta?.rootDir ?? path.resolve(__dirname, "..");
  const resourceRegistry = path.join(pluginRoot, "resources", "registry");

  api.registerCli(({ program }: any) => {
    program
      .command("task-system")
      .description("Install/initialize the background task system (tasks/ registry + cron templates).")
      .command("init")
      .description("Sync tasks/_registry into workspace and ensure cron templates exist (disabled by default).")
      .action(() => {
        const workspaceDir = api?.config?.workspace?.dir ?? path.join(os.homedir(), ".openclaw", "workspace");
        const tasksRoot = path.join(workspaceDir, "tasks");
        const registryDst = path.join(tasksRoot, "_registry");

        ensureDir(tasksRoot);
        copyDir(resourceRegistry, registryDst);

        const tasksJson = path.join(registryDst, "tasks.json");
        const reg = readJson(tasksJson, { version: 1, updatedAt: null, tasks: {}, system: {} } as any);

        // Ensure cron templates exist (disabled).
        // Prefer ids already stored in registry when they exist in the cron store.
        const storePath = path.join(os.homedir(), ".openclaw", "cron", "jobs.json");
        let jobs: any[] = [];
        try { jobs = JSON.parse(fs.readFileSync(storePath, "utf-8"))?.jobs ?? []; } catch { jobs = []; }

        const existingRunner = reg?.system?.runnerCronJobId && jobs.find((j) => j.id === reg.system.runnerCronJobId)
          ? reg.system.runnerCronJobId
          : null;
        const existingMonitor = reg?.system?.monitorCronJobId && jobs.find((j) => j.id === reg.system.monitorCronJobId)
          ? reg.system.monitorCronJobId
          : null;

        const runnerId = existingRunner ?? cronAddIfMissing("task-runner", [
          "--name",
          "task-runner",
          "--cron",
          "0 * * * * *",
          "--exact",
          "--session",
          "isolated",
          "--no-deliver",
          "--disabled",
          "--message",
          "You are the Task Runner. Follow instructions in /Users/admin/.openclaw/workspace/tasks/_registry/runner.prompt.md. Use taskctl.py for IO. Run exactly one step per tick; never ask the user questions. If idle or done, disable yourself.",
        ]);

        const monitorId = existingMonitor ?? cronAddIfMissing("task-progress-monitor", [
          "--name",
          "task-progress-monitor",
          "--cron",
          "0 * * * * *",
          "--exact",
          "--session",
          "isolated",
          "--no-deliver",
          "--disabled",
          "--message",
          "You are a progress monitor. Do NOT do new work. Read /Users/admin/.openclaw/workspace/logs/task-monitor.active. If missing, output 'monitor:inactive; removing job' and remove yourself (openclaw cron remove <jobId>, extract from [cron:<jobId>...]). If present, append a timestamped line to the active task's runlog at /Users/admin/.openclaw/workspace/tasks/<TASK_ID>/runlog.md, and also append to /Users/admin/.openclaw/workspace/logs/monitor-heartbeat.log.",
        ]);

        reg.system = reg.system ?? {};
        reg.system.runnerCronJobId = runnerId;
        reg.system.monitorCronJobId = monitorId;
        reg.updatedAt = Date.now();
        writeJson(tasksJson, reg);

        process.stdout.write(
          [
            "task-system init: ok",
            `- workspace: ${workspaceDir}`,
            `- registry: ${registryDst}`,
            `- runnerCronJobId: ${runnerId} (disabled)` ,
            `- monitorCronJobId: ${monitorId} (disabled)` ,
          ].join("\n") + "\n",
        );
      });
  }, { commands: ["task-system"] });
}
