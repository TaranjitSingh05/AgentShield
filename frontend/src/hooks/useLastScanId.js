import { useEffect, useState } from "react";
import { SCANS_EVENT, lastScanId } from "../domain/previews.js";

export function useLastScanId() {
  const [id, setId] = useState(() => lastScanId());
  useEffect(() => {
    const update = () => setId(lastScanId());
    window.addEventListener(SCANS_EVENT, update);
    return () => window.removeEventListener(SCANS_EVENT, update);
  }, []);
  return id;
}
