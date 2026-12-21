import { label } from "../../domain/expenses";
import { useTranslation } from "react-i18next";
import { accountInfo, type Workspace } from "../../workspace";
import { day, money } from "../../i18n/financial";
import type {
  Transaction,
  Category,
  SortColumn,
  SortOrder,
} from "../../api/transactions";

type RowContext = {
  data: Workspace;
  options: Category[] | undefined;
  onSelect: (id: string) => void;
};
function TransactionRow({
  data,
  options,
  onSelect,
  item,
}: RowContext & { item: Transaction }) {
  const { t, i18n } = useTranslation();
  const { account, owner } = accountInfo(data, item.account_id);
  const category = options?.find((entry) => entry.id === item.category_id);
  const bookingDate = day(i18n.language, item.booking_date);
  return (
    <tr>
      <td>
        <button
          className="link"
          aria-label={t("details") + " " + bookingDate}
          onClick={() => onSelect(item.id)}
        >
          {bookingDate}
        </button>
      </td>
      <td>
        {account?.display_name}
        <br />
        {owner?.display_name}
      </td>
      <td>{item.counterparty_name || "—"}</td>
      <td>
        <span className="summary">{item.description || "—"}</span>
      </td>
      <td>{category ? label(t, category) : t("unassigned")}</td>
      <td
        className={
          BigInt(item.amount_minor) > 0n ? "amount positive" : "amount"
        }
      >
        {money(i18n.language, item.amount_minor, item.currency)}
      </td>
    </tr>
  );
}

type TableProps = RowContext & {
  items: Transaction[];
  sort: SortColumn;
  order: SortOrder;
  sortBy: (key: SortColumn) => void;
};
export function TransactionTable({
  items,
  sort,
  order,
  sortBy,
  ...context
}: TableProps) {
  const { t } = useTranslation();
  function sortable(key: SortColumn) {
    return (
      <th
        aria-sort={
          sort !== key ? "none" : order === "desc" ? "descending" : "ascending"
        }
      >
        <button onClick={() => sortBy(key)}>
          {t(key)} {sort === key ? (order === "desc" ? "↓" : "↑") : "↕"}
        </button>
      </th>
    );
  }

  if (!items.length) return <p>{t("empty")}</p>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {sortable("booking_date")}
            <th>
              {t("account")} / {t("owner")}
            </th>
            {sortable("counterparty")}
            <th>{t("description")}</th>
            <th>{t("category")}</th>
            {sortable("amount")}
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <TransactionRow key={item.id} item={item} {...context} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
