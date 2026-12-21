import { it, expect } from "vitest";
import { serializeFilters } from "./transactionFilters";
function form(fields: Record<string, string>) {
  const data = new FormData();
  for (const [key, value] of Object.entries(fields)) data.set(key, value);
  return data;
}

it("keeps exact boundaries, search text and batch IDs and omits empty controls", () => {
  const filters = serializeFilters(
    form({
      min_minor: "92233720368547758.07",
      max_minor: "92233720368547758,08",
      q: " A&B + Ö ",
      owner_id: "",
    }),
    "batch&one",
  );
  expect(filters).toBe(
    "min_minor=9223372036854775807&max_minor=9223372036854775808&q=+A%26B+%2B+%C3%96+&batch_id=batch%26one",
  );
});
it.each<Record<string, string>>([
  { min_minor: "0.001" },
  { max_minor: "92233720368547758.09" },
  { min_minor: "92233720368547758.08", max_minor: "92233720368547758.07" },
  { start: "2026-09-02", end: "2026-09-01" },
])("rejects invalid filters %j", (fields) => {
  expect(serializeFilters(form(fields), null)).toBeNull();
});
