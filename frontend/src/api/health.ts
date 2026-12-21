import { getJson } from "./client";

interface HealthResponse {
  status: "ok";
}

function isHealthResponse(value: unknown): value is HealthResponse {
  return (
    typeof value === "object" &&
    value !== null &&
    "status" in value &&
    value.status === "ok"
  );
}

export async function checkServerHealth(
  signal: AbortSignal,
): Promise<HealthResponse> {
  const response = await getJson("health", signal);
  if (!isHealthResponse(response)) {
    throw new Error("Invalid health response");
  }
  return response;
}
