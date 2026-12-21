import { useTranslation } from "react-i18next";
import { LanguageSelector } from "./LanguageSelector";
import { Logo } from "./Logo";

export function Header() {
  const { t } = useTranslation();
  return (
    <header className="app-header">
      <strong className="app-brand">
        <Logo />
        {t("brand")}
      </strong>
      <LanguageSelector />
    </header>
  );
}
