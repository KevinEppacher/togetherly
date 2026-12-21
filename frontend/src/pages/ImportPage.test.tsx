import { it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { setupWorkspaceTests, change, workspace } from "../../tests/workspace";
import en from "../i18n/locales/en.json";
import { ImportPage } from "./ImportPage";
setupWorkspaceTests();
it.each([
  "imported",
  "already_imported",
  "review_required",
  "rejected",
] as const)("confirms original bytes and displays %s", async (outcome) => {
  const request = vi.fn().mockResolvedValue(
    Response.json(
      {
        outcome,
        total_count: 1,
        imported_count: outcome === "imported" ? 1 : 0,
        duplicate_count: 0,
        ambiguous_count: 0,
        missing_count: 0,
        invalid_count: 0,
        first_booking_date: null,
        last_booking_date: null,
        batch_id: outcome === "imported" ? "batch&1" : null,
        verification: "unverified",
        warnings: [],
        errors: [],
      },
      { status: outcome === "rejected" ? 422 : 200 },
    ),
  );
  vi.stubGlobal("fetch", request);
  render(<ImportPage {...workspace} />);
  change(screen.getByRole("combobox"), "a");
  const file = new File(["synthetic"], "test.csv");
  fireEvent.change(screen.getByLabelText(en.file), {
    target: { files: [file] },
  });
  screen.getByText(en.ownership_unverified);
  expect(screen.getByText(en.confirm).hasAttribute("disabled")).toBe(true);
  expect(screen.queryByLabelText(en.start)).toBeNull();
  fireEvent.click(screen.getByLabelText(en.complete));
  change(screen.getByLabelText(en.start), "2026-09-02");
  change(screen.getByLabelText(en.end), "2026-09-01");
  fireEvent.click(screen.getByLabelText(/I confirm/));
  fireEvent.click(screen.getByText(en.confirm));
  await screen.findByText(en.invalid_coverage);
  expect(request).not.toHaveBeenCalled();
  change(screen.getByLabelText(en.end), "2026-09-30");
  fireEvent.click(screen.getByText(en.confirm));
  await screen.findByText(en[outcome]);
  if (outcome === "imported")
    expect(screen.getByText(en.viewBatch).getAttribute("href")).toBe(
      "/households/one/transactions?batch_id=batch%261",
    );
  expect(request.mock.calls[0][1].body).toBe(file);
  expect(request.mock.calls[0][0]).toContain("coverage_end=2026-09-30");
});

it("blocks oversized files and resets confirmation on a new drop", () => {
  render(<ImportPage {...workspace} />);
  change(screen.getByRole("combobox"), "a");
  const input = screen.getByLabelText(en.file);
  fireEvent.click(screen.getByLabelText(/I confirm/));
  fireEvent.drop(input, {
    dataTransfer: {
      files: [new File([new Uint8Array(8 * 1024 * 1024 + 1)], "large.csv")],
    },
  });
  screen.getByText(en.file_too_large);
  expect(screen.getByLabelText<HTMLInputElement>(/I confirm/).checked).toBe(
    false,
  );
  fireEvent.click(screen.getByLabelText(/I confirm/));
  expect(screen.getByText(en.confirm).hasAttribute("disabled")).toBe(true);
});

it("submits a dropped George file only once and reports an unknown outcome without retry", async () => {
  let rejectUpload!: (reason: Error) => void;
  const request = vi.fn(
    () =>
      new Promise<Response>((_, reject) => {
        rejectUpload = reject;
      }),
  );
  vi.stubGlobal("fetch", request);
  render(
    <ImportPage
      {...workspace}
      accounts={[{ ...workspace.accounts[0], bank_provider: "george" }]}
    />,
  );
  change(screen.getByRole("combobox"), "a");
  const file = new File([new Uint8Array([255, 254, 1, 0])], "statement.csv");
  fireEvent.drop(screen.getByLabelText(en.file), {
    dataTransfer: { files: [file] },
  });
  const button = screen.getByText(en.confirm);
  fireEvent.click(button);
  expect(button.hasAttribute("disabled")).toBe(true);
  fireEvent.click(button);
  expect(request).toHaveBeenCalledWith(
    "/api/households/one/accounts/a/imports?provider=george",
    expect.objectContaining({ body: file, method: "POST" }),
  );
  rejectUpload(new Error());
  await screen.findByText(en.unknownOutcome);
  expect(request).toHaveBeenCalledOnce();
});
