import { useTranslation } from "react-i18next";
import { Header } from "./components/Header";
import { HomePage } from "./pages/HomePage";
import { SetupPage } from "./pages/SetupPage";
import { Workspace } from "./components/Workspace";
import { useResource } from "./hooks/useResource";
import { households } from "./api/finance";
import { Feedback } from "./components/Feedback";

import { householdRoute, setupRoute } from "./api/routes";
import { useHouseholdRoute, selectHousehold } from "./hooks/useHouseholdRoute";

export function App() {
  const { t } = useTranslation();
  const { data, error } = useResource("households", households);
  const { current, section, setup, home } = useHouseholdRoute(data);
  return (
    <>
      <Header />
      <main className="workspace">
        <p className="warning">{t("warning")}</p>
        {home && <HomePage />}
        {!data ? (
          <Feedback error={error} />
        ) : setup ? (
          <SetupPage select={selectHousehold} />
        ) : !current ? (
          <section className="panel compact">
            <Feedback error="invalidHousehold" />
            {data.map((item) => (
              <p key={item.id}>
                <a href={householdRoute(item.id)}>{item.name}</a>
              </p>
            ))}
            <a href={setupRoute()}>{t("setup")}</a>
          </section>
        ) : (
          <Workspace
            householdId={current.id}
            path={section}
            selection={
              <label>
                {t("household")}
                <select
                  value={current.id}
                  onChange={(event) => selectHousehold(event.target.value)}
                >
                  {data.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
            }
          />
        )}
      </main>
    </>
  );
}
