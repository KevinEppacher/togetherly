import { it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { setupWorkspaceTests, change, workspace } from "../../tests/workspace";
import en from "../i18n/locales/en.json";
import { AccountsPage } from "./AccountsPage";
import { AccountForm } from "../components/accounts/AccountForm";
setupWorkspaceTests();
it("submits the selected owner and shows a localized account conflict", async () => {
  const request = vi
    .fn()
    .mockResolvedValue(
      Response.json({ detail: "duplicate_iban" }, { status: 409 }),
    );
  vi.stubGlobal("fetch", request);
  render(<AccountsPage {...workspace} />);
  change(screen.getByLabelText(en.display), "Checking");
  fireEvent.click(screen.getByText(en.save));
  await screen.findByText(en.duplicate_iban);
  expect(JSON.parse(request.mock.calls[0][1].body)).toMatchObject({
    display_name: "Checking",
    owner_id: "owner",
    bank_provider: "george",
  });
});

it.each([
  { action: "create", original: undefined, active: true },
  { action: "archive", original: workspace.accounts[0], active: false },
  {
    action: "reactivate",
    original: { ...workspace.accounts[0], is_active: false },
    active: true,
  },
])(
  "saves the correct account fields for $action",
  async ({ original, active }) => {
    const request = vi
      .fn()
      .mockResolvedValue(
        Response.json({ ...workspace.accounts[0], is_active: active }),
      );
    vi.stubGlobal("fetch", request);
    const saved = vi.fn();
    render(
      <AccountForm
        data={workspace}
        original={original}
        cancel={vi.fn()}
        onSaved={saved}
      />,
    );
    change(screen.getByLabelText(en.display), "Edited");
    change(screen.getByLabelText(en.provider), "raiffeisen");
    change(
      screen.getByLabelText(en.iban),
      original ? "  AT000000000000000001 " : " ",
    );
    if (original) fireEvent.click(screen.getByLabelText(en.active));
    fireEvent.click(screen.getByText(en.save));
    await waitFor(() => expect(saved).toHaveBeenCalledOnce());
    const [path, options] = request.mock.calls[0];
    expect(path).toBe("/api/households/one/accounts" + (original ? "/a" : ""));
    expect(options.method).toBe(original ? "PATCH" : "POST");
    expect(JSON.parse(options.body)).toEqual({
      display_name: "Edited",
      owner_id: "owner",
      bank_provider: "raiffeisen",
      iban: original ? "AT000000000000000001" : null,
      is_active: active,
    });
  },
);

it("loads full identity only when editing and reports a locked identity", async () => {
  const request = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({ ...workspace.accounts[0], iban: "AT000000000000000001" }),
    )
    .mockResolvedValueOnce(
      Response.json({ detail: "identity_locked" }, { status: 409 }),
    );
  vi.stubGlobal("fetch", request);
  render(
    <AccountsPage
      {...workspace}
      accounts={[{ ...workspace.accounts[0], iban: "****0001" }]}
    />,
  );
  screen.getByText(/\*\*\*\*0001/);
  expect(request).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText(en.edit));
  await screen.findByDisplayValue("AT000000000000000001");
  change(screen.getByLabelText(en.provider), "george");
  fireEvent.click(screen.getByText(en.save));
  await screen.findByText(en.identity_locked);
});
