import { useState, useCallback, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import {
  saveRule,
  DuplicateRule,
  getRules,
  type EditableRule,
  type RuleInput,
  type Expense,
} from "../../api/expenses";
import type { Category } from "../../api/transactions";
import { useSubmission, useResource } from "../../hooks/useResource";
import { Feedback } from "../Feedback";
import { CategorySelect, AllocationSelect } from "./Controls";
import { readRule, decimal } from "../../domain/rules";
import { RuleSummary } from "./RuleSummary";
import { RulePreview } from "./RulePreview";

type Props = {
  data: Workspace;
  categories: Category[];
  rule?: EditableRule;
  source?: Expense;
  close: () => void;
  onSaved?: () => void;
};
export function RuleEditor(props: Props) {
  const [edit, setEdit] = useState(props.rule);
  return (
    <RuleForm key={edit?.id ?? "new"} {...props} rule={edit} edit={setEdit} />
  );
}
function ExistingRules({
  data,
  categories,
  source,
  duplicate,
  edit,
}: {
  data: Workspace;
  categories: Category[];
  source?: string;
  duplicate?: string;
  edit: (rule: EditableRule) => void;
}) {
  const { t } = useTranslation();
  const result = useResource(
    getRules(data.base, duplicate ? undefined : source),
  );
  if (!result.data) return <Feedback error={result.error} />;
  const rows = result.data.filter((r) => !duplicate || duplicate === r.id);
  if (!rows.length) return null;
  return (
    <aside className="related">
      <strong>{t(duplicate ? "duplicateRule" : "relatedRules")}</strong>
      {rows.map((rule) => (
        <div key={rule.id}>
          <RuleSummary data={data} categories={categories} rule={rule} />
          <button type="button" className="link" onClick={() => edit(rule)}>
            {t(rule.active ? "editRule" : "editInactive")}
          </button>
        </div>
      ))}
    </aside>
  );
}
function RuleForm({
  data,
  categories,
  rule,
  source,
  close,
  onSaved,
  edit,
}: Props & { edit: (rule: EditableRule) => void }) {
  const [duplicate, setDuplicate] = useState<string>();
  const { t, i18n } = useTranslation();

  const [input, setInput] = useState<RuleInput | null>();
  const [refresh, setRefresh] = useState(0);
  const { run, error, pending } = useSubmission();
  const initialize = useCallback((form: HTMLFormElement | null) => {
    if (form) setInput(readRule(new FormData(form)));
  }, []);
  function update(event: FormEvent<HTMLFormElement>) {
    setDuplicate(undefined);
    setInput(readRule(new FormData(event.currentTarget)));
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const draft = readRule(form);
    if (!draft?.pattern || duplicate) return;
    void run(async () => {
      try {
        await saveRule(data.base, draft, rule?.id, source?.id);
      } catch (reason) {
        if (reason instanceof DuplicateRule) {
          setDuplicate(reason.id);
          return;
        }
        throw reason;
      }
      if (onSaved) onSaved();
      else window.location.reload();
    });
  }
  const merchant = source?.counterparty.trim() ?? "";
  return (
    <form
      className="panel"
      ref={initialize}
      onSubmit={submit}
      onChange={update}
    >
      <h2>{t(rule ? "editRule" : "learn")}</h2>
      <p>{t("ruleHint")}</p>
      {!rule && source && !duplicate && (
        <ExistingRules
          data={data}
          categories={categories}
          source={source.id}
          edit={edit}
        />
      )}
      <div className="fields">
        <label>
          {t("pattern")}
          <input
            name="pattern"
            required
            maxLength={500}
            defaultValue={
              rule?.pattern ??
              (/^[\p{L} .&'-]{2,50}$/u.test(merchant) ? merchant : "")
            }
          />
        </label>
        <CategorySelect
          rule
          optional
          categories={categories.filter((c) => c.system_key !== "unknown")}
          value={rule ? (rule.category_id ?? "") : source?.category}
        />
        <AllocationSelect
          rule
          data={data}
          value={rule?.allocation ?? source?.allocation}
        />
        {(["minimum", "maximum"] as const).map((k) => (
          <label key={k}>
            {t(k === "minimum" ? "fromAmount" : "toAmount")}
            <input
              inputMode="decimal"
              name={k}
              defaultValue={decimal(i18n.language, rule?.[k])}
            />
          </label>
        ))}
      </div>
      {input === null && <p role="alert">{t("badRange")}</p>}
      <details>
        <summary>{t("advanced")}</summary>
        <div className="fields">
          <label>
            {t("ruleName")}
            <input name="name" maxLength={150} defaultValue={rule?.name} />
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
            <select name="field" defaultValue={rule?.field ?? "both"}>
              <option value="both">{t("both")}</option>
              <option value="counterparty">{t("counterparty")}</option>
              <option value="description">{t("description")}</option>
            </select>
          </label>
          <label>
            {t("mode")}
            <select name="mode" defaultValue={rule?.mode ?? "contains"}>
              <option value="exact">{t("exact")}</option>
              <option value="contains">{t("contains")}</option>
            </select>
          </label>
        </div>
      </details>
      <label className="check">
        <input
          type="checkbox"
          name="active"
          defaultChecked={rule?.active ?? true}
        />
        {t("active")}
      </label>
      <p>{t("sourceRule")}</p>
      {duplicate && (
        <ExistingRules
          data={data}
          categories={categories}
          duplicate={duplicate}
          edit={edit}
        />
      )}
      <div className="line">
        <button
          type="button"
          className="quiet"
          onClick={() => setRefresh((x) => x + 1)}
        >
          {t("preview")}
        </button>
        <button
          disabled={
            pending ||
            !!duplicate ||
            !input?.pattern ||
            (!input.category_id && input.allocation === "unresolved")
          }
          value="save"
        >
          {t("saveRule")}
        </button>
        <button type="button" className="quiet" onClick={close}>
          {t("cancel")}
        </button>
      </div>
      {error && <Feedback error={error} />}
      {input?.pattern &&
        (input.category_id || input.allocation !== "unresolved") && (
          <RulePreview
            key={JSON.stringify(input) + refresh}
            data={data}
            input={input}
            categories={categories}
            id={rule?.id}
            onDuplicate={setDuplicate}
          />
        )}
    </form>
  );
}
