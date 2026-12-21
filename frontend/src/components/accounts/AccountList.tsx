import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
export function AccountList({
  data,
  onEdit,
}: {
  data: Workspace;
  onEdit: (id: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <section>
      {!data.accounts.length && <p>{t("noAccounts")}</p>}
      {data.accounts.map((item) => (
        <article key={item.id} className="panel">
          <div className="line">
            <strong>{item.display_name}</strong>
            <span className="status-badge">
              {t(item.is_active ? "active" : "archived")}
            </span>
          </div>
          <p>
            {
              data.members.find((person) => person.id === item.owner_id)
                ?.display_name
            }{" "}
            · {t(item.bank_provider)} {item.iban}
          </p>
          <button className="quiet" onClick={() => onEdit(item.id)}>
            {t("edit")}
          </button>
        </article>
      ))}
    </section>
  );
}
