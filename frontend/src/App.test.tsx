/// <reference types="vitest/jsdom" />
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { App } from "./App";
import { preferredLanguage, selectLanguage } from "./i18n";
import en from "./i18n/locales/en.json";
import de from "./i18n/locales/de-AT.json";

beforeEach(() => {
  vi.stubGlobal("localStorage", jsdom.window.localStorage);
});
afterEach(() => {
  cleanup();
  selectLanguage("en");
  window.localStorage.clear();
  vi.unstubAllGlobals();
});
it("supports browser defaults and complete translations", () => {
  expect(preferredLanguage(null, "de-AT")).toBe("de-AT");
  expect(preferredLanguage(null, "fr")).toBe("en");
  expect(Object.keys(en).sort()).toEqual(Object.keys(de).sort());
});
it("shows health and restores the selected language on startup", async () => {
  selectLanguage("en");
  const request = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", request);
  render(<App />);
  await screen.findByText(en.online);
  expect(request).toHaveBeenCalledWith("/api/health", expect.anything());
  fireEvent.change(screen.getByRole("combobox"), {
    target: { value: "de-AT" },
  });
  await screen.findByText(de.online);
  expect(
    preferredLanguage(window.localStorage.getItem("togetherly.language"), "en"),
  ).toBe("de-AT");
  expect(document.documentElement.lang).toBe("de-AT");
});
it("allows retry after a failed health check", async () => {
  selectLanguage("en");
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockRejectedValueOnce(new Error())
      .mockResolvedValue(Response.json({ status: "ok" })),
  );
  render(<App />);
  fireEvent.click(await screen.findByText(en.retry));
  await screen.findByText(en.online);
});
