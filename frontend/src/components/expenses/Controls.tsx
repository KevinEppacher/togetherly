import { useState } from "react";
import type { ResetField } from "../../api/expenses";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import type { Category } from "../../api/transactions";
import { label } from "../../domain/expenses";

export function CategorySelect({
  categories,
  value,
  optional = false,
  rule = false,
}: {
  categories: Category[];
  value?: string;
  optional?: boolean;
  rule?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <label>
      {t("category")}
      <select
        name="category_id"
        required={!optional}
        defaultValue={value || ""}
      >
        <option value="">
          {t(rule ? "unspecified" : optional ? "keep" : "choose")}
        </option>
        {categories
          .filter((c) => c.is_active)
          .map((c) => (
            <option key={c.id} value={c.id}>
              {label(t, c)}
            </option>
          ))}
      </select>
    </label>
  );
}
export function AllocationSelect({
  data,
  value,
  optional = false,
  rule = false,
}: {
  data: Workspace;
  value?: string;
  optional?: boolean;
  rule?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <label>
      {t("allocation")}
      <select
        name="allocation"
        defaultValue={value ?? (optional ? "" : "unresolved")}
      >
        {optional && <option value="">{t("keep")}</option>}
        <option value="unresolved">
          {t(rule ? "unspecified" : "unresolved")}
        </option>
        {data.members.length === 2 && (
          <>
            <option value="shared">{t("shared")}</option>
            {data.members.map((m) => (
              <option key={m.id} value={m.id}>
                {t("entire", { name: m.display_name })}
              </option>
            ))}
          </>
        )}
        <option value="payer">{t("payer")}</option>
        <option value="excluded">{t("excluded")}</option>
      </select>
    </label>
  );
}
export function ScopeFilters({
  data,
  query,
}: {
  data: Workspace;
  query: URLSearchParams;
}) {
  const { t } = useTranslation();
  return (
    <>
      <label>
        {t("owner")}
        <select name="payer" defaultValue={query.get("payer") || ""}>
          <option value="">{t("all")}</option>
          {data.members.map((x) => (
            <option value={x.id} key={x.id}>
              {x.display_name}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t("account")}
        <select name="account" defaultValue={query.get("account") || ""}>
          <option value="">{t("all")}</option>
          {data.accounts.map((x) => (
            <option value={x.id} key={x.id}>
              {x.display_name}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}

export function AutomaticRules({
  disabled,
  apply,
}: {
  disabled: boolean;
  apply: (field: ResetField) => void;
}) {
  const { t } = useTranslation();
  const [field, setField] = useState<ResetField>("allocation");
  return (
    <div className="line">
      <label>
        {t("resetField")}
        <select
          value={field}
          onChange={(event) => setField(event.target.value as ResetField)}
        >
          {(["allocation", "category", "both"] as const).map((key) => (
            <option key={key} value={key}>
              {t(key === "both" ? "resetBoth" : key)}
            </option>
          ))}
        </select>
      </label>
      <button type="button" disabled={disabled} onClick={() => apply(field)}>
        {t("automaticRules")}
      </button>
    </div>
  );
}
