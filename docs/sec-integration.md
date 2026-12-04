# SEC ingestion and annual normalization

Sources: [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), [SEC fair access](https://www.sec.gov/about/developer-resources). Only the backend contacts SEC. CompanyFacts is a standardized XBRL source, not a price feed.

## Retrieval and freshness

Directory: `www.sec.gov/files/company_tickers_exchange.json`. CompanyFacts: `data.sec.gov/api/xbrl/companyfacts/CIK##########.json`. Submissions: `data.sec.gov/submissions/CIK##########.json`.

CIKs are zero-padded to ten digits. Hosts are an explicit HTTPS allowlist and redirects are disabled. A real contact in `SEC_USER_AGENT` is required before retrieval. The shared HTTPX client has connection limits and a 30-second per-request timeout. A lock spaces request starts to 3/s by default, with at most four attempts, exponential backoff and jitter. 429/5xx honor Retry-After (seconds or HTTP date); requests asking for more than 60 seconds fail promptly instead of silently retrying early. 403/404 fail without retries. There are no rotating identities or proxy bypasses.

| Data | TTL | Cache behavior |
| --- | --- | --- |
| Company directory | 7 days | Local metadata updated in a transaction; paginated searches never request CompanyFacts |
| Raw financial facts | 24 hours | Persisted by CIK; normalized once per snapshot/company |
| Submission metadata | 6 hours | Recent annual/quarterly filing records upserted locally |

On upstream failure, previously cached data can be returned even when expired; every such response is explicitly stale. There is no maximum stale age: the retrieval date is always exposed. No cache means an actionable upstream error. Database failures return 503. Cache fill locks coalesce simultaneous misses in one process and PostgreSQL advisory locks coordinate workers; API and research worker requests now also share a PostgreSQL advisory-lock pacer. All services sharing an egress IP must use the same coordination database and aggregate budget.

`make directory` forces an operator-only directory refresh, with a failing exit status if it only obtained stale data. There is no unauthenticated refresh endpoint. Automatic reads refresh expired financial/submission caches. The recent submissions array is used; older `filings.files` archives are not fetched in Phase 1.

## Deterministic selection

1. Inspect `facts.us-gaap` and documented concepts only. Accept USD observations from 10-K and 10-K/A. Other taxonomy/currency/form coverage is explicitly unavailable. Monetary JSON decimals are read as strings to avoid binary float loss.
2. Duration candidates require valid actual start/end dates and a 330–380 day span. This accommodates normal and 52/53-week fiscal years; transition/stub periods are excluded. Form/FY labels alone never establish annual duration. Quarterly and YTD facts are excluded.
3. Group by actual end date; select the most frequently observed valid annual start (stable start-date tie break). Take instant assets/liabilities/equity at precisely that annual end.
4. For each metric and compatible period/unit, apply concept precedence. Within the selected concept, choose latest filing date, then accession. This includes amendments and comparative restatements in later annual filings. Identical duplicates collapse to one observation; conflicting values with identical winning filing provenance are unavailable. The result is latest-restated history, not data known at the historical date.
5. The earliest annual filing label associated with the end supplies the original fiscal-year name; subsequent comparative `fy` labels do not rename the period. Always expose actual period dates as the authoritative context.
6. Normalize six periods internally for five visible periods and first-visible-year growth/average-assets inputs. Store selected reported facts separately from derived metrics with full provenance.

Concept precedence (first available per annual period):

| Metric | US-GAAP concepts in precedence order |
| --- | --- |
| Revenue | RevenueFromContractWithCustomerExcludingAssessedTax; RevenueFromContractWithCustomerIncludingAssessedTax; Revenues; SalesRevenueNet |
| Net income | NetIncomeLoss; ProfitLoss |
| Operating income | OperatingIncomeLoss |
| Operating cash flow | NetCashProvidedByUsedInOperatingActivities |
| Capital expenditures | PaymentsToAcquirePropertyPlantAndEquipment |
| Assets | Assets |
| Liabilities | Liabilities |
| Equity | StockholdersEquity; StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest |

Equity fallback can include noncontrolling interests; concept inspection makes this distinction visible. Revenue fallbacks can differ in assessed-tax scope; inspect the concept when comparing issuers. No inferred component sums or proprietary concept mappings are introduced.

## Calculations

Python Decimal is used before Numeric(38,8) persistence. API monetary/percentage amounts are decimal strings. Float conversion occurs only for frontend chart coordinates/presentation.

- Free cash flow = operating cash flow − nonnegative capex, requiring identical actual periods, currency and accession. If the selected inputs come from different filings, FCF is unavailable.
- Net margin = net income / revenue × 100.
- Operating margin = operating income / revenue × 100.
- Revenue growth = (current revenue / prior annual revenue − 1) × 100; requires positive prior revenue and consecutive annual ends 300–430 days apart.
- ROA = annual net income / average(current assets, prior assets) × 100; requires positive average assets and consecutive annual ends.

Ratios require compatible monetary units; zero denominators yield unavailable values. Negative income and negative margins remain valid. Missing metrics are never replaced with zero. Debt metrics and standalone quarterly calculations are deferred.

Every reported value retains provider, CIK, taxonomy/concept, form, accession, filing date, period dates, unit and original filing index URL. Derived values retain formulas and complete input observations. The source dialog exposes both. Primary document links use SEC-provided filenames and validated accessions; missing filenames fall back to an accession-derived SEC index URL.

## Limits

CompanyFacts omits issuer extensions and may not cover a particular business well. Accounting policy changes, restatements and fallback concepts can affect comparability. Fiscal-calendar transitions may leave gaps. This phase conservatively omits unsupported values rather than asserting a complete financial statement. International accounting and more granular compatibility rules remain future work. Phase 2 saved reports retain immutable snapshots of their numerical inputs and filing evidence.

## Phase 2 document and calculation additions

The original SEC transport now supports bounded streamed HTML downloads through the same host allowlist and retry policy. API and separate worker requests share PostgreSQL advisory-lock pacing. See [RAG pipeline](rag-pipeline.md) for parsing, section-aware chunking, model identity and source metadata.

Operating cash-flow growth follows the existing revenue-growth rule: consecutive compatible annual ends, positive prior operating cash flow, matching monetary units, then `(current / prior - 1) * 100` using Decimal. Missing or nonpositive prior values remain unavailable. The cache/report normalization identity is `annual-v2`.

Research planning never silently substitutes model-inferred historical years for "latest". Explicit question years are filters; otherwise source services choose actual available periods. Reports still show issuer fiscal ends and comparison limitations.
