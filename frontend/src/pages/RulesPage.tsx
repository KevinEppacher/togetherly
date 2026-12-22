import { RulePreview } from "../components/expenses/RulePreview";
import { range, inputOf } from "../domain/rules";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../workspace";
import {
  getRules,
  saveRule,
  removeRule,
  reapply,
  type Rule,
} from "../api/expenses";
import { categories } from "../api/transactions";
import { useResource } from "../hooks/useResource";
import { useExpenseAction } from "../hooks/useExpenseAction";
import { allocationName, label } from "../domain/expenses";
import { RuleEditor } from "../components/expenses/RuleEditor";
import { Feedback } from "../components/Feedback";

export function RulesPage({ data }: { data: Workspace }) {
  const [show, setShow] = useState<Rule>();
  const { t, i18n } = useTranslation();
  const rules = useResource(getRules(data.base));
  const list = useResource(categories(data.base));
  const [editId, setEditId] = useState<string | undefined>(
    () => new URLSearchParams(location.search).get("edit") ?? undefined,
  );
  const editor =
    editId === "new" ? "new" : rules.data?.find((x) => x.id === editId);

  const { pending, error, save } = useExpenseAction();
  const names = Object.fromEntries(
    data.members.map((m) => [m.id, m.display_name]),
  );
  function inspect(rule?: Rule) {
    setEditId(undefined);
    setShow(rule);
    window.scrollTo(0, 0);
  }
  function toggle(rule: Rule) {
    const input = inputOf(rule);
    const id = rule.id;
    save(() => saveRule(data.base, { ...input, active: !input.active }, id));
  }
  function remove(rule: Rule) {
    if (window.confirm(t("removeConfirm", { name: rule.name })))
      save(() => removeRule(data.base, rule.id));
  }
  if (!rules.data || !list.data)
    return <Feedback error={rules.error || list.error} />;
  return (
    <>
      <h1>{t("rules")}</h1>
      <p>{t("precedence")}</p>
      {editor ? (
        <RuleEditor
          key={editor === "new" ? editor : editor.id}
          data={data}
          categories={list.data}
          rule={editor === "new" ? undefined : editor}
          close={() => setEditId(undefined)}
        />
      ) : (
        <div className="line">
          <button
            onClick={() => {
              setShow(undefined);
              setEditId("new");
            }}
          >
            {t("learn")}
          </button>
          <button
            disabled={pending}
            onClick={() => save(() => reapply(data.base, true))}
          >
            {t("applyPending")}
          </button>
          <button
            className="quiet"
            disabled={pending}
            onClick={() => {
              if (window.confirm(t("applyExisting")))
                save(() => reapply(data.base, false));
            }}
          >
            {t("reapply")}
          </button>
        </div>
      )}
      {error && <Feedback error={error} />}
      {show && (
        <div className="panel">
          <button className="quiet" onClick={() => setShow(undefined)}>
            {t("close")}
          </button>
          <h2>{show.name}</h2>
          <RulePreview
            key={show.id}
            data={data}
            id={show.id}
            input={inputOf(show)}
            categories={list.data}
          />
        </div>
      )}
      {!rules.data.length ? (
        <p>{t("noRules")}</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "ruleName",
                  "pattern",
                  "scope",
                  "category",
                  "allocation",
                  "active",
                  "actions",
                ].map((k) => (
                  <th key={k}>{t(k)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rules.data.map((rule) => {
                const category = list.data?.find(
                  (c) => c.id === rule.category_id,
                );
                return (
                  <tr key={rule.id}>
                    <td>
                      {rule.name}
                      {rule.duplicate_of && (
                        <div className="warning">
                          {t("redundant")}{" "}
                          <button
                            className="link"
                            onClick={() =>
                              inspect(
                                rules.data?.find(
                                  (r) => r.id === rule.duplicate_of,
                                ),
                              )
                            }
                          >
                            {t("inspectOriginal")}
                          </button>
                        </div>
                      )}
                      <br />
                      <button className="link" onClick={() => inspect(rule)}>
                        {t("matches", { total: rule.count })}
                      </button>
                    </td>
                    <td>
                      {t(rule.field)} · {t(rule.mode)}
                      <br />
                      {rule.pattern}
                      <br />
                      {range(i18n.language, rule)}
                    </td>
                    <td>
                      {rule.account_id
                        ? data.accounts.find((a) => a.id === rule.account_id)
                            ?.display_name
                        : rule.member_id
                          ? names[rule.member_id]
                          : t("allAccounts")}
                    </td>
                    <td>{category ? label(t, category) : t("unspecified")}</td>
                    <td>
                      {rule.allocation === "unresolved"
                        ? t("unspecified")
                        : allocationName(t, rule.allocation, names)}
                    </td>
                    <td>
                      <button
                        className="quiet"
                        disabled={pending}
                        onClick={() => toggle(rule)}
                      >
                        {t(rule.active ? "deactivate" : "activate")}
                      </button>
                    </td>
                    <td>
                      <button
                        className="link"
                        onClick={() => {
                          setShow(undefined);
                          setEditId(rule.id);
                          window.scrollTo(0, 0);
                        }}
                      >
                        {t("editRule")}
                      </button>
                      <button
                        className="quiet"
                        disabled={pending}
                        onClick={() => remove(rule)}
                      >
                        {t("remove")}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
