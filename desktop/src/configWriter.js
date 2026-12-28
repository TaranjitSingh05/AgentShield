import fs from "node:fs";
import path from "node:path";

export function backupConfigFile(filePath) {
  if (!filePath || !fs.existsSync(filePath)) return null;
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  const backupPath = `${filePath}.agentshield-backup-${stamp}`;
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.copyFileSync(filePath, backupPath);
  return backupPath;
}

export function writeConfigFile(filePath, text) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, text, "utf8");
}