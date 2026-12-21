import { list, object, string, nullable, boolean, invalid } from "./validation";
import { sendJson } from "./client";

export const providers = ["george", "raiffeisen"] as const;
export function provider(value: unknown) {
  return providers.find((bank) => bank === value) ?? invalid();
}
const account = object((row) => ({
  id: string(row.id),
  display_name: string(row.display_name),
  owner_id: string(row.owner_id),
  bank_provider: provider(row.bank_provider),
  is_active: boolean(row.is_active),
  iban: nullable(row.iban),
}));

export type Account = ReturnType<typeof account>;
export type AccountInput = Omit<Account, "id">;
const decodeAccounts = list(account);
const accountPath = (base: string, id?: string) =>
  base + "/accounts" + (id ? "/" + id : "");
export const accounts = (base: string) => ({
  path: accountPath(base),
  decode: decodeAccounts,
});
export const accountDetails = (base: string, id: string) => ({
  path: accountPath(base, id),
  decode: account,
});
export const saveAccount = (base: string, input: AccountInput, id?: string) =>
  sendJson(accountPath(base, id), input, account, id ? "PATCH" : "POST");
