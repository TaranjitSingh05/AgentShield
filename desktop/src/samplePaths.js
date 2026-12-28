import fs from "node:fs";
import path from "node:path";

export function resolveSamplePaths({ projectRoot, desktopRoot }) {
  const candidates = [
    {
      harmless: path.join(projectRoot, "mcp_server", "sample_docs", "harmless.txt"),
      attack: path.join(projectRoot, "mcp_server", "sample_docs", "injection_attack.txt"),
    },
    {
      harmless: path.join(desktopRoot, "samples", "harmless.txt"),
      attack: path.join(desktopRoot, "samples", "injection_attack.txt"),
    },
  ];
  for (const pair of candidates) {
    if (fs.existsSync(pair.harmless) && fs.existsSync(pair.attack)) return pair;
  }
  throw new Error("Built-in self-test samples are missing from the app package.");
}