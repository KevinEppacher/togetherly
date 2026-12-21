import { useTranslation } from "react-i18next";
export function TransactionPagination({
  current,
  size,
  total,
  onChange,
}: {
  current: number;
  size: number;
  total: number;
  onChange: (page: number) => void;
}) {
  const { t, i18n } = useTranslation();
  return (
    <div className="line">
      <strong>
        {t("matches", {
          total: total.toLocaleString(i18n.language),
        })}
      </strong>
      <div>
        <button
          className="quiet"
          disabled={current === 1}
          onClick={() => onChange(current - 1)}
        >
          {t("prev")}
        </button>{" "}
        {current}{" "}
        <button
          className="quiet"
          disabled={current * size >= total}
          onClick={() => onChange(current + 1)}
        >
          {t("next")}
        </button>
      </div>
    </div>
  );
}
