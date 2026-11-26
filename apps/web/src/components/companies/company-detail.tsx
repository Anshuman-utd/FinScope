"use client";
import { useRef, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowUpRight,
  Clock3,
  Database,
  ExternalLink,
  FileText,
  Info,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatDate, formatValue, title } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { LoadingState, EmptyState, ErrorState } from "@/components/ui/states";
import { WatchlistAction } from "./watchlist-action";
import { FinancialChart } from "@/components/charts/financial-chart";
import type { FinancialValue } from "@/types/api";
const metrics = [
  "revenue",
  "net_income",
  "operating_margin",
  "net_margin",
  "operating_cash_flow",
  "revenue_growth",
];
const tableMetrics = [
  "revenue",
  "net_income",
  "operating_income",
  "net_margin",
  "operating_margin",
  "operating_cash_flow",
  "capital_expenditures",
  "free_cash_flow",
  "assets",
  "liabilities",
  "equity",
  "return_on_assets",
  "revenue_growth",
];
function Provenance({ value }: { value: FinancialValue }) {
  const p = value.provenance;
  return (
    <div className="provenance">
      <h3>
        {title(value.metric)} <strong>{formatValue(value, false)}</strong>
      </h3>
      <dl>
        <div>
          <dt>Period</dt>
          <dd>
            {value.period_start
              ? `${formatDate(value.period_start)} – `
              : "As of "}
            {formatDate(value.period_end)}
          </dd>
        </div>
        <div>
          <dt>Unit</dt>
          <dd>{value.unit}</dd>
        </div>
        <div>
          <dt>Source</dt>
          <dd>SEC EDGAR · CIK {p.cik}</dd>
        </div>
        {p.derived ? (
          <div>
            <dt>Calculation</dt>
            <dd>{p.formula}</dd>
          </div>
        ) : (
          <>
            <div>
              <dt>Concept</dt>
              <dd>
                {p.taxonomy}:{p.concept}
              </dd>
            </div>
            <div>
              <dt>Filing</dt>
              <dd>
                {p.form} · {formatDate(p.filed || null)}
              </dd>
            </div>
            <div>
              <dt>Accession</dt>
              <dd>{p.accession || "Unavailable"}</dd>
            </div>
          </>
        )}
      </dl>
      {p.url && (
        <a className="text-link" href={p.url} target="_blank" rel="noreferrer">
          Open original SEC filing
          <ExternalLink size={14} />
        </a>
      )}
      {p.inputs?.map((input, i) => (
        <details key={i}>
          <summary>
            Input: {title(input.metric)} · {formatDate(input.period_end)}
          </summary>
          <Provenance value={input} />
        </details>
      ))}
    </div>
  );
}
export function CompanyDetail({ ticker }: { ticker: string }) {
  const company = useQuery({
    queryKey: ["company", ticker],
    queryFn: () => api.company(ticker),
  });
  const financials = useQuery({
    queryKey: ["financials", ticker],
    queryFn: () => api.financials(ticker),
  });
  const [filingOffset, setFilingOffset] = useState(0);
  const filings = useQuery({
    queryKey: ["filings", ticker, filingOffset],
    queryFn: () => api.filings(ticker, filingOffset),
  });
  const [selected, setSelected] = useState<FinancialValue | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  function inspect(value: FinancialValue) {
    setSelected(value);
    dialog.current?.showModal();
  }
  if (company.isPending) return <LoadingState />;
  if (company.error || !company.data)
    return (
      <ErrorState
        error={company.error || new Error("Company unavailable")}
        retry={() => void company.refetch()}
      />
    );
  const c = company.data,
    periods = financials.data?.periods || [],
    latest = periods.at(-1);
  return (
    <>
      <Link className="back-link" href="/companies">
        <ArrowLeft size={14} />
        Company explorer
      </Link>
      <div className="company-heading">
        <div className="company-heading-main">
          <span className="company-monogram large">{c.ticker.slice(0, 2)}</span>
          <div>
            <div className="company-title-line">
              <h1>{c.name}</h1>
              <span className="badge">{c.ticker}</span>
            </div>
            <p>
              {c.exchange || "Exchange unavailable"} <i />{" "}
              {c.industry || "SEC registered company"} <i /> CIK {c.cik}
            </p>
          </div>
        </div>
        <WatchlistAction companyId={c.id} />
      </div>
      <div className="company-subnav">
        <a href="#overview" className="selected">
          Financial overview
        </a>
        <a href="#history">Financial history</a>
        <a href="#filings">SEC filings</a>
        <a
          className="sec-link"
          href={`https://www.sec.gov/edgar/browse/?CIK=${c.cik}`}
          target="_blank"
          rel="noreferrer"
        >
          View on SEC
          <ArrowUpRight size={14} />
        </a>
      </div>
      <section id="overview">
        <div className="section-heading">
          <h2>Annual financial overview</h2>
          <span>
            <Clock3 size={13} />
            {latest
              ? `FY ${latest.fiscal_year} · ended ${formatDate(latest.period_end)}`
              : "Annual reporting periods"}
          </span>
        </div>
        {financials.isPending ? (
          <LoadingState />
        ) : financials.error ? (
          <ErrorState
            error={financials.error}
            retry={() => void financials.refetch()}
          />
        ) : !latest ? (
          <EmptyState
            title="No supported annual financials"
            description="FinScope could not identify reliable annual USD US-GAAP facts for this company. Original filings may contain additional information."
          />
        ) : (
          <>
            {financials.data?.stale && (
              <div className="notice">
                <Info size={17} />
                {financials.data.warning}
              </div>
            )}
            <div className="metric-grid">
              {metrics.map((key, i) => {
                const value = latest.values[key];
                return (
                  <button
                    key={key}
                    className={`metric-card ${i === 0 ? "metric-featured" : ""}`}
                    onClick={() => value && inspect(value)}
                    disabled={!value}
                  >
                    <span>
                      {title(key)}
                      <ArrowUpRight size={14} />
                    </span>
                    <strong>{formatValue(value)}</strong>
                    <small>
                      {value
                        ? value.provenance.derived
                          ? "Calculated from reported financials"
                          : "Reported · USD"
                        : "Not reliably available"}
                    </small>
                  </button>
                );
              })}
            </div>
            <div className="charts-grid">
              <FinancialChart periods={periods} />
              <FinancialChart periods={periods} cash />
            </div>
            <section id="history" className="panel history-panel">
              <div className="panel-heading">
                <div>
                  <h2>Financial history</h2>
                  <p>Annual fiscal periods · USD unless shown as %</p>
                </div>
                <span className="badge">
                  <Database size={12} />
                  SEC CompanyFacts
                </span>
              </div>
              <div className="table-scroll">
                <table>
                  <caption className="sr-only">
                    Annual financial metrics. Select a value to inspect its
                    source and calculation.
                  </caption>
                  <thead>
                    <tr>
                      <th>FINANCIAL METRIC</th>
                      {[...periods].reverse().map((p) => (
                        <th key={p.period_end}>
                          FY {p.fiscal_year}
                          <small>{formatDate(p.period_end)}</small>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {tableMetrics.map((key) => (
                      <tr key={key}>
                        <th>{title(key)}</th>
                        {[...periods].reverse().map((p) => (
                          <td key={p.period_end}>
                            {p.values[key] ? (
                              <button
                                className="table-value"
                                title="Inspect source"
                                onClick={() => inspect(p.values[key])}
                              >
                                {formatValue(p.values[key])}
                              </button>
                            ) : (
                              <span className="muted" aria-label="Unavailable">
                                —
                              </span>
                            )}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="table-footnote">
                <Info size={14} />
                Select any value to inspect the original fact or calculation. A
                dash means reliable data is unavailable.
              </div>
            </section>
          </>
        )}
      </section>
      <section id="filings" className="panel filings-panel">
        <div className="panel-heading">
          <div>
            <h2>
              <FileText size={18} />
              SEC filings
            </h2>
            <p>Recent annual and quarterly reports · original documents</p>
          </div>
          <span className="badge">10-K / 10-Q</span>
        </div>
        {filings.isPending ? (
          <LoadingState />
        ) : filings.error ? (
          <ErrorState
            error={filings.error}
            retry={() => void filings.refetch()}
          />
        ) : !filings.data?.items.length ? (
          <EmptyState
            title="No recent filings found"
            description="Visit SEC EDGAR for the company’s complete filing archive."
          />
        ) : (
          <>
            {filings.data.stale && (
              <div className="notice">{filings.data.warning}</div>
            )}
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>FORM</th>
                    <th>FILING DATE</th>
                    <th>REPORTING PERIOD</th>
                    <th>ORIGINAL DOCUMENT</th>
                  </tr>
                </thead>
                <tbody>
                  {filings.data.items.map((f) => (
                    <tr key={f.accession}>
                      <th>
                        <span className="form-badge">{f.form}</span>
                      </th>
                      <td>{formatDate(f.filed)}</td>
                      <td>{formatDate(f.period_end)}</td>
                      <td>
                        {f.url ? (
                          <a
                            className="text-link"
                            href={f.url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Read filing
                            <ArrowUpRight size={14} />
                          </a>
                        ) : (
                          "Link unavailable"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="pagination">
              <small>Retrieved {formatDate(filings.data.fetched_at)}</small>
              <div>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!filingOffset}
                  onClick={() =>
                    setFilingOffset(Math.max(0, filingOffset - 20))
                  }
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={filings.data.items.length < 20}
                  onClick={() => setFilingOffset(filingOffset + 20)}
                >
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </section>
      <div className="source-disclaimer">
        <Database size={18} />
        <div>
          <strong>Transparent by design.</strong>
          <p>
            Source: US Securities and Exchange Commission, EDGAR.{" "}
            {financials.data &&
              `Financial facts retrieved ${formatDate(financials.data.fetched_at)}. `}
            Annual data reflects reported fiscal periods and may include
            subsequent restatements. No stock prices or real-time valuations.
            For research and education; not personalized investment advice.
          </p>
        </div>
      </div>
      <dialog
        ref={dialog}
        className="source-dialog"
        aria-labelledby="source-dialog-title"
      >
        <div className="dialog-heading">
          <span className="eyebrow">FOLLOW THE EVIDENCE</span>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Close source details"
            onClick={() => dialog.current?.close()}
          >
            <X size={19} />
          </Button>
        </div>
        <h2 id="source-dialog-title">Behind the number</h2>
        {selected && <Provenance value={selected} />}
      </dialog>
    </>
  );
}
