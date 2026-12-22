import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { useTranslation } from "react-i18next";
import type { Expense, Report } from "../../api/expenses";
import { categoryName } from "../../domain/expenses";
import { categoryColor, spending } from "../../domain/workspace";
import { money } from "../../i18n/financial";
type Props = {
  report: Report;
  person: Report["members"][number];
  all: boolean;
};
export default function SpendingChart({ report, person, all }: Props) {
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const { sum, points } = spending(report.lines, person.id, all);
  const percent = new Intl.NumberFormat(language, {
    style: "percent",
    maximumFractionDigits: 1,
  });
  const label = (x: Expense) => categoryName(t, x.name, x.system);
  const eur = (x: string) => money(language, x, "EUR");
  if (!points.length) return <p>{t("empty")}</p>;
  return (
    <div className="donut">
      <strong>
        {t("actual")} · {eur(sum)}
      </strong>
      <ResponsiveContainer width="100%" height={165}>
        <PieChart>
          <Pie
            data={points}
            dataKey="size"
            innerRadius="60%"
            isAnimationActive={false}
          >
            {points.map(({ item }) => (
              <Cell key={item.category} fill={categoryColor(item.category)} />
            ))}
          </Pie>
          <Tooltip
            content={({ payload }) => {
              const p: (typeof points)[number] | undefined =
                payload?.[0]?.payload;
              return p ? (
                <div className="panel">
                  {label(p.item)} · {eur(p.amount)} ·{" "}
                  {percent.format(p.fraction)}
                </div>
              ) : null;
            }}
          />
        </PieChart>
      </ResponsiveContainer>
      {points.map(({ item, amount, fraction }) => (
        <div className="stat" key={item.category}>
          <span>
            <span
              className="swatch"
              style={{ background: categoryColor(item.category) }}
            />
            {label(item)}
          </span>
          <span>
            {eur(amount)} · {percent.format(fraction)}
          </span>
        </div>
      ))}
    </div>
  );
}
