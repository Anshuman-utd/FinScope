"""Validate external SEC shapes before accepting a new persistent cache snapshot."""

import re
from typing import Any
from urllib.parse import quote

from app.services.financials.normalize import parse_date, source_url
from app.services.sec.client import SECError


def directory_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    fields, data = payload.get("fields"), payload.get("data")
    if (
        not isinstance(fields, list)
        or not isinstance(data, list)
        or not data
        or not {"cik", "name", "ticker", "exchange"}.issubset(fields)
    ):
        raise SECError("SEC company directory has an unexpected format.")
    output = []
    for row in data:
        if not isinstance(row, list) or len(row) != len(fields):
            raise SECError("SEC directory columns are inconsistent.")
        record = dict(zip(fields, row, strict=True))
        cik, ticker, name = str(record["cik"]), record["ticker"], record["name"]
        if (
            not cik.isdigit()
            or not 1 <= len(cik) <= 10
            or not isinstance(ticker, str)
            or not isinstance(name, str)
        ):
            raise SECError("SEC directory contains invalid company identifiers.")
        ticker = ticker.upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9.-]{0,19}", ticker):
            continue
        output.append(
            {
                "ticker": ticker,
                "cik": cik.zfill(10),
                "name": name[:300],
                "exchange": str(record["exchange"])[:50] if record["exchange"] else None,
            }
        )
    return output


def filing_rows(payload: dict[str, Any], cik: str) -> list[dict[str, Any]]:
    filings = payload.get("filings", {})
    recent = filings.get("recent", {}) if isinstance(filings, dict) else None
    if not isinstance(recent, dict):
        raise SECError("SEC submissions have an unexpected format.")
    accessions = recent.get("accessionNumber", [])
    if not isinstance(accessions, list):
        raise SECError("SEC filing accessions have an unexpected format.")
    for column in ["form", "filingDate"]:
        values = recent.get(column, [])
        if not isinstance(values, list) or len(values) != len(accessions):
            raise SECError("SEC filing columns are inconsistent.")
    output = []
    for i, accession in enumerate(accessions):
        form, filed = recent["form"][i], parse_date(recent["filingDate"][i])
        if form not in {"10-K", "10-K/A", "10-Q", "10-Q/A"}:
            continue
        index_url = source_url(cik, accession) if isinstance(accession, str) else None
        if not index_url or not filed:
            raise SECError("SEC filing identifiers or dates are invalid.")
        documents, reports = recent.get("primaryDocument", []), recent.get("reportDate", [])
        document = documents[i] if isinstance(documents, list) and i < len(documents) else None
        report = reports[i] if isinstance(reports, list) and i < len(reports) else None
        url = index_url
        if isinstance(document, str) and document and "/" not in document and "\\" not in document:
            url = index_url.rsplit("/", 1)[0] + "/" + quote(document, safe=".-_")
        output.append(
            {
                "form": form,
                "accession": accession,
                "filed": filed,
                "period_end": parse_date(report),
                "url": url,
            }
        )
    return output


def validate_facts(payload: dict[str, Any]) -> None:
    facts = payload.get("facts", {})
    if not isinstance(facts, dict):
        raise SECError("SEC financial facts have an unexpected format.")
    for taxonomy in facts.values():
        if not isinstance(taxonomy, dict):
            raise SECError("SEC taxonomy has an unexpected format.")
        for concept in taxonomy.values():
            units = concept.get("units", {}) if isinstance(concept, dict) else None
            if not isinstance(units, dict):
                raise SECError("SEC units have an unexpected format.")
            for observations in units.values():
                if not isinstance(observations, list) or any(
                    not isinstance(o, dict) for o in observations
                ):
                    raise SECError("SEC observations have an unexpected format.")
