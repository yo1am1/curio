"""The dataset downloads retry transient failures (`scripts.download`); nothing here sleeps."""

import hashlib
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from scripts import download, prepare_books, prepare_cocktails
from scripts.download import MAX_RETRY_AFTER, RETRY_WAITS, with_retries

URL = "https://example.com/data.csv"


@pytest.fixture
def waits(monkeypatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr(download, "sleep", slept.append)
    return slept


def _server(monkeypatch, *answers) -> list[str]:
    """`httpx.stream` answering each request with the next of `answers`."""
    requested: list[str] = []
    left = list(answers)

    def handler(request: httpx.Request) -> httpx.Response:
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def stream(method: str, url: str, **kwargs):
        requested.append(url)
        return httpx.Client(transport=httpx.MockTransport(handler)).stream(method, url)

    monkeypatch.setattr(httpx, "stream", stream)
    return requested


def test_cocktails_retry_a_503_and_a_dropped_connection(monkeypatch, waits):
    requested = _server(
        monkeypatch,
        httpx.Response(503),
        httpx.ConnectError("reset"),
        httpx.Response(200, content=b"id,name\n"),
    )
    checksum = hashlib.sha256(b"id,name\n").hexdigest()
    assert prepare_cocktails.read_source(URL, sha256=checksum) == "id,name\n"
    assert requested == [URL] * 3
    assert waits == list(RETRY_WAITS[:2]) and waits == sorted(waits)


def test_books_start_the_file_over_after_a_broken_stream(monkeypatch, waits, tmp_path):
    def broken():
        yield b"book_id\n1"
        raise httpx.ReadError("cut off")

    body = b"book_id\n1\n"
    _server(monkeypatch, httpx.Response(200, content=broken()), httpx.Response(200, content=body))
    file = prepare_books.SourceFile("books.csv", hashlib.sha256(body).hexdigest(), 100)
    target = prepare_books.fetch("https://example.com", file, tmp_path / "books.csv")
    assert target.read_bytes() == body
    assert len(waits) == 1


def test_a_wrong_checksum_is_an_error_and_never_retried(monkeypatch, waits, tmp_path):
    file = prepare_books.SourceFile("books.csv", "0" * 64, 100)
    requested = _server(monkeypatch, httpx.Response(503), httpx.Response(200, content=b"x"))
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        prepare_books.fetch("https://example.com", file, tmp_path / "books.csv")
    assert len(requested) == 2


@pytest.mark.parametrize("status", [400, 403, 404])
def test_other_client_errors_are_raised_at_once(monkeypatch, waits, status):
    requested = _server(monkeypatch, httpx.Response(status))
    with pytest.raises(httpx.HTTPStatusError):
        prepare_cocktails.read_source(URL)
    assert len(requested) == 1 and waits == []


def test_the_last_failure_is_raised(monkeypatch, waits):
    requested = _server(monkeypatch, *(httpx.Response(500) for _ in range(9)))
    with pytest.raises(httpx.HTTPStatusError, match="500"):
        prepare_cocktails.read_source(URL)
    assert len(requested) == len(RETRY_WAITS) + 1 and waits == list(RETRY_WAITS)


@pytest.mark.parametrize(
    ("header", "wait"),
    [
        ("5", 5.0),
        ("3600", MAX_RETRY_AFTER),
        (format_datetime(datetime.now(UTC) + timedelta(hours=1)), MAX_RETRY_AFTER),
        ("soon", RETRY_WAITS[0]),
    ],
)
def test_retry_after_is_honoured_within_a_cap(waits, header, wait):
    answers = [429, 200]

    def fetch() -> int:
        status = answers.pop(0)
        request = httpx.Request("GET", URL)
        response = httpx.Response(status, headers={"retry-after": header}, request=request)
        return response.raise_for_status().status_code

    assert with_retries(fetch) == 200
    assert waits == [wait]
