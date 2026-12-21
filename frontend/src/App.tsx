import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { formats, languages, selectLanguage } from "./i18n";
import { getJson } from "./api/client";

export function App() {
  const { t, i18n } = useTranslation();
  const [attempt, retry] = useState(0);
  const [result, setResult] = useState<{
    status: "online" | "offline";
    time: Date;
  }>();
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    let active = true;
    async function check() {
      let online = false;
      try {
        online =
          (await getJson<{ status: string }>("health", controller.signal))
            .status === "ok";
      } catch {
        /* Connection failures share a translated status. */
      } finally {
        clearTimeout(timer);
      }
      if (active)
        setResult({ status: online ? "online" : "offline", time: new Date() });
    }
    void check();
    return () => {
      active = false;
      clearTimeout(timer);
      controller.abort();
    };
  }, [attempt]);
  const status = result?.status ?? "checking";
  return (
    <>
      <header>
        <strong>
          <svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
            <rect width="36" height="36" rx="11" fill="#164a42" />
            <g fill="none" strokeWidth="3" transform="rotate(-35 18 18)">
              <circle cx="13" cy="18" r="8" stroke="#abecd0" />
              <circle cx="23" cy="18" r="8" stroke="white" />
            </g>
          </svg>
          {t("brand")}
        </strong>
        <select
          aria-label={t("language")}
          value={i18n.language}
          onChange={(event) => selectLanguage(event.target.value)}
        >
          {Object.entries(languages).map(([id, name]) => (
            <option key={id} lang={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      </header>
      <main>
        <h1>{t("heading")}</h1>
        <p>{t("privacy")}</p>
        <section role="status">
          <div>
            <b>{t("server")}</b>
            {result && (
              <small>
                {t("checked", {
                  time: formats(i18n.language).date.format(result.time),
                })}
              </small>
            )}
          </div>
          <span className={status}>{t(status)}</span>
          {status === "offline" && (
            <button
              onClick={() => {
                setResult(undefined);
                retry(attempt + 1);
              }}
            >
              {t("retry")}
            </button>
          )}
        </section>
      </main>
    </>
  );
}
