import os from "node:os";
import path from "node:path";

/** User-level Claude Code settings (hooks live under `hooks`). */
export function claudeCodeSettingsPath(homeDir = os.homedir()) {
  return path.join(homeDir, ".claude", "settings.json");
}

export const AGENTSHIELD_HOOK_MARKER = "agentshield-cli-hook";

function quoteCmdValue(value) {
  const text = String(value ?? "");
  if (!/[\s"&|<>^]/.test(text)) return text;
  return `"${text.replace(/"/g, '\\"')}"`;
}

function hookCommandEntry({ pythonPath, projectRoot, hookEnv, platform }) {
  const root = path.resolve(projectRoot);
  const py = path.resolve(pythonPath);
  const envPairs = {
    PYTHONUNBUFFERED: "1",
    PYTHONPATH: root,
    ...(hookEnv && typeof hookEnv === "object" ? hookEnv : {}),
  };
  if (platform === "win32") {
    const sets = Object.entries(envPairs)
      .filter(([, value]) => String(value).trim() !== "")
      .map(([key, value]) => `set ${key}=${quoteCmdValue(value)}`)
      .join("&& ");
    return {
      type: "command",
      command: `cmd /c "${sets}&& ${quoteCmdValue(py)} -m agentshield_cli hook"`,
      timeout: 120,
      onFailure: "block",
      _agentshield: AGENTSHIELD_HOOK_MARKER,
    };
  }
  const exports = Object.entries(envPairs)
    .filter(([, value]) => String(value).trim() !== "")
    .map(([key, value]) => `${key}=${quoteCmdValue(value)}`)
    .join(" ");
  return {
    type: "command",
    command: `${exports} ${quoteCmdValue(py)} -m agentshield_cli hook`,
    timeout: 120,
    onFailure: "block",
    _agentshield: AGENTSHIELD_HOOK_MARKER,
  };
}

function isAgentshieldHook(handler) {
  if (!handler || typeof handler !== "object") return false;
  if (handler._agentshield === AGENTSHIELD_HOOK_MARKER) return true;
  const args = Array.isArray(handler.args) ? handler.args : [];
  if (args.includes("agentshield_cli") && args.includes("hook")) return true;
  const command = String(handler.command || "");
  return command.includes("agentshield_cli") && command.includes("hook");
}

export function agentshieldHookFragments({ pythonPath, projectRoot, hookEnv, platform }) {
  const entry = hookCommandEntry({ pythonPath, projectRoot, hookEnv, platform });
  return {
    PreToolUse: [
      {
        matcher: "Read|WebFetch|WebSearch|Bash|Write|Edit",
        hooks: [{ ...entry }],
      },
    ],
    PostToolUse: [
      {
        matcher: "Read|WebFetch",
        hooks: [{ ...entry }],
      },
    ],
  };
}

function stripAgentshieldHooks(eventList) {
  if (!Array.isArray(eventList)) return [];
  return eventList
    .map((group) => {
      if (!group || typeof group !== "object") return null;
      const hooks = Array.isArray(group.hooks) ? group.hooks.filter((h) => !isAgentshieldHook(h)) : [];
      if (hooks.length === 0) return null;
      return { ...group, hooks };
    })
    .filter(Boolean);
}

export function mergeClaudeCodeHooks(existingText, { pythonPath, projectRoot, hookEnv, guardEnv, platform }) {
  const resolvedHookEnv = hookEnv ?? guardEnv;
  let document = {};
  const trimmed = String(existingText || "").trim();
  if (trimmed) {
    const parsed = JSON.parse(trimmed);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) document = parsed;
  }
  if (!document.hooks || typeof document.hooks !== "object" || Array.isArray(document.hooks)) {
    document.hooks = {};
  }

  const fragments = agentshieldHookFragments({
    pythonPath,
    projectRoot,
    hookEnv: resolvedHookEnv,
    platform,
  });
  for (const [eventName, incoming] of Object.entries(fragments)) {
    const current = Array.isArray(document.hooks[eventName]) ? [...document.hooks[eventName]] : [];
    const cleaned = stripAgentshieldHooks(current);
    cleaned.push(incoming[0]);
    document.hooks[eventName] = cleaned;
  }

  return `${JSON.stringify(document, null, 2)}\n`;
}

export function removeClaudeCodeHooks(existingText) {
  let document = {};
  const trimmed = String(existingText || "").trim();
  if (trimmed) {
    const parsed = JSON.parse(trimmed);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) document = parsed;
  }
  if (!document.hooks || typeof document.hooks !== "object") {
    return trimmed ? `${trimmed}\n` : "{}\n";
  }
  const nextHooks = {};
  for (const [eventName, eventList] of Object.entries(document.hooks)) {
    const stripped = stripAgentshieldHooks(eventList);
    if (stripped.length > 0) nextHooks[eventName] = stripped;
  }
  document.hooks = nextHooks;
  if (Object.keys(document.hooks).length === 0) delete document.hooks;
  return `${JSON.stringify(document, null, 2)}\n`;
}

function findAgentshieldHookGroup(eventList) {
  if (!Array.isArray(eventList)) return null;
  for (const group of eventList) {
    if (!group?.hooks) continue;
    if (group.hooks.some((h) => isAgentshieldHook(h))) return group;
  }
  return null;
}

export function assessClaudeCodeHooks(existingText, options) {
  const trimmed = String(existingText || "").trim();
  const installed = claudeCodeHooksInstalled(trimmed);
  if (!installed) {
    return {
      ok: false,
      installed: false,
      issue: "AgentShield Claude Code hooks are not installed.",
    };
  }
  const expectedText = mergeClaudeCodeHooks("{}", options);
  const expected = JSON.parse(expectedText);
  let document = {};
  if (trimmed) {
    try {
      const parsed = JSON.parse(trimmed);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) document = parsed;
    } catch {
      return { ok: false, installed: true, issue: "Claude Code settings JSON is malformed." };
    }
  }
  const mismatches = [];
  for (const eventName of ["PreToolUse", "PostToolUse"]) {
    const expectedGroup = expected.hooks?.[eventName]?.[0];
    const currentGroup = findAgentshieldHookGroup(document.hooks?.[eventName]);
    if (!expectedGroup || !currentGroup) {
      mismatches.push(`${eventName} AgentShield hook entry is missing.`);
      continue;
    }
    if (currentGroup.matcher !== expectedGroup.matcher) {
      mismatches.push(`${eventName} tool matcher was changed.`);
    }
    const expectedCmd = expectedGroup.hooks?.[0]?.command;
    const currentCmd = currentGroup.hooks?.[0]?.command;
    if (expectedCmd !== currentCmd) {
      mismatches.push(`${eventName} hook command was changed.`);
    }
    if (currentGroup.hooks?.[0]?.onFailure !== "block") {
      mismatches.push(`${eventName} hook must keep onFailure: block.`);
    }
  }
  return {
    ok: mismatches.length === 0,
    installed: true,
    issue: mismatches.join(" "),
  };
}

export function claudeCodeHooksInstalled(existingText) {
  const trimmed = String(existingText || "").trim();
  if (!trimmed) return false;
  try {
    const parsed = JSON.parse(trimmed);
    const hooks = parsed?.hooks;
    if (!hooks || typeof hooks !== "object") return false;
    for (const list of Object.values(hooks)) {
      if (!Array.isArray(list)) continue;
      for (const group of list) {
        if (!group?.hooks) continue;
        if (group.hooks.some((h) => isAgentshieldHook(h))) return true;
      }
    }
  } catch {
    return false;
  }
  return false;
}