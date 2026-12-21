import { minorUnits } from "../i18n/financial";

export function serializeFilters(
  form: FormData,
  batch: string | null,
): string | null {
  const params = new URLSearchParams();
  for (const [key, value] of form) {
    if (!value) continue;
    if (key === "min_minor" || key === "max_minor") {
      const cents = minorUnits(String(value));
      if (cents === null) return null;
      params.set(key, cents);
    } else params.set(key, String(value));
  }
  const start = params.get("start"),
    end = params.get("end");
  const min = params.get("min_minor"),
    max = params.get("max_minor");
  if (start && end && start > end) return null;
  if (min && max && BigInt(min) > BigInt(max)) return null;
  if (batch) params.set("batch_id", batch);
  return params.toString();
}
