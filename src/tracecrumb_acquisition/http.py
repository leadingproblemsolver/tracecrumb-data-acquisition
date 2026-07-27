from __future__ import annotations

import json
import random
import time
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .errors import ProviderError

_RETRYABLE = {408, 425, 429, 500, 502, 503, 504}


class HttpClient:
    def __init__(self, user_agent: str = "TraceCrumb-Acquisition/1.0", retries: int = 3) -> None:
        self.user_agent = user_agent
        self.retries = max(0, retries)

    def request_json(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        payload: Any | None = None,
        timeout: int = 60,
    ) -> Any:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        merged = {"Accept": "application/json", "User-Agent": self.user_agent}
        if body is not None:
            merged["Content-Type"] = "application/json"
        if headers:
            merged.update(headers)

        for attempt in range(self.retries + 1):
            request = Request(url, data=body, method=method.upper(), headers=merged)
            try:
                with urlopen(request, timeout=timeout) as response:
                    raw = response.read().decode("utf-8")
                    return json.loads(raw) if raw.strip() else {}
            except HTTPError as exc:
                raw = exc.read().decode("utf-8", errors="replace")[:4000]
                if exc.code in _RETRYABLE and attempt < self.retries:
                    time.sleep(self._delay(attempt, exc.headers.get("Retry-After")))
                    continue
                raise ProviderError(f"HTTP {exc.code} from provider: {raw}") from exc
            except (URLError, TimeoutError) as exc:
                if attempt < self.retries:
                    time.sleep(self._delay(attempt, None))
                    continue
                reason = getattr(exc, "reason", exc)
                raise ProviderError(f"Provider network failure: {reason}") from exc
            except json.JSONDecodeError as exc:
                raise ProviderError("Provider returned invalid JSON") from exc
        raise ProviderError("Provider request failed after retries")

    @staticmethod
    def _delay(attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(60.0, max(0.0, float(retry_after)))
            except ValueError:
                try:
                    delta = parsedate_to_datetime(retry_after).timestamp() - time.time()
                    return min(60.0, max(0.0, delta))
                except (TypeError, ValueError):
                    pass
        return min(30.0, (2**attempt) + random.random())
