"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Plus } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { LoadingState, ErrorState, EmptyState } from "@/components/ui/states";
import { CompanyList } from "./company-list";
export function Watchlist() {
  const list = useQuery({ queryKey: ["watchlist"], queryFn: api.watchlist });
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">YOUR RESEARCH, ORGANIZED</span>
          <h1>Watchlist</h1>
          <p>A focused collection of businesses to understand better.</p>
        </div>
        <Button asChild>
          <Link href="/companies">
            <Plus size={17} />
            Find companies
          </Link>
        </Button>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <h2>Saved companies</h2>
          <span className="badge">{list.data?.length ?? "—"} saved</span>
        </div>
        {list.isPending ? (
          <LoadingState />
        ) : list.error ? (
          <ErrorState error={list.error} retry={() => void list.refetch()} />
        ) : list.data?.length ? (
          <CompanyList companies={list.data} />
        ) : (
          <EmptyState
            title="Make room for your next discovery."
            description="Save companies from the explorer to keep your research within reach."
            action
          />
        )}
      </section>
    </>
  );
}
