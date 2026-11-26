export interface User {
  id: string;
  name: string;
  email: string;
  created_at: string;
}
export interface Company {
  id: string;
  cik: string;
  ticker: string;
  name: string;
  exchange: string | null;
  country: string | null;
  industry: string | null;
  provider: string;
}
export interface SearchResult {
  items: Company[];
  total: number;
  offset: number;
  limit: number;
  directory_updated_at: string | null;
  stale: boolean;
}
export interface Provenance {
  provider: string;
  cik: string;
  concept?: string;
  taxonomy?: string;
  form?: string;
  accession?: string;
  filed?: string;
  url?: string;
  derived: boolean;
  formula?: string;
  inputs?: FinancialValue[];
}
export interface FinancialValue {
  metric: string;
  value: string;
  unit: string;
  period_start: string | null;
  period_end: string;
  provenance: Provenance;
}
export interface FinancialPeriod {
  fiscal_year: number;
  period_start: string;
  period_end: string;
  values: Record<string, FinancialValue>;
}
export interface Financials {
  company: Company;
  periods: FinancialPeriod[];
  fetched_at: string;
  stale: boolean;
  warning: string | null;
}
export interface Filing {
  form: string;
  accession: string;
  filed: string;
  period_end: string | null;
  url: string | null;
}
export interface Filings {
  items: Filing[];
  fetched_at: string;
  stale: boolean;
  warning: string | null;
}
