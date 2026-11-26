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

    async def _pace(self):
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

    async def get(self, url: str) -> dict[str, Any]:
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
                response = await self.client.get(url, headers={"User-Agent": agent})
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
                data = response.json(parse_float=str)
                if not isinstance(data, dict):
                    raise SECError("SEC returned an unexpected response.")
                return data
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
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
