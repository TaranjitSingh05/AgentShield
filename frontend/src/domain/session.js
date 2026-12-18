const URL_KEY = "agentshield.apiBaseUrl";
const KEY_KEY = "agentshield.apiKey";
const STRATEGY_KEY = "agentshield.strategy";

export const SETTINGS_EVENT = "agentshield-settings";

export function createMemoryStorage() {
  const map = new Map();
  return {
    getItem(key) {
      return map.has(key) ? map.get(key) : null;
    },
    setItem(key, value) {
      map.set(String(key), String(value));
    },
    removeItem(key) {
      map.delete(key);
    },
  };
}

export function createSessionStore(storage) {
  return {
    read() {
      return {
        apiBaseUrl: storage.getItem(URL_KEY) || "",
        apiKey: storage.getItem(KEY_KEY) || "",
        strategy: storage.getItem(STRATEGY_KEY) || "weighted",
      };
    },
    describe() {
      const current = this.read();
      return {
        apiBaseUrl: current.apiBaseUrl,
        strategy: current.strategy,
        hasKey: current.apiKey.length > 0,
      };
    },
    save(partial) {
      if ("apiBaseUrl" in partial) {
        storage.setItem(URL_KEY, String(partial.apiBaseUrl || "").trim());
      }
      if ("strategy" in partial && partial.strategy) {
        storage.setItem(STRATEGY_KEY, String(partial.strategy));
      }
      if ("apiKey" in partial) {
        const key = partial.apiKey;
        if (typeof key === "string" && key.length > 0) storage.setItem(KEY_KEY, key);
        else storage.removeItem(KEY_KEY);
      }
    },
    saveKey(key) {
      this.save({ apiKey: typeof key === "string" ? key : "" });
    },
  };
}

export const browserSession = createSessionStore(
  typeof sessionStorage === "undefined" ? createMemoryStorage() : sessionStorage,
);

export function describeSession() {
  return browserSession.describe();
}

export function notifySettingsChanged() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(SETTINGS_EVENT));
  }
}
