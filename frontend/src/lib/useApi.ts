// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
// Kopiert aus kalkulierBAR (frontend/src/hooks.ts, useApi), Kandidat für @basicbar/ui.

import { useCallback, useEffect, useRef, useState } from "react";

/** Load data on mount / when deps change; `reload()` re-runs the loader.
 *  Superseded or post-unmount responses are ignored. */
export function useApi<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const latest = useRef(0);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(load, deps);
  const reload = useCallback(() => {
    const id = ++latest.current;
    setLoading(true);
    setError(null);
    run()
      .then((result) => {
        if (id !== latest.current) return;
        setData(result);
      })
      .catch((err) => {
        if (id !== latest.current) return;
        setError(err);
      })
      .finally(() => {
        if (id === latest.current) setLoading(false);
      });
  }, [run]);
  useEffect(() => {
    reload();
    return () => {
      latest.current++;
    };
  }, [reload]);
  return { data, error, loading, reload };
}
