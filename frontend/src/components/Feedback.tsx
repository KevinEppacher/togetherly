import { useTranslation } from "react-i18next";
export function Feedback({ error }: { error?: string }) {
  const { t } = useTranslation();
  return error ? (
    <p role="alert">{t([error, "failure"])}</p>
  ) : (
    <p aria-live="polite">{t("loading")}</p>
  );
}
