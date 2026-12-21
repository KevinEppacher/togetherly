/// <reference types="vitest/jsdom" />
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import en from "../i18n/locales/en.json";
import de from "../i18n/locales/de-AT.json";

afterEach(() => {
  cleanup();
  jsdom.window.localStorage.clear();
  vi.unstubAllGlobals();
});

it("restores the saved preference at startup and persists both language choices", async () => {
  vi.stubGlobal("localStorage", jsdom.window.localStorage);
  window.localStorage.setItem("togetherly.language", "de-AT");
  const { LanguageSelector } = await import("./LanguageSelector");
  render(<LanguageSelector />);
  const selector = screen.getByRole<HTMLSelectElement>("combobox", {
    name: de.language,
  });
  expect(selector.value).toBe("de-AT");
  expect(document.documentElement.lang).toBe("de-AT");
  expect(
    screen.getAllByRole("option").map((option) => option.textContent),
  ).toEqual(Object.values(en.languages));
  for (const [locale, label] of [
    ["en", en.language],
    ["de-AT", de.language],
  ]) {
    fireEvent.change(selector, { target: { value: locale } });
    expect(await screen.findByRole("combobox", { name: label })).toBe(selector);
    expect(selector.value).toBe(locale);
    expect(document.documentElement.lang).toBe(locale);
    expect(window.localStorage.getItem("togetherly.language")).toBe(locale);
  }
});
