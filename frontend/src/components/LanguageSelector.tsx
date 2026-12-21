import type { ChangeEvent } from "react";
import { useTranslation } from "react-i18next";
import { languages, selectLanguage } from "../i18n";

function handleLanguageChange(event: ChangeEvent<HTMLSelectElement>) {
  selectLanguage(event.currentTarget.value);
}

export function LanguageSelector() {
  const { t, i18n } = useTranslation();
  return (
    <select
      className="language-selector"
      aria-label={t("language")}
      value={i18n.language}
      onChange={handleLanguageChange}
    >
      {languages.map((locale) => (
        <option key={locale} lang={locale} value={locale}>
          {t(`languages.${locale}`)}
        </option>
      ))}
    </select>
  );
}
