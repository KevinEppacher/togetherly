import { type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { getMinimum, setMinimum, saveCategory } from "../api/expenses";
import { categories } from "../api/transactions";
import { householdRoute } from "../api/routes";
import { ApiError } from "../api/client";
import { Feedback } from "../components/Feedback";
import { label } from "../domain/expenses";
import { minorUnits } from "../i18n/financial";
import { useResource } from "../hooks/useResource";
import { useExpenseAction } from "../hooks/useExpenseAction";
import type { Workspace } from "../workspace";

export function SettingsPage({ data }: { data: Workspace }) {
  const { t, i18n } = useTranslation();
  const minimum = useResource(getMinimum(data.base));
  const list = useResource(categories(data.base));
  const { save, pending, error } = useExpenseAction();
  function threshold(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = minorUnits(
      String(new FormData(event.currentTarget).get("minimum")),
    );
    save(async () => {
      if (value === null) throw new ApiError("invalid_input");
      return setMinimum(data.base, value);
    });
  }
  function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    save(() =>
      saveCategory(
        data.base,
        String(form.get("name") || form.get("original") || ""),
        String(form.get("id") || "") || undefined,
        form.has("active"),
      ),
    );
  }
  if (!list.data || minimum.data === undefined)
    return <Feedback error={minimum.error || list.error} />;
  const cents = minimum.data.padStart(3, "0");
  return (
    <>
      <h1>{t("settings")}</h1>
      <form onSubmit={threshold} className="panel">
        <label>
          {t("minimum")}
          <input
            name="minimum"
            required
            inputMode="decimal"
            defaultValue={
              cents.slice(0, -2) +
              (i18n.language === "en" ? "." : ",") +
              cents.slice(-2)
            }
          />
        </label>
        <p>{t("minimumHint")}</p>
        <button disabled={pending}>{t("save")}</button>
      </form>
      {error && <Feedback error={error} />}
      <section className="panel">
        <h2>{t("categories")}</h2>
        <p>{t("archiveHint")}</p>
        <form className="line" onSubmit={update}>
          <input
            aria-label={t("newCategory")}
            name="name"
            required
            maxLength={150}
            placeholder={t("newCategory")}
          />
          <input type="hidden" name="active" value="yes" />
          <button disabled={pending}>{t("newCategory")}</button>
        </form>
        {list.data.map((c) => (
          <form key={c.id} className="category-edit" onSubmit={update}>
            <input type="hidden" name="id" value={c.id} />
            <input type="hidden" name="original" value={c.name} />
            <a
              href={
                householdRoute(data.householdId, "review") +
                "?status=all&category=" +
                c.id
              }
            >
              {label(t, c)}
            </a>
            <input
              aria-label={t("rename")}
              name="name"
              placeholder={label(t, c)}
              defaultValue={c.name === c.system_key ? "" : c.name}
              maxLength={150}
            />
            <label className="check">
              <input
                type="checkbox"
                name="active"
                defaultChecked={c.is_active}
              />
              {t("active")}
            </label>
            <button disabled={pending}>{t("save")}</button>
          </form>
        ))}
      </section>
    </>
  );
}
