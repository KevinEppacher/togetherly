import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../workspace";
import { useTransactions } from "../hooks/useTransactions";
import { Feedback } from "../components/Feedback";
import { TransactionFilters } from "../components/transactions/TransactionFilters";
import { TransactionDetails } from "../components/transactions/TransactionDetails";
import { TransactionPagination } from "../components/transactions/TransactionPagination";
import { TransactionTable } from "../components/transactions/TransactionTable";

export function TransactionsPage(data: Workspace) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState("");
  const { records, options, batch, applyFilters, sorting, pagination } =
    useTransactions(data.base, data.householdId);
  return (
    <>
      <h1>{t("transactions")}</h1>
      <TransactionFilters
        data={data}
        options={options.data}
        batch={batch}
        apply={applyFilters}
      />
      {options.error && <Feedback error={options.error} />}
      {!records.data ? (
        <Feedback error={records.error} />
      ) : (
        <>
          <TransactionPagination {...pagination} total={records.data.total} />
          <TransactionTable
            data={data}
            options={options.data}
            items={records.data.items}
            {...sorting}
            onSelect={setSelected}
          />
        </>
      )}
      {selected && (
        <TransactionDetails
          data={data}
          id={selected}
          close={() => setSelected("")}
        />
      )}
    </>
  );
}
