import { useEffect, useState } from "react";

const POLL_MS = 2000;

async function request(path: string, options?: RequestInit): Promise<unknown> {
  const response = await fetch(`/api${path}`, options);
  if (response.ok) return response.json();
  if (response.status >= 500) throw new Error("The backend isn't responding.");
  const { detail } = (await response.json()) as { detail: string };
  throw new Error(detail);
}

export function post(path: string, body: object): Promise<unknown> {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function reason(cause: unknown): string {
  return cause instanceof Error ? cause.message : String(cause);
}

/** Reads a path every two seconds. Keeps the last data when a read fails. */
export function usePolled(path: string) {
  const [data, setData] = useState<unknown>(null);
  const [error, setError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function load() {
      try {
        const next = await request(path);
        if (!active) return;
        setData(next);
        setLoaded(true);
        setError(null);
      } catch (cause) {
        if (!active) return;
        setError(reason(cause));
      }
      timer = setTimeout(() => void load(), POLL_MS);
    }

    void load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [path]);

  return { data, error, loaded, setData };
}
