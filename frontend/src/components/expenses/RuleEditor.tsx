import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import {
  preview,
  saveRule,
  type Rule,
  type RuleInput,
  type Expense,
} from "../../api/expenses";
import type { Category } from "../../api/transactions";
import { useSubmission } from "../../hooks/useResource";
import { Feedback } from "../Feedback";
import { CategorySelect, AllocationSelect } from "./Controls";
import { day, money } from "../../i18n/financial";

export function RuleEditor({
  data,
  categories,
  rule,
  source,
  close,
}: {
  data: Workspace;
  categories: Category[];
  rule?: Rule;
  source?: Expense;
  close: () => void;
}) {
  const { t, i18n } = useTranslation();
  const [matches, setMatches] = useState<Expense[]>();
  const { run, error, pending } = useSubmission();
  const [field, setField] = useState(
    rule?.field ?? (source?.counterparty ? "counterparty" : "description"),
  );
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (key: string) => String(form.get(key));
    const scope = text("scope");
    const input: RuleInput = {
      name: text("name"),
      pattern: text("pattern"),
      field,
      mode: text("mode"),
      category_id: text("category_id"),
      allocation: text("allocation"),
      active: form.has("active"),
      account_id: scope.startsWith("a:") ? scope.slice(2) : null,
      member_id: scope.startsWith("m:") ? scope.slice(2) : null,
    };
    const button = (event.nativeEvent as SubmitEvent).submitter;
    void run(async () => {
      if (button?.getAttribute("value") === "save") {
        await saveRule(
          data.base,
          input,
          form.has("apply"),
          rule?.id,
          source?.id,
        );
        window.location.reload();
      } else setMatches(await preview(data.base, input));
    });
  }
  return (
    <form
      className="panel"
      onSubmit={submit}
      onChange={() => setMatches(undefined)}
    >
      <h2>{t(rule ? "editRule" : "learn")}</h2>
      <p>{t("ruleHint")}</p>
      <div className="fields">
        <label>
          {t("ruleName")}
          <input
            name="name"
            required
            maxLength={150}
            defaultValue={rule?.name ?? source?.counterparty}
          />
        </label>
        <label>
          {t("scope")}
          <select
            name="scope"
            defaultValue={
              rule?.account_id
                ? "a:" + rule.account_id
                : rule?.member_id
                  ? "m:" + rule.member_id
                  : ""
            }
          >
            <option value="">{t("allAccounts")}</option>
            {data.members.map((m) => (
              <option key={m.id} value={"m:" + m.id}>
                {t("owner")} · {m.display_name}
              </option>
            ))}
            {data.accounts.map((a) => (
              <option key={a.id} value={"a:" + a.id}>
                {t("account")} · {a.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("field")}
          <select value={field} onChange={(e) => setField(e.target.value)}>
            <option value="counterparty">{t("counterparty")}</option>
            <option value="description">{t("description")}</option>
          </select>
        </label>
        <label>
          {t("mode")}
          <select name="mode" defaultValue={rule?.mode}>
            <option value="exact">{t("exact")}</option>
            <option value="contains">{t("contains")}</option>
          </select>
        </label>
        <label>
          {t("pattern")}
          <input
            key={field}
            name="pattern"
            required
            maxLength={500}
            defaultValue={
              rule?.pattern ??
              (field === "counterparty"
                ? source?.counterparty
                : source?.description)
            }
          />
        </label>
        <CategorySelect
          categories={categories}
          value={rule?.category_id ?? source?.category}
        />
        <AllocationSelect
          data={data}
          value={rule?.allocation ?? source?.allocation}
        />
      </div>
      <label className="check">
        <input
          type="checkbox"
          name="active"
          defaultChecked={rule?.active ?? true}
        />
        {t("active")}
      </label>
      {source && <p>{t("sourceRule")}</p>}
      <label className="check">
        <input type="checkbox" name="apply" />
        {t("applyExisting")}
      </label>
      <div className="line">
        <button disabled={pending} value="preview">
          {t("preview")}
        </button>
        <button disabled={pending} value="save">
          {t("saveRule")}
        </button>
        <button type="button" className="quiet" onClick={close}>
          {t("cancel")}
        </button>
      </div>
      {error && <Feedback error={error} />}
      {matches && (
        <div className="preview">
          <strong>
            {t("matches", {
              total: matches.length.toLocaleString(i18n.language),
            })}
          </strong>
          {matches.map((x) => (
            <p key={x.id}>
              {day(i18n.language, x.day)} · {x.bank} · {x.counterparty}{" "}
              {x.description} · {money(i18n.language, x.amount, "EUR")}
            </p>
          ))}
        </div>
      )}
    </form>
  );
}
