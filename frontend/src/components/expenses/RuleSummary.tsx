import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import type { Expense, RuleInput, EditableRule } from "../../api/expenses";
import type { Category } from "../../api/transactions";
import { allocationName, label } from "../../domain/expenses";
import { range } from "../../domain/rules";
import { householdRoute } from "../../api/routes";

type Context = { data: Workspace; categories: Category[] };

export function RuleSummary({
  rule,
  data,
  categories,
  categoryConflict,
  allocationConflict,
}: {
  rule: RuleInput;
  categoryConflict?: boolean;
  allocationConflict?: boolean;
} & Context) {
  const { t, i18n } = useTranslation();
  const category = categories.find((c) => c.id === rule.category_id);
  const names = Object.fromEntries(
    data.members.map((m) => [m.id, m.display_name]),
  );
  const scope = rule.account_id
    ? data.accounts.find((a) => a.id === rule.account_id)?.display_name
    : rule.member_id
      ? names[rule.member_id]
      : t("allAccounts");
  return (
    <div className="ruleSummary">
      <strong>{rule.name}</strong> · {t("pattern")} “{rule.pattern}”
      <small>
        {t(rule.field)} · {t(rule.mode)} · {scope}
        {(rule.minimum || rule.maximum) && " · " + range(i18n.language, rule)}
      </small>
      <span className={categoryConflict ? "difference" : undefined}>
        {category ? label(t, category) : t("unspecified")}
      </span>{" "}
      ·{" "}
      <span className={allocationConflict ? "difference" : undefined}>
        {rule.allocation === "unresolved"
          ? t("unspecified")
          : allocationName(t, rule.allocation, names)}
      </span>
    </div>
  );
}

export function Conflicts({
  item,
  data,
  categories,
  editing,
  onEdit,
}: {
  item: Expense;
  editing?: string;
  onEdit?: (rule: EditableRule) => void;
} & Context) {
  const { t } = useTranslation();
  if (!item.conflicts.length) return null;
  const category = item.category_source.startsWith("conflict:");
  const allocation = item.allocation_source.startsWith("conflict:");
  return (
    <aside className="related">
      <strong>
        {t("conflicting")} ·{" "}
        {[category && t("category"), allocation && t("allocation")]
          .filter(Boolean)
          .join(" / ")}
      </strong>
      {item.conflicts.map((rule) => (
        <div key={rule.id ?? "draft"}>
          <RuleSummary
            data={data}
            categories={categories}
            rule={rule}
            categoryConflict={category}
            allocationConflict={allocation}
          />
          {rule.id && onEdit ? (
            <button
              type="button"
              className="link"
              onClick={() => {
                if (rule.id) onEdit({ ...rule, id: rule.id });
              }}
            >
              {t("editRule")}
            </button>
          ) : rule.id && rule.id !== editing ? (
            <a
              href={
                householdRoute(data.householdId, "rules") + "?edit=" + rule.id
              }
            >
              {t("editRule")}
            </a>
          ) : (
            <small>{t("currentDraft")}</small>
          )}
        </div>
      ))}
    </aside>
  );
}
