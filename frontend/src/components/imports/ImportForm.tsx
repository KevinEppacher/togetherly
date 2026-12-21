import { useTranslation } from "react-i18next";
import { Feedback } from "../Feedback";
import type { FormEvent } from "react";
import type { Account } from "../../api/accounts";
import type { Member } from "../../api/households";
import { useStatementImport } from "../../hooks/useStatementImport";
import { FileSelector } from "./FileSelector";
import { CoverageSelector } from "./CoverageSelector";
import { ImportResult } from "./ImportResult";

type Props = {
  householdId: string;
  base: string;
  available: Account[];
  members: Member[];
};
function AccountSelector({
  available,
  members,
  accountId,
  selectAccount,
}: Pick<Props, "available" | "members"> & {
  accountId: string;
  selectAccount: (id: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <label>
      {t("account")}
      <select
        required
        value={accountId}
        onChange={(event) => selectAccount(event.target.value)}
      >
        <option value="">{t("select")}</option>
        {available.map((item) => (
          <option key={item.id} value={item.id}>
            {item.display_name} ·{" "}
            {
              members.find((member) => member.id === item.owner_id)
                ?.display_name
            }{" "}
            · {t(item.bank_provider)} {item.iban}
          </option>
        ))}
      </select>
    </label>
  );
}

export function ImportForm({ householdId, base, available, members }: Props) {
  const { t } = useTranslation();
  const {
    selection,
    fileInput,
    coverageInput,
    canSubmit,
    pending,
    submit,
    result,
    error,
  } = useStatementImport(base, available);
  const { target, requiresConfirmation, confirmed, setConfirmed } = selection;
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    submit({
      start: String(form.get("start") ?? ""),
      end: String(form.get("end") ?? ""),
    });
  }
  return (
    <div className="columns">
      <form className="panel" onSubmit={handleSubmit}>
        <fieldset disabled={pending}>
          <AccountSelector
            available={available}
            members={members}
            accountId={selection.accountId}
            selectAccount={selection.selectAccount}
          />
          <FileSelector {...fileInput} />
          <CoverageSelector {...coverageInput} />
          {target && (requiresConfirmation || !target.iban) && (
            <p className="warning">{t("ownership_unverified")}</p>
          )}
          {target && requiresConfirmation && (
            <label className="check">
              <input
                type="checkbox"
                required
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
              />
              {t("confirmAccount", { name: target.display_name })}
            </label>
          )}
          {error && <Feedback error={error} />}

          <button disabled={!canSubmit}>
            {t(pending ? "loading" : "confirm")}
          </button>
        </fieldset>
      </form>
      {result && <ImportResult householdId={householdId} result={result} />}
    </div>
  );
}
