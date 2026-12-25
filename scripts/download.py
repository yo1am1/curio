"""Retries for the dataset downloads (`scripts.prepare_cocktails`, `scripts.prepare_books`)."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from time import sleep

import httpx

# Waits before the second, third and fourth try, in seconds.
RETRY_WAITS = (1.0, 3.0, 8.0)
# The longest wait a server's Retry-After can ask for.
MAX_RETRY_AFTER = 30.0

logger = logging.getLogger(__name__)


def with_retries[T](download: Callable[[], T]) -> T:
    """The result of `download`, run again after a connection error, HTTP 429 or a 5xx. It
    must start over each time. Other errors, and the last failure, are raised unchanged."""
    for wait in RETRY_WAITS:
        try:
            return download()
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            if not _is_transient(error):
                raise
            pause = _retry_after(error) or wait
            logger.warning("Download failed (%s); trying again in %.0f s", _reason(error), pause)
        sleep(pause)
    return download()


def _is_transient(error: httpx.TransportError | httpx.HTTPStatusError) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        return status == 429 or status >= 500
    return not isinstance(error, httpx.UnsupportedProtocol)


def _reason(error: Exception) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__


def _retry_after(error: Exception) -> float | None:
    """The wait a Retry-After header asks for (seconds or a date), at most MAX_RETRY_AFTER."""
    if not isinstance(error, httpx.HTTPStatusError):
        return None
    value = error.response.headers.get("retry-after", "").strip()
    if value.isdecimal():
        seconds = float(value)
    else:
        try:
            when = parsedate_to_datetime(value)
        except ValueError:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        seconds = (when - datetime.now(UTC)).total_seconds()
    return min(max(seconds, 0.0), MAX_RETRY_AFTER)
