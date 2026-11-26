# SEC filing retrieval

The worker discovers original 10-K/10-Q HTML documents using existing filing metadata. It never ingests an arbitrary submitted URL. SEC archive hosts/paths are allowlisted, redirects are disabled, User-Agent contact is required, HTTP retries/pacing are reused, and decoded response size is bounded (15 MB by default). Decoded bytes are not decompressed a second time.

`sec-html-v2` parses real HTML/inline XBRL with BeautifulSoup, removes scripts, hidden XBRL context/header blocks and navigation noise, retains headings and readable table rows, and assigns stable paragraph locations. Repeated company/form/page footers are excluded. Section-aware chunks are capped at 750 characters to fit MiniLM's short sequence limit, with sentence boundaries and deduplication. It is a bounded HTML parser, not a perfect reconstruction of every SEC presentation.

The local `sentence-transformers/all-MiniLM-L6-v2` model runs on CPU, uses normalized 384-dimensional embeddings, and does not execute remote model code. The first run downloads public model weights; no paid embedding API or Hugging Face token is required. Model identity, dimensions, parser version, content checksum and ingestion timestamp are persisted. A hard limit of 3,500 chunks per document bounds ingestion work. Documents with the same filing/parser/model identity are idempotent; a completed immutable accession version is reused. Failed ingestion can be retried.

## Storage and retrieval

Chunks store text plus JSON vectors in PostgreSQL. The additive hybrid-retrieval migration enables pgvector when available and creates a GIN full-text index. The configured hosted Prisma Postgres instance was checked for extension availability/permission; extension creation and a real cosine-distance query succeeded. JSON vectors are cast to pgvector for exact cosine queries. There is no ANN/HNSW index in this phase.

Candidate selection filters company, filing form (including amendments), explicit report-end years, current parser/model identity and dimensions. It is bounded at 12,000 recent candidate chunks. PostgreSQL full-text search and cosine ranking are fused using reciprocal rank fusion. Search keywords are combined rather than requiring every word in a natural-language question. Very short passages and low-relevance candidates are excluded; company results are interleaved before the final context cap.

If pgvector is absent or `VECTOR_ENABLED=false`, genuine semantic cosine ranking runs over the bounded local embedding vectors in Python, alongside PostgreSQL FTS. SQLite tests use deterministic lexical/cosine equivalents. This fallback is slower and unsuitable for an unbounded corpus; it is not described as indexed vector search. Extension use is checked at runtime rather than silently failing on the local stock PostgreSQL image.

Citations retain exact chunk identity, text, document checksum, original URL, accession, section and paragraph. HTML citations do not invent PDF page numbers. Report snapshots preserve the actual passages used after future ingestion/normalization changes. Documents are public provider data shared across research jobs; all private sessions, reports and events remain user-owned.

## Limits and tests

This release covers recent primary HTML filings, not PDF-only exhibits, complete archive backfills or issuer-specific financial taxonomies. Explicit fiscal-year document filters use report-end year; unusual issuer year labels may differ and remain visible. Context selection is bounded and cannot guarantee exhaustive risk coverage.

Live retrieval initially surfaced page footers instead of substantive disclosures. The v2 parser and section-aware retrieval were introduced in response. The corrected live disclosure job produced findings citing actual risk-factor paragraphs. Normal tests use synthetic HTML and deterministic embeddings; live SEC/model checks are separate opt-ins.
