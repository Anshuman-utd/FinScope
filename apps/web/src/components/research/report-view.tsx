"use client";
import { useRef, useState } from "react";
import { ArrowUpRight, Download, FileCheck2, X } from "lucide-react";
import { toast } from "sonner";
import { researchApi } from "@/lib/research-api";
import { Button } from "@/components/ui/button";
import { FinancialChart } from "@/components/charts/financial-chart";
import { formatDate, formatValue, title } from "@/lib/format";
import type { Evidence, ResearchReport } from "@/types/research";
export function ReportView({ report }: { report: ResearchReport }) {
  const data = report.content,
    dialog = useRef<HTMLDialogElement>(null),
    [selected, setSelected] = useState<Evidence | null>(null);
  const [downloading, setDownloading] = useState(false);
  async function download(
    event: React.MouseEvent<HTMLAnchorElement>,
    format: "markdown" | "pdf",
  ) {
    event.preventDefault();
    setDownloading(true);
    try {
      const result = await researchApi.download(report.id, format);
      const url = URL.createObjectURL(result.blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setDownloading(false);
    }
  }
  const evidence = new Map(data.evidence.map((e) => [e.id, e]));
  function inspect(id: string) {
    setSelected(evidence.get(id) || null);
    dialog.current?.showModal();
  }
  return (
    <article className="report-view">
      <header className="report-header">
        <span className="eyebrow">
          <FileCheck2 size={14} />
          RESEARCH REPORT · {data.companies.join(" / ")}
        </span>
        <h1>{data.title}</h1>
        <p>{data.question}</p>
        <div>
          <small>
            {formatDate(report.created_at)} · {data.usage.calls} model calls ·{" "}
            {data.usage.tokens.toLocaleString()} tokens
          </small>
          <div className="report-downloads">
            {["markdown", "pdf"].map((format) => (
              <Button asChild size="sm" variant="outline" key={format}>
                <a
                  href={`/api/v1/research/reports/${report.id}/export?format=${format}`}
                  download
                  onClick={(event) =>
                    void download(event, format as "markdown" | "pdf")
                  }
                  aria-disabled={downloading}
                >
                  <Download size={13} />
                  {format === "pdf" ? "PDF" : "Markdown"}
                </a>
              </Button>
            ))}
          </div>
        </div>
      </header>
      <section className="report-findings">
        <div className="section-heading">
          <h2>Findings & interpretation</h2>
          <span>AI interpretation · evidence linked</span>
        </div>
        {data.findings.length ? (
          data.findings.map((finding, i) => (
            <div className="finding" key={i}>
              <span className="finding-number">
                {String(i + 1).padStart(2, "0")}
              </span>
              <div>
                <p>{finding.text}</p>
                <div className="citation-list">
                  {finding.evidence_ids.map((id) => (
                    <button key={id} onClick={() => inspect(id)}>
                      <FileCheck2 size={12} />
                      {evidence.get(id)?.ticker || "SEC"} ·{" "}
                      {evidence.get(id)?.kind === "filing"
                        ? evidence.get(id)?.section?.slice(0, 45) ||
                          "Filing passage"
                        : evidence.get(id)?.value?.metric
                          ? title(evidence.get(id)!.value!.metric)
                          : "Financial fact"}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ))
        ) : (
          <p className="notice">
            No qualitative findings passed verification. The reported financial
            evidence remains available below.
          </p>
        )}
      </section>
      {data.comparison.length > 1 && (
        <section className="panel table-scroll compare-table">
          <div className="panel-heading">
            <h2>Deterministic comparison</h2>
          </div>
          <table>
            <thead>
              <tr>
                <th>Company / period coverage</th>
                <th>Revenue change</th>
                <th>Operating margin variability</th>
              </tr>
            </thead>
            <tbody>
              {data.comparison.map((c) => (
                <tr key={c.ticker}>
                  <th>
                    {c.ticker}
                    <small>
                      {formatDate(c.start)} – {formatDate(c.end)}
                    </small>
                  </th>
                  <td>
                    {c.revenue_change_percent === null
                      ? "—"
                      : `${Number(c.revenue_change_percent).toFixed(1)}%`}
                  </td>
                  <td>
                    {c.operating_margin_stddev_points === null
                      ? "—"
                      : `${Number(c.operating_margin_stddev_points).toFixed(2)} percentage points`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="table-footnote">
            Revenue change spans available annual periods. Margin variability is
            population standard deviation; it is not an investment ranking.
          </p>
        </section>
      )}
      {data.financials.map((snapshot) => (
        <section className="report-financials" key={snapshot.company.id}>
          <div className="section-heading">
            <h2>{snapshot.company.name} · Annual financial evidence</h2>
            <span>Reported and calculated · USD / %</span>
          </div>
          <FinancialChart periods={snapshot.periods} />
          <div className="panel table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Metric</th>
                  {snapshot.periods.map((p) => (
                    <th key={p.period_end}>
                      FY {p.fiscal_year}
                      <small>{formatDate(p.period_end)}</small>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[
                  "revenue",
                  "revenue_growth",
                  "operating_margin",
                  "net_income",
                  "operating_cash_flow",
                  "free_cash_flow",
                ].map((metric) => (
                  <tr key={metric}>
                    <th>{title(metric)}</th>
                    {snapshot.periods.map((p) => {
                      const e = data.evidence.find(
                        (e) =>
                          e.kind === "financial" &&
                          e.ticker === snapshot.company.ticker &&
                          e.value?.metric === metric &&
                          e.value?.period_end === p.period_end,
                      );
                      return (
                        <td key={p.period_end}>
                          {e ? (
                            <button
                              className="table-value"
                              onClick={() => inspect(e.id)}
                            >
                              {formatValue(p.values[metric])}
                            </button>
                          ) : (
                            formatValue(p.values[metric])
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
      <section className="report-limitations">
        <h2>Coverage & limitations</h2>
        <ul>
          {data.limitations.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ul>
        <small>
          Financial research and education · Not personalized investment advice
        </small>
      </section>
      <details className="report-evidence">
        <summary>
          Evidence library · {data.evidence.length} source records
        </summary>
        {data.evidence.map((e) => (
          <button key={e.id} onClick={() => inspect(e.id)}>
            {e.ticker} ·{" "}
            {e.kind === "filing" ? e.section : e.value && title(e.value.metric)}
            <ArrowUpRight size={14} />
          </button>
        ))}
      </details>
      <dialog
        ref={dialog}
        className="source-dialog evidence-dialog"
        aria-labelledby="evidence-title"
      >
        <div className="dialog-heading">
          <span className="eyebrow">SUPPORTING EVIDENCE</span>
          <Button
            size="icon"
            variant="ghost"
            aria-label="Close evidence"
            onClick={() => dialog.current?.close()}
          >
            <X size={18} />
          </Button>
        </div>
        <h2 id="evidence-title">
          {selected?.ticker} ·{" "}
          {selected?.kind === "filing"
            ? "Original filing passage"
            : "Financial evidence"}
        </h2>
        {selected && (
          <>
            <p className="evidence-excerpt">{selected.text}</p>
            <dl className="evidence-metadata">
              {[
                ["Section", selected.section],
                ["Location", selected.location],
                ["Accession", selected.accession],
                [
                  "Reporting period",
                  selected.period_end || selected.value?.period_end,
                ],
                ["Concept", selected.value?.provenance.concept],
                ["Formula", selected.value?.provenance.formula],
              ]
                .filter(([, v]) => v)
                .map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
            </dl>
            {selected.value?.provenance.inputs?.map((v, i) => (
              <div className="evidence-input" key={i}>
                {title(v.metric)} · {formatValue(v, false)} ·{" "}
                {formatDate(v.period_end)}
                {v.provenance.url && (
                  <a href={v.provenance.url} target="_blank" rel="noreferrer">
                    Original filing
                    <ArrowUpRight size={12} />
                  </a>
                )}
              </div>
            ))}
            {selected.url && (
              <a
                className="text-link"
                href={selected.url}
                target="_blank"
                rel="noreferrer"
              >
                Open original SEC filing
                <ArrowUpRight size={14} />
              </a>
            )}
          </>
        )}
      </dialog>
    </article>
  );
}
