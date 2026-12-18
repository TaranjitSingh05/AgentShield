const SENSITIVE_KEYS = new Set([
  "text",
  "matched_text",
  "segments",
  "apikey",
  "api_key",
  "authorization",
  "token",
  "password",
  "secret",
  "artifact",
]);

export function omitSensitive(value) {
  if (Array.isArray(value)) return value.map(omitSensitive);
  if (value && typeof value === "object") {
    const clean = {};
    for (const [key, inner] of Object.entries(value)) {
      if (SENSITIVE_KEYS.has(key) || SENSITIVE_KEYS.has(key.toLowerCase())) continue;
      clean[key] = omitSensitive(inner);
    }
    return clean;
  }
  return value;
}
