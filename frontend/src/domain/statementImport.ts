import type { Coverage } from "../api/imports";
const maxFileBytes = 8 * 1024 * 1024;
export function isOversized(file: File) {
  return file.size > maxFileBytes;
}
export function validCoverage({ start, end }: Coverage) {
  return Boolean(start && end && start <= end);
}
