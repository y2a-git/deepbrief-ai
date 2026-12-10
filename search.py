"""Search provider boundary and DDGS adapter."""

import os
import re
from threading import BoundedSemaphore
from typing import Protocol

import httpx
from ddgs import DDGS
from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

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
        # Cap concurrent DDGS calls across hosted sessions as well as per run.
        if not _DDGS_SLOTS.acquire(timeout=SEARCH_TIMEOUT):
            raise DDGSException("Search capacity reached")
        try:
            with DDGS(timeout=SEARCH_TIMEOUT) as client:
                rows = client.text(query, max_results=max_results, backend=self.backend)
        finally:
            _DDGS_SLOTS.release()
        return [
            {
                "title": row.get("title"),
                "url": row.get("href"),
                "snippet": row.get("body"),
                "search_backend": self.backend,
            }
            for row in rows[:max_results]
            if isinstance(row, dict)
        ]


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
