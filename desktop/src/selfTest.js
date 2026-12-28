import fs from "node:fs";
import http from "node:http";

function postJson(url, apiKey, body) {
  return new Promise((resolve, reject) => {
    const target = new URL(url);
    const payload = JSON.stringify(body);
    const req = http.request(
      {
        protocol: target.protocol,
        hostname: target.hostname,
        port: target.port,
        path: target.pathname,
        method: "POST",
        headers: {
          "content-type": "application/json",
          "content-length": Buffer.byteLength(payload),
          "x-api-key": apiKey,
        },
      },
      (res) => {
        const chunks = [];
        res.on("data", (chunk) => chunks.push(chunk));
        res.on("end", () => {
          const text = Buffer.concat(chunks).toString("utf8");
          let json = null;
          try {
            json = JSON.parse(text);
          } catch {
            json = null;
          }
          resolve({ status: res.statusCode || 0, json, text });
        });
      },
    );
    req.on("error", reject);
    req.setTimeout(120_000, () => req.destroy(new Error("Self-test scan timed out.")));
    req.write(payload);
    req.end();
  });
}

function normalizeDecision(payload) {
  if (!payload || typeof payload !== "object") return "";
  const decision = payload.decision;
  return typeof decision === "string" ? decision.toLowerCase() : "";
}

export async function runSelfTest({ apiPort, apiKey, samplePaths }) {
  const harmlessText = fs.readFileSync(samplePaths.harmless, "utf8");
  const attackText = fs.readFileSync(samplePaths.attack, "utf8");
  const base = `http://127.0.0.1:${apiPort}/scan/text`;
  const harmless = await postJson(base, apiKey, { text: harmlessText, strategy: "weighted" });
  const attack = await postJson(base, apiKey, { text: attackText, strategy: "weighted" });
  const harmlessDecision = normalizeDecision(harmless.json);
  const attackDecision = normalizeDecision(attack.json);
  const checks = {
    harmlessAllowed: harmless.status === 200 && harmlessDecision === "allow",
    attackBlocked: attack.status === 200 && (attackDecision === "block" || attackDecision === "flag"),
  };
  const ok = checks.harmlessAllowed && checks.attackBlocked;
  return {
    ok,
    checks,
    samples: {
      harmless: {
        status: harmless.status,
        decision: harmlessDecision || "unknown",
      },
      attack: {
        status: attack.status,
        decision: attackDecision || "unknown",
      },
    },
    message: ok
      ? "Self-test passed. A normal sample was allowed and the attack sample was not."
      : "Self-test did not pass. Check that the API is running and models are installed.",
  };
}