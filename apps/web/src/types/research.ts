import type { Financials, FinancialValue } from "./api";
export interface ResearchSession {
  latest_status?: string | null;
  id: string;
  title: string;
  question: string;
  tickers: string[];
  created_at: string;
  updated_at: string;
}
export interface ResearchJob {
  id: string;
  session_id: string;
  question: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  stage: string;
  attempts: number;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}
export interface Evidence {
  id: string;
  kind: "financial" | "filing";
  text: string;
  url?: string | null;
  ticker?: string;
  section?: string;
  location?: string;
  accession?: string;
  period_end?: string;
  checksum?: string;
  value?: FinancialValue;
}
export interface Finding {
  text: string;
  evidence_ids: string[];
  kind: "interpretation" | "disclosure";
}
export interface ComparisonCalculation {
  ticker: string;
  start: string;
  end: string;
  period_count: number;
  revenue_change_percent: string | null;
  operating_margin_stddev_points: string | null;
}
export interface ReportContent {
  title: string;
  question: string;
  companies: string[];
  findings: Finding[];
  limitations: string[];
  financials: Financials[];
  comparison: ComparisonCalculation[];
  evidence: Evidence[];
  usage: { calls: number; tokens: number };
  model: string;
  verification: { accepted: number; withheld: number };
}
export interface ResearchReport {
  id: string;
  session_id: string;
  job_id: string;
  title: string;
  content: ReportContent;
  created_at: string;
}
export interface SessionDetail {
  session: ResearchSession;
  jobs: ResearchJob[];
  reports: ResearchReport[];
}
export interface ProgressEvent {
  id: number;
  stage: string;
  kind: string;
  message: string;
  details: Record<string, number>;
  created_at: string;
}
export interface Comparison {
  companies: Financials[];
  calculations: ComparisonCalculation[];
  alignment_note: string;
}
