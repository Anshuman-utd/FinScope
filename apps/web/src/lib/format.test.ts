import { describe, it, expect } from "vitest";
import { formatDate, formatValue, title } from "./format";
import type { FinancialValue } from "@/types/api";
const value = (amount: string, unit = "USD"): FinancialValue => ({
  metric: "revenue",
  value: amount,
  unit,
  period_start: "2023-01-01",
  period_end: "2023-12-31",
  provenance: { provider: "sec", cik: "1", derived: false },
});
describe("financial presentation", () => {
  it("distinguishes missing, zero, negative and invalid values", () => {
    expect(formatValue()).toBe("—");
    expect(formatValue(value("0"))).toBe("$0");
    expect(formatValue(value("-1200000000"))).toBe("-$1.2B");
    expect(formatValue(value("NaN"))).toBe("—");
  });
  it("formats percentage points without multiplying a second time", () => {
    expect(formatValue(value("24.25", "percent"))).toBe("24.3%");
  });
  it("keeps annual dates independent of viewer timezone", () => {
    expect(formatDate("2023-09-30")).toBe("Sep 30, 2023");
    expect(formatDate("2023-09-30T00:00:00")).toBe("Sep 30, 2023");
    expect(formatDate(null)).toBe("Unavailable");
  });
  it("labels calculated metrics", () => {
    expect(title("free_cash_flow")).toBe("Free cash flow");
  });
});
