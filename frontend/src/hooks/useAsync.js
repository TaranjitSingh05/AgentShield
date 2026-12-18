import { useEffect, useState } from "react";

export function useAsync(loader, deps) {
  const [state, setState] = useState({ loading: true, error: null, data: null });
  useEffect(() => {
    let active = true;
    setState({ loading: true, error: null, data: null });
    Promise.resolve()
      .then(loader)
      .then((data) => {
        if (active) setState({ loading: false, error: null, data });
      })
      .catch((error) => {
        if (active) setState({ loading: false, error, data: null });
      });
    return () => {
      active = false;
    };
  }, deps);
  return state;
}
