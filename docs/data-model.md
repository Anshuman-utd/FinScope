# Data model

Initial Alembic revision: `8046840ad069`. SQLAlchemy metadata is never used to create production tables; `create_all` is confined to isolated test fixtures. All stored datetimes use naive UTC consistently across PostgreSQL and tests; financial periods are dates. IDs are UUID strings, except opaque cache/throttle keys and token digests.

| Table | Responsibility / constraints |
| --- | --- |
| `users` | Name, normalized unique email, Argon2id hash, creation/update times |
| `auth_sessions` | Hashed token primary key, user foreign key, indexed fixed expiry |
| `auth_throttles` | Hashed attempt bucket key, count, expiry; no raw email/IP |
| `companies` | Unique indexed ticker, ten-digit CIK, name, exchange, nullable country and SEC SIC industry, provider and timestamps |
| `provider_cache` | Raw provider JSON, retrieved/expiry timestamps and normalized-cache markers |
| `filings` | Company, provider, form, accession, filing/report dates, source URL; unique company/accession |
| `financial_facts` | Selected reported annual/instant values, Numeric(38,8), unit, actual period, concept/filing provenance |
| `financial_metrics` | Derived values with exact formula and embedded source inputs; Numeric(38,8) |
| `watchlist_items` | User/company ownership, saved time; unique pair; cascade foreign keys |

A single default watchlist per user is intentional; a separate empty watchlists entity would add no Phase 1 behavior. Company records are ticker-level because SEC can map multiple securities to one CIK. Raw facts/submissions caches are shared by CIK; normalized rows attach to each company record. Company+metric+period end+unit is unique in each normalized table. A synchronization transaction replaces the selected snapshot atomically while raw responses preserve the wider source observations.

Original raw responses live in `provider_cache`, rather than duplicating every XBRL observation in a second raw facts table. `financial_facts` stores only the chosen canonical observations. This is a latest-restated snapshot, not an immutable historical data warehouse or point-in-time backtesting dataset. Derived provenance embeds its input observations so sources remain auditable even when outside the five visible years.

Provider fields and financial period/unit/provenance records can support new connectors later. International listings will need a migration from globally unique ticker to a provider/exchange-aware security identity. CIK remains SEC-specific nullable metadata in that future design. Do not compare identical ticker strings across markets without that migration.

Watchlist foreign keys preserve ownership boundaries. Removed directory entries are retained; deleting source-company records would unexpectedly destroy saved references. Expired caches are refreshed on read; the operator CLI safely forces a directory refresh. Expired sessions and throttle buckets are cleaned during authentication activity.

Country is left unavailable: SEC’s business-address state/country description alone does not reliably distinguish a US state from a country.
