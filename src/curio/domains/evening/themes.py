"""Evening themes: the one shared mood that drives every part of a planned evening.

An occasion in free text ("rainy Sunday in", "summer garden party") maps to one theme by the
words it uses; each theme says what to wear (an outfit occasion plus a query per slot for the
`OutfitPlanner`), what to read (book searches for the books recommender, tried in order) and
which drinks suit it (words that pick, among the drinks the pairer pairs with the chosen
book, the one that fits the evening best). The table is hand-written and English-only.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from curio.domains.books.models import BookQuery
from curio.domains.fashion.outfits import SlotName

ThemeId = Literal[
    "cosy", "romantic", "glamorous", "summery", "mysterious", "thoughtful", "adventurous", "playful"
]
# Genres an evening plan never reads unless the reader asks for them: picture books and
# middle grade are not an evening read for grown-ups. Young-adult books stay, and the pairer
# keeps their drinks alcohol-free.
EVENING_EXCLUDED_GENRES = ("Children's",)


@dataclass(frozen=True)
class BookSearch:
    """One book search a theme tries: a query, genres (all must apply), a mood and limits."""

    query: str = ""
    genres: tuple[str, ...] = ()
    mood: str | None = None
    min_rating: float | None = None
    exclude_genres: tuple[str, ...] = ()
    # Children's books are left out of an evening read, except for an evening with kids.
    for_children: bool = False

    def to_query(self, top_k: int) -> BookQuery:
        left_out = () if self.for_children else EVENING_EXCLUDED_GENRES
        return BookQuery(
            query=self.query,
            genres=list(self.genres),
            mood=self.mood,
            min_rating=self.min_rating,
            exclude_genres=[*left_out, *self.exclude_genres],
            top_k=top_k,
        )

    def describe(self) -> str:
        parts = list(self.genres)
        if self.mood:
            parts.append(f"{self.mood} mood")
        if self.query:
            parts.append(f"“{self.query}”")
        if self.min_rating is not None:
            parts.append(f"★{self.min_rating:g}+")
        return ", ".join(parts)


@dataclass(frozen=True)
class Theme:
    id: ThemeId
    label: str  # "Cosy"
    icon: str  # a Material icon name for the UI
    # Words in an occasion or mood that point to this theme, matched as whole words.
    words: tuple[str, ...]
    # What the evening feels like, for explanations: "a warm night in".
    feeling: str
    # The outfit: an occasion for `OutfitPlanner` (its words pick the template's style and
    # season), the slots to fill, and a query per slot.
    outfit_occasion: str
    slots: tuple[SlotName, ...] = ()
    queries: tuple[tuple[SlotName, str], ...] = ()
    # Menswear queries that replace `queries` for the same slots.
    men_queries: tuple[tuple[SlotName, str], ...] = ()
    # Book searches, tried in order until one finds a book.
    books: tuple[BookSearch, ...] = ()
    # Drink words (ingredients, names, glasses): among the pairer's drinks for the book, the
    # first one using any of them suits the evening best.
    drink_words: tuple[str, ...] = ()
    # Shown as "pairs with …" when a drink uses one of `drink_words`.
    drink_feeling: str = ""

    def queries_for(self, audience: str | None) -> tuple[tuple[SlotName, str], ...]:
        """The slot queries for an audience: menswear replaces the slots it names."""
        if audience != "men":
            return self.queries
        return tuple({**dict(self.queries), **dict(self.men_queries)}.items())


THEMES: tuple[Theme, ...] = (
    Theme(
        id="cosy",
        label="Cosy",
        icon="fireplace",
        words=(
            "rainy",
            "rain",
            "sunday",
            "night in",
            "evening in",
            "stay in",
            "staying in",
            "cosy",
            "cozy",
            "sofa",
            "couch",
            "home",
            "winter",
            "snow",
            "snowy",
            "christmas",
            "fireside",
            "fireplace",
            "blanket",
            "hygge",
            "lazy",
            "chill",
            "autumn",
            "movie night",
            "film night",
            "movies",
        ),
        feeling="a warm night in",
        outfit_occasion="casual autumn weekend at home",
        slots=("top", "bottom", "outerwear"),
        queries=(
            ("top", "chunky knit sweater"),
            ("bottom", "soft relaxed trousers"),
            ("outerwear", "soft knit cardigan"),
        ),
        books=(
            BookSearch(genres=("Fantasy",), min_rating=4.5),
            BookSearch(mood="Cosy", min_rating=3.8),
        ),
        drink_words=(
            "hot",
            "warm",
            "toddy",
            "honey",
            "cinnamon",
            "chocolate",
            "cocoa",
            "coffee",
            "tea",
            "milk",
            "cream",
            "cider",
            "nutmeg",
            "irish coffee cup",
            "coffee mug",
        ),
        drink_feeling="warming",
    ),
    Theme(
        id="romantic",
        label="Romantic",
        icon="favorite",
        words=(
            "date",
            "date night",
            "first date",
            "anniversary",
            "valentine",
            "valentines",
            "romantic",
            "romance",
            "proposal",
            "honeymoon",
            "for two",
            "candlelit",
        ),
        feeling="an evening for two",
        outfit_occasion="date dinner",
        queries=(
            ("dress", "elegant romantic dress"),
            ("shoes", "elegant heeled sandals"),
            ("bag", "small elegant handbag"),
            ("accessory", "delicate earrings"),
        ),
        men_queries=(
            ("top", "smart shirt"),
            ("bottom", "slim smart trousers"),
            ("shoes", "smart leather shoes"),
            ("accessory", "leather belt"),
        ),
        books=(
            # Mainstream first: the classic love stories everyone knows.
            BookSearch(genres=("Romance", "Classics"), min_rating=4.0),
            BookSearch(mood="Romantic", min_rating=4.2, exclude_genres=("Young adult",)),
            BookSearch(genres=("Romance",), exclude_genres=("Young adult",)),
        ),
        drink_words=(
            "champagne",
            "prosecco",
            "sparkling",
            "strawberry",
            "strawberries",
            "raspberry",
            "cherry",
            "rose",
            "chocolate",
            "champagne flute",
            "kir",
        ),
        drink_feeling="sparkling and sweet",
    ),
    Theme(
        id="glamorous",
        label="Glamorous",
        icon="diamond",
        words=(
            "party",
            "gala",
            "cocktail party",
            "new year",
            "new year's eve",
            "nye",
            "celebration",
            "celebrate",
            "birthday",
            "glamorous",
            "glam",
            "black tie",
            "night out",
            "premiere",
            "opening",
            "dance",
            "dancing",
            "disco",
        ),
        feeling="a night to dress up for",
        outfit_occasion="party",
        queries=(
            ("dress", "sparkly party dress"),
            ("shoes", "party heels"),
            ("bag", "small evening bag"),
            ("accessory", "statement earrings"),
        ),
        men_queries=(
            ("top", "satin party shirt"),
            ("bottom", "slim black trousers"),
            ("shoes", "smart leather shoes"),
            ("accessory", "watch"),
        ),
        books=(
            BookSearch(query="jazz age glamour party", genres=("Classics",)),
            BookSearch(genres=("Classics",), min_rating=4.0),
        ),
        drink_words=(
            "champagne",
            "prosecco",
            "sparkling",
            "martini",
            "vermouth",
            "gin",
            "cocktail glass",
            "champagne flute",
            "cognac",
        ),
        drink_feeling="a classic cocktail",
    ),
    Theme(
        id="summery",
        label="Summery",
        icon="sunny",
        words=(
            "summer",
            "garden",
            "picnic",
            "beach",
            "barbecue",
            "bbq",
            "rooftop",
            "sunny",
            "terrace",
            "outdoor",
            "outdoors",
            "pool",
            "sun",
            "patio",
            "festival",
            "july",
            "august",
            "heatwave",
        ),
        feeling="a long light evening outdoors",
        outfit_occasion="summer party",
        queries=(
            ("dress", "light floral summer dress"),
            ("shoes", "summer sandals"),
            ("bag", "straw summer bag"),
            ("accessory", "sunglasses"),
        ),
        men_queries=(
            ("top", "linen summer shirt"),
            ("bottom", "light linen trousers"),
            ("shoes", "summer sneakers"),
            ("accessory", "sunglasses"),
        ),
        books=(
            BookSearch(query="summer", min_rating=4.0, exclude_genres=("Young adult",)),
            BookSearch(mood="Funny", min_rating=4.0),
        ),
        drink_words=(
            "lime",
            "mint",
            "lemon",
            "soda",
            "tonic",
            "pineapple",
            "ice",
            "cucumber",
            "watermelon",
            "orange",
            "grapefruit",
            "lemonade",
            "highball glass",
            "collins glass",
        ),
        drink_feeling="fresh and long",
    ),
    Theme(
        id="mysterious",
        label="Mysterious",
        icon="dark_mode",
        words=(
            "mystery",
            "murder",
            "murder mystery",
            "halloween",
            "spooky",
            "noir",
            "dark",
            "stormy",
            "storm",
            "gothic",
            "crime",
            "detective",
            "mysterious",
            "thriller",
            "midnight",
            "candlelight",
        ),
        feeling="a dark and stormy night",
        outfit_occasion="casual autumn evening walk",
        slots=("top", "bottom", "outerwear", "shoes"),
        queries=(
            ("top", "black turtleneck sweater"),
            ("bottom", "black trousers"),
            ("outerwear", "dark long coat"),
            ("shoes", "black ankle boots"),
        ),
        books=(
            BookSearch(genres=("Mystery",), mood="Dark", min_rating=3.9),
            BookSearch(genres=("Mystery",), min_rating=4.0),
        ),
        drink_words=(
            "bitters",
            "absinthe",
            "coffee",
            "dark",
            "black",
            "whiskey",
            "bourbon",
            "rye",
            "scotch",
            "blackberry",
            "old-fashioned glass",
        ),
        drink_feeling="dark and bitter",
    ),
    Theme(
        id="thoughtful",
        label="Thoughtful",
        icon="psychology",
        words=(
            "book club",
            "reading group",
            "book group",
            "discussion",
            "literary",
            "thoughtful",
            "salon",
            "debate",
            "philosophy",
            "quiet",
            "reading",
            "read",
        ),
        feeling="an evening of good conversation",
        outfit_occasion="casual smart weekend",
        slots=("top", "bottom", "shoes"),
        queries=(
            ("top", "smart casual blouse"),
            ("bottom", "tailored trousers"),
            ("shoes", "classic loafers"),
        ),
        men_queries=(("top", "smart casual shirt"), ("bottom", "chinos")),
        books=(
            BookSearch(mood="Thought-provoking", min_rating=4.2),
            BookSearch(genres=("Literary fiction",), min_rating=4.0),
        ),
        drink_words=(
            "whiskey",
            "scotch",
            "tea",
            "vermouth",
            "sherry",
            "port",
            "bitters",
            "wine",
            "coffee",
        ),
        drink_feeling="to sip slowly",
    ),
    Theme(
        id="adventurous",
        label="Adventurous",
        icon="explore",
        words=(
            "adventure",
            "adventurous",
            "trip",
            "travel",
            "camping",
            "hike",
            "hiking",
            "road trip",
            "explore",
            "exploring",
            "campfire",
            "mountain",
            "journey",
        ),
        feeling="an evening with a sense of adventure",
        outfit_occasion="casual autumn weekend trip",
        slots=("top", "bottom", "outerwear", "shoes"),
        queries=(
            ("top", "utility shirt"),
            ("bottom", "cargo trousers"),
            ("outerwear", "rain jacket"),
            ("shoes", "sturdy boots"),
        ),
        books=(
            BookSearch(mood="Adventurous", min_rating=4.2, exclude_genres=("Young adult",)),
            BookSearch(genres=("Adventure",), min_rating=4.0),
        ),
        drink_words=(
            "rum",
            "ginger",
            "pineapple",
            "tequila",
            "coconut",
            "lime",
            "spiced",
            "dark rum",
        ),
        drink_feeling="bold and spiced",
    ),
    Theme(
        id="playful",
        label="Playful",
        icon="celebration",
        words=(
            "game night",
            "games",
            "board games",
            "friends",
            "girls night",
            "girls' night",
            "boys night",
            "boys' night",
            "baby shower",
            "kids party",
            "kids' party",
            "comedy",
            "laugh",
            "laughs",
            "fun",
            "playful",
            "karaoke",
            "quiz",
            "silly",
        ),
        feeling="an evening of laughs",
        outfit_occasion="casual weekend with friends",
        slots=("top", "bottom", "shoes", "accessory"),
        queries=(
            ("top", "colourful printed t-shirt"),
            ("bottom", "relaxed jeans"),
            ("shoes", "colourful sneakers"),
            ("accessory", "fun earrings"),
        ),
        men_queries=(("accessory", "cap"),),
        books=(
            BookSearch(mood="Funny", min_rating=4.0, exclude_genres=("Graphic novels",)),
            BookSearch(genres=("Humour",)),
        ),
        drink_words=(
            "fruit",
            "grenadine",
            "punch",
            "cherry",
            "blue curacao",
            "juice",
            "peach",
            "strawberry",
            "watermelon",
        ),
        drink_feeling="fruity and fun",
    ),
)
THEMES_BY_ID: dict[str, Theme] = {theme.id: theme for theme in THEMES}
# Tried after a theme's own searches, so an evening always has a well-rated book.
FALLBACK_BOOKS = BookSearch(min_rating=4.0)
# An evening with kids reads a well-loved children's book first.
KIDS_BOOKS = BookSearch(genres=("Children's",), min_rating=4.0, for_children=True)
# With no theme word in the occasion or mood, an evening is planned cosy.
DEFAULT_THEME = THEMES_BY_ID["cosy"]


# Occasions that are never romantic or glamorous, whatever else they say: with kids, with
# family, or for work. Each has a theme to fall back on when nothing else names one.
Guard = Literal["kids", "family", "work"]
GUARDS: dict[Guard, tuple[str, ...]] = {
    "kids": (
        "kids",
        "kid",
        "kids'",
        "kiddies",
        "children",
        "children's",
        "childrens",
        "child",
        "toddler",
        "toddlers",
        "little ones",
        "family-friendly",
        "family friendly",
        "sleepover",
        "playdate",
    ),
    "family": (
        "family",
        "families",
        "parents",
        "parent",
        "mum",
        "mom",
        "mother",
        "dad",
        "father",
        "in-laws",
        "in laws",
        "grandparents",
        "grandma",
        "grandpa",
        "granny",
        "relatives",
        "baby shower",
        "christening",
        "baptism",
    ),
    "work": (
        "work",
        "business",
        "client",
        "clients",
        "colleague",
        "colleagues",
        "coworkers",
        "co-workers",
        "office",
        "team",
        "networking",
        "conference",
        "boss",
        "meeting",
    ),
}
GUARDED_THEMES: frozenset[str] = frozenset({"romantic", "glamorous"})
GUARD_FALLBACK: dict[Guard, ThemeId] = {
    "kids": "playful",
    "family": "thoughtful",
    "work": "thoughtful",
}
GUARD_LABELS: dict[Guard, str] = {
    "kids": "an evening with kids",
    "family": "a family occasion",
    "work": "a work occasion",
}


@dataclass(frozen=True)
class ThemeMatch:
    theme: Theme
    # The words that chose it, as written ("rainy", "Sunday"); empty for the default.
    words: tuple[str, ...]
    source: Literal["mood", "occasion", "guard", "default"]
    # Why romance and glamour are off the table ("kids", "family", "work"), if they are.
    guard: Guard | None = None

    def evidence(self, occasion: str) -> str:
        """Why this theme, in plain words ("you mentioned rainy and Sunday"); it reads after
        the theme's label: "Cosy: you mentioned rainy and Sunday"."""
        if self.source == "mood" and self.words:
            return f"you asked for a {self.words[0].lower()} mood"
        if self.source == "guard" and self.guard is not None:
            said = and_words(self.words[:2])
            return f"{GUARD_LABELS[self.guard]} (you mentioned {said})"
        if not self.words:
            return "the occasion names no theme"
        return f"you mentioned {and_words(self.words[:3])}"


def and_words(words: Sequence[str]) -> str:
    """The words as a list in a sentence ("a, b and c")."""
    words = list(words)
    return ", ".join(words[:-1]) + " and " + words[-1] if len(words) > 1 else "".join(words)


def _pattern(words: Iterable[str]) -> re.Pattern[str]:
    return re.compile(
        r"(?<![\w'])("
        + "|".join(map(re.escape, sorted(words, key=len, reverse=True)))
        + r")(?![\w'])",
        re.IGNORECASE,
    )


_PATTERNS = {theme.id: _pattern(theme.words) for theme in THEMES}
_GUARD_PATTERNS = {guard: _pattern(words) for guard, words in GUARDS.items()}
# "not a date", "no kids tonight", "without alcohol is boring": a mention that says the
# opposite. Checked on the words just before a match, and on what follows it.
_NEGATED_BEFORE = re.compile(
    r"(?:\b(?:not|no|never|without|nothing|hate|hates|skip|isn't|isnt|aren't|wasn't|"
    r"don't|dont|doesn't|won't)\b|\bnot\s+(?:really|very|too)\b)"
    r"(?:\s+(?:a|an|the|any|really|very|so|too|being|into|for))?\s*[\w'-]*\s*$",
    re.IGNORECASE,
)
_NEGATED_AFTER = re.compile(
    r"^[\s,-]*(?:is|are|'s|feels?|sounds?|seems?)?\s*(?:so\s+|too\s+|really\s+)?"
    r"(?:boring|lame|dull|overrated|no fun|not (?:for me|fun|happening|my thing)|sucks?)\b",
    re.IGNORECASE,
)
NEGATION_WINDOW = 24

# "I don't drink", "she isn't drinking", but not "I don't drink much" or "don't drink coffee":
# one drink ruled out (unless alcohol is too), or a habit, is no request.
_ONE_DRINK = (
    r"(?:(?:red|white|sparkling|any|hot|strong|black|cheap|warm|bad)\s+)?(?:wine|beer|cider|gin|vodka|rum|"
    r"whiske?y|scotch|bourbon|tequila|brandy|champagne|prosecco|coffee|espresso|tea|caffeine|"
    r"milk|soda|juice|water|ros[eé])"
)
_NOT_DRINKING = (
    r"(?:(?:don't|dont|do not|doesn't|doesnt|does not|can't|cant|cannot|can not|never|"
    r"mustn't|must not|shouldn't|should not|not allowed to)\s+drink|"
    r"(?:not|isn't|isnt|aren't|arent|no longer|stopped|quit|given up|gave up)\s+drinking)"
    r"(?!\s+(?:much|a lot|a ton|too much|that much|enough|often|alone|fast|before|"
    rf"{_ONE_DRINK}(?!\s*(?:,|or|and|nor)\s*{_ONE_DRINK}))\b"
    r"(?![^.;!?]*\balcohol\b))|non-?drinkers?|"
    r"(?:won't|wont|will not) be drinking|"
    r"(?:nobody|no one|no-one|none of us) (?:drinks?|is drinking)|"
    r"(?:can't|cant|cannot|don't|dont|do not|doesn't|doesnt|does not|won't|mustn't|shouldn't) "
    r"(?:have|want|like|touch|serve|need|consume) (?:any )?alcohol|"
    r"not (?:a|much of a) drinker|"
    r"(?:gave|given|giving) up (?:alcohol|drinking)|(?:quit|off|avoid|avoiding) alcohol"
)
# Words that ask for an alcohol-free evening, and those that make one alcohol-free for
# safety (a pregnancy, breastfeeding, recovery, a driver, anyone under 18). They decide the
# drink only (`planner.alcohol_free_in`): they never choose or change the theme, nor count as
# a guard (`drink_words_removed`).
_ALCOHOL_FREE = (
    r"alcohol[- ]free|no alcohol|no booze|non[- ]?alcoholic|sober|mocktails?|dry january|"
    r"without alcohol|"
    rf"teetotal|teetotall?er|booze[- ]free|zero[- ]proof|{_NOT_DRINKING}"
)
ALCOHOL_FREE_WORDS = re.compile(rf"(?<![\w'])({_ALCOHOL_FREE})(?![\w'])", re.IGNORECASE)
_EXPECTING = r"expecting(?!\s+(?:guests|friends|company|people|visitors|rain|snow|a crowd))"
_DRIVER = (
    r"designated drivers?|driving|(?:i'm|i am|i'll be|i will be) the driver|"
    r"(?:i'll|i will|i have to|i need to|i've got to|i must|i'm going to|i am going to) drive"
)
# Where a clause ends or goes on without an object: "I'm nursing, so no wine" is about a baby,
# "I'm nursing a cold" is not.
_CLAUSE_END = r"(?=\s*(?:$|[.,;!?)](?!\d)|(?:and|so|but|now|today|tonight|next|this)\b))"
_NURSING = (
    r"(?<!stopped )(?<!finished )(?<!done )breast[- ]?feed(?:s|ing)?|"
    r"nursing (?:mothers?|mums?|moms?)|"
    r"nursing (?:(?:my|our|her|a|the) )?(?:newborn|baby|infant|twins|son|daughter|little one)|"
    rf"(?:i'm|i am|she's|she is|still) nursing{_CLAUSE_END}"
)
_RECOVERY = (
    r"recovering (?:alcoholics?|addicts?)|recovering from (?:alcoholism|addiction)|"
    r"(?:former|ex)[- ]alcoholics?|alcoholism|alcoholics anonymous|(?:in|at|from) aa|"
    r"aa meetings?|(?:of|my|our|his|her|their) sobriety|"
    rf"(?:an|recovered) alcoholic{_CLAUSE_END}|"
    # "in recovery from knee surgery" is not about alcohol.
    r"in recovery(?!\s+(?:mode|from (?!alcohol|addiction|drink|drugs)))"
)
# An age from 1 to 17, in digits or words.
_MINOR_DIGITS = r"(?:1[0-7]|[1-9])"
# After "I'm 16": what makes the number a count, a time or a measure ("I'm 5 minutes away").
_NOT_AN_AGE = (
    r"(?!\d|[.,:]\d|\s*(?:%|€|£|\$|years?|yrs?|months?|weeks?|days?|hours?|hrs?|min(?:ute)?s?|"
    r"seconds?|am|pm|o'clock|km|kms|miles?|blocks?|stops?|doors?|feet|foot|ft|cm|kg|stone|"
    r"pounds?|euros?|dollars?|points?|drinks?|glasses|people|guests|of|out|for|times|episodes?|"
    r"chapters?|pages?|books?|seasons?|levels?|rounds?|songs?|films?|movies?)(?!\w)|"
    # "I'm 12 recipes into it": something counted.
    r"\s+\w+\s+(?:into|away|behind|ahead|deep|left)(?!\w))"
)
_MINOR = (
    rf"(?:{_MINOR_DIGITS}|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
    r"fourteen|fifteen|sixteen|seventeen)"
)
_MINOR_ORDINAL = (
    r"(?:1st|2nd|3rd|[4-9]th|1[0-7]th|first|second|third|fourth|fifth|sixth|seventh|eighth|"
    r"ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth)"
)
_RELATIVE = (
    r"(?:(?:grand|step)?(?:sons?|daughters?|child|children|kids?)|nieces?|nephews?|brothers?|"
    r"sisters?|cousins?|twins|triplets|boys?|girls?|girlfriend|boyfriend|friends?|date|"
    r"students?|classmates?)"
)
_CHILD = rf"(?:my|our|his|her|their|the) (?:[\w']+ )?{_RELATIVE}"
# Who an age belongs to: "I'm", "im", "I am", "he's", "hes", "my son is", "my son's", "my
# daughter Emma is", "my twins are"; then "still", "only", "almost"…
_PERSON_IS = (
    r"(?:i'?m|i am|i'?ll be|i will be|he'?s|he is|she'?s|she is|(?:he|she)(?:'ll| will) be|"
    rf"who'?s|who is|{_CHILD}(?: (?!is\b|are\b)[\w-]+)?(?:'s| is| are)|"
    r"(?:we're|we are|they're|they are) (?:both|all))"
    r"(?: (?:only|just|almost|nearly|still|currently|actually|really|literally|now|also|barely|"
    r"about to be|going to be)){0,2}"
)
# "we're 8" and "they're 12" are usually a head count; from 13 to 17 it may be an age.
_WE_ARE = r"(?:(?:we're|we are|they're|theyre|they are)(?: (?:only|just|still))?)"
_MINOR_TEEN_WORD = r"(?:thirteen|fourteen|fifteen|sixteen|seventeen)"
# "16 year old", "8-year-olds", "5yo", "aged 14", "turning 16", "I'm 16", "my son is 12". The
# ages of whiskies, dogs and marriages are taken out first (`_AGED_THING`).
_MINOR_AGE = (
    rf"{_MINOR}(?:\s*(?:-|to|and|or)\s*\d{{1,2}})?[\s-]*"
    r"(?:(?:years?|yrs?)[\s-]*(?:olds?|of age)|y[/.]?o)(?:'s)?|"
    rf"(?<!ice )age:? {_MINOR_DIGITS}(?!\d)|"
    rf"(?:(?<!ice )(?:aged?|ages) (?:of )?|under the age of ){_MINOR}"
    r"(?!\s*(?:years?|yrs?|months?)\b(?! old))|"
    rf"(?:turn(?:s|ed|ing)?|{_PERSON_IS}) "
    rf"(?:{_MINOR}{_CLAUSE_END}|(?:{_MINOR_DIGITS}|{_MINOR_TEEN_WORD}){_NOT_AN_AGE})|"
    rf"{_WE_ARE} (?:1[3-7]|{_MINOR_TEEN_WORD})(?:{_CLAUSE_END}|(?= (?:and|or) 1\d(?!\d)))|"
    rf"{_CHILD}(?:, | \(){_MINOR}{_CLAUSE_END}"
)
_UNDERAGE = (
    r"under-?\s?age|minors(?! league)|(?:i'?m|i am|he'?s|she'?s|is) a minor(?!\s+\w)|"
    r"friends and i are 1[3-7](?!\d)|(?:nearly|almost|not (?:yet|quite)) (?:18|eighteen)|"
    r"(?:i|he|she|who) turns? (?:18|eighteen) (?:next|in|soon)|"
    r"(?:too young|not old enough) to drink|"
    r"under (?:the )?(?:legal )?drinking age|(?:not|isn't|aren't) (?:18|21) yet|"
    r"under(?:[- ]?18s?| the age of 18)(?!\s*(?:€|£|\$|%|°|euros?|eur|pounds?|dollars?|degrees|"
    r"people|guests|minutes))"
)
_MINORS = (
    r"(?:pre-?)?teen(?:s|aged?|agers?)?(?:'s?)?"
    r"(?!\s+(?:years|mutant|drama|movies?|comed(?:y|ies)|wolf|romance|show|series|novel)\b"
    r"(?! night)|\s+are (?:away|out|asleep|gone|at)\b)|tweens?|"
    rf"(?:{_PERSON_IS}|{_WE_ARE}|still) in (?:(?:high|middle|elementary|primary|secondary) school|"
    r"(?:the )?(?:[1-9]|1[0-2])(?:st|nd|rd|th) grade)|"
    r"(?:[1-9]|1[0-2])(?:st|nd|rd|th)[- ]graders?|sixth[- ]form(?:ers?)?|"
    r"(?:freshman|freshmen|sophomores?|juniors?|seniors?) in high school|"
    r"babysitting|(?:youth|scout|girl guides?|brownies?) (?:group|troop|camp|pack)|"
    r"(?:high|middle|elementary|primary|secondary)[- ]schoolers?|"
    r"school(?:children|kids|girls?|boys?)|"
    r"(?:high|middle|elementary|primary|secondary) school (?:students?|pupils?|kids)"
)
# Occasions of minors also name the evening ("birthday", "party"), so themes still read them.
_SCHOOL_EVENT = r"(?:graduation|prom|dance|disco|party|formal|leavers)"
_NOT_A_PERSON = "".join(
    rf"(?<!{owner}'s )"
    for owner in ("company", "firm", "shop", "bar", "pub", "brewery", "club", "dog", "cat")
)
_MINOR_OCCASION = (
    rf"{_NOT_A_PERSON}{_MINOR_ORDINAL} (?:birthday|bday|b-day)"
    # "my first birthday in Paris" counts birthdays, unless it is someone's: "our son's first".
    r"(?:(?<=first birthday)(?!\s+(?:in|since|as|without|after|with|together|here|abroad|away)\b)|"
    r"(?<=s first birthday)|(?<!first birthday))|"
    r"sweet (?:sixteen|16)|(?:bar|bat|b'nai) mitzvahs?|"
    r"(?<!old )(?<!old-)school (?:disco|dance|prom|formal|leavers)|"
    r"homecoming dance|year (?:[1-9]|1[0-3]) leavers|"
    rf"(?:high|middle|elementary|primary|secondary) school {_SCHOOL_EVENT}(?!\s+reunion)|"
    r"(?<!adult )(?<!0s )prom(?: night)?(?![- ]themed)|quincea[nñ]era"
)
_SAFETY = (
    rf"pregnant|pregnancy|postpartum|months along|{_EXPECTING}|{_NURSING}|{_RECOVERY}|{_DRIVER}|"
    rf"{_MINOR_AGE}|{_UNDERAGE}|{_MINORS}"
)
SAFETY_WORDS = re.compile(
    rf"(?<![\w'])(baby shower|{_MINOR_OCCASION}|{_SAFETY})(?![\w'])", re.IGNORECASE
)
# The same words without the occasions ("baby shower", "16th birthday"), which name an evening
# as well as a reason to keep the drink alcohol-free.
_DRINK_ONLY = re.compile(rf"(?<![\w'])(?:{_ALCOHOL_FREE}|{_SAFETY})(?![\w'])", re.IGNORECASE)
_AGE_SAID = re.compile(rf"(?<![\w']){_MINOR}(?!\d|teen)", re.IGNORECASE)
_OWN_SUBJECT = re.compile(r"(?:i|he|she)(?:'| )", re.IGNORECASE)
_MINOR_AGE_ONLY = re.compile(_MINOR_AGE, re.IGNORECASE)
# The age of a thing, never of a guest: "18 year old whisky", "a 12-year-old Macallan", "rum
# aged 12 years", "our 10 year old dog", "the Scotch is 16 years old".
_AGED_DRINK = (
    r"(?:whiske?y|whiskies|scotch|bourbon|rye|rum|malt|brandy|cognac|armagnac|calvados|tequila|"
    r"mezcal|port|sherry|madeira|wine|champagne|macallan|lagavulin|talisker|ardbeg|laphroaig|"
    r"bowmore|oban|balvenie|springbank|yamazaki|hibiki|redbreast|glen(?:fiddich|livet|morangie|dronach|farclas)|"
    r"highland park)"
)
_THING = (
    rf"(?:{_AGED_DRINK}|cheddar|cheese|balsamic|dog|puppy|cat|kitten|marriage|relationship|"
    r"friendship|tradition|company|business)"
)
_THING_WORD = (
    r"(?:single|double|blended|islay|speyside|highland|japanese|irish|scottish|scotch|bottle of|"
    r"glass of|aged|dark|tawny|peated|cask|strength|vintage|rescue)"
)
_YEARS = r"\d{1,3}(?:\s*(?:-|to|or)\s*\d{1,3})?[\s-]*(?:years?|yrs?)"
_AGED_THING = re.compile(
    rf"(?<![\w'])(?:{_YEARS}[\s-]*olds?|\d{{1,2}}\s?y/?o)\s+(?:{_THING_WORD}\s+){{0,2}}{_THING}s?"
    r"(?![\w-]|\s+(?:lovers?|fans?))|"
    rf"(?<![\w']){_THING}(?:,?\s+(?:is|was|that's|that is|which is|aged))+\s+{_YEARS}"
    rf"(?:[\s-]*old)?(?!\w)|(?<![\w']){_AGED_DRINK}\s+aged\s+\d{{1,3}}(?!\w)",
    re.IGNORECASE,
)
# Where the car goes is not the evening's mood or a work occasion: "driving us home",
# "drive back", "I'm driving to work tomorrow".
_DRIVE_HOME = re.compile(
    r"(?<![\w'])(driv(?:e|es|ing)|drove)\b((?:\s+[\w']+){0,3}?)\s+"
    r"(?:home|back|(?:to|from) (?:work|the office))(?![\w'])",
    re.IGNORECASE,
)
# What a removed word leaves behind: a clause break, so no negation reaches across it.
_GAP = " ; "


def drink_words_removed(text: str) -> str:
    """`text` without the words that only decide the drink: a driver (and where the car
    goes), a pregnancy, an alcohol-free or sober evening. Themes and guards are read from
    this, so "Date night, I'm driving us home" stays romantic, and "without alcohol" never
    negates the theme word after it."""
    text = text.replace("\u2019", "'")
    text = _DRIVE_HOME.sub(lambda m: f"{_GAP}{m.group(2).strip()}{_GAP}", text)
    return _DRINK_ONLY.sub(_GAP, text)


def safety_words(text: str) -> tuple[str, ...]:
    """What `text` says that makes an evening alcohol-free for safety, as a reason names it:
    "pregnant", "16th birthday", "a 16-year-old" (for "I'm 16" and "my 16 year old")."""
    text = _AGED_THING.sub(_GAP, text.replace("\u2019", "'"))
    return tuple(
        dict.fromkeys(
            _said(m.group(1))
            for m in SAFETY_WORDS.finditer(text)
            # "Don't worry, I'm 16" negates the worry, not the age.
            if _OWN_SUBJECT.match(m.group(1)) or not negated(text, m.start(), m.end())
        )
    )


def _said(words: str) -> str:
    words = words.lower()
    if _MINOR_AGE_ONLY.fullmatch(words) and (age := _AGE_SAID.search(words)):
        article = "an" if age[0] in ("8", "11", "eight", "eleven") else "a"
        return f"{article} {age[0]}-year-old"
    if words.endswith(" nursing"):
        return "nursing"
    return words.removesuffix("'s").rstrip("'")


def negated(text: str, start: int, end: int) -> bool:
    """Whether the mention at text[start:end] is negated ("not a date", "no kids",
    "alcohol-free is boring")."""
    before = text[max(0, start - NEGATION_WINDOW) : start]
    return bool(_NEGATED_BEFORE.search(before) or _NEGATED_AFTER.match(text[end:]))


def mentions(pattern: re.Pattern[str], text: str) -> tuple[str, ...]:
    """The distinct words `pattern` finds in `text` that are not negated, as written (a
    typographic apostrophe counts as a plain one)."""
    text = text.replace("\u2019", "'")
    return tuple(
        dict.fromkeys(
            m.group(1) for m in pattern.finditer(text) if not negated(text, m.start(), m.end())
        )
    )


def guard_in(text: str) -> tuple[Guard, tuple[str, ...]] | None:
    """The first guard `text` mentions (kids before family before work), with its words.
    Words that only decide the drink are not read (`drink_words_removed`)."""
    text = drink_words_removed(text)
    for guard, pattern in _GUARD_PATTERNS.items():
        if words := mentions(pattern, text):
            return guard, words
    return None


def _matches(
    text: str, blocked: frozenset[str] = frozenset()
) -> list[tuple[Theme, tuple[str, ...]]]:
    """Themes whose words `text` uses (negated mentions aside), most words first (ties in
    table order); `blocked` themes never match."""
    found = []
    for position, theme in enumerate(THEMES):
        if theme.id in blocked:
            continue
        if words := mentions(_PATTERNS[theme.id], text):
            found.append((len(words), position, theme, words))
    found.sort(key=lambda item: (-item[0], item[1]))
    return [(theme, words) for _, _, theme, words in found]


def detect_theme(occasion: str, mood: str | None = None) -> ThemeMatch:
    """The theme of an evening: a mood that names one wins, then the occasion's words (the
    theme with most matching words, ties in table order), else the cosy default.

    An occasion with kids, with family or for work (`GUARDS`) is never romantic or
    glamorous, even when it says "dinner", "party" or "birthday", or the mood asks for it:
    its other words decide, else the guard's own theme (`GUARD_FALLBACK`).

    Words that only decide the drink ("I'm driving", "pregnant", "sober", "alcohol-free")
    never choose or change the theme: they are removed first (`drink_words_removed`).
    """
    occasion = drink_words_removed(occasion)
    mood = drink_words_removed(mood) if mood else mood
    found_guard = guard_in(f"{occasion} {mood or ''}")
    guard, guard_words = found_guard if found_guard else (None, ())
    blocked = GUARDED_THEMES if guard else frozenset()
    if mood and (found := _matches(mood, blocked)):
        return ThemeMatch(found[0][0], found[0][1], "mood", guard)
    if mood and (theme := THEMES_BY_ID.get(mood.strip().casefold())) and theme.id not in blocked:
        return ThemeMatch(theme, (mood.strip(),), "mood", guard)
    if found := _matches(occasion, blocked):
        return ThemeMatch(found[0][0], found[0][1], "occasion", guard)
    if guard is not None:
        return ThemeMatch(THEMES_BY_ID[GUARD_FALLBACK[guard]], guard_words, "guard", guard)
    return ThemeMatch(DEFAULT_THEME, (), "default")
