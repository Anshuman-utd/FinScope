from copy import deepcopy
from decimal import Decimal

from app.services.financials.normalize import normalize, source_url
from tests.conftest import fact


def rows(facts, tag="RevenueFromContractWithCustomerExcludingAssessedTax"):
    return facts["facts"]["us-gaap"][tag]["units"]["USD"]


def test_growth_margins_free_cash_flow_and_roa(facts):
    periods = normalize(facts, "0000000001")
    v = periods[-1].values
    assert v["revenue_growth"].value == 20
    assert v["net_margin"].value == 15
    assert v["operating_margin"].value == 20
    assert v["free_cash_flow"].value == 25
    assert v["return_on_assets"].value == Decimal(18) / 220 * 100
    assert v["free_cash_flow"].provenance["derived"]
    assert len(v["free_cash_flow"].provenance["inputs"]) == 2


def test_actual_periods_ignore_comparative_fy_and_quarterly_ytd(facts):
    rows(facts).extend(
        [
            fact(999, fy=2025, start="2023-07-01", form="10-Q"),
            fact(999, fy=2025, start="2023-01-01", form="10-Q"),
            fact(125, fy=2024, filed="2024-11-01"),
        ]
    )
    periods = normalize(facts, "0000000001")
    assert periods[-1].values["revenue"].value == 125
    assert periods[-1].fiscal_year == 2023
    assert periods[-1].period_start.isoformat() == "2022-10-01"


def test_amendment_latest_filed_and_deterministic_duplicates(facts):
    rows(facts).extend(
        [
            fact(126, form="10-K/A", filed="2024-01-01", accn="0000000001-24-000999"),
            fact(126, form="10-K/A", filed="2024-01-01", accn="0000000001-24-000999"),
        ]
    )
    result = normalize(facts, "0000000001")
    assert result[-1].values["revenue"].value == 126
    assert result[-1].values["revenue"].provenance["form"] == "10-K/A"
    reverse = deepcopy(facts)
    rows(reverse).reverse()
    assert normalize(reverse, "0000000001") == result


def test_concept_precedence_and_fallback_per_period(facts):
    facts["facts"]["us-gaap"]["Revenues"] = {"units": {"USD": [fact(900), fact(80, 2021)]}}
    result = normalize(facts, "0000000001")
    assert result[-1].values["revenue"].value == 120
    assert result[0].values["revenue"].value == 80


def test_missing_zero_and_currency_mismatch(facts):
    rows(facts)[-1]["val"] = 0
    rows(facts)[0]["val"] = 0
    del facts["facts"]["us-gaap"]["Assets"]
    facts["facts"]["us-gaap"]["NetIncomeLoss"]["units"] = {"EUR": [fact(50)]}
    v = normalize(facts, "0000000001")[-1].values
    for key in [
        "net_income",
        "net_margin",
        "operating_margin",
        "revenue_growth",
        "return_on_assets",
    ]:
        assert key not in v
    assert normalize({}, "0000000001") == []


def test_cash_flow_requires_same_filing_and_positive_capex(facts):
    rows(facts, "PaymentsToAcquirePropertyPlantAndEquipment")[0]["accn"] = "0000000001-24-999999"
    assert "free_cash_flow" not in normalize(facts, "0000000001")[-1].values
    rows(facts, "PaymentsToAcquirePropertyPlantAndEquipment")[0]["val"] = -5
    assert "free_cash_flow" not in normalize(facts, "0000000001")[-1].values


def test_gap_prevents_growth_and_invalid_period_is_ignored(facts):
    rows(facts).insert(0, fact(70, 2020))
    rows(facts).extend([fact(1000, start="2023-09-01"), fact("NaN"), fact(10, end="invalid")])
    periods = normalize(facts, "0000000001")
    assert "revenue_growth" not in periods[1].values
    assert periods[-1].values["revenue"].value == 120
    assert source_url("1", "bad") is None


def test_only_latest_five_periods_and_noncalendar_fiscal_year(facts):
    rows(facts)[:] = [fact(100, year, end=f"{year}-09-29") for year in range(2010, 2025)]
    result = normalize(facts, "0000000001")
    assert len(result) == 5
    assert result[-1].fiscal_year == 2024


def test_53_week_year_and_instant_alignment(facts):
    rows(facts)[-1]["start"] = "2022-09-25"
    # Matching 371-day period is accepted; net income's old start must not be mixed.
    rows(facts, "Assets")[-1]["end"] = "2023-09-29"
    result = normalize(facts, "0000000001")[-1].values
    assert "assets" not in result
    # Majority of other metrics still establishes Oct 1 as canonical annual start.
    assert "revenue" not in result

    for concept in facts["facts"]["us-gaap"].values():
        for observation in concept["units"]["USD"]:
            if "start" in observation and observation["end"] == "2023-09-30":
                observation["start"] = "2022-09-25"
    assert normalize(facts, "0000000001")[-1].values["revenue"].value == 120


def test_conflicting_duplicate_with_same_provenance_is_unavailable(facts):
    rows(facts).append(fact(999))
    assert "revenue" not in normalize(facts, "0000000001")[-1].values
