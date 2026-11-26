"""Conservative US-GAAP annual normalization; no YTD-to-quarter inference."""

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.schemas.contracts import FinancialPeriod, FinancialValue

# Ordered precedence, chosen per period (never splice concepts by filing fiscal-year labels).
CONCEPTS = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "operating_income": ["OperatingIncomeLoss"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capital_expenditures": ["PaymentsToAcquirePropertyPlantAndEquipment"],
    "assets": ["Assets"],
    "liabilities": ["Liabilities"],
    "equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
}
INSTANT = {"assets", "liabilities", "equity"}
ANNUAL_FORMS = {"10-K", "10-K/A"}


def parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def source_url(cik: str, accession: str) -> str | None:
    import re

    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession) or not cik.isdigit():
        return None
    return (
        f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
        f"{accession.replace('-', '')}/{accession}-index.html"
    )


def normalize(payload: dict[str, Any], cik: str) -> list[FinancialPeriod]:
    facts = payload.get("facts", {}).get("us-gaap", {})
    observations: dict[str, list[tuple[int, str, dict[str, Any]]]] = defaultdict(list)
    anchors: dict[date, Counter[date]] = defaultdict(Counter)
    labels: dict[date, list[tuple[date, int]]] = defaultdict(list)
    for metric, concepts in CONCEPTS.items():
        for priority, concept in enumerate(concepts):
            # Phase 1 monetary coverage is explicitly USD. Other units remain in raw cache.
            for raw in facts.get(concept, {}).get("units", {}).get("USD", []):
                end, start, filed = (parse_date(raw.get(k)) for k in ("end", "start", "filed"))
                if raw.get("form") not in ANNUAL_FORMS or end is None or filed is None:
                    continue
                accession = raw.get("accn")
                if (
                    filed < end
                    or not isinstance(accession, str)
                    or source_url(cik, accession) is None
                ):
                    continue
                try:
                    value = Decimal(str(raw["val"]))
                    if not value.is_finite() or abs(value) >= Decimal("1e29"):
                        continue
                except (KeyError, InvalidOperation):
                    continue
                if metric not in INSTANT:
                    if start is None or not 330 <= (end - start).days <= 380:
                        continue
                    anchors[end][start] += 1
                    if raw.get("fp") == "FY" and isinstance(raw.get("fy"), int):
                        # Earliest filing identifies the original fiscal-year label.
                        labels[end].append((filed, raw["fy"]))
                observations[metric].append((priority, concept, raw))

    periods: list[FinancialPeriod] = []
    # Keep six internally for five-year growth / average-assets calculations.
    for end in sorted(anchors)[-6:]:
        start = sorted(anchors[end], key=lambda d: (-anchors[end][d], d))[0]
        values: dict[str, FinancialValue] = {}
        for metric, candidates in observations.items():
            eligible = [
                (p, c, r)
                for p, c, r in candidates
                if parse_date(r.get("end")) == end
                and (metric in INSTANT or parse_date(r.get("start")) == start)
            ]
            if not eligible:
                continue
            # Concept precedence, then latest filing, then stable accession.
            priority = min(p for p, _, _ in eligible)
            _, concept, raw = max(
                (item for item in eligible if item[0] == priority),
                key=lambda x: (x[2]["filed"], x[2].get("accn", "")),
            )
            winning_key = (raw["filed"], raw["accn"])
            same_filing = [
                r
                for p, c, r in eligible
                if p == priority and (r["filed"], r["accn"]) == winning_key
            ]
            if len({Decimal(str(r["val"])) for r in same_filing}) != 1:
                # Conflicting values with indistinguishable provenance are unavailable.
                continue
            values[metric] = FinancialValue(
                metric=metric,
                value=Decimal(str(raw["val"])),
                unit="USD",
                period_start=None if metric in INSTANT else start,
                period_end=end,
                provenance={
                    "provider": "sec",
                    "cik": cik,
                    "taxonomy": "us-gaap",
                    "concept": concept,
                    "form": raw["form"],
                    "accession": raw.get("accn"),
                    "filed": raw["filed"],
                    "period_start": raw.get("start"),
                    "period_end": raw["end"],
                    "unit": "USD",
                    "derived": False,
                    "url": source_url(cik, raw.get("accn", "")),
                },
            )

        calculate(values, start, end, cik, periods[-1] if periods else None)
        fiscal_year = min(labels[end])[1] if labels[end] else end.year
        periods.append(
            FinancialPeriod(
                fiscal_year=fiscal_year, period_start=start, period_end=end, values=values
            )
        )
    return periods[-5:]


def calculate(
    values: dict[str, FinancialValue],
    start: date,
    end: date,
    cik: str,
    previous: FinancialPeriod | None,
) -> None:
    def derived(name: str, value: Decimal, unit: str, inputs: list[FinancialValue], formula: str):
        values[name] = FinancialValue(
            metric=name,
            value=value,
            unit=unit,
            period_start=start,
            period_end=end,
            provenance={
                "provider": "sec",
                "cik": cik,
                "derived": True,
                "formula": formula,
                "inputs": [v.model_dump(mode="json") for v in inputs],
            },
        )

    def ratio(name: str, numerator: str, denominator: str):
        a, b = values.get(numerator), values.get(denominator)
        if a and b and b.value != 0 and a.unit == b.unit:
            derived(
                name,
                a.value / b.value * 100,
                "percent",
                [a, b],
                f"{numerator} / {denominator} * 100",
            )

    ratio("net_margin", "net_income", "revenue")
    ratio("operating_margin", "operating_income", "revenue")
    ocf, capex = values.get("operating_cash_flow"), values.get("capital_expenditures")
    if (
        ocf
        and capex
        and capex.value >= 0
        and ocf.provenance["accession"] == capex.provenance["accession"]
    ):
        derived(
            "free_cash_flow",
            ocf.value - capex.value,
            "USD",
            [ocf, capex],
            "operating_cash_flow - capital_expenditures",
        )
    if previous and 300 <= (end - previous.period_end).days <= 430:
        for metric, output in [
            ("revenue", "revenue_growth"),
            ("operating_cash_flow", "cash_flow_growth"),
        ]:
            current, prior = values.get(metric), previous.values.get(metric)
            if current and prior and prior.value > 0 and current.unit == prior.unit:
                derived(
                    output,
                    (current.value / prior.value - 1) * 100,
                    "percent",
                    [current, prior],
                    f"({metric} / prior_{metric} - 1) * 100",
                )
        assets, old_assets, income = (
            values.get("assets"),
            previous.values.get("assets"),
            values.get("net_income"),
        )
        if assets and old_assets and income and assets.value + old_assets.value > 0:
            derived(
                "return_on_assets",
                income.value / ((assets.value + old_assets.value) / 2) * 100,
                "percent",
                [income, assets, old_assets],
                "net_income / average_assets * 100",
            )
