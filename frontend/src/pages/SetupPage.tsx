import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { languages } from "../i18n";
import { setup, addMember, type MemberInput } from "../api/households";
import { useSubmission } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";

function MemberFields({ index }: { index: number }) {
  const { t, i18n } = useTranslation();
  return (
    <fieldset className="fields">
      <legend>{t("person", { index })}</legend>
      <label>
        {t("display")}
        <input
          name={"name" + index}
          required
          maxLength={150}
          pattern=".*\S.*"
        />
      </label>
      <label>
        {t("preference")}
        <select name={"language" + index} defaultValue={i18n.language}>
          {languages.map((locale) => (
            <option key={locale} value={locale}>
              {t("languages." + locale)}
            </option>
          ))}
        </select>
      </label>
    </fieldset>
  );
}
function memberInput(data: FormData, index: number): MemberInput {
  return {
    display_name: String(data.get("name" + index)),
    preferred_locale: String(data.get("language" + index)),
  };
}
export function SetupPage({ select }: { select: (id: string) => void }) {
  const { t } = useTranslation();
  const { pending, error, run } = useSubmission();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void run(async () => {
      const created = await setup(String(data.get("household")), [
        memberInput(data, 1),
        memberInput(data, 2),
      ]);
      select(created.id);
    });
  }
  return (
    <form className="panel compact" onSubmit={submit}>
      <h2>{t("setup")}</h2>
      <label>
        {t("householdName")}
        <input name="household" required maxLength={150} pattern=".*\S.*" />
      </label>
      <MemberFields index={1} />
      <MemberFields index={2} />
      {error && <Feedback error={error} />}
      <button disabled={pending}>{t("create")}</button>
    </form>
  );
}
export function AddMember({ base, index }: { base: string; index: number }) {
  const { t } = useTranslation();
  const { pending, error, run } = useSubmission();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void run(async () => {
      await addMember(base, memberInput(data, index));
      window.location.reload();
    });
  }
  return (
    <form onSubmit={submit}>
      <MemberFields index={index} />
      {error && <Feedback error={error} />}
      <button disabled={pending}>{t("addMember")}</button>
    </form>
  );
}
