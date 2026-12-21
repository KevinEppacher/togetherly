import { useTranslation } from "react-i18next";
import { useServerHealth } from "../hooks/useServerHealth";
import { formats } from "../i18n";

export function ServerStatus() {
  const { t, i18n } = useTranslation();
  const { status, lastChecked, retry } = useServerHealth();
  return (
    <section className="server-status" role="status">
      <div className="server-details">
        <b>{t("server")}</b>
        {lastChecked && (
          <small className="last-checked">
            {t("checked", {
              time: formats(i18n.language).date.format(lastChecked),
            })}
          </small>
        )}
      </div>
      <span className={`status-badge ${status}`}>{t(status)}</span>
      {status === "offline" && (
        <button className="retry-button" type="button" onClick={retry}>
          {t("retry")}
        </button>
      )}
    </section>
  );
}
