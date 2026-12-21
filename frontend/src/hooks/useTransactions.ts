import { useState } from "react";
import {
  transactions,
  categories,
  type SortColumn,
  type SortOrder,
} from "../api/transactions";
import { batchRoute, householdRoute } from "../api/routes";
import { useResource } from "./useResource";
const size = 25;

export function useTransactions(base: string, householdId: string) {
  const [filters, setFilters] = useState(() => {
    const batch = new URLSearchParams(location.search).get("batch_id");
    return batch ? new URLSearchParams({ batch_id: batch }).toString() : "";
  });
  const [current, setCurrent] = useState(1);
  const [sort, setSort] = useState<SortColumn>("booking_date");
  const [order, setOrder] = useState<SortOrder>("desc");

  const batch = new URLSearchParams(filters).get("batch_id");
  const records = useResource(
    transactions(base, { filters, sort, order, page: current, size }),
  );
  const options = useResource(categories(base));
  function sortBy(key: SortColumn) {
    setOrder(sort === key && order === "asc" ? "desc" : "asc");
    setSort(key);
    setCurrent(1);
  }
  function applyFilters(value: string) {
    setFilters(value);
    setCurrent(1);
    const batchId = new URLSearchParams(value).get("batch_id");
    const route = batchId
      ? batchRoute(householdId, batchId)
      : householdRoute(householdId, "transactions");
    window.history.replaceState(null, "", route);
  }

  return {
    records,
    options,
    batch,
    applyFilters,
    pagination: { current, size, onChange: setCurrent },
    sorting: { sort, order, sortBy },
  };
}
