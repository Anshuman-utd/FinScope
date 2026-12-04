"use client";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader2, Scale, Sparkles } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { researchApi } from "@/lib/research-api";
import { formatDate, formatValue, title } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { CompanyPicker } from "./company-picker";
import { ErrorState } from "@/components/ui/states";
import {
  WorkerAvailability,
  useResearchAvailability,
} from "./worker-availability";
export function CompareCompanies() {
  const availability = useResearchAvailability();
  const [tickers, setTickers] = useState<string[]>([]),
    [years, setYears] = useState(3),
    [metric, setMetric] = useState("revenue"),
    [error, setError] = useState("");
  const router = useRouter();
  const compare = useMutation({
    mutationFn: () => researchApi.compare(tickers, years),
  });
  const research = useMutation({
    mutationFn: () =>
      researchApi.create(
        `Compare ${tickers.join(", ")} over ${years} annual fiscal periods. Explain revenue growth, operating margin stability, cash flow and fiscal-period limitations.`,
        tickers,
        crypto.randomUUID(),
      ),
    onSuccess: (r) => router.push(`/research/${r.session.id}`),
    onError: (e) => setError(e.message),
  });
  const data = compare.data,
    colors = ["#196d61", "#79914f", "#8b708c"],
    chartYears = [
      ...new Set(
        data?.companies.flatMap((s) => s.periods.map((p) => p.fiscal_year)) ||
          [],
      ),
    ].sort();
  const chartData = chartYears.map((year) => ({
    year: `FY ${year}`,
    ...Object.fromEntries(
      data?.companies.map((s) => {
        const p = s.periods.find((p) => p.fiscal_year === year);
        return [
          s.company.ticker,
          p?.values[metric] ? Number(p.values[metric].value) : null,
        ];
      }) || [],
    ),
  }));
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">PERSPECTIVE THROUGH COMPARISON</span>
          <h1>Company compare</h1>
          <p>
            Explore the fundamentals side by side, with fiscal context kept in
            view.
          </p>
        </div>
        <span className="badge">
          <Scale size={14} />
          Up to three companies
        </span>
      </div>
      <section className="panel compare-controls">
        <CompanyPicker
          selected={tickers}
          onChange={(values) => {
            setTickers(values);
            compare.reset();
          }}
        />
        <div className="compare-actions">
          <label>
            Annual periods
            <select
              aria-label="Annual periods"
              value={years}
              onChange={(e) => {
                setYears(Number(e.target.value));
                compare.reset();
              }}
            >
              {[2, 3, 4, 5].map((y) => (
                <option value={y} key={y}>
                  {y} fiscal years
                </option>
              ))}
            </select>
          </label>
          <Button
            disabled={tickers.length < 2 || compare.isPending}
            onClick={() => compare.mutate()}
          >
            {compare.isPending ? (
              <Loader2 size={15} className="spin" />
            ) : (
              <Scale size={15} />
            )}
            Compare financials
          </Button>
        </div>
      </section>
      {compare.error && <ErrorState error={compare.error} />}
      {data && (
        <>
          <div className="notice">{data.alignment_note}</div>
          <section className="panel comparison-chart">
            <div className="panel-heading">
              <div>
                <h2>Annual {title(metric).toLowerCase()}</h2>
                <p>
                  Issuer-defined fiscal-year labels · missing values remain gaps
                </p>
              </div>
              <select
                aria-label="Comparison metric"
                value={metric}
                onChange={(e) => setMetric(e.target.value)}
              >
                {[
                  "revenue",
                  "revenue_growth",
                  "operating_margin",
                  "net_margin",
                  "operating_cash_flow",
                ].map((m) => (
                  <option key={m} value={m}>
                    {title(m)}
                  </option>
                ))}
              </select>
            </div>
            <div className="chart-legend">
              {data.companies.map((s, i) => (
                <span key={s.company.id}>
                  <i style={{ background: colors[i] }} />
                  {s.company.ticker}
                </span>
              ))}
            </div>
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={chartData}
                  margin={{ left: 15, right: 25, top: 15, bottom: 10 }}
                >
                  <CartesianGrid vertical={false} stroke="#edf0ee" />
                  <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                  <YAxis
                    tick={{ fontSize: 10 }}
                    tickFormatter={(value) =>
                      [
                        "revenue_growth",
                        "operating_margin",
                        "net_margin",
                      ].includes(metric)
                        ? `${value}%`
                        : `$${(Number(value) / 1e9).toFixed(0)}B`
                    }
                  />
                  <Tooltip
                    formatter={(value) =>
                      [
                        "revenue_growth",
                        "operating_margin",
                        "net_margin",
                      ].includes(metric)
                        ? `${Number(value).toFixed(1)}%`
                        : new Intl.NumberFormat("en-US", {
                            style: "currency",
                            currency: "USD",
                            notation: "compact",
                          }).format(Number(value))
                    }
                  />
                  {data.companies.map((s, i) => (
                    <Line
                      key={s.company.id}
                      dataKey={s.company.ticker}
                      stroke={colors[i]}
                      strokeWidth={2}
                      connectNulls={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>
          <section className="panel table-scroll compare-table">
            <table>
              <thead>
                <tr>
                  <th>Company / fiscal period</th>
                  <th>Latest revenue</th>
                  <th>Operating margin</th>
                  <th>Revenue change across available periods</th>
                  <th>Operating margin std. deviation</th>
                </tr>
              </thead>
              <tbody>
                {data.companies.map((s) => {
                  const latest = s.periods.at(-1),
                    calc = data.calculations.find(
                      (c) => c.ticker === s.company.ticker,
                    );
                  return (
                    <tr key={s.company.id}>
                      <th>
                        {s.company.ticker}
                        <small>
                          {latest
                            ? formatDate(latest.period_end)
                            : "No annual coverage"}
                        </small>
                      </th>
                      <td>{formatValue(latest?.values.revenue)}</td>
                      <td>{formatValue(latest?.values.operating_margin)}</td>
                      <td>
                        {calc?.revenue_change_percent
                          ? `${Number(calc.revenue_change_percent).toFixed(1)}%`
                          : "—"}
                      </td>
                      <td>
                        {calc?.operating_margin_stddev_points
                          ? `${Number(calc.operating_margin_stddev_points).toFixed(2)} pp`
                          : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </section>
          <section className="comparison-research">
            <div>
              <h2>Investigate the differences.</h2>
              <p>
                Launch a saved research workflow to interpret these financials
                and review supporting evidence.
              </p>
            </div>
            <Button
              disabled={research.isPending || !availability.available}
              onClick={() => {
                if (availability.available) research.mutate();
              }}
            >
              {research.isPending ? (
                <Loader2 size={15} className="spin" />
              ) : (
                <Sparkles size={15} />
              )}
              Research this comparison
              <ArrowRight size={15} />
            </Button>
          </section>
          <WorkerAvailability availability={availability} />
        </>
      )}
      {error && (
        <div className="form-error" role="alert">
          {error}
        </div>
      )}
    </>
  );
}
