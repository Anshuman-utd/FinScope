"use client";
import { AlertCircle, ArrowRight, SearchX } from "lucide-react";
import Link from "next/link";
import { Button } from "./button";
export function LoadingState() {
  return (
    <div aria-label="Loading content" role="status" className="skeleton-stack">
      <div className="skeleton h-12 w-1/3" />
      <div className="metric-grid">
        {[1, 2, 3].map((i) => (
          <div key={i} className="skeleton h-32" />
        ))}
      </div>
      <div className="skeleton h-72" />
      <span className="sr-only">Loading…</span>
    </div>
  );
}
export function ErrorState({
  error,
  retry,
}: {
  error: Error;
  retry?: () => void;
}) {
  return (
    <div role="alert" className="state-panel error-panel">
      <AlertCircle size={28} />
      <h3>We couldn’t load this data</h3>
      <p>{error.message}</p>
      {retry && (
        <Button variant="outline" onClick={retry}>
          Try again
        </Button>
      )}
    </div>
  );
}
export function EmptyState({
  title,
  description,
  action = false,
}: {
  title: string;
  description: string;
  action?: boolean;
}) {
  return (
    <div className="state-panel">
      <div className="state-icon">
        <SearchX size={25} />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
      {action && (
        <Button asChild>
          <Link href="/companies">
            Explore companies <ArrowRight size={16} />
          </Link>
        </Button>
      )}
    </div>
  );
}
