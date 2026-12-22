import { categoryColor } from "../../domain/workspace";
import { useTranslation } from "react-i18next";
import {
  BarChart,
  Bar,
  CartesianGrid,
  Cell,
  Legend,
  PieChart,
  Pie,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Ranking, Report } from "../../api/expenses";
import { categoryName } from "../../domain/expenses";
import { money } from "../../i18n/financial";

export default function Charts({
  rows,
  members,
  colors,
}: {
  rows: Ranking[];
  members: Report["members"];
  colors: string[];
}) {
  const { t, i18n } = useTranslation();
  // Only Recharts geometry uses approximate numbers. Tooltips use the exact API strings.
  const points = rows.map((row) => ({
    name: categoryName(t, row.name, row.system),
    total: Number(row.total),
    left: Number(row.paid[members[0].id] ?? 0),
    right: Number(row.paid[members[1].id] ?? 0),
    row,
  }));
  function tooltip(row?: Ranking) {
    if (!row) return null;
    return (
      <div className="panel">
        <strong>
          {categoryName(t, row.name, row.system)} ·{" "}
          {money(i18n.language, row.total, "EUR")}
        </strong>
        {members.map((m) => (
          <p key={m.id}>
            {m.name} · {money(i18n.language, row.paid[m.id] ?? "0", "EUR")}
          </p>
        ))}
      </div>
    );
  }
  return (
    <div className="columns">
      <section className="panel">
        <h2>{t("distribution")}</h2>
        <ResponsiveContainer width="100%" height={280}>
          <PieChart>
            <Pie
              data={points}
              dataKey="total"
              nameKey="name"
              innerRadius="54%"
              outerRadius="88%"
              isAnimationActive={false}
            >
              {rows.map((r) => (
                <Cell key={r.category} fill={categoryColor(r.category)} />
              ))}
            </Pie>
            <Tooltip
              content={({ payload }) => tooltip(payload?.[0]?.payload?.row)}
              isAnimationActive={false}
            />
          </PieChart>
        </ResponsiveContainer>
      </section>
      <section className="panel">
        <h2>{t("comparison")}</h2>
        <ResponsiveContainer
          width="100%"
          height={Math.max(280, rows.length * 46 + 45)}
        >
          <BarChart data={points} layout="vertical">
            <CartesianGrid horizontal={false} />
            <XAxis type="number" hide />
            <YAxis
              type="category"
              dataKey="name"
              width={115}
              interval={0}
              tick={{ fontSize: 12 }}
              tickFormatter={(v) =>
                String(v).length > 18 ? String(v).slice(0, 16) + "…" : String(v)
              }
            />
            <Tooltip
              content={({ payload }) => tooltip(payload?.[0]?.payload?.row)}
              isAnimationActive={false}
            />
            <Legend />
            {members.map((m, i) => (
              <Bar
                key={m.id}
                dataKey={i ? "right" : "left"}
                name={m.name}
                stackId="paid"
                fill={colors[i]}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </section>
    </div>
  );
}
