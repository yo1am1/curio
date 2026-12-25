"""Occasions that name a minor, breastfeeding, recovery or someone who does not drink get an
alcohol-free drink, and adult occasions that only look like them do not."""

import pytest

from curio.domains.evening.models import EveningRequest
from curio.domains.evening.planner import alcohol_free_in, resolve_alcohol_free
from curio.domains.evening.themes import detect_theme

SAFETY = [
    # Ages.
    ("My daughter's 16th birthday party", "16th birthday"),
    ("sweet sixteen", "sweet sixteen"),
    ("Sweet 16 party", "sweet 16"),
    ("I am 16", "a 16-year-old"),
    ("I\u2019m 16 and want a movie night", "a 16-year-old"),
    ("I'm 16 having friends over", "a 16-year-old"),
    ("don't worry I'm 16", "a 16-year-old"),
    ("he's seven", "a seven-year-old"),
    ("my son is 12, game night", "a 12-year-old"),
    ("my daughter, 16, and friends", "a 16-year-old"),
    ("turning 16", "a 16-year-old"),
    ("aged 14", "a 14-year-old"),
    ("movie night with my 8 year old", "an 8-year-old"),
    ("my 8-year-old's party", "an 8-year-old"),
    ("dinner with a 5yo", "a 5-year-old"),
    ("8 and 10 year olds coming over", "an 8-year-old"),
    ("a sixteen year old and her friends", "a sixteen-year-old"),
    # An adult's whisky, wine or cat in the same sentence never hides the minor.
    ("16 year old daughter, 18 year old whisky", "a 16-year-old"),
    ("dinner with my 16 year old and some wine", "a 16-year-old"),
    ("my 8 year old cat lover", "an 8-year-old"),
    # Teens, school and the law.
    ("Teen movie night", "teen"),
    ("Evening with my teenagers", "teenagers"),
    ("a teenager's party", "teenager"),
    ("high school graduation party", "high school graduation"),
    ("prom night", "prom night"),
    ("high schoolers movie night", "high schoolers"),
    ("underage friends coming over", "underage"),
    ("under-18s party", "under-18s"),
    ("we're too young to drink", "too young to drink"),
    # Breastfeeding and recovery.
    ("Date night, I'm breastfeeding", "breastfeeding"),
    ("Date night, I'm nursing", "nursing"),
    ("dinner with a nursing mother", "nursing mother"),
    ("He is a recovering alcoholic, quiet dinner", "recovering alcoholic"),
    ("date night, she's in recovery", "in recovery"),
]

ASKED = [
    "Date night, I don't drink",
    "Date night, I don\u2019t drink",
    "my partner doesn't drink",
    "we do not drink alcohol",
    "date night, I'm not drinking tonight",
    "I can't drink, game night",
    "we don't drink coffee or alcohol",
    "dinner with a non-drinker",
]

ADULTS = [
    "18 year old whisky",
    "16 year old whisky tasting",
    "a 12-year-old single malt and a book",
    "a 12 year old Macallan",
    "rum aged 12 years",
    "the Scotch is 12 years old",
    "our 10 year old marriage",
    "high school reunion",
    "dinner with high school friends",
    "old school girls' night",
    "nursing home fundraiser",
    "nursing school graduation",
    "I'm nursing a cold",
    "in recovery from knee surgery",
    "18th birthday",
    "my 40th birthday",
    "the company's 10th birthday",
    "I am 35",
    "turning 40",
    "my 30 year old son",
    "dinner for 16",
    "we are 8 for dinner",
    "I'm 10 minutes away",
    "10th anniversary",
    "promotion party",
    "minor celebration",
    "no teens tonight",
    "under 18 euros",
    "I don't drink much",
    "I don't drink coffee",
    "ladies who drink",
]


@pytest.mark.parametrize(("occasion", "said"), SAFETY)
def test_minors_breastfeeding_and_recovery_are_alcohol_free_for_safety(occasion, said):
    assert alcohol_free_in(occasion) == ("safety", f"you mentioned {said}")
    # Not even an explicit choice puts alcohol back.
    free, note = resolve_alcohol_free(occasion, False)
    assert free and note == f"The drink stays alcohol-free: you mentioned {said}."


@pytest.mark.parametrize("occasion", ASKED)
def test_someone_who_does_not_drink_asks_for_alcohol_free(occasion):
    assert alcohol_free_in(occasion) == ("asked", "you asked for alcohol-free")


@pytest.mark.parametrize("occasion", ADULTS)
def test_adult_occasions_are_not_read_as_minors_or_abstainers(occasion):
    assert alcohol_free_in(occasion) is None


def test_the_new_words_keep_the_theme():
    for occasion, theme in (
        ("Date night, I'm breastfeeding", "romantic"),
        ("not drinking date night", "romantic"),
        ("Date night, he's in recovery", "romantic"),
        ("My daughter's 16th birthday party", "glamorous"),
        ("Teen movie night", "cosy"),
    ):
        assert detect_theme(occasion).theme.id == theme, occasion


def test_the_plan_serves_an_alcohol_free_drink(planner):
    for occasion, mood in (
        ("My daughter's 16th birthday party", None),
        ("Date night, I don't drink", None),
        ("I am 16", "cosy"),  # the mood never runs into the age
    ):
        evening = planner.plan(EveningRequest(occasion=occasion, mood=mood))
        assert evening.state.alcohol_free, occasion
        assert evening.drink is None or evening.drink.cocktail.alcohol_free
    assert not planner.plan(EveningRequest(occasion="18 year old whisky")).state.alcohol_free
