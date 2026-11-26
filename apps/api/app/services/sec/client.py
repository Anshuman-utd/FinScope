import asyncio
import random
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from time import monotonic
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import Settings


class SECError(Exception):
    def __init__(self, message: str, status: int = 503):
        self.message, self.status = message, status
        super().__init__(message)


class SECClient:
    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings, self.client = settings, client
        self.lock = asyncio.Lock()
        self.next_request = 0.0
        self.distributed_pace = None

    async def _pace(self):
        if self.distributed_pace is not None:
            await self.distributed_pace()
        async with self.lock:
            await asyncio.sleep(max(0, self.next_request - monotonic()))
            self.next_request = monotonic() + 1 / self.settings.sec_requests_per_second

    @staticmethod
    def retry_after(value: str | None) -> float:
        if value:
            try:
                return max(0, float(value))
            except ValueError:
                try:
                    return max(
                        0, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
                    )
                except (ValueError, TypeError):
                    pass
        return 0

    async def _request(self, url: str, document: bool = False):
        parsed = urlparse(url)
        if (
            parsed.scheme != "https"
            or parsed.netloc not in {"www.sec.gov", "data.sec.gov"}
            or parsed.username
            or parsed.fragment
        ):
            raise SECError("SEC host is not allowed", 400)
        try:
            agent = self.settings.require_sec_contact()
        except ValueError as exc:
            raise SECError(str(exc)) from exc
        for attempt in range(4):
            await self._pace()
            delay = 0.0
            try:
                async with self.client.stream(
                    "GET", url, headers={"User-Agent": agent}
                ) as streamed:
                    chunks, size = [], 0
                    async for chunk in streamed.aiter_bytes():
                        size += len(chunk)
                        if size > self.settings.document_max_bytes:
                            raise SECError("SEC response exceeds the configured size limit")
                        chunks.append(chunk)
                    decoded_headers = dict(streamed.headers)
                    decoded_headers.pop("content-encoding", None)
                    decoded_headers.pop("content-length", None)
                    response = httpx.Response(
                        streamed.status_code,
                        headers=decoded_headers,
                        content=b"".join(chunks),
                        request=streamed.request,
                    )
                if response.status_code == 403:
                    raise SECError(
                        "SEC denied this request. Check your contact configuration and try later."
                    )
                if response.status_code == 404:
                    raise SECError("No SEC data is available for this company.", 404)
                if response.status_code == 429 or response.status_code >= 500:
                    delay = self.retry_after(response.headers.get("Retry-After"))
                    if delay > 60:
                        raise SECError("SEC asked us to wait. Please try again later.")
                    # Coordinate upstream cooldown with every request in this process.
                    async with self.lock:
                        self.next_request = max(self.next_request, monotonic() + delay)
                    raise httpx.HTTPStatusError(
                        "Temporary SEC failure", request=response.request, response=response
                    )
                response.raise_for_status()
                if document:
                    content_type = response.headers.get("content-type", "").lower()
                    if not any(
                        kind in content_type for kind in ("text/html", "application/xhtml+xml")
                    ):
                        raise SECError("SEC filing is not an HTML document")
                    return response.content
                data = response.json(parse_float=str)
                if not isinstance(data, dict):
                    raise SECError("SEC returned an unexpected response.")
                return data
            except (httpx.RequestError, httpx.HTTPStatusError) as exc:
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 429:
                    raise SECError("SEC returned an unexpected status.") from exc
                if attempt == 3:
                    raise SECError(
                        "SEC is temporarily unavailable. Please try again shortly."
                    ) from exc
                await asyncio.sleep(max(delay, 2**attempt + random.uniform(0, 0.3)))
            except ValueError as exc:
                raise SECError("SEC returned invalid JSON.") from exc
        raise SECError("SEC is temporarily unavailable")

    async def get(self, url: str) -> dict[str, Any]:
        return await self._request(url)

    async def document(self, url: str) -> bytes:
        parsed = urlparse(url)
        if parsed.netloc != "www.sec.gov" or not parsed.path.startswith("/Archives/edgar/data/"):
            raise SECError("Only original SEC filing archive documents can be ingested", 400)
        return await self._request(url, document=True)
