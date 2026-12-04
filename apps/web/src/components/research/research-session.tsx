"use client";
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Clock3,
  Loader2,
  Square,
  Wifi,
  AlertCircle,
} from "lucide-react";
import { toast } from "sonner";
import { researchApi } from "@/lib/research-api";
import { Button } from "@/components/ui/button";
import { ErrorState, LoadingState } from "@/components/ui/states";
import { ReportView } from "./report-view";
import {
  WorkerAvailability,
  useResearchAvailability,
} from "./worker-availability";
import type { ProgressEvent, ResearchJob } from "@/types/research";
const active = (job?: ResearchJob) =>
  job && ["queued", "running"].includes(job.status);
function Timeline({ job }: { job: ResearchJob }) {
  const [events, setEvents] = useState<ProgressEvent[]>([]),
    [connection, setConnection] = useState("Connecting");
  const client = useQueryClient();
  useEffect(() => {
    const source = new EventSource(`/api/v1/research/jobs/${job.id}/events`);
    source.onopen = () => setConnection("Connected");
    source.onerror = () => {
      if (["queued", "running"].includes(job.status)) {
        setConnection("Reconnecting · checking job status periodically");
      } else {
        source.close();
        setConnection("Live stream ended · saved job status shown");
      }
    };
    source.addEventListener("progress", (event) => {
      try {
        const data = JSON.parse((event as MessageEvent).data) as ProgressEvent;
        setEvents((previous) =>
          previous.some((e) => e.id === data.id)
            ? previous
            : [...previous, data],
        );
        if (["completed", "failed", "cancelled"].includes(data.kind)) {
          source.close();
          setConnection("Finished");
          void client.invalidateQueries({
            queryKey: ["research-session", job.session_id],
          });
        }
      } catch {
        setConnection("Unable to read event");
      }
    });
    return () => source.close();
  }, [job.id, job.session_id, job.status, client]);
  const cancel = useMutation({
    mutationFn: () => researchApi.cancel(job.id),
    onSuccess: () => {
      void client.invalidateQueries({
        queryKey: ["research-session", job.session_id],
      });
      toast.success("Research cancelled");
    },
    onError: (e) => toast.error(e.message),
  });
  return (
    <section className="panel research-timeline">
      <div className="panel-heading">
        <div>
          <h2>{active(job) ? "Research in progress" : "Execution record"}</h2>
          <p>Persistent workflow events · {job.status}</p>
        </div>
        <span className="badge">
          <Wifi size={12} />
          {connection}
        </span>
      </div>
      <ol>
        {events.length ? (
          events.map((e) => (
            <li
              key={e.id}
              className={e.kind === "failed" ? "event-failed" : ""}
            >
              <span>
                {e.kind === "failed" ? (
                  <AlertCircle size={14} />
                ) : e.kind === "queued" ? (
                  <Clock3 size={14} />
                ) : (
                  <Check size={14} />
                )}
              </span>
              <div>
                <strong>{e.message}</strong>
                <small>
                  {new Date(e.created_at + "Z").toLocaleTimeString()}{" "}
                  {e.details.tokens ? `· ${e.details.tokens} tokens` : ""}
                </small>
              </div>
            </li>
          ))
        ) : (
          <li>
            <Clock3 size={17} />
            <p>Waiting for persisted events…</p>
          </li>
        )}
      </ol>
      {active(job) && (
        <div className="timeline-footer">
          <span>
            <Loader2 size={14} className="spin" />
            {job.status === "queued"
              ? "Waiting for an available research worker"
              : "Working through the research plan"}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={cancel.isPending}
            onClick={() => cancel.mutate()}
          >
            <Square size={11} />
            Cancel
          </Button>
        </div>
      )}
    </section>
  );
}
export function ResearchSessionView({ id }: { id: string }) {
  const availability = useResearchAvailability();
  const client = useQueryClient(),
    [question, setQuestion] = useState("");
  const detail = useQuery({
    queryKey: ["research-session", id],
    queryFn: () => researchApi.session(id),
    refetchInterval: (query) =>
      active(query.state.data?.jobs.at(-1)) ? 3000 : false,
  });
  const submit = useMutation({
    mutationFn: () => researchApi.followup(id, question, crypto.randomUUID()),
    onSuccess: () => {
      setQuestion("");
      void client.invalidateQueries({ queryKey: ["research-session", id] });
    },
    onError: (e) => toast.error(e.message),
  });
  if (detail.isPending) return <LoadingState />;
  if (detail.error)
    return (
      <ErrorState error={detail.error} retry={() => void detail.refetch()} />
    );
  if (!detail.data) return null;
  const data = detail.data,
    job = data.jobs.at(-1),
    report = data.reports[0];
  return (
    <>
      <Link className="back-link" href="/research/history">
        <ArrowLeft size={14} />
        Research history
      </Link>
      <div className="page-heading">
        <div>
          <span className="eyebrow">
            RESEARCH WORKSPACE ·{" "}
            {data.session.tickers.join(" / ") || "RESOLVING COMPANIES"}
          </span>
          <h1>{data.session.title}</h1>
        </div>
        {job && <span className={`badge job-${job.status}`}>{job.status}</span>}
      </div>
      {job && <Timeline key={job.id} job={job} />}
      {detail.isRefetchError && (
        <div className="notice" role="alert">
          We couldn’t refresh this job. Your last saved progress is shown;
          retrying automatically.
        </div>
      )}
      <WorkerAvailability availability={availability} />
      {job?.error && (
        <div className="notice" role="alert">
          <AlertCircle size={16} />
          {job.error}
        </div>
      )}
      {job?.status === "cancelled" && (
        <div className="notice">
          This job was cancelled. You can start a follow-up to retry.
        </div>
      )}
      {report && <ReportView report={report} />}
      <section className="panel followup-form">
        <h2>{report ? "Take the research further" : "Refine your question"}</h2>
        <p>Keep the same company context and saved evidence-backed findings.</p>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (
              availability.available &&
              !active(job) &&
              question.trim().length >= 10
            )
              submit.mutate();
          }}
        >
          <label className="sr-only" htmlFor="follow-up">
            Follow-up question
          </label>
          <textarea
            id="follow-up"
            minLength={10}
            maxLength={2000}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="What should we investigate next?"
            disabled={!!active(job) || !availability.available}
          />
          <Button
            type="submit"
            disabled={
              !!active(job) ||
              submit.isPending ||
              question.trim().length < 10 ||
              !availability.available
            }
          >
            {submit.isPending ? (
              <Loader2 size={15} className="spin" />
            ) : (
              <ArrowRight size={15} />
            )}
            Research follow-up
          </Button>
        </form>
      </section>
      {data.jobs.length > 1 && (
        <details className="past-research">
          <summary>Session questions · {data.jobs.length}</summary>
          {data.jobs.map((j) => (
            <div key={j.id}>
              <span className="badge">{j.status}</span>
              <p>{j.question}</p>
              {data.reports
                .filter((r) => r.job_id === j.id)
                .map((r) => (
                  <Link
                    className="text-link"
                    key={r.id}
                    href={`/reports/${r.id}`}
                  >
                    Read saved report
                    <ArrowRight size={13} />
                  </Link>
                ))}
            </div>
          ))}
        </details>
      )}
    </>
  );
}
