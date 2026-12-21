import { list, object, string } from "./validation";
import { sendJson } from "./client";
const household = object((row) => ({
  id: string(row.id),
  name: string(row.name),
}));
const member = object((row) => ({
  id: string(row.id),
  display_name: string(row.display_name),
  preferred_locale: string(row.preferred_locale),
}));

export const households = { path: "households", decode: list(household) };
const decodeMembers = list(member);
export const members = (base: string) => ({
  path: base + "/members",
  decode: decodeMembers,
});
export type Household = ReturnType<typeof household>;
export type Member = ReturnType<typeof member>;
export type MemberInput = Omit<Member, "id">;
export const setup = (name: string, members: MemberInput[]) =>
  sendJson("households", { name, members }, household);
export const addMember = (base: string, input: MemberInput) =>
  sendJson(base + "/members", input, member);
