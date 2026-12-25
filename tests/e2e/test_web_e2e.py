"""The React app (web/) end to end: the real API serving the built app, the scripted LLM and
Chromium. Covers the landing on Plan my evening, a plan and a swap, a fashion chat turn with
its step trace and grounding badge, an approval narrowed before approving, a book's drink
pairing, and the browse pages: the fashion feed and its strategies, description and photo
search, product connections, model quality, recipe search, "What can I make?", book search,
"Because you liked…", browse by mood, the reading list's cocktail and the Compare dialogs.
Screenshots go to the artifacts folder as `web-*.png`.

The API serves `web/dist` itself (`curio.app.web`), so this reuses the session's API. The
build is made with `npm run build` when `web/dist` is missing and `web/node_modules` exists;
otherwise these tests skip.
"""

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.conftest import DATA_DIR, results, type_to_pick

BOOKS_READY = (DATA_DIR / "books.parquet").exists() and (DATA_DIR / "cocktails.parquet").exists()


@pytest.mark.fashion
@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_a_visit_lands_on_plan_my_evening(web):
    web.open("/")
    expect(web.page).to_have_url(re.compile(r"/evening$"))
    expect(web.page.get_by_role("heading", name="Plan my evening", level=1)).to_be_visible()
    switch = web.page.get_by_role("navigation", name="Catalog")
    for label in ("Fashion", "Cocktails", "Books", "Evening"):
        expect(switch.get_by_role("link", name=label)).to_be_visible()
    expect(switch.get_by_role("link", name="Evening")).to_have_attribute("aria-current", "page")
    expect(
        web.page.get_by_text("Pick an occasion above, or describe your own", exact=False)
    ).to_be_visible()
    web.shot("01-landing")
    # The switch opens each domain on its main page, with the domain's pages beside its chat.
    for label, path, heading in (
        ("Books", "/reading", "Books"),
        ("Cocktails", "/drinks", "Cocktails"),
        ("Fashion", "/fashion", "For you"),
    ):
        switch.get_by_role("link", name=label).click()
        expect(web.page).to_have_url(re.compile(rf"{path}$"))
        expect(web.page.get_by_role("heading", name=heading, level=1)).to_be_visible()
        pages = web.page.get_by_role("navigation", name=f"{label} pages")
        expect(pages.get_by_role("link", name="Ask Curio")).to_be_visible()
    # A deep link opens its page, also after a reload (the API's SPA fallback).
    web.open("/ask/cocktails")
    expect(web.page.get_by_role("heading", name="Ask Curio about cocktails")).to_be_visible()
    for path, heading in (
        ("/reading/moods", "Books"),
        ("/drinks/pantry", "Cocktails"),
        ("/fashion/quality", "Model quality"),
    ):
        web.open(path)
        web.page.reload()
        expect(web.page.get_by_role("heading", name=heading, level=1)).to_be_visible()


@pytest.mark.fashion
@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_plan_an_evening_swap_the_book_and_save_it(web):
    web.open("/evening")
    web.page.get_by_role("button", name="Rainy Sunday in", exact=True).click()
    web.page.get_by_role("button", name="Plan my evening").click()
    plan = web.page.get_by_test_id("evening-plan")
    expect(plan).to_be_visible(timeout=120_000)
    expect(plan.get_by_text("Why it works")).to_be_visible()
    for part in ("outfit", "book", "drink"):
        expect(web.page.get_by_test_id(f"evening-{part}")).to_be_visible()
    assert web.page.get_by_test_id("evening-outfit").locator("[data-slot]").count() >= 2
    book = web.page.get_by_test_id("evening-book")
    title = book.locator("p").first.inner_text()
    web.shot("02-evening-plan", full_page=True)

    with web.page.expect_response(lambda r: r.url.endswith("/evening/swap")) as swap:
        book.get_by_role("button", name="Another book").click()
    assert swap.value.ok
    expect(book.locator("p").first).not_to_have_text(title, timeout=30_000)
    web.shot("03-evening-swapped-book", full_page=True)

    web.page.get_by_role("button", name="Save evening").click()
    dialog = web.page.get_by_role("dialog", name="Save this evening?")
    expect(dialog).to_be_visible()
    ticks = dialog.get_by_role("checkbox")
    count = ticks.count()
    assert count >= 3
    ticks.first.uncheck()  # narrow: leave the first piece out
    web.shot("04-evening-save")
    dialog.get_by_role("button", name="Save").click()
    expect(dialog).to_be_hidden()
    session = web.session()
    saved = (
        len(session["shortlist"]) + len(session["readingList"]) + len(session["cocktailShortlist"])
    )
    assert saved == count - 1
    assert len(session["readingList"]) == 1 and len(session["cocktailShortlist"]) == 1


@pytest.mark.fashion
def test_fashion_chat_streams_its_steps_and_is_verified(web):
    web.open("/ask/fashion")
    expect(web.page.get_by_role("heading", name="Ask Curio about fashion")).to_be_visible()
    box = web.page.get_by_label("Message Curio")
    box.fill("Black trousers under €30")
    box.press("Enter")
    # The live trace appears while the turn streams.
    expect(web.page.get_by_test_id("running-turn")).to_be_visible(timeout=30_000)
    turn = web.page.get_by_test_id("assistant-turn").last
    expect(turn).to_be_visible(timeout=120_000)
    badge = turn.get_by_test_id("grounding-badge")
    expect(badge).to_have_text(re.compile(r"^\d+ facts from the catalog$"))
    expect(turn).to_contain_text("€")
    expect(turn).not_to_contain_text(re.compile(r"\{\w+:"))
    trace = turn.get_by_role("button", name=re.compile(r"How Curio worked · \d+ actions? · "))
    trace.click()
    for label in ("Plan", "Search catalog", "Grounding check"):
        expect(turn.get_by_text(label, exact=True)).to_be_visible()
    cards = turn.get_by_test_id("product-card")
    assert cards.count() >= 3
    prices = [
        float(m.group(1)) for t in cards.all_inner_texts() if (m := re.search(r"€([\d.]+)", t))
    ]
    assert len(prices) >= 3 and max(prices) <= 30
    web.shot("05-fashion-trace", full_page=True)
    # The request carried no domain: fashion requests look as they always did.
    assert web.chat_bodies[0]["message"] == "Black trousers under €30"
    assert "domain" not in web.chat_bodies[0]


@pytest.mark.fashion
def test_fashion_approval_narrowed_before_approving(web):
    web.open("/ask/fashion")
    web.send("Red dress")
    web.send("Save the first two")
    drawer = web.page.get_by_test_id("approval-drawer")
    expect(drawer.get_by_role("heading", name="Needs your approval")).to_be_visible()
    ticks = drawer.get_by_role("checkbox")
    expect(ticks).to_have_count(2)
    kept = drawer.locator("label").first.inner_text()
    ticks.last.uncheck()
    web.shot("06-approval-narrowed")
    drawer.get_by_role("button", name="Approve").click()
    expect(drawer).to_be_hidden(timeout=120_000)
    panel = web.page.get_by_test_id("session-panel")
    expect(panel.get_by_role("heading", name=re.compile(r"Shortlist · 1"))).to_be_visible()
    expect(web.page.get_by_text(re.compile(r"^Approved without: "))).to_be_visible()
    decision = web.chat_bodies[-1]["decision"]
    assert decision["approved"] is True
    proposed = decision["action"]["args"]["product_ids"]
    assert decision["edited_args"] == {"product_ids": proposed[:1]}
    session = web.session()
    assert [p["product_id"] for p in session["shortlist"]] == proposed[:1]
    assert session["shortlist"][0]["display_name"] in kept
    web.shot("07-approval-applied", full_page=True)


@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_pair_a_drink_with_a_book(web):
    web.open("/ask/books")
    web.send("Fantasy like The Name of the Wind")
    turn = web.page.get_by_test_id("assistant-turn").last
    expect(turn.get_by_test_id("grounding-badge")).to_be_visible()
    turn.get_by_test_id("book-card").first.get_by_role("button").first.click()
    dialog = web.page.get_by_role("dialog")
    expect(dialog.get_by_role("heading", level=2)).to_be_visible()
    expect(dialog.get_by_text("Readers also liked")).to_be_visible()
    dialog.get_by_role("button", name="Pair a drink").click()
    drinks = dialog.get_by_test_id("pairing-drink")
    expect(drinks.first).to_be_visible(timeout=60_000)
    web.shot("08-book-pairing")
    dialog.get_by_role("switch", name="Alcohol-free only").check()
    expect(dialog.get_by_text("Alcoholic", exact=True)).to_have_count(0, timeout=30_000)
    expect(drinks.first.get_by_text("Alcohol-free", exact=True)).to_be_visible()
    # A drink's recipe opens from the pairing, with a way back to the book.
    drinks.first.get_by_role("button", name=re.compile(r"^Open the .+ recipe$")).click()
    expect(dialog.get_by_role("heading", name="Ingredients")).to_be_visible()
    expect(dialog.get_by_text(re.compile("TheCocktailDB"))).to_be_visible()
    dialog.get_by_role("button", name="Back").click()
    expect(dialog.get_by_role("button", name="Pair a drink")).to_be_visible()
    web.page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    # The book agent pairs a drink too, with the same pairer.
    web.send("What should I drink with Dune?")
    turn = web.page.get_by_test_id("assistant-turn").last
    expect(turn.get_by_test_id("pairing-drink").first).to_be_visible()
    web.shot("09-book-chat-pairing", full_page=True)


@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_browser_back_closes_the_dialog_before_leaving_the_page(web_phone):
    page = web_phone.page
    web_phone.open("/drinks")
    page.get_by_role("navigation", name="Catalog").get_by_role("link", name="Books").click()
    page.get_by_role("button", name="Short classic novels").click()
    cards = results(web_phone, "Matching books").get_by_test_id("book-card")
    cards.first.get_by_role("button").first.click()
    dialog = page.get_by_role("dialog")
    save = dialog.get_by_role("button", name="Save to reading list")
    expect(save).to_be_in_viewport(ratio=1)
    web_phone.shot("13-phone-book-dialog")
    page.go_back()
    expect(dialog).to_be_hidden()
    expect(page).to_have_url(re.compile(r"/reading$"))

    # Closing it with the button leaves no extra step, also after opening a related book.
    cards.first.get_by_role("button").first.click()
    title = dialog.get_by_role("heading", level=2)
    first = title.inner_text()
    related = dialog.get_by_role("region").or_(dialog.locator("section")).locator("ul button")
    related.first.click()
    expect(title).not_to_have_text(first)
    dialog.get_by_role("button", name="Back").click()
    expect(title).to_have_text(first)
    dialog.get_by_role("button", name="Close").click()
    expect(dialog).to_be_hidden()
    page.go_back()
    expect(page).to_have_url(re.compile(r"/drinks$"))

    # "Ask Curio about it" goes to the chat, and Back returns to the page.
    page.go_forward()
    cards.first.get_by_role("button").first.click()
    dialog.get_by_role("button", name="Ask Curio about it").click()
    expect(page).to_have_url(re.compile(r"/ask/books$"))
    expect(dialog).to_be_hidden()
    expect(page.get_by_test_id("assistant-turn").last).to_be_visible(timeout=120_000)
    # Asked from a card in that chat, it adds no second entry for the chat.
    page.get_by_test_id("assistant-turn").last.get_by_test_id("book-card").first.get_by_role(
        "button"
    ).first.click()
    dialog.get_by_role("button", name="Ask Curio about it").click()
    expect(page.get_by_test_id("assistant-turn")).to_have_count(2, timeout=120_000)
    page.go_back()
    expect(page).to_have_url(re.compile(r"/reading$"))
    expect(dialog).to_be_hidden()


@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_phone_layouts_do_not_scroll_sideways(web_phone):
    for path, name in (
        ("/evening", "10-phone-evening"),
        ("/ask/fashion", "11-phone-fashion"),
        ("/fashion", "30-phone-for-you"),
        ("/fashion/discover", "31-phone-discover"),
        ("/fashion/connections", "32-phone-connections"),
        ("/fashion/quality", "33-phone-quality"),
        ("/drinks", "34-phone-cocktails"),
        ("/drinks/pantry", "35-phone-pantry"),
        ("/reading", "36-phone-books"),
        ("/reading/because", "37-phone-because"),
        ("/reading/moods", "38-phone-moods"),
    ):
        web_phone.open(path)
        expect(web_phone.page.get_by_role("navigation", name="Catalog")).to_be_visible()
        assert web_phone.no_horizontal_scroll(), path
        web_phone.shot(name)
    web_phone.open("/evening")
    web_phone.page.get_by_role("button", name="Book club", exact=True).click()
    web_phone.page.get_by_role("button", name="Plan my evening").click()
    expect(web_phone.page.get_by_test_id("evening-plan")).to_be_visible(timeout=120_000)
    assert web_phone.no_horizontal_scroll()
    web_phone.shot("12-phone-evening-plan", full_page=True)


# --- Browse pages ------------------------------------------------------------------------


@pytest.mark.fashion
def test_fashion_feed_switches_strategy_with_evidence(web):
    with web.page.expect_response(re.compile(r"/users/\d+/recommendations\?strategy=")) as first:
        web.open("/fashion")
    assert first.value.ok
    expect(web.page.get_by_role("heading", name="For you", level=1)).to_be_visible()
    shopper = web.page.get_by_role("combobox", name="Shopping history")
    expect(shopper).to_contain_text("#")
    feed = results(web, "Personalised ranking")
    expect(feed.get_by_test_id("product-card")).to_have_count(12)
    web.shot("20-for-you", full_page=True)

    with web.page.expect_response(re.compile(r"strategy=repeat")) as repeat:
        web.page.get_by_role("radio", name="Buy again").click()
    assert repeat.value.ok
    feed = results(web, "Buy again")
    card = feed.get_by_test_id("product-card").first
    expect(card).to_contain_text("Buy again: last purchased on")
    card.get_by_role("button", name="Why this pick").click()
    expect(card.get_by_text(re.compile(r"Ranking score: -?\d"))).to_be_visible()
    # Every other strategy fills the feed too.
    for strategy in ("Bought together with their items", "Purchase connections", "Visual style"):
        web.page.get_by_role("radio", name=strategy).click()
        expect(results(web, strategy).get_by_test_id("product-card")).to_have_count(12)
    web.shot("20b-for-you-visual-style", full_page=True)
    # The explanation, and Model quality linked from it (outside the navigation).
    web.page.get_by_role("button", name="How picks are chosen").click()
    web.page.get_by_role("link", name=re.compile("How each approach scores")).click()
    expect(web.page).to_have_url(re.compile(r"/fashion/quality$"))
    expect(web.page.get_by_role("heading", name="Model quality", level=1)).to_be_visible()
    expect(web.page.get_by_role("table")).to_contain_text("Buy again + best-sellers")
    expect(web.page.get_by_role("img", name=re.compile("MAP@12 by strategy"))).to_be_visible()
    web.shot("21-model-quality", full_page=True)


@pytest.mark.fashion
def test_describe_a_piece(web):
    web.open("/fashion/discover")
    with web.page.expect_request(lambda r: r.url.endswith("/search/text")) as request:
        web.page.get_by_role("button", name="white sneakers").click()
    assert request.value.post_data_json == {"query": "white sneakers", "top_k": 9, "section": None}
    found = results(web, "Matching pieces")
    cards = found.get_by_test_id("product-card")
    expect(cards).to_have_count(9)
    assert any("Sneakers" in text for text in cards.all_inner_texts())
    # A filter applies at once to the search on screen.
    with web.page.expect_request(lambda r: r.url.endswith("/search/text")) as request:
        web.page.get_by_label("Section").select_option("Menswear")
    assert request.value.post_data_json["section"] == "Menswear"
    expect(results(web, "Matching pieces").get_by_test_id("product-card").first).to_be_visible()
    web.shot("22-discover-text", full_page=True)


@pytest.mark.fashion
def test_search_with_an_example_photo(web):
    web.open("/fashion/discover")
    web.page.get_by_role("radio", name="Photo").click()
    examples = web.page.get_by_role("list", name="Example photos").get_by_role("button")
    expect(examples.first).to_be_visible()
    with web.page.expect_request(lambda r: "/search/image" in r.url) as request:
        examples.first.click()
    upload = request.value
    assert upload.method == "POST"
    assert upload.headers["content-type"].startswith("multipart/form-data; boundary=")
    found = results(web, "Visually similar pieces")
    expect(found.get_by_test_id("product-card")).to_have_count(9)
    expect(web.page.get_by_text("Your photo")).to_be_visible()
    web.shot("23-discover-photo", full_page=True)


@pytest.mark.fashion
def test_connections_graph_opens_a_product(web):
    web.open("/fashion/connections")
    nodes = web.page.get_by_test_id("graph-node")
    expect(nodes.first).to_be_visible(timeout=60_000)
    assert nodes.count() >= 3
    neighbor = web.page.locator('[data-testid="graph-node"][data-kind="product"]:not([data-focus])')
    expect(neighbor.first).to_be_visible()
    neighbor.first.hover()
    web.shot("24-connections")  # waits for the hover's transition to settle
    label = neighbor.first.get_attribute("aria-label") or ""
    name = label.split(" (")[0]
    with web.page.expect_response(re.compile(r"/products/\d+$")) as opened:
        neighbor.first.click()
    assert opened.value.ok
    dialog = web.page.get_by_role("dialog")
    expect(dialog.get_by_role("button", name="Save to shortlist")).to_be_visible()
    expect(dialog.get_by_role("heading", level=2)).to_be_visible()
    web.page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    # The related products follow the selected piece.
    expect(web.page.get_by_role("heading", name=f"Related products · {name}")).to_be_visible()
    web.page.get_by_role("button", name=re.compile(r"Relationships · \d+")).click()
    expect(web.page.get_by_role("table")).to_contain_text("Bought together")


@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_search_recipes_with_filters(web):
    web.open("/drinks")
    box = web.page.get_by_role("combobox", name="Must include")
    type_to_pick(web, box, "Lime")
    box.press("Enter")
    box.press("Escape")
    web.page.get_by_role("radio", name="Alcohol-free").click()
    with web.page.expect_request(lambda r: r.url.endswith("/cocktails/search")) as request:
        web.page.get_by_role("button", name="Something with rum and lime").click()
    body = request.value.post_data_json
    assert body["ingredients"] == ["Lime"] and body["alcohol"] == "non_alcoholic"
    found = results(web, "Matching drinks")
    cards = found.get_by_test_id("cocktail-card")
    expect(cards.first).to_be_visible()
    for text in cards.all_inner_texts():
        assert "Alcohol-free" in text
    web.shot("25-cocktail-search", full_page=True)


@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_what_can_i_make(web):
    web.open("/drinks/pantry")
    expect(web.page.get_by_text("Add at least one ingredient")).to_be_visible()
    box = web.page.get_by_role("combobox", name="Ingredients you have")
    for name in ("Gin", "Lime Juice", "Tonic Water"):
        type_to_pick(web, box, name)
        box.press("Enter")
    box.press("Escape")
    with web.page.expect_request(lambda r: r.url.endswith("/cocktails/pantry")) as request:
        web.page.get_by_role("radio", name="1", exact=True).click()
    assert request.value.post_data_json == {
        "ingredients": ["Gin", "Lime Juice", "Tonic Water"],
        "alcohol": "any",
        "max_missing": 1,
        "exclude_ingredients": [],
        "top_k": 9,
    }
    found = results(web, "Drinks from your ingredients")
    first = found.get_by_test_id("cocktail-card").first
    meter = first.get_by_role("meter")
    expect(meter).to_have_accessible_name(re.compile(r"You have \d of \d ingredients"))
    expect(first.get_by_role("list", name="Ingredients you have")).to_contain_text("Gin")
    web.shot("26-pantry", full_page=True)


@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_book_pages_and_the_reading_list_cocktail(web):
    web.open("/reading")
    expect(web.page.get_by_test_id("reading-list-pairing")).to_have_count(0)
    with web.page.expect_request(lambda r: r.url.endswith("/books/search")) as request:
        web.page.get_by_role("button", name="A cosy mystery").click()
    assert request.value.post_data_json["query"] == "A cosy mystery"
    found = results(web, "Matching books")
    expect(found.get_by_test_id("book-card")).to_have_count(12)
    found.get_by_role("button", name=re.compile("Save .* to your reading list")).first.click()

    # The reading list's cocktail appears once the list has a book.
    card = web.page.get_by_test_id("reading-list-pairing")
    expect(card.get_by_test_id("pairing-drink").first).to_be_visible(timeout=60_000)
    web.shot("27-books-search", full_page=True)

    # Because you liked…: starts from the reading list; add a title from the picker.
    web.page.get_by_role("link", name="Because you liked…").click()
    box = web.page.get_by_role("combobox", name="Books you loved")
    chosen = web.page.get_by_role("list", name="Chosen books you loved")
    expect(chosen.get_by_role("listitem")).to_have_count(1)
    type_to_pick(web, box, "The Hobbit")
    with web.page.expect_request(lambda r: r.url.endswith("/books/because")) as request:
        box.press("Enter")
    assert len(request.value.post_data_json["liked"]) == 2
    box.press("Escape")
    found = results(web, "Readers like you also loved")
    expect(found.get_by_test_id("book-card").first).to_be_visible()
    web.shot("28-because", full_page=True)

    # Browse by mood.
    web.page.get_by_role("link", name="Browse by mood").click()
    with web.page.expect_request(lambda r: r.url.endswith("/books/search")) as request:
        web.page.get_by_role("radio", name="Cosy").click()
    assert request.value.post_data_json["mood"] == "Cosy"
    found = results(web, "Cosy")
    expect(found.get_by_test_id("book-card").first).to_be_visible()
    web.shot("29-moods", full_page=True)


@pytest.mark.fashion
@pytest.mark.skipif(not BOOKS_READY, reason="Books or cocktails not prepared")
def test_compare_saved_pieces_and_drinks(web):
    web.open("/fashion")
    feed = results(web, "Personalised ranking")
    for _ in range(2):
        feed.get_by_role("button", name=re.compile("Save .* to your shortlist")).first.click()
    web.page.get_by_role("button", name=re.compile("^Your session")).click()
    sheet = web.page.get_by_role("dialog", name="Your session")
    expect(sheet.get_by_role("list", name="Saved pieces").get_by_role("listitem")).to_have_count(2)
    sheet.get_by_role("button", name="Compare").click()
    dialog = web.page.get_by_role("dialog")
    expect(dialog.get_by_role("heading", name="Compare pieces")).to_be_visible()
    expect(dialog.get_by_test_id("compare-piece")).to_have_count(2)
    expect(dialog.get_by_text("Lowest price").first).to_be_visible()
    web.shot("40-compare-pieces")
    web.page.keyboard.press("Escape")

    web.open("/drinks")
    web.page.get_by_role("button", name="Margarita").click()
    found = results(web, "Matching drinks")
    for _ in range(2):
        found.get_by_role("button", name=re.compile("Save .* to your shortlist")).first.click()
    web.page.get_by_role("button", name=re.compile("^Your session")).click()
    sheet = web.page.get_by_role("dialog", name="Your session")
    sheet.get_by_role("button", name="Compare").click()
    dialog = web.page.get_by_role("dialog")
    expect(dialog.get_by_role("heading", name="Compare drinks")).to_be_visible()
    expect(dialog.get_by_test_id("compare-drink")).to_have_count(2)
    web.shot("41-compare-drinks")
    # A drink opens from the comparison, with a way back.
    dialog.get_by_role("button", name=re.compile("^View ")).first.click()
    expect(dialog.get_by_role("heading", name="Ingredients")).to_be_visible()
    dialog.get_by_role("button", name="Back").click()
    expect(dialog.get_by_role("heading", name="Compare drinks")).to_be_visible()
