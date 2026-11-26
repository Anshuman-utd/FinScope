"use client";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { FinancialPeriod } from "@/types/api";
import { EmptyState } from "@/components/ui/states";
import { formatDate, title } from "@/lib/format";
export function FinancialChart({
  periods,
  cash = false,
}: {
  periods: FinancialPeriod[];
  cash?: boolean;
}) {
  const [mode, setMode] = useState<"cash" | "margin">("cash");
  const keys = cash
    ? mode === "cash"
      ? ["operating_cash_flow", "free_cash_flow"]
      : ["net_margin", "operating_margin"]
    : ["revenue", "net_income"];
  const percentage = cash && mode === "margin";
  const colors = ["#17756d", "#a9cfc6"];
  const data = periods.map((p) => ({
    label: `FY ${p.fiscal_year}`,
    end: p.period_end,
    ...Object.fromEntries(
      keys.map((k) => [k, p.values[k] ? Number(p.values[k].value) : null]),
    ),
  }));
  const available = periods.some((p) => keys.some((k) => p.values[k]));
  const axis = (value: number) =>
    percentage
      ? `${value}%`
      : Math.abs(value) >= 1e9
        ? `$${(value / 1e9).toFixed(0)}B`
        : Math.abs(value) >= 1e6
          ? `$${(value / 1e6).toFixed(0)}M`
          : `$${value}`;
  return (
    <section className="panel chart-panel">
      <div className="panel-heading">
        <div>
          <h2>{cash ? "Cash & profitability" : "Business performance"}</h2>
          <p>
            {percentage
              ? "Annual margins · percent"
              : "Annual reported financials · USD"}
          </p>
        </div>
        {cash ? (
          <div className="segmented" aria-label="Chart metric">
            <button
              aria-pressed={mode === "cash"}
              onClick={() => setMode("cash")}
            >
              Cash flow
            </button>
            <button
              aria-pressed={mode === "margin"}
              onClick={() => setMode("margin")}
            >
              Margins
            </button>
          </div>
        ) : (
          <span className="badge">Annual</span>
        )}
      </div>
      {!available ? (
        <EmptyState
          title="No reliable chart data"
          description="These metrics are unavailable for the selected annual periods."
        />
      ) : (
        <>
          <div className="chart-legend">
            {keys.map((k, i) => (
              <span key={k}>
                <i style={{ background: colors[i] }} />
                {title(k)}
              </span>
            ))}
          </div>
          <div
            className="chart-container"
            role="img"
            aria-label={`${keys.map(title).join(" and ")} by fiscal year. Values are also provided in the financial history table.`}
          >
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              {cash ? (
                <LineChart
                  data={data}
                  margin={{ top: 10, right: 20, bottom: 10, left: 0 }}
                >
                  <CartesianGrid vertical={false} stroke="#edf0ee" />
                  <XAxis
                    dataKey="label"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fontSize: 11, fill: "#7c8884" }}
                    dy={10}
                  />
                  <YAxis
                    tickFormatter={axis}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fontSize: 11, fill: "#7c8884" }}
                    width={65}
                  />
                  <Tooltip
                    content={({ active, payload, label }) =>
                      active && payload?.length ? (
                        <div className="chart-tooltip">
                          <strong>{label}</strong>
                          {payload.map((p) => (
                            <div key={String(p.dataKey)}>
                              {title(String(p.dataKey))}
                              <b>
                                {percentage
                                  ? `${Number(p.value).toFixed(1)}%`
                                  : new Intl.NumberFormat("en-US", {
                                      style: "currency",
                                      currency: "USD",
                                      notation: "compact",
                                      maximumFractionDigits: 2,
                                    }).format(Number(p.value))}
                              </b>
                            </div>
                          ))}
                        </div>
                      ) : null
                    }
                  />
                  {keys.map((k, i) => (
                    <Line
                      key={k}
                      type="linear"
                      dataKey={k}
                      stroke={colors[i]}
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                      connectNulls={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              ) : (
                <BarChart
                  data={data}
                  barGap={4}
                  margin={{ top: 10, right: 20, bottom: 10, left: 0 }}
                >
                  <CartesianGrid vertical={false} stroke="#edf0ee" />
                  <XAxis
                    dataKey="label"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fontSize: 11, fill: "#7c8884" }}
                    dy={10}
                  />
                  <YAxis
                    tickFormatter={axis}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fontSize: 11, fill: "#7c8884" }}
                    width={65}
                  />
                  <Tooltip
                    cursor={{ fill: "#f2f6f4" }}
                    content={({ active, payload, label }) =>
                      active && payload?.length ? (
                        <div className="chart-tooltip">
                          <strong>{label}</strong>
                          <small>
                            Period ended{" "}
                            {formatDate(String(payload[0].payload.end))}
                          </small>
                          {payload.map((p) => (
                            <div key={String(p.dataKey)}>
                              {title(String(p.dataKey))}
                              <b>
                                {new Intl.NumberFormat("en-US", {
                                  style: "currency",
                                  currency: "USD",
                                  notation: "compact",
                                  maximumFractionDigits: 2,
                                }).format(Number(p.value))}
                              </b>
                            </div>
                          ))}
                        </div>
                      ) : null
                    }
                  />
                  {keys.map((k, i) => (
                    <Bar
                      key={k}
                      dataKey={k}
                      fill={colors[i]}
                      radius={[3, 3, 0, 0]}
                      maxBarSize={32}
                      isAnimationActive={false}
                    />
                  ))}
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>
        </>
      )}
    </section>
  );
}
