import { it, expect } from "vitest";
import { isOversized, validCoverage } from "./statementImport";

it("allows exactly eight MiB and rejects one additional byte", () => {
  const limit = 8 * 1024 * 1024;
  const file = new File([new Uint8Array(limit)], "statement.csv");
  expect(isOversized(file)).toBe(false);
  expect(isOversized(new File([file, "x"], "large.csv"))).toBe(true);
});

it.each([
  ["", "2026-09-01", false],
  ["2026-09-01", "", false],
  ["2026-09-02", "2026-09-01", false],
  ["2026-09-01", "2026-09-01", true],
])("validates explicit coverage from %s to %s", (start, end, valid) => {
  expect(validCoverage({ start, end })).toBe(valid);
});
