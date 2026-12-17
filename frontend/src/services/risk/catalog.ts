import { useCallback, useEffect, useState } from "react";
import { api, errorMessages } from "../../api";
import type { Catalog } from "./types";

let cached: Promise<Catalog> | null = null;

export function loadCatalog(): Promise<Catalog> {
  if (!cached) {
    cached = api<Catalog>("/api/risk/catalog").catch((e) => {
      cached = null;
      throw e;
    });
  }
  return cached;
}

export function useCatalog(): { catalog: Catalog | null; error: string; retry: () => void } {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setError("");
    loadCatalog()
      .then((c) => alive && setCatalog(c))
      .catch((e) => alive && setError(errorMessages(e)[0]));
    return () => {
      alive = false;
    };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { catalog, error, retry };
}
