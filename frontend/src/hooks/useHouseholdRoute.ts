import { useEffect, useState } from "react";
import { householdRoute, parseHouseholdRoute, setupRoute } from "../api/routes";
import type { households } from "../api/finance";

const preference = "togetherly.household";

export function selectHousehold(id: string) {
  try {
    window.localStorage.setItem(preference, id);
  } catch {
    // Navigation works even when preference storage is blocked.
  }
  window.location.assign(householdRoute(id));
}

function initialPreference() {
  try {
    return window.localStorage.getItem(preference);
  } catch {
    return null;
  }
}

export function useHouseholdRoute(data?: ReturnType<typeof households>) {
  const path = window.location.pathname.replace(/\/$/, "");
  const [preferred] = useState(() => (path ? null : initialPreference()));
  const initialId = preferred ?? data?.[0]?.id;
  const route = path
    ? parseHouseholdRoute(path)
    : { householdId: initialId, section: "" as const };
  const current = data?.find((item) => item.id === route?.householdId);
  useEffect(() => {
    if (!path && current) {
      window.history.replaceState(null, "", householdRoute(current.id));
    }
  }, [path, current]);
  return {
    current,
    section: route?.section ?? "",
    setup: path === setupRoute() || (!path && data?.length === 0),
    home: !path || route?.section === "",
  };
}
