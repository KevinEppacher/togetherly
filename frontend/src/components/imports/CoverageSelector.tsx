import { useTranslation } from "react-i18next";
export function CoverageSelector({
  complete,
  onChange,
}: {
  complete: boolean;
  onChange: (value: boolean) => void;
}) {
  const { t } = useTranslation();
  return (
    <>
      <label className="check">
        <input
          type="checkbox"
          checked={complete}
          onChange={(event) => onChange(event.target.checked)}
        />
        {t("complete")}
      </label>
      <p>{t("coverageHint")}</p>
      {complete && (
        <div className="fields">
          <label>
            {t("start")}
            <input name="start" type="date" required />
          </label>
          <label>
            {t("end")}
            <input name="end" type="date" required />
          </label>
        </div>
      )}
    </>
  );
}
