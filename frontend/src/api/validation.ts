export type Decode<T> = (value: unknown) => T;
export function invalid(): never {
  throw Error("unexpected_response");
}
export function string(value: unknown) {
  return typeof value === "string" ? value : invalid();
}
export function integer(value: unknown) {
  return typeof value === "number" && Number.isSafeInteger(value)
    ? value
    : invalid();
}
export function boolean(value: unknown) {
  return typeof value === "boolean" ? value : invalid();
}
export function optional<T>(decode: Decode<T>) {
  return (value: unknown) => (value === null ? null : decode(value));
}
export function list<T>(decode: Decode<T>) {
  return (value: unknown) =>
    Array.isArray(value) ? value.map(decode) : invalid();
}

export function object<T>(
  decode: (fields: Record<string, unknown>) => T,
): Decode<T> {
  return (value) => {
    if (!value || typeof value !== "object" || Array.isArray(value)) invalid();
    return decode(value as Record<string, unknown>);
  };
}
export const nullable = optional(string);
