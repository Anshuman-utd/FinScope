"use client";
import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, Database, ChevronLeft, ChevronRight } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { CompanyList } from "./company-list";
export function Explorer() {
  const [input, setInput] = useState(""),
    [q, setQ] = useState(""),
    [offset, setOffset] = useState(0);
  useEffect(() => {
    const timeout = setTimeout(() => {
      setQ(input.trim());
      setOffset(0);
    }, 300);
    return () => clearTimeout(timeout);
  }, [input]);
  const results = useQuery({
    queryKey: ["companies", q, offset],
    queryFn: () => api.search(q, offset),
  });
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">DISCOVER & RESEARCH</span>
          <h1>Company explorer</h1>
          <p>Find the business. Understand the fundamentals.</p>
        </div>
        <span className="badge">
          <Database size={13} /> SEC company directory
        </span>
      </div>
      <div className="panel explorer-panel">
        <div className="explorer-search">
          <Search size={21} />
          <input
            aria-label="Search companies"
            placeholder="Search by company name or ticker…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <span className="desktop-only">US public companies</span>
        </div>
        <div className="panel-toolbar">
          <span>
            {results.data
              ? `${results.data.total.toLocaleString()} companies${q ? " found" : " in the directory"}`
              : "Searching the directory"}
          </span>
          <span>NAME / TICKER / EXCHANGE</span>
        </div>
        {results.isPending ? (
          <LoadingState />
        ) : results.error ? (
          <ErrorState
            error={results.error}
            retry={() => void results.refetch()}
          />
        ) : results.data?.items.length ? (
          <CompanyList companies={results.data.items} />
        ) : (
          <EmptyState
            title="No matching companies"
            description="Try a different company name or ticker symbol."
          />
        )}
        {results.data && (
          <div className="pagination">
            <small>
              {results.data.stale ? "Cached directory · " : "Updated "}
              {formatDate(results.data.directory_updated_at)}
            </small>
            <div>
              <Button
                size="sm"
                variant="outline"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - 20))}
              >
                <ChevronLeft size={16} />
                Previous
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={offset + 20 >= results.data.total}
                onClick={() => setOffset(offset + 20)}
              >
                Next
                <ChevronRight size={16} />
              </Button>
            </div>
          </div>
        )}
      </div>
      <div className="info-strip">
        <Database size={16} />
        <p>
          The directory comes from SEC EDGAR. Financial coverage varies by
          company. Stock prices and live market data are not included.
        </p>
      </div>
    </>
  );
}
