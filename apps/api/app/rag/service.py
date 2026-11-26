import asyncio
import hashlib
import json
import re

from sqlalchemy import delete, func, select, text

from app.db.session import utcnow
from app.models.entities import Filing
from app.models.research import FilingChunk, FilingDocument
from app.rag.embeddings import cosine
from app.rag.parser import PARSER_VERSION, chunk_passages, parse_html


class RetrievalService:
    def __init__(self, settings, sessions, sec, embeddings):
        self.settings, self.sessions, self.sec, self.embeddings = (
            settings,
            sessions,
            sec,
            embeddings,
        )

    async def ingest(self, filing_id: str) -> str:
        async with self.sessions() as db:
            filing = await db.get(Filing, filing_id)
            if not filing or not filing.url or filing.url.endswith("-index.html"):
                raise ValueError("An original primary HTML filing is required")
            # Transaction-scoped lock prevents duplicate ingestion across workers.
            if db.bind.dialect.name == "postgresql":
                key = int(hashlib.sha256(filing_id.encode()).hexdigest()[:15], 16)
                await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
            document = await db.scalar(
                select(FilingDocument).where(
                    FilingDocument.filing_id == filing_id,
                    FilingDocument.parser_version == PARSER_VERSION,
                    FilingDocument.embedding_model == self.settings.embedding_model,
                )
            )
            if document and document.status == "completed":
                return document.id
            if document is None:
                document = FilingDocument(
                    filing_id=filing.id,
                    company_id=filing.company_id,
                    url=filing.url,
                    parser_version=PARSER_VERSION,
                    embedding_model=self.settings.embedding_model,
                    dimensions=self.settings.embedding_dimensions,
                )
                db.add(document)
                await db.flush()
            try:
                content = await self.sec.document(filing.url)
                chunks = await asyncio.to_thread(lambda: chunk_passages(parse_html(content)))
                if not chunks:
                    raise ValueError("No readable filing passages were found")
                # A hard cap bounds CPU, vector storage and context ingestion costs.
                if len(chunks) > 3500:
                    raise ValueError("Filing exceeds the supported chunk limit")
                vectors = await self.embeddings.encode([p.section + "\n" + p.text for p in chunks])
                await db.execute(delete(FilingChunk).where(FilingChunk.document_id == document.id))
                checksum = hashlib.sha256(content).hexdigest()
                for i, (p, v) in enumerate(zip(chunks, vectors, strict=True)):
                    cid = hashlib.sha256(f"{document.id}:{checksum}:{i}".encode()).hexdigest()
                    db.add(
                        FilingChunk(
                            id=cid,
                            document_id=document.id,
                            ordinal=i,
                            section=p.section,
                            location=p.location,
                            text=p.text,
                            embedding=v,
                        )
                    )
                document.checksum, document.status, document.error = checksum, "completed", None
                document.ingested_at = utcnow()
                await db.commit()
                return document.id
            except Exception:
                document.status, document.error = "failed", "Filing ingestion failed; safe to retry"
                await db.commit()
                raise

    async def search(self, company_id: str, query: str, form: str, years: list[int], limit: int):
        query = query[:500]
        vector = (await self.embeddings.encode([query]))[0]
        async with self.sessions() as db:
            conditions = [
                FilingDocument.company_id == company_id,
                FilingDocument.status == "completed",
                FilingDocument.parser_version == PARSER_VERSION,
                FilingDocument.dimensions == self.settings.embedding_dimensions,
                FilingDocument.embedding_model == self.settings.embedding_model,
                Filing.form.in_([form, form + "/A"]),
            ]
            if years:
                # Fiscal-year labels vary: filter on requested annual report-end years,
                # surfaced to users.
                from sqlalchemy import extract

                conditions.append(extract("year", Filing.period_end).in_(years))
            rows = (
                await db.execute(
                    select(FilingChunk, FilingDocument, Filing)
                    .join(FilingDocument, FilingChunk.document_id == FilingDocument.id)
                    .join(Filing, FilingDocument.filing_id == Filing.id)
                    .where(*conditions)
                    .where(func.length(FilingChunk.text) >= 80)
                    .order_by(Filing.filed.desc(), FilingChunk.ordinal)
                    .limit(12000)
                )
            ).all()
            if not rows:
                return []
            by_id = {row[0].id: row for row in rows}
            semantic = sorted(rows, key=lambda r: cosine(vector, r[0].embedding), reverse=True)[:50]
            words = set(re.findall(r"[a-z]{3,}", query.lower())) - {
                "the",
                "and",
                "what",
                "were",
                "company",
            }
            lexical = sorted(
                rows, key=lambda r: sum(r[0].text.lower().count(w) for w in words), reverse=True
            )[:50]
            if db.bind.dialect.name == "postgresql":
                ids = list(by_id)
                # PostgreSQL FTS and pgvector are primary retrieval paths; Python is a
                # bounded fallback.
                lex = await db.execute(
                    text(
                        "SELECT id FROM filing_chunks WHERE id=ANY(:ids) "
                        "AND to_tsvector('english',text) @@ websearch_to_tsquery('english',:q) "
                        "ORDER BY ts_rank_cd(to_tsvector('english',text),"
                        "websearch_to_tsquery('english',:q)) DESC LIMIT 50"
                    ),
                    {"ids": ids, "q": " OR ".join(sorted(words)[:20]) or query},
                )
                lexical = [by_id[i] for i in lex.scalars()]
                vector_available = bool(
                    await db.scalar(text("SELECT 1 FROM pg_extension WHERE extname='vector'"))
                )
                if self.settings.vector_enabled and vector_available:
                    sem = await db.execute(
                        text(
                            "SELECT id FROM filing_chunks WHERE id=ANY(:ids) "
                            "ORDER BY (embedding::text::vector) <=> CAST(:v AS vector) LIMIT 50"
                        ),
                        {"ids": ids, "v": json.dumps(vector)},
                    )
                    semantic = [by_id[i] for i in sem.scalars()]
            scores = {}
            for ranking in [semantic, lexical]:
                for rank, row in enumerate(ranking):
                    scores[row[0].id] = scores.get(row[0].id, 0) + 1 / (60 + rank + 1)
            relevant = {
                row[0].id for row in lexical if any(w in row[0].text.lower() for w in words)
            }
            selected = [
                cid
                for cid in sorted(scores, key=lambda cid: scores[cid], reverse=True)
                if cid in relevant or cosine(vector, by_id[cid][0].embedding) >= 0.18
            ][:limit]
            return [
                {
                    "id": "D-" + cid[:20],
                    "kind": "filing",
                    "company_id": company_id,
                    "document_id": by_id[cid][1].id,
                    "chunk_id": cid,
                    "section": by_id[cid][0].section,
                    "location": by_id[cid][0].location,
                    "text": by_id[cid][0].text,
                    "url": by_id[cid][1].url,
                    "accession": by_id[cid][2].accession,
                    "form": by_id[cid][2].form,
                    "filed": str(by_id[cid][2].filed),
                    "period_end": str(by_id[cid][2].period_end),
                    "score": scores[cid],
                    "checksum": by_id[cid][1].checksum,
                    "embedding_model": self.settings.embedding_model,
                }
                for cid in selected
            ]
