"""A query that is a whole title finds that book first, and text the index cannot read finds
nothing."""

from pathlib import Path

import pytest

from curio.domains.books.catalog import BookCatalog
from curio.domains.books.models import BookQuery
from curio.domains.books.recommend import BookRecommender
from tests.conftest import book_frame, book_neighbours_frame

DATA = Path(__file__).resolve().parents[3] / "data"


def ids(recommender, query: str, **filters) -> list[int]:
    return [hit.book.book_id for hit in recommender.search(BookQuery(query=query, **filters))]


def test_a_later_book_of_a_series_is_found_by_its_title(book_recommender):
    hits = book_recommender.search(BookQuery(query="The Wise Man's Fear"))
    assert hits[0].book.book_id == 2
    assert hits[0].reasons[0] == 'Title matches "wise man s fear"'
    found = [h.book.book_id for h in hits]
    assert len(found) == len(set(found))
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
    assert ids(book_recommender, "the wise man's fear", top_k=1) == [2]


def test_title_words_that_read_as_filters_do_not_hide_the_book():
    rows = [
        (1, "Memoirs of a Geisha", ["Arthur Golden"], None, None, 1997, 4.1, 1_300_000, 434,
         ["Historical fiction"], ["japan"], True),
        (2, "A Brief History of Humankind", ["Yuval Noah Harari"], None, None, 2011, 4.4, 60_000,
         443, ["Science"], ["anthropology"], True),
        (3, "Mystery", ["Peter Straub"], None, None, 1990, 4.0, 5_000, 500, ["Horror"], [], True),
        (4, "Gone Girl", ["Gillian Flynn"], None, None, 2012, 4.0, 1_600_000, 399, ["Mystery"],
         ["dark"], True),
    ]  # fmt: skip
    books = BookRecommender(BookCatalog(book_frame(rows)), book_neighbours_frame())
    assert ids(books, "Memoirs of a Geisha")[0] == 1
    (humankind,) = books.search(BookQuery(query="A Brief History of Humankind"))
    assert humankind.book.book_id == 2
    # Its reasons are about the title, not the page limit "brief" would mean.
    assert humankind.reasons == ['Title matches "brief history humankind"']
    # A bare genre word asks for the genre, not for the book called that.
    assert ids(books, "mystery") == [4]


def test_the_callers_own_filters_and_exclusions_win_over_a_title(book_recommender):
    title = "The Wise Man's Fear"
    for filters in (
        {"genres": ["Horror"]},
        {"max_pages": 300},
        {"min_rating": 4.6},
        {"exclude_authors": ["Patrick Rothfuss"]},
        {"exclude_genres": ["Fantasy"]},
    ):
        assert 2 not in ids(book_recommender, title, **filters), filters


@pytest.mark.parametrize(
    "query", ["Кобзар Шевченко", "ノルウェイの森", "ノルウェイの森 1", "!!!", "книга about"]
)
def test_text_the_index_cannot_read_finds_nothing(book_recommender, query):
    assert ids(book_recommender, query) == []
    # Remembered exclusions and liked genres, sent with every search, change nothing.
    assert ids(book_recommender, query, exclude_genres=["Horror"], boost_genres=["Fantasy"]) == []
    # A filter the reader set still lists what it allows.
    assert ids(book_recommender, query, genres=["Horror"]) == [7]


@pytest.mark.skipif(not (DATA / "books.parquet").exists(), reason="Real book data not prepared.")
def test_the_most_rated_titles_are_found_by_their_exact_title():
    import pandas as pd

    catalog = BookCatalog.from_parquet(DATA / "books.parquet")
    recommender = BookRecommender(catalog, pd.read_parquet(DATA / "book_neighbours.parquet"))
    top = sorted(catalog, key=lambda b: (-b.ratings_count, b.book_id))[:200]
    top += [
        catalog.by_title(title)[0]
        for title in ("Children of Dune", "Sapiens: A Brief History of Humankind")
    ]
    for book in top:
        hits = recommender.search(BookQuery(query=book.title, top_k=12))
        assert book.book_id in [h.book.book_id for h in hits], book.title
        # Books may share a title; the most rated of them comes first.
        assert hits[0].book.title.casefold() == book.title.casefold(), book.title
