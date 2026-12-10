"""Search provider boundary and DDGS adapter."""

import os
import re
from threading import BoundedSemaphore
from typing import Protocol
from urllib.parse import parse_qsl, urlsplit

import httpx
from ddgs import DDGS
from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

from evidence import canonical_url

SEARCH_TIMEOUT = 7
DDGS_BACKENDS = frozenset(
    {
        "auto",
        "brave",
        "duckduckgo",
        "grokipedia",
        "mojeek",
        "startpage",
        "wikipedia",
        "yahoo",
    }
)
_DDGS_SLOTS = BoundedSemaphore(5)


class SearchConfigurationError(ValueError):
    """An operator supplied an unsupported search configuration."""


def configured_backend(backend=None):
    if backend is None:
        backend = os.getenv("DEEPBRIEF_SEARCH_BACKEND", "auto")
    if isinstance(backend, str):
        backend = backend.strip().lower()
        if backend in DDGS_BACKENDS:
            return backend
    raise SearchConfigurationError(
        "Set DEEPBRIEF_SEARCH_BACKEND to one of: "
        + ", ".join(sorted(DDGS_BACKENDS))
        + "."
    )


class SearchProvider(Protocol):
    def search(self, query: str, max_results: int) -> list[dict]: ...


class DDGSSearchProvider:
    def __init__(self, backend=None):
        self.backend = configured_backend(backend)

    def search(self, query, max_results):
        return self._search_backend(query, max_results, self.backend)

    def alternative_search(self, query, max_results):
        backend = "mojeek" if self.backend == "brave" else "brave"
        return self._search_backend(query, max_results, backend)

    def _search_backend(self, query, max_results, backend):
        # Cap concurrent DDGS calls across hosted sessions as well as per run.
        if not _DDGS_SLOTS.acquire(timeout=SEARCH_TIMEOUT):
            raise DDGSException("Search capacity reached")
        try:
            with DDGS(timeout=SEARCH_TIMEOUT) as client:
                rows = client.text(query, max_results=max_results, backend=backend)
        finally:
            _DDGS_SLOTS.release()
        return [
            {
                "title": row.get("title"),
                "url": normalize_destination(row.get("href"), backend),
                "snippet": row.get("body"),
                "search_backend": backend,
            }
            if isinstance(row, dict)
            else {}
            for row in rows[:max_results]
        ]


def normalize_destination(url, backend):
    """Unwrap a known local redirect format without resolving or fetching it."""
    if (
        not isinstance(url, str)
        or len(url) > 2048
        or any(not c.isprintable() or c.isspace() for c in url)
    ):
        return None
    try:
        parts = urlsplit(url)
        if parts.path.startswith("/go/v1/"):
            # DDGS exposes neither the origin nor a destination for these opaque paths.
            return None
        known_redirect = parts.path in {"/l", "/l/"} and (
            (not parts.scheme and not parts.netloc and backend == "duckduckgo")
            or (
                parts.scheme == "https"
                and parts.netloc in {"duckduckgo.com", "www.duckduckgo.com"}
            )
        )
        if known_redirect:
            if parts.fragment:
                return None
            fields = parse_qsl(
                parts.query,
                keep_blank_values=True,
                strict_parsing=True,
                max_num_fields=8,
            )
            destinations = [value for key, value in fields if key == "uddg"]
            if len(destinations) != 1 or any(
                key not in {"uddg", "rut"} for key, _ in fields
            ):
                return None
            url = destinations[0]
            if urlsplit(url).path in {"/l", "/l/"} or urlsplit(url).path.startswith(
                "/go/v1/"
            ):
                return None
    except ValueError:
        return None
    return url if canonical_url(url) else None


def failure_reason(error):
    # DDGS 9.x can wrap an engine exception as its first argument or flatten
    # a transport status into text. Keep all upstream details out of the UI.
    wrapped = error.args[0] if error.args else None
    original = wrapped if isinstance(wrapped, Exception) else error
    status = (
        original.response.status_code
        if isinstance(original, httpx.HTTPStatusError)
        else None
    )
    message = str(error).strip().casefold()
    if (
        isinstance(original, RatelimitException)
        or status == 429
        or re.search(
            r"\b(?:429|too many requests|rate[ -]?limit(?:ed| exceeded)?)\b", message
        )
    ):
        return "rate_limited"
    if (
        isinstance(error, TimeoutException)
        or isinstance(
            original, (TimeoutException, TimeoutError, httpx.TimeoutException)
        )
        or "timed out" in message
    ):
        return "timeout"
    if message.rstrip(".") == "no results found":
        return "empty"
    if (
        isinstance(original, (ConnectionError, httpx.NetworkError))
        or status in {502, 503, 504}
        or re.search(
            r"\b(?:502 bad gateway|503 service unavailable|504 gateway timeout|connection reset)\b",
            message,
        )
    ):
        return "transient"
    return "unavailable"
