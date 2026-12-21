import { useTranslation } from "react-i18next";
import { Feedback } from "../Feedback";
import { useRef, useEffect } from "react";
import { accountInfo, type Workspace } from "../../workspace";
import { transactionDetails } from "../../api/transactions";
import { householdRoute, batchRoute } from "../../api/routes";
import { day, money } from "../../i18n/financial";
import { useResource } from "../../hooks/useResource";
export function TransactionDetails({
  data,
  id,
  close,
}: {
  data: Workspace;
  id: string;
  close: () => void;
}) {
  const { t, i18n } = useTranslation();
  const { data: item, error } = useResource(transactionDetails(data.base, id));
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (dialog.current?.showModal) dialog.current.showModal();
    else dialog.current?.setAttribute("open", "");
  }, []);
  const { account, owner } = accountInfo(data, item?.account_id);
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
              owner: owner?.display_name,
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
          <a
            href={
              householdRoute(data.householdId, "review") +
              "?status=all&id=" +
              encodeURIComponent(id)
            }
          >
            {t("review")}
          </a>
          <a href={batchRoute(data.householdId, item.import_batch_id)}>
            {t("viewBatch")}
          </a>
        </>
      )}
    </dialog>
  );
}
