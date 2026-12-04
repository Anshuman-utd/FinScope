import { request } from "./api";
import type {
  Comparison,
  ResearchJob,
  ResearchReport,
  ResearchSession,
  SessionDetail,
} from "@/types/research";
export const researchApi = {
  availability: () =>
    request<{
      status: "available" | "unavailable";
      retry_after_seconds: number;
    }>("/research/availability", "GET", undefined, 12000),
  download: async (id: string, format: "markdown" | "pdf") => {
    const response = await fetch(
      `/api/v1/research/reports/${id}/export?format=${format}`,
      { credentials: "same-origin", signal: AbortSignal.timeout(90000) },
    );
    if (!response.ok) {
      if (response.status === 401)
        window.location.replace(
          new URL("/login", window.location.origin).toString(),
        );
      const error = await response.json().catch(() => null);
      throw new Error(
        error?.detail ||
          "Report download is temporarily unavailable. Please try again shortly.",
      );
    }
    const disposition = response.headers.get("content-disposition") || "";
    const filename =
      /filename="([^"\r\n]+)"/.exec(disposition)?.[1] ||
      `finscope-${id}.${format === "pdf" ? "pdf" : "md"}`;
    return { blob: await response.blob(), filename };
  },
  create: (question: string, tickers: string[], key: string) =>
    request<{ session: ResearchSession; job: ResearchJob }>(
      "/research/sessions",
      "POST",
      { question, tickers, idempotency_key: key },
    ),
  sessions: (q = "", offset = 0) =>
    request<ResearchSession[]>(
      `/research/sessions?q=${encodeURIComponent(q)}&offset=${offset}&limit=20`,
    ),
  session: (id: string) => request<SessionDetail>(`/research/sessions/${id}`),
  followup: (id: string, question: string, key: string) =>
    request<ResearchJob>(`/research/sessions/${id}/jobs`, "POST", {
      question,
      tickers: [],
      idempotency_key: key,
    }),
  cancel: (id: string) =>
    request<ResearchJob>(`/research/jobs/${id}/cancel`, "POST"),
  remove: (id: string) => request(`/research/sessions/${id}`, "DELETE"),
  reports: (offset = 0) =>
    request<ResearchReport[]>(`/research/reports?offset=${offset}&limit=20`),
  report: (id: string) => request<ResearchReport>(`/research/reports/${id}`),
  compare: (tickers: string[], years: number) =>
    request<Comparison>("/research/compare", "POST", { tickers, years }),
};
