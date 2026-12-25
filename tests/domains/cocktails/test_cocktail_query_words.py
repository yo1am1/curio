"""Query words that are not matched as text: "no egg" and "without lime" exclude an
ingredient, and text in another script finds nothing."""

import pytest

from curio.domains.cocktails.models import CocktailQuery
from curio.domains.cocktails.recommend import _TOKEN_OR_COMMA, CocktailRecommender, _fold


@pytest.fixture
def recommender(cocktail_catalog) -> CocktailRecommender:
    return CocktailRecommender(cocktail_catalog)


def search(recommender, query: str, **filters):
    return recommender.search(CocktailQuery(query=query, top_k=50, **filters))


def ingredients(hit) -> str:
    return " ".join(i.name.lower() for i in hit.cocktail.ingredients)


@pytest.mark.parametrize(
    ("query", "excluded", "reason"),
    [
        ("no mint", ["mint"], "Without mint"),
        ("rum no mint", ["mint"], "Without mint"),
        ("rum without any mint", ["mint"], "Without mint"),
        ("without mint or gin", ["mint", "gin"], "Without mint, gin"),
        ("without mint and gin", ["mint", "gin"], "Without mint, gin"),
        # The longest ingredient name wins: soda water, not every soda.
        ("rum without soda water", ["soda water"], "Without soda water"),
        ("no alcohol or mint", ["mint"], "Without mint"),
    ],
)
def test_no_and_without_exclude_an_ingredient(recommender, query, excluded, reason):
    hits = search(recommender, query)
    assert hits
    for hit in hits:
        assert reason in hit.reasons
        padded = f" {ingredients(hit)} "  # "ginger ale" is not gin
        assert not any(f" {name} " in padded for name in excluded), hit.cocktail.name


def test_an_exclusion_alone_is_a_filter_and_the_other_words_still_rank(recommender):
    assert [h.cocktail.name for h in search(recommender, "no mint")] == [
        h.cocktail.name for h in search(recommender, "", exclude_ingredients=["mint"])
    ]
    assert search(recommender, "rum no mint")[0].cocktail.name == "Daiquiri"
    # "no mint and rum" may want the rum.
    assert all("rum" in ingredients(h) for h in search(recommender, "no mint and rum"))


def test_no_alcohol_and_words_that_are_no_ingredient_read_as_before(recommender):
    for query in ("no alcohol", "without alcohol", "without any alcohol", "no alcohol or mint"):
        hits = search(recommender, query)
        assert hits and all(h.cocktail.alcohol_free for h in hits), query
    fuss = search(recommender, "no fuss mojito")
    assert fuss[0].cocktail.name == "Mojito"
    assert not any("Without" in reason for reason in fuss[0].reasons)


@pytest.mark.parametrize("query", ["коктейль з лаймом", "モヒート", "!!!", "a й"])
def test_text_the_index_cannot_read_finds_nothing(recommender, query):
    assert search(recommender, query) == []
    # A remembered avoided ingredient, sent with every search, is no request either.
    assert search(recommender, query, exclude_ingredients=["egg"]) == []
    # A filter the visitor set still lists what it allows.
    assert search(recommender, query, ingredients=["mint"])


def test_the_pantry_leaves_out_excluded_ingredients(recommender):
    pantry = ["Light rum", "lime", "sugar", "mint", "soda"]
    names = {m.cocktail.name for m in recommender.pantry(pantry)}
    without = {m.cocktail.name for m in recommender.pantry(pantry, exclude_ingredients=["Mint"])}
    assert "Mojito" in names and "Daiquiri" in without
    assert without == names - {"Mojito", "Virgin Mojito"}


@pytest.mark.parametrize(
    ("query", "excluded"),
    [
        ("no rum, mint or gin", ["rum", "mint", "gin"]),
        ("no mint, rum and gin", ["mint"]),  # asks for rum and gin
        ("without rum with mint", ["rum"]),
        ("no dry gin", ["gin"]),
        ("nothing without gin", []),
        ("not without gin", []),
    ],
)
def test_exclusions_follow_lists_and_leave_the_rest(recommender, query, excluded):
    words = _TOKEN_OR_COMMA.findall(_fold(query))
    assert recommender._exclusion_words(words)[1] == excluded


@pytest.mark.parametrize("query", ["no rum please", "I have no rum", "something without rum"])
def test_filler_around_an_exclusion_still_lists_drinks(recommender, query):
    hits = search(recommender, query)
    assert hits
    assert not any("rum" in ingredients(hit) for hit in hits)
