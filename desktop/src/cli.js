const RESET_SETUP_FLAGS = new Set(["--reset-setup", "--reset-first-run"]);

export function shouldResetSetup(argv = process.argv, env = process.env) {
  const args = Array.isArray(argv) ? argv : [];
  if (args.some((entry) => RESET_SETUP_FLAGS.has(String(entry)))) return true;
  const raw = String(env.AGENTSHIELD_RESET_SETUP || "").trim().toLowerCase();
  return raw === "1" || raw === "true" || raw === "yes";
}

export function chooseStartRoute(userConfig) {
  return userConfig?.setupComplete ? "#/" : "#/setup";
}