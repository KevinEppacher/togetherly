import { batchRoute, householdRoute } from "../api/routes";
import { useState, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { categories, page, detail, type Workspace } from "../api/finance";
import { useResource } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";
import { day, money, minorUnits } from "../i18n/financial";
import { providers } from "./AccountsPage";

const size = 25;
function Filters({
  data,
  apply,
  batch,
  options,
}: {
  options: ReturnType<typeof useResource<ReturnType<typeof categories>>>;
  data: Workspace;
  apply: (params: string) => void;
  batch: string | null;
}) {
  const { t } = useTranslation();
  const [invalid, setInvalid] = useState(false);
  return (
    <form
      className="panel"
      onReset={() => {
        setInvalid(false);
        apply("");
      }}
      onSubmit={(event) => {
        event.preventDefault();
        const params = new URLSearchParams();
        for (const [key, value] of new FormData(event.currentTarget)) {
          if (!value) continue;
          if (key === "min_minor" || key === "max_minor") {
            const cents = minorUnits(String(value));
            if (cents === null) {
              setInvalid(true);
              return;
            }
            params.set(key, cents);
          } else params.set(key, String(value));
        }
        if (
          (params.get("start") ?? "") > (params.get("end") ?? "9999-12-31") ||
          BigInt(params.get("min_minor") ?? 0) >
            BigInt(params.get("max_minor") ?? 2n ** 63n)
        ) {
          setInvalid(true);
          return;
        }
        if (batch) params.set("batch_id", batch);
        setInvalid(false);
        apply(params.toString());
      }}
    >
      {batch && <p>{t("batchFilter")}</p>}
      <div className="fields filters">
        <label>
          {t("search")}
          <input type="search" name="q" maxLength={256} />
        </label>
        <label>
          {t("account")}
          <select name="account_id">
            <option value="">{t("all")}</option>
            {data.accounts.map((item) => (
              <option key={item.id} value={item.id}>
                {item.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("owner")}
          <select name="owner_id">
            <option value="">{t("all")}</option>
            {data.members.map((item) => (
              <option key={item.id} value={item.id}>
                {item.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("provider")}
          <select name="provider">
            <option value="">{t("all")}</option>
            {providers.map((item) => (
              <option key={item} value={item}>
                {t(item)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("direction")}
          <select name="direction">
            <option value="">{t("all")}</option>
            {["incoming", "outgoing"].map((item) => (
              <option key={item} value={item}>
                {t(item)}
              </option>
            ))}
          </select>
        </label>
        {["start", "end"].map((key) => (
          <label key={key}>
            {t(key)}
            <input name={key} type="date" />
          </label>
        ))}
        {["min_minor", "max_minor"].map((key) => (
          <label key={key}>
            {t(key)}
            <input name={key} inputMode="decimal" maxLength={20} />
          </label>
        ))}
        {!!options.data?.length && (
          <label>
            {t("category")}
            <select name="category_id">
              <option value="">{t("all")}</option>
              {options.data.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
        )}
        <div>
          <button>{t("apply")}</button>
          <button type="reset" className="quiet">
            {t("reset")}
          </button>
        </div>
      </div>
      {invalid && <Feedback error="invalid_input" />}
    </form>
  );
}
function Details({
  data,
  id,
  close,
}: {
  data: Workspace;
  id: string;
  close: () => void;
}) {
  const { t, i18n } = useTranslation();
  const { data: item, error } = useResource(
    data.base + "/transactions/" + id,
    detail,
  );
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (dialog.current?.showModal) dialog.current.showModal();
    else dialog.current?.setAttribute("open", "");
  }, []);
  const account = data.accounts.find((bank) => bank.id === item?.account_id);
  const locale = i18n.language;
  return (
    <dialog ref={dialog} onClose={close} aria-label={t("details")}>
      <div className="line">
        <h2>{t("details")}</h2>
        <button className="quiet" onClick={close}>
          {t("close")}
        </button>
      </div>
      {!item ? (
        <Feedback error={error} />
      ) : (
        <>
          <dl>
            {Object.entries({
              amount:
                money(locale, item.amount_minor, item.currency) +
                " " +
                item.currency,
              booking_date: day(locale, item.booking_date),
              account: account?.display_name,
              owner: data.members.find(
                (member) => member.id === account?.owner_id,
              )?.display_name,
              counterparty: item.counterparty_name,
              partnerIban: item.counterparty_iban,
              description: item.description,
              secondary:
                item.secondary_date && day(locale, item.secondary_date),
              timestamp: item.source_timestamp?.replace("T", " "),
              batch: item.import_batch_id,
            }).map(([label, value]) => (
              <div key={label}>
                <dt>{t(label)}</dt>
                <dd>{value || "—"}</dd>
              </div>
            ))}
          </dl>
          <a href={batchRoute(data.householdId, item.import_batch_id)}>
            {t("viewBatch")}
          </a>
        </>
      )}
    </dialog>
  );
}

export function TransactionsPage(data: Workspace) {
  const { t, i18n } = useTranslation();
  const [filters, setFilters] = useState(() => {
    const batch = new URLSearchParams(location.search).get("batch_id");
    return batch ? new URLSearchParams({ batch_id: batch }).toString() : "";
  });
  const [current, setCurrent] = useState(1);
  const [sort, setSort] = useState("booking_date");
  const [order, setOrder] = useState("desc");
  const [selected, setSelected] = useState("");
  const params = new URLSearchParams(filters);
  const batch = params.get("batch_id");
  const { data: records, error } = useResource(
    data.base +
      "/transactions?" +
      new URLSearchParams({
        ...Object.fromEntries(params),
        sort,
        order,
        page: String(current),
        size: String(size),
      }),
    page,
  );
  const options = useResource(data.base + "/categories", categories);
  function applyFilters(value: string) {
    setFilters(value);
    setCurrent(1);
    const batchId = new URLSearchParams(value).get("batch_id");
    const route = batchId
      ? batchRoute(data.householdId, batchId)
      : householdRoute(data.householdId, "transactions");
    window.history.replaceState(null, "", route);
  }

  function sortable(key: string) {
    return (
      <th
        aria-sort={
          sort !== key ? "none" : order === "desc" ? "descending" : "ascending"
        }
      >
        <button
          onClick={() => {
            setOrder(sort === key && order === "asc" ? "desc" : "asc");
            setSort(key);
            setCurrent(1);
          }}
        >
          {t(key)} {sort === key ? (order === "desc" ? "↓" : "↑") : "↕"}
        </button>
      </th>
    );
  }
  return (
    <>
      <h1>{t("transactions")}</h1>
      <Filters
        options={options}
        data={data}
        batch={batch}
        apply={applyFilters}
      />
      {options.error && <Feedback error={options.error} />}
      {!records ? (
        <Feedback error={error} />
      ) : (
        <>
          <div className="line">
            <strong>
              {t("matches", {
                total: records.total.toLocaleString(i18n.language),
              })}
            </strong>
            <div>
              <button
                className="quiet"
                disabled={current === 1}
                onClick={() => setCurrent(current - 1)}
              >
                {t("prev")}
              </button>{" "}
              {current}{" "}
              <button
                className="quiet"
                disabled={current * size >= records.total}
                onClick={() => setCurrent(current + 1)}
              >
                {t("next")}
              </button>
            </div>
          </div>
          {!records.items.length ? (
            <p>{t("empty")}</p>
          ) : (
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
                  {records.items.map((item) => {
                    const account = data.accounts.find(
                      (bank) => bank.id === item.account_id,
                    );
                    const owner = data.members.find(
                      (person) => person.id === account?.owner_id,
                    );
                    return (
                      <tr key={item.id}>
                        <td>
                          <button
                            className="link"
                            aria-label={
                              t("details") +
                              " " +
                              day(i18n.language, item.booking_date)
                            }
                            onClick={() => setSelected(item.id)}
                          >
                            {day(i18n.language, item.booking_date)}
                          </button>
                        </td>
                        <td>
                          {account?.display_name}
                          <br />
                          {owner?.display_name}
                        </td>
                        <td>{item.counterparty_name || "—"}</td>
                        <td>
                          <span className="summary">
                            {item.description || "—"}
                          </span>
                        </td>
                        <td>
                          {options.data?.find(
                            (category) => category.id === item.category_id,
                          )?.name ?? t("unassigned")}
                        </td>
                        <td
                          className={
                            BigInt(item.amount_minor) > 0n
                              ? "amount positive"
                              : "amount"
                          }
                        >
                          {money(
                            i18n.language,
                            item.amount_minor,
                            item.currency,
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
      {selected && (
        <Details data={data} id={selected} close={() => setSelected("")} />
      )}
    </>
  );
}
