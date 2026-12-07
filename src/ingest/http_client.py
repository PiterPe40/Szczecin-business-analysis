"""Polite HTTP client: rate limiting, retry with backoff, on-disk JSON cache.

Reusable by every ingest module (CEIDG, GUS, Overpass...).
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

import requests

log = logging.getLogger(__name__)

ParamValue = str | int | Sequence[str]
Params = Mapping[str, ParamValue]

RETRY_STATUS = {429, 500, 502, 503, 504}


class BudgetExhausted(RuntimeError):
    """Raised when the per-run request budget is used up (resume later)."""


def _flatten_params(params: Params | None) -> list[tuple[str, str]]:
    """Expand list params into repeated keys (CEIDG style: pkd=A&pkd=B), sorted for stable cache keys."""
    out: list[tuple[str, str]] = []
    for key, value in (params or {}).items():
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            out.extend((key, str(v)) for v in value)
        else:
            out.append((key, str(value)))
    return sorted(out)


class PoliteClient:
    def __init__(
        self,
        base_url: str,
        headers: Mapping[str, str] | None = None,
        cache_dir: Path | None = None,
        max_requests_per_hour: int = 900,
        max_retries: int = 6,
        timeout: float = 60.0,
        request_budget: int | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.session.headers.update(headers or {})
        self.cache_dir = cache_dir
        self.min_interval = 3600.0 / max_requests_per_hour if max_requests_per_hour else 0.0
        self.max_retries = max_retries
        self.timeout = timeout
        self.request_budget = request_budget
        self.requests_made = 0
        self._last_request_at = 0.0

    # -- cache -------------------------------------------------------------
    def _cache_path(self, path: str, flat: list[tuple[str, str]]) -> Path | None:
        if self.cache_dir is None:
            return None
        key = path + "?" + "&".join(f"{k}={v}" for k, v in flat)
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
        return self.cache_dir / digest[:2] / f"{digest}.json"

    # -- request -----------------------------------------------------------
    def _throttle(self) -> None:
        wait = self.min_interval - (time.monotonic() - self._last_request_at)
        if wait > 0:
            time.sleep(wait)
        self._last_request_at = time.monotonic()

    def get_json(self, path: str, params: Params | None = None, use_cache: bool = True) -> Any | None:
        """GET base_url/path. Returns parsed JSON, or None for HTTP 204 (no data)."""
        flat = _flatten_params(params)
        cache_path = self._cache_path(path, flat) if use_cache else None
        if cache_path is not None and cache_path.exists():
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            return payload["body"]

        url = f"{self.base_url}/{path.lstrip('/')}"
        resp = self._request(url, flat, label=path)
        body = None if resp.status_code == 204 else resp.json()
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(
                json.dumps({"path": path, "params": flat, "status": resp.status_code, "body": body}, ensure_ascii=False),
                encoding="utf-8",
            )
        return body

    def get_bytes(self, url: str) -> bytes:
        """GET an absolute URL (e.g. a report download link) and return the raw body."""
        return self._request(url, [], label=url).content

    def _request(self, url: str, flat: list[tuple[str, str]], label: str) -> requests.Response:
        """Throttled GET with retry/backoff. Returns a 2xx response or raises."""
        path = label
        for attempt in range(self.max_retries + 1):
            if self.request_budget is not None and self.requests_made >= self.request_budget:
                raise BudgetExhausted(f"request budget of {self.request_budget} used up")
            self._throttle()
            self.requests_made += 1
            try:
                resp = self.session.get(url, params=flat, timeout=self.timeout)
            except requests.RequestException as exc:
                delay = min(2 ** attempt * 5, 600)
                log.warning("network error %s (attempt %d), retry in %ss", exc, attempt + 1, delay)
                time.sleep(delay)
                continue

            if resp.status_code in RETRY_STATUS:
                retry_after = resp.headers.get("Retry-After")
                delay = float(retry_after) if retry_after and retry_after.isdigit() else min(2 ** attempt * 10, 900)
                log.warning("HTTP %s for %s (attempt %d), retry in %ss", resp.status_code, path, attempt + 1, delay)
                time.sleep(delay)
                continue

            if not resp.ok:
                # 400/401/403/404: not retryable — surface the server message (decoded as UTF-8).
                content = getattr(resp, "content", None)
                msg = content.decode("utf-8", "replace")[:500] if isinstance(content, bytes) else resp.text[:500]
                raise requests.HTTPError(f"HTTP {resp.status_code} for {path}: {msg}", response=resp)
            return resp

        raise RuntimeError(f"giving up on {path} after {self.max_retries + 1} attempts")
