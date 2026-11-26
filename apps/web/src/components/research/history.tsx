"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { ArrowRight, FileCheck2, Plus, Search } from "lucide-react";
import { researchApi } from "@/lib/research-api";
import { formatDate } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
export function ResearchHistory({ reports = false }: { reports?: boolean }) {
  const [q, setQ] = useState(""),
    [offset, setOffset] = useState(0);
  const sessions = useQuery({
    queryKey: ["research-history", q, offset],
    queryFn: () => researchApi.sessions(q, offset),
    enabled: !reports,
  });
  const saved = useQuery({
    queryKey: ["research-reports", offset],
    queryFn: () => researchApi.reports(offset),
    enabled: reports,
  });
  const items = reports ? saved.data : sessions.data,
    pending = reports ? saved.isPending : sessions.isPending,
    error = reports ? saved.error : sessions.error;
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">YOUR RESEARCH, PRESERVED</span>
          <h1>{reports ? "Research reports" : "Research history"}</h1>
          <p>
            {reports
              ? "Evidence-backed findings and financial snapshots, ready to revisit."
              : "Return to a question, follow a job, or continue an investigation."}
          </p>
        </div>
        <Button asChild>
          <Link href="/research">
            <Plus size={15} />
            New research
          </Link>
        </Button>
      </div>
      {!reports && (
        <div className="history-search">
          <Search size={17} />
          <input
            aria-label="Search research history"
            placeholder="Search your research questions"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setOffset(0);
            }}
          />
        </div>
      )}
      {pending ? (
        <LoadingState />
      ) : error ? (
        <ErrorState error={error} />
      ) : !items?.length ? (
        <section className="panel">
          <EmptyState
            title={
              reports
                ? "A place for your findings."
                : "Your research story starts here."
            }
            description="Launch an investigation to save source-linked findings, financial evidence and a complete execution record."
          />
          <div className="research-empty-action">
            <Button asChild>
              <Link href="/research">
                Start your first research
                <ArrowRight size={15} />
              </Link>
            </Button>
          </div>
        </section>
      ) : (
        <div className="research-history-list">
          {items.map((item) => (
            <Link
              className="panel research-history-card"
              key={item.id}
              href={reports ? `/reports/${item.id}` : `/research/${item.id}`}
            >
              <span className="history-card-icon">
                <FileCheck2 size={20} />
              </span>
              <div>
                <h2>{item.title}</h2>
                {"latest_status" in item && item.latest_status && (
                  <span className={`badge job-${item.latest_status}`}>
                    {item.latest_status}
                  </span>
                )}
                <p>
                  {"question" in item
                    ? item.question
                    : "Saved financial research report"}
                </p>
                <small>
                  {formatDate(item.created_at)} ·{" "}
                  {"tickers" in item
                    ? item.tickers.join(" / ")
                    : "Verified evidence snapshots"}
                </small>
              </div>
              <ArrowRight size={17} />
            </Link>
          ))}
        </div>
      )}
      <div className="pagination">
        <span />
        <div>
          <Button
            size="sm"
            variant="outline"
            disabled={!offset}
            onClick={() => setOffset(Math.max(0, offset - 20))}
          >
            Previous
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={!items || items.length < 20}
            onClick={() => setOffset(offset + 20)}
          >
            Next
          </Button>
        </div>
      </div>
    </>
  );
}
