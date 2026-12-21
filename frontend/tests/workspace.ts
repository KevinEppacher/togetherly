/// <reference types="vitest/jsdom" />
import { beforeEach, afterEach, vi } from "vitest";
import { fireEvent, cleanup } from "@testing-library/react";
import { selectLanguage } from "../src/i18n";
import type { Workspace } from "../src/workspace";

export const workspace: Workspace = {
  householdId: "one",
  base: "households/one",
  members: [{ id: "owner", display_name: "Test", preferred_locale: "en" }],
  accounts: [
    {
      id: "a",
      bank_provider: "raiffeisen",
      display_name: "Synthetic",
      iban: null,
      is_active: true,
      owner_id: "owner",
    },
  ],
};
export const transaction = {
  id: "t",
  account_id: "a",
  description: "Überweisung",
  counterparty_name: null,
  category_id: null,
  booking_date: "2026-09-01",
  amount_minor: "-9223372036854775808",
  currency: "EUR",
};
export const page = { items: [transaction], total: 42 };
export function change(input: HTMLElement, value: string) {
  fireEvent.change(input, { target: { value } });
}
export function setupWorkspaceTests() {
  beforeEach(() => {
    vi.stubGlobal("localStorage", jsdom.window.localStorage);
    selectLanguage("en");
  });
  afterEach(() => {
    cleanup();
    jsdom.window.localStorage.clear();
    window.history.replaceState(null, "", "/");
    vi.unstubAllGlobals();
  });
}
