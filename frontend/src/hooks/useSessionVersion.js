import { useEffect, useState } from "react";
import { SETTINGS_EVENT } from "../domain/session.js";

export function useSessionVersion() {
  const [version, setVersion] = useState(0);
  useEffect(() => {
    const update = () => setVersion((current) => current + 1);
    window.addEventListener(SETTINGS_EVENT, update);
    return () => window.removeEventListener(SETTINGS_EVENT, update);
  }, []);
  return version;
}
