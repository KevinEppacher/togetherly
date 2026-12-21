export const sections = [
  "",
  "transactions",
  "review",
  "settlement",
  "settlements",
  "rules",
  "accounts",
  "import",
  "history",
  "settings",
] as const;
export type HouseholdSection = (typeof sections)[number];

export function parseHouseholdRoute(path: string) {
  const match = /^\/households\/([^/]+)(?:\/([^/]+))?$/.exec(path);
  if (!match) return;
  const section = sections.find((item) => item === (match[2] ?? ""));
  if (section === undefined) return;
  try {
    return { householdId: decodeURIComponent(match[1]), section };
  } catch {
    return;
  }
}

export function householdRoute(
  householdId: string,
  section: HouseholdSection = "",
) {
  return (
    "/households/" +
    encodeURIComponent(householdId) +
    (section ? "/" + section : "")
  );
}
export function batchRoute(householdId: string, batchId: string) {
  return (
    householdRoute(householdId, "transactions") +
    "?batch_id=" +
    encodeURIComponent(batchId)
  );
}
export function setupRoute() {
  return "/setup";
}
