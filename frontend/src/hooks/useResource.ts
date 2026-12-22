import { useEffect, useState } from "react";
import { ApiError, read, type Resource } from "../api/client";

export function useResource<T>({ path, decode }: Resource<T>, revision = 0) {
  const [state, setState] = useState<{
    path: string;
    revision: number;
    data?: T;
    error?: string;
  }>();
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    read(path, decode, signal).then(
      (data) => {
        if (!signal.aborted) setState({ path, revision, data });
      },
      () => {
        if (!signal.aborted) setState({ path, revision, error: "failure" });
      },
    );
    return () => controller.abort();
  }, [path, decode, revision]);
  return state?.path === path && state.revision === revision
    ? state
    : { path, revision };
}

export function useSubmission() {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function run(action: () => Promise<void>, fallback = "failure") {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      await action();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : fallback);
    } finally {
      setPending(false);
    }
  }
  return { pending, error, run };
}
