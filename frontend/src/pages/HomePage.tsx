import { useTranslation } from "react-i18next";
import { ServerStatus } from "../components/ServerStatus";

export function HomePage() {
  const { t } = useTranslation();
  return (
    <main className="home-page">
      <h1 className="home-heading">{t("heading")}</h1>
      <p className="privacy-note">{t("privacy")}</p>
      <ServerStatus />
    </main>
  );
}
