import asyncio
import hashlib
import json
from decimal import Decimal

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.ai.schemas import ComparisonInput, ToolArgs
from app.models.entities import Filing
from app.schemas.contracts import CompanyOut, FilingsOut, FinancialsOut


class ToolResult(BaseModel):
    name: str
    ok: bool
    data: dict = Field(default_factory=dict)
    error: str | None = None


TOOL_NAMES = (
    "get_company_profile",
    "get_financial_statements",
    "calculate_financial_ratios",
    "list_company_filings",
    "search_filing_documents",
    "compare_company_metrics",
)
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": (
                ComparisonInput if name == "compare_company_metrics" else ToolArgs
            ).model_json_schema(),
        },
    }
    for name, description in zip(
        TOOL_NAMES,
        [
            "Resolve a selected company to its SEC profile.",
            "Fetch annual financial statements with provenance.",
            "Read deterministic annual growth and financial ratios.",
            "Discover available original SEC filings.",
            "Search already indexed filing evidence for a selected company.",
            "Compare two or three companies using deterministic fiscal-period metrics.",
        ],
        strict=True,
    )
]


class FinancialTools:
    def __init__(self, sessions, companies, retrieval):
        self.sessions, self.companies, self.retrieval = sessions, companies, retrieval

    async def profile(self, ticker: str):
        async with self.sessions() as db:
            result = CompanyOut.model_validate(await self.companies.get(db, ticker)).model_dump(
                mode="json"
            )
            await db.commit()
            return result

    async def statements(self, args: ToolArgs):
        async with self.sessions() as db:
            company = await self.companies.get(db, args.ticker)
            output = FinancialsOut.model_validate(await self.companies.financials(db, company))
            await db.commit()
        output.periods = [
            p for p in output.periods if not args.fiscal_years or p.fiscal_year in args.fiscal_years
        ][-args.years :]
        if args.metrics:
            for period in output.periods:
                period.values = {k: v for k, v in period.values.items() if k in args.metrics}
        return output.model_dump(mode="json")

    async def filings(self, args: ToolArgs, form: str = "10-K"):
        async with self.sessions() as db:
            company = await self.companies.get(db, args.ticker)
            result = FilingsOut.model_validate(await self.companies.filings(db, company, 0, 100))
            await db.commit()
        return result.model_dump(mode="json")

    async def filing_ids(self, ticker: str, form: str, years: list[int], limit: int):
        await self.filings(ToolArgs(ticker=ticker))
        async with self.sessions() as db:
            company = await self.companies.get(db, ticker)
            rows = (
                await db.scalars(
                    select(Filing)
                    .where(Filing.company_id == company.id, Filing.form.in_([form, form + "/A"]))
                    .order_by(Filing.filed.desc())
                )
            ).all()
            return [
                r.id for r in rows if not years or (r.period_end and r.period_end.year in years)
            ][:limit]

    async def compare(self, args: ComparisonInput):
        snapshots = [
            await self.statements(ToolArgs(ticker=ticker, years=args.years))
            for ticker in args.tickers
        ]
        return comparison(snapshots)

    async def execute(self, name: str, arguments: dict, allowed: list[str]) -> ToolResult:
        if name not in TOOL_NAMES:
            return ToolResult(name=name, ok=False, error="Tool is not allowed")
        try:
            async with asyncio.timeout(110):
                if name == "compare_company_metrics":
                    args = ComparisonInput.model_validate(arguments)
                    if not set(args.tickers).issubset(allowed):
                        raise ValueError("Tool company is outside the research plan")
                    data = await self.compare(args)
                else:
                    args = ToolArgs.model_validate(arguments)
                    if args.ticker not in allowed:
                        raise ValueError("Tool company is outside the research plan")
                    if name == "get_company_profile":
                        data = {"company": await self.profile(args.ticker)}
                    elif name in {"get_financial_statements", "calculate_financial_ratios"}:
                        data = await self.statements(args)
                    elif name == "list_company_filings":
                        data = await self.filings(args)
                    else:
                        company = await self.profile(args.ticker)
                        data = {
                            "evidence": await self.retrieval.search(
                                company["id"], args.query, "10-K", args.fiscal_years, 6
                            )
                        }
                return ToolResult(name=name, ok=True, data=data)
        except Exception:
            # Provider/DB exception strings may contain internal URLs. Store only a safe summary.
            return ToolResult(
                name=name, ok=False, error="Tool failed, timed out, or received invalid arguments"
            )


def financial_evidence(snapshots: list[dict]) -> list[dict]:
    evidence = []
    for snapshot in snapshots:
        ticker = snapshot["company"]["ticker"]
        for period in snapshot["periods"]:
            for metric, value in period["values"].items():
                canonical = json.dumps({"ticker": ticker, **value}, sort_keys=True)
                eid = "F-" + hashlib.sha256(canonical.encode()).hexdigest()[:20]
                evidence.append(
                    {
                        "id": eid,
                        "kind": "financial",
                        "ticker": ticker,
                        "fiscal_year": period["fiscal_year"],
                        "metric": metric,
                        "text": (
                            f"{ticker} FY {period['fiscal_year']}, "
                            f"period ended {period['period_end']}: "
                            f"{metric} = {value['value']} {value['unit']}"
                        ),
                        "value": value,
                        "url": value["provenance"].get("url"),
                        "normalization_version": "annual-v2",
                        "fetched_at": snapshot["fetched_at"],
                    }
                )
    return evidence


def comparison(snapshots: list[dict]) -> dict:
    findings = []
    for snapshot in snapshots:
        periods = snapshot["periods"]
        if not periods:
            continue
        first, last = periods[0], periods[-1]

        def amount(period, key):
            v = period["values"].get(key)
            return Decimal(v["value"]) if v else None

        a, b = amount(first, "revenue"), amount(last, "revenue")
        growth = (
            (b / a - 1) * 100
            if a is not None and a > 0 and b is not None and len(periods) > 1
            else None
        )
        margins = [amount(p, "operating_margin") for p in periods]
        margins = [v for v in margins if v is not None]
        stability = None
        if len(margins) > 1:
            mean = sum(margins) / len(margins)
            stability = (sum((v - mean) ** 2 for v in margins) / len(margins)).sqrt()
        findings.append(
            {
                "ticker": snapshot["company"]["ticker"],
                "start": first["period_end"],
                "end": last["period_end"],
                "period_count": len(periods),
                "revenue_change_percent": str(growth) if growth is not None else None,
                "operating_margin_stddev_points": str(stability) if stability is not None else None,
            }
        )
    return {
        "companies": snapshots,
        "calculations": findings,
        "alignment_note": (
            "Fiscal years are issuer-defined and may end on different dates. "
            "Changes cover available reported periods, not identical calendar "
            "intervals. Standard deviation uses available annual operating "
            "margins; lower variability is not an investment ranking."
        ),
    }
