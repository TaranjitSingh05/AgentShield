import fs from "node:fs";

const KEY_PATTERN = /^[A-Za-z_][A-Za-z0-9_]*$/;

export function parseEnvLine(line) {
  const trimmed = String(line || "").trim();
  if (!trimmed || trimmed.startsWith("#")) return null;
  const body = trimmed.startsWith("export ") ? trimmed.slice(7).trim() : trimmed;
  const eq = body.indexOf("=");
  if (eq <= 0) return null;
  const key = body.slice(0, eq).trim();
  if (!KEY_PATTERN.test(key)) return null;
  let value = body.slice(eq + 1).trim();
  if (value.length >= 2) {
    const quote = value[0];
    if ((quote === '"' || quote === "'") && value.endsWith(quote)) {
      return { key, value: value.slice(1, -1) };
    }
  }
  const comment = value.search(/\s+#/);
  if (comment !== -1) value = value.slice(0, comment).trim();
  return { key, value };
}

export function applyEnvFile(filePath, env) {
  if (!filePath || !fs.existsSync(filePath)) return;
  const text = fs.readFileSync(filePath, "utf8").replace(/^\uFEFF/, "");
  for (const line of text.split(/\r?\n/)) {
    const parsed = parseEnvLine(line);
    if (!parsed) continue;
    const current = env[parsed.key];
    if (typeof current === "string" && current.trim()) continue;
    env[parsed.key] = parsed.value;
  }
}

export function redactLine(line, secrets) {
  let text = String(line);
  text = text.replace(
    /(api[_-]?key|secret|token|password|authorization)\s*[=:]\s*\S+/gi,
    "$1=[redacted]",
  );
  const list = Array.isArray(secrets) ? secrets : [secrets];
  for (const secret of list) {
    if (typeof secret !== "string") continue;
    const value = secret.trim();
    if (value.length < 6) continue;
    text = text.split(value).join("[redacted]");
  }
  return text;
}
