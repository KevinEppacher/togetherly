import { SettlementHistory } from "../pages/SettlementHistory";
import { ReportPage } from "../pages/ReportPage";
import { SettingsPage } from "../pages/SettingsPage";
import { RulesPage } from "../pages/RulesPage";
import { ReviewPage } from "../pages/ReviewPage";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { accounts } from "../api/accounts";
import { members } from "../api/households";
import { useResource } from "../hooks/useResource";
import { Feedback } from "./Feedback";
import { AccountsPage } from "../pages/AccountsPage";
import { AddMember } from "../pages/SetupPage";
import { ImportPage } from "../pages/ImportPage";
import { TransactionsPage } from "../pages/TransactionsPage";
import { HistoryPage } from "../pages/HistoryPage";

import {
  householdRoute,
  setupRoute,
  sections,
  type HouseholdSection,
} from "../api/routes";

export function Workspace({
  householdId,
  path,
  selection,
}: {
  householdId: string;
  path: HouseholdSection;
  selection: ReactNode;
}) {
  const { t } = useTranslation();
  const base = "households/" + encodeURIComponent(householdId);
  const people = useResource(members(base));
  const banks = useResource(accounts(base));
  const data = people.data &&
    banks.data && {
      householdId,
      base,
      accounts: banks.data,
      members: people.data,
    };
  function page() {
    if (!data) return <Feedback error={people.error || banks.error} />;
    switch (path) {
      case "accounts":
        return <AccountsPage {...data} />;
      case "import":
        return <ImportPage {...data} />;
      case "transactions":
        return <TransactionsPage {...data} />;
      case "history":
        return <HistoryPage {...data} />;
      case "review":
        return <ReviewPage data={data} />;
      case "rules":
        return <RulesPage data={data} />;
      case "settings":
        return <SettingsPage data={data} />;
      case "settlement":
        return <ReportPage data={data} dashboard={false} />;
      case "settlements":
        return <SettlementHistory data={data} />;
      default:
        return (
          <>
            <ReportPage data={data} dashboard />
            <section className="panel compact">
              <h2>{t("members")}</h2>
              {data.members.map((person) => (
                <p className="line" key={person.id}>
                  <strong>{person.display_name}</strong>
                  {t("languages." + person.preferred_locale)}
                </p>
              ))}
              <AddMember base={base} index={data.members.length + 1} />
              <p>
                <a href={setupRoute()}>{t("setup")}</a>
              </p>
            </section>
          </>
        );
    }
  }
  return (
    <>
      <div className="toolbar">
        <nav>
          {sections.map((section) => (
            <a
              href={householdRoute(householdId, section)}
              key={section}
              aria-current={path === section ? "page" : undefined}
            >
              {t(section || "overview")}
            </a>
          ))}
        </nav>
        {selection}
      </div>
      {page()}
    </>
  );
}
