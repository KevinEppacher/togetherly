import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en.json";
import de from "./locales/de-AT.json";

const resources = { "de-AT": { translation: de }, en: { translation: en } };
export const languages = Object.keys(resources);
const languageStorageKey = "togetherly.language";

export function preferredLanguage(saved: string | null, browser: string) {
  if (saved && languages.includes(saved)) return saved;
  return /^de(-|$)/i.test(browser) ? "de-AT" : "en";
}

function savedLanguage() {
  try {
    return window.localStorage.getItem(languageStorageKey);
  } catch {
    return null;
  }
}

i18n.on("languageChanged", (language) => {
  document.documentElement.lang = language;
});
void i18n.use(initReactI18next).init({
  resources,
  lng: preferredLanguage(savedLanguage(), navigator.language),
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

export function selectLanguage(language: string) {
  void i18n.changeLanguage(language);
  try {
    window.localStorage.setItem(languageStorageKey, language);
  } catch {
    /* Storage may be disabled. */
  }
}

export const formats = (locale: string) => ({
  date: new Intl.DateTimeFormat(locale, {
    dateStyle: "short",
    timeStyle: "short",
  }),
  number: new Intl.NumberFormat(locale),
  currency: (currency: string) =>
    new Intl.NumberFormat(locale, { style: "currency", currency }),
});
