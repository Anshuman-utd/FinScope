"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { researchApi } from "@/lib/research-api";
import { ErrorState, LoadingState } from "@/components/ui/states";
import { ReportView } from "./report-view";
export function SavedReport({ id }: { id: string }) {
  const result = useQuery({
    queryKey: ["report", id],
    queryFn: () => researchApi.report(id),
  });
  return (
    <>
      <Link className="back-link" href="/reports">
        <ArrowLeft size={14} />
        All reports
      </Link>
      {result.isPending ? (
        <LoadingState />
      ) : result.error ? (
        <ErrorState error={result.error} />
      ) : result.data ? (
        <ReportView report={result.data} />
      ) : null}
    </>
  );
}
