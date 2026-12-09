import { spawnSync } from "node:child_process";
import path from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  // 把 /feature、/acceptance-tests 与 /epic 映射为 Pi 的 /skill:<name> 命令
  pi.on("input", async (event) => {
    if (/^\/(feature|acceptance-tests|epic)(?=\s|$)/.test(event.text)) {
      return { action: "transform", text: `/skill:${event.text.slice(1)}` };
    }
    return { action: "continue" };
  });

  // 复用同一个 .claude/hooks/protect-acceptance.sh 拦截对 acceptance/ 的 write/edit
  pi.on("tool_call", async (event, ctx) => {
    if (event.toolName !== "write" && event.toolName !== "edit") {
      return undefined;
    }

    const filePath = (event.input as { path?: string }).path ?? "";
    const hookScript = path.join(ctx.cwd, ".claude", "hooks", "protect-acceptance.sh");
    const payload = JSON.stringify({
      tool_name: event.toolName,
      tool_input: { file_path: filePath },
    });

    const result = spawnSync(hookScript, {
      input: payload,
      encoding: "utf-8",
      env: { ...process.env, CLAUDE_PROJECT_DIR: ctx.cwd },
    });

    if (result.error || result.status !== 0) {
      const detail = result.error?.message || result.stderr?.trim() || `exit ${result.status}`;
      return {
        block: true,
        reason: `protect-acceptance.sh 执行失败（${detail}），已按 fail-closed 拦截写入。`,
      };
    }

    const stdout = result.stdout.trim();
    if (!stdout) return undefined;

    try {
      const parsed = JSON.parse(stdout) as {
        hookSpecificOutput?: {
          permissionDecision?: string;
          permissionDecisionReason?: string;
        };
      };
      const out = parsed.hookSpecificOutput;
      if (out?.permissionDecision === "deny") {
        const reason = out.permissionDecisionReason || "acceptance/ 已冻结。";
        if (ctx.hasUI) {
          ctx.ui.notify(reason, "warning");
        }
        return { block: true, reason };
      }
    } catch (err) {
      return {
        block: true,
        reason: `protect-acceptance.sh 输出解析失败: ${String(err)}`,
      };
    }

    return undefined;
  });
}
