import type { Account } from "./api/accounts";
import type { Member } from "./api/households";
export type Workspace = {
  householdId: string;
  base: string;
  accounts: Account[];
  members: Member[];
};

export function accountInfo(data: Workspace, id: string | undefined) {
  const account = data.accounts.find((item) => item.id === id);
  const owner = data.members.find((person) => person.id === account?.owner_id);
  return { account, owner };
}
