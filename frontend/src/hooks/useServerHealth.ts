import { useEffect, useState } from "react";
import { checkServerHealth } from "../api/health";

const HEALTH_CHECK_TIMEOUT_MS = 8_000;

type HealthResult = {
  status: "online" | "offline";
  lastChecked: Date;
};

interface ServerHealthState {
  status: "checking" | HealthResult["status"];
  lastChecked: Date | null;
  retry: () => void;
}

export function useServerHealth(): ServerHealthState {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<HealthResult | null>(null);

  function retry() {
    setResult(null);
    setAttempt((previous) => previous + 1);
  }

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => {
      finish("offline");
      controller.abort();
    }, HEALTH_CHECK_TIMEOUT_MS);

    function finish(status: HealthResult["status"]) {
      if (controller.signal.aborted) return;
      clearTimeout(timeout);
      setResult({ status, lastChecked: new Date() });
    }

    void checkServerHealth(controller.signal).then(
      () => finish("online"),
      () => finish("offline"),
    );

    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [attempt]);

  return {
    status: result?.status ?? "checking",
    lastChecked: result?.lastChecked ?? null,
    retry,
  };
}
