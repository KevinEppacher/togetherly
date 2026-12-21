import { string, type Decode } from "./validation";
export async function getJson(
  path: string,
  signal: AbortSignal,
): Promise<unknown> {
  const response = await fetch("/api/" + path, { signal, cache: "no-store" });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export type Resource<T> = { path: string; decode: Decode<T> };
export class ApiError extends Error {}
export async function read<T>(
  path: string,
  decode: Decode<T>,
  signal: AbortSignal,
) {
  return decode(await getJson(path, signal));
}

export async function send(
  path: string,
  body: BodyInit,
  contentType: string,
  method: "POST" | "PATCH" = "POST",
) {
  const response = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": contentType },
    body,
    cache: "no-store",
  });
  const data: unknown = await response.json();
  return { ok: response.ok, data };
}

export function serverError(data: unknown) {
  return new ApiError(
    data && typeof data === "object" && "detail" in data
      ? string(data.detail)
      : "failure",
  );
}

export async function sendJson<T>(
  path: string,
  input: object,
  decode: Decode<T>,
  method: "POST" | "PATCH" = "POST",
) {
  const { ok, data } = await send(
    path,
    JSON.stringify(input),
    "application/json",
    method,
  );
  if (!ok) throw serverError(data);
  return decode(data);
}
