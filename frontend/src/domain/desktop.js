export function desktopBridge() {
  if (typeof window === "undefined") return null;
  const bridge = window.agentShield;
  if (!bridge || bridge.isDesktop !== true) return null;
  return bridge;
}

export function isDesktopApp() {
  return desktopBridge() !== null;
}