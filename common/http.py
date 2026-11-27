"""Hardened HTTP helpers shared by every task.

Every external response is treated as untrusted input:
  * connect/read timeouts on every call (no hanging workers),
  * bounded retries with exponential backoff, only on idempotent GETs and
    only for transient status codes (429 / 5xx), honouring Retry-After,
  * a hard cap on response size, so a hostile or broken server cannot
    exhaust memory,
  * a content-type check before JSON parsing.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

DEFAULT_TIMEOUT = (3.05, 15)  # (connect, read) seconds
MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MiB is far above any page we expect
USER_AGENT = "accuknox-assignment/1.0 (+https://github.com/may-vaz)"


class ApiError(RuntimeError):
    """Raised when an upstream API cannot be used safely."""


def build_session(total_retries: int = 3, backoff: float = 0.5) -> requests.Session:
    retry = Retry(
        total=total_retries,
        connect=total_retries,
        read=total_retries,
        status=total_retries,
        backoff_factor=backoff,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=4)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    return session


def get_json(
    session: requests.Session,
    url: str,
    params: dict[str, Any] | None = None,
    timeout: tuple[float, float] = DEFAULT_TIMEOUT,
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> Any:
    """GET a URL and return parsed JSON, enforcing size and type limits."""
    try:
        with session.get(url, params=params, timeout=timeout, stream=True) as resp:
            if resp.status_code != 200:
                raise ApiError(f"GET {resp.url} returned HTTP {resp.status_code}")

            ctype = resp.headers.get("Content-Type", "")
            if "json" not in ctype.lower():
                raise ApiError(f"Unexpected Content-Type {ctype!r} from {resp.url}")

            declared = resp.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise ApiError(f"Response too large ({declared} bytes) from {resp.url}")

            body = bytearray()
            for chunk in resp.iter_content(chunk_size=64 * 1024):
                body.extend(chunk)
                if len(body) > max_bytes:
                    raise ApiError(f"Response exceeded {max_bytes} bytes from {resp.url}")
    except requests.RequestException as exc:  # network errors, timeouts, retries exhausted
        raise ApiError(f"Request to {url} failed: {exc}") from exc

    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise ApiError(f"Invalid JSON from {url}: {exc}") from exc
