"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  Bookmark,
  Building2,
  FileText,
  Search,
  ShieldCheck,
} from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import { CompanyList } from "@/components/companies/company-list";
export function Dashboard({ name }: { name: string }) {
  const list = useQuery({ queryKey: ["watchlist"], queryFn: api.watchlist });
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">YOUR FINANCIAL RESEARCH WORKSPACE</span>
          <h1>A clearer view, {name.split(" ")[0]}.</h1>
          <p>Follow the evidence. Build your perspective.</p>
        </div>
        <span className="badge">
          <span className="status-dot" /> SEC EDGAR powered
        </span>
      </div>
      <section className="research-hero">
        <div>
          <span className="eyebrow">FUNDAMENTALS FIRST</span>
          <h2>
            Know what’s behind
            <br />
            the business.
          </h2>
          <p>
            Explore annual financials, understand the trends,
            <br className="desktop-only" /> and go straight to the original
            filings.
          </p>
          <Button asChild>
            <Link href="/companies">
              <Search size={17} />
              Explore companies
              <ArrowRight size={17} />
            </Link>
          </Button>
        </div>
        <div className="research-steps">
          {[
            {
              icon: Building2,
              title: "Find a company",
              text: "Search the SEC company directory.",
            },
            {
              icon: FileText,
              title: "Read the fundamentals",
              text: "Five years of reported annual financials.",
            },
            {
              icon: ShieldCheck,
              title: "Trace the evidence",
              text: "Source-linked facts and calculations.",
            },
          ].map(({ icon: Icon, title, text }, i) => (
            <div key={title}>
              <span className="step-number">0{i + 1}</span>
              <Icon size={20} />
              <div>
                <strong>{title}</strong>
                <small>{text}</small>
              </div>
            </div>
          ))}
        </div>
      </section>
      <div className="dashboard-grid">
        <section className="panel">
          <div className="panel-heading">
            <h2>
              <Bookmark size={18} />
              Your watchlist{" "}
              <span className="count-pill">{list.data?.length ?? "—"}</span>
            </h2>
            <Link href="/watchlist" className="text-link">
              View all
              <ArrowUpRight size={15} />
            </Link>
          </div>
          {list.isPending ? (
            <LoadingState />
          ) : list.error ? (
            <ErrorState error={list.error} retry={() => void list.refetch()} />
          ) : list.data?.length ? (
            <CompanyList companies={list.data.slice(0, 5)} />
          ) : (
            <EmptyState
              title="Your next insight starts here."
              description="Find a company you’re curious about and save it to your watchlist."
              action
            />
          )}
        </section>
        <aside className="research-note">
          <span className="eyebrow">THE FINSCOPE APPROACH</span>
          <h2>
            Context before
            <br />
            conclusions.
          </h2>
          <p>
            Annual statements tell a longer story. Look at revenue alongside
            margins and cash flow, then read the filing for context.
          </p>
          <div>
            <span>01</span>Reported, not estimated
          </div>
          <div>
            <span>02</span>Fiscal years, clearly labeled
          </div>
          <div>
            <span>03</span>Sources you can inspect
          </div>
          <Link href="/companies" className="text-link">
            Start your research
            <ArrowRight size={15} />
          </Link>
        </aside>
      </div>
    </>
  );
}
