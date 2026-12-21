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
  expect(en.languages).toEqual(de.languages);
  expect(preferredLanguage("invalid", "de-DE")).toBe("de-AT");
});

it("renders the shell and translates the page without rechecking health", async () => {
  selectLanguage("en");
  const request = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", (url: string, options: RequestInit) =>
    url === "/api/households"
      ? Promise.resolve(Response.json([]))
      : request(url, options),
  );
  render(<App />);
  expect(screen.getByRole("banner").textContent).toContain(en.brand);
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    en.heading,
  );
  expect(screen.getByRole("main").textContent).toContain(en.privacy);
  expect(screen.getByRole("status").textContent).toContain(en.checking);
  await screen.findByText(en.online);
  expect(request).toHaveBeenCalledWith("/api/health", expect.anything());
  fireEvent.change(
    screen.getByRole("combobox", {
      name: document.documentElement.lang === "en" ? en.language : de.language,
    }),
    {
      target: { value: "de-AT" },
    },
  );
  await screen.findByText(de.online);
  expect(
    preferredLanguage(window.localStorage.getItem("togetherly.language"), "en"),
  ).toBe("de-AT");
  expect(document.documentElement.lang).toBe("de-AT");
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    de.heading,
  );
  expect(screen.getByRole("main").textContent).toContain(de.privacy);
  fireEvent.change(
    screen.getByRole("combobox", {
      name: document.documentElement.lang === "en" ? en.language : de.language,
    }),
    { target: { value: "en" } },
  );
  await screen.findByText(en.online);
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    en.heading,
  );
  expect(request).toHaveBeenCalledTimes(1);
});

it("allows retry after a failed health check", async () => {
  selectLanguage("en");
  const health = vi
    .fn()
    .mockRejectedValueOnce(new Error())
    .mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", (url: string) =>
    url === "/api/health" ? health() : Promise.resolve(Response.json([])),
  );
  render(<App />);
  await screen.findByText(en.offline);
  expect(screen.getByRole("status").textContent).toContain(
    en.checked.split("{{")[0],
  );
  fireEvent.click(await screen.findByText(en.retry));
  await screen.findByText(en.online);
});
