"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { researchApi } from "@/lib/research-api";
import { Button } from "@/components/ui/button";

export function useResearchAvailability() {
  const query = useQuery({
    queryKey: ["research-availability"],
    queryFn: researchApi.availability,
    retry: false,
    staleTime: 30000,
    refetchInterval: 15000,
    refetchOnWindowFocus: "always",
  });
  return {
    ...query,
    available:
      query.data?.status === "available" && !query.isError && !query.isStale,
  };
}

export function WorkerAvailability({
  availability,
}: {
  availability: ReturnType<typeof useResearchAvailability>;
}) {
  const message = availability.available
    ? "AI Research available"
    : availability.isPending ||
        (availability.isFetching && !availability.isError)
      ? "Checking AI Research availability…"
      : availability.isError
        ? "We couldn’t check AI Research availability. The service may be starting up. Try again shortly."
        : "AI Research is temporarily unavailable. You can still explore companies, review financial data, and access saved research reports.";
  return (
    <section
      className={`worker-availability ${availability.available ? "worker-online" : ""}`}
      aria-label="AI worker status"
    >
      <p role="status" aria-live="polite">
        <span className="worker-status-dot" aria-hidden="true" />
        {message}
      </p>
      {!availability.available && !availability.isPending && (
        <div>
          <Link href="/companies">Explore companies</Link>
          <Link href="/reports">Saved reports</Link>
          <Button
            variant="ghost"
            size="sm"
            disabled={availability.isFetching}
            onClick={() => void availability.refetch()}
          >
            Check again
          </Button>
        </div>
      )}
    </section>
  );
}
