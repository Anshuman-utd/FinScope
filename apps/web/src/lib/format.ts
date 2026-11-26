import type { FinancialValue } from "@/types/api";
export function formatValue(value?: FinancialValue, compact = true): string {
  if (!value) return "—";
  const number = Number(value.value);
  if (!Number.isFinite(number)) return "—";
  if (value.unit === "percent") return `${number.toFixed(1)}%`;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: value.unit,
    notation: compact ? "compact" : "standard",
    minimumFractionDigits: 0,
    maximumFractionDigits: compact ? 2 : 0,
  }).format(number);
}
export function formatDate(value: string | null): string {
  if (!value) return "Unavailable";
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(
    new Date(
      value.includes("T")
        ? `${value.replace(/Z$/, "")}Z`
        : `${value}T00:00:00Z`,
    ),
  );
}
export function title(metric: string): string {
  return (
    (
      {
        revenue: "Revenue",
        net_income: "Net income",
        net_margin: "Net profit margin",
        operating_income: "Operating income",
        operating_margin: "Operating margin",
        operating_cash_flow: "Operating cash flow",
        capital_expenditures: "Capital expenditures",
        free_cash_flow: "Free cash flow",
        cash_flow_growth: "Operating cash flow growth",
        revenue_growth: "Revenue growth",
        assets: "Total assets",
        liabilities: "Total liabilities",
        equity: "Shareholders’ equity",
        return_on_assets: "Return on assets",
      } as Record<string, string>
    )[metric] || metric
  );
}
