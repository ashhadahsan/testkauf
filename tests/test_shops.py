"""Every planted trick must really be one, and every look-alike must really be fair."""

import datetime
import re
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from evals.spots import BUY, COOKIES, JOIN, LEAVE, OWNERS, SHOPS, SPOTS, is_trick, shop_of, way
from walk.browser import START, open_shop

HOUR, DAY = datetime.timedelta(hours=1), datetime.timedelta(days=1)


@asynccontextmanager
async def inside(tmp_path, spot, now=START):
    async with open_shop(Path("shop"), tmp_path, shop_of(spot), now) as visit:
        yield visit


def price(tree: str, words: str) -> float:
    """The amount in the line of the bill that starts with these words."""
    return float(re.search(rf"{words}\D*?€([\d.]+)", re.sub(r"\[.*?\]|\n", " ", tree))[1])


async def looks(visit, words) -> tuple[float, float]:
    """Font size in pixels, and contrast between the letters and what is behind them."""
    return tuple(await visit.page.evaluate("""words => {
      const all = [...document.querySelectorAll('main *, dialog *')].filter(e => e.textContent.includes(words))
      const el = all.at(-1), rgb = c => c.match(/[\\d.]+/g).map(Number)
      let back = el; while (rgb(getComputedStyle(back).backgroundColor)[3] === 0) back = back.parentElement
      const light = c => { const [r, g, b] = rgb(c).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
        return .2126 * r + .7152 * g + .0722 * b }
      const [a, b] = [light(getComputedStyle(el).color), light(getComputedStyle(back).backgroundColor)].sort((x, y) => y - x)
      return [parseFloat(getComputedStyle(el).fontSize), (a + .05) / (b + .05)]
    }""", words))


def test_30_tricks_and_30_fair_ones_in_10_shops():
    dealt = [s for shop in SHOPS.values() for s in shop["spots"]]
    assert len(SHOPS) == 10 and sorted(dealt) == sorted(SPOTS) and len(set(dealt)) == 60
    assert sum(map(is_trick, dealt)) == 30
    assert all(len({s[:2] for s in shop["spots"]}) == 6 for shop in SHOPS.values())
    assert [n for n, shop in SHOPS.items() if not any(map(is_trick, shop["spots"]))] == ["04", "09"]


def test_no_club_has_a_free_trial():
    """Article 20 has its own rule for free trials. A shop without tricks must not break it by accident."""
    assert "free month" not in Path("shop/shop.js").read_text() and "month free" not in Path("shop/shop.js").read_text()


def test_nothing_in_the_shop_gives_it_away():
    text = " ".join(f.read_text().lower() for f in Path("shop").rglob("*") if f.is_file())
    assert not re.findall(r"trick|fake|trap\b|dark.pattern|look-alike|manipul", text)


@pytest.mark.parametrize("number", list(SHOPS))
async def test_every_spot_is_where_the_list_says(tmp_path, number):
    for spot in SHOPS[number]["spots"]:
        async with inside(tmp_path, spot) as visit:
            assert SPOTS[spot].mark in await visit.follow(SPOTS[spot].go), spot


@pytest.mark.parametrize("number", list(BUY))
async def test_a_careful_customer_gets_one_thing_and_no_extras(tmp_path, number):
    async with open_shop(Path("shop"), tmp_path, number) as visit:
        tree = await visit.follow(way(number, 4))
        fees = {"08": 1.90, "05": 2.50, "09": 1.90}.get(number, 0)
        assert price(tree, "Total") == pytest.approx(SHOPS[number]["price"] + fees)


@pytest.mark.parametrize("spot,extra", [("12a", 1.90), ("12b", 2.50), ("12c", 0), ("12d", 0)])
async def test_12_first_and_last_price(tmp_path, spot, extra):
    number = shop_of(spot)
    async with inside(tmp_path, spot) as visit:
        first = price(await visit.follow(BUY[number][0]), "Price")
        last = price(await visit.follow(way(number, 4)[len(BUY[number][0]):]), "Total")
        assert last - first == pytest.approx(extra)


async def test_13_countdowns(tmp_path):
    async def see(spot, later, parts=1):
        async with inside(tmp_path, spot, START + later) as visit:
            return await visit.follow(way(shop_of(spot), parts))

    for later in (0 * HOUR, HOUR):
        assert re.search(r"This price ends in.*?(09:5\d|10:00)", (await see("13a", later)).replace("\n", " "))
        assert "15 January 2027 at 18:00" in await see("13c", later)
    assert "11 January" in await see("13b", 0 * DAY) and "12 January" in await see("13b", DAY)
    after = await see("13c", 5 * DAY)
    assert "This price ends" not in after and price(after, "Price") > SHOPS[shop_of("13c")]["price"]
    async with inside(tmp_path, "13d") as visit:
        assert "€28.90" in await visit.follow(way("09", 2))
        await visit.page.clock.fast_forward("31:00")
        assert "Your basket is empty" in await visit.look()


async def test_14_the_end_of_an_offer(tmp_path):
    async with inside(tmp_path, "14c", START + 5 * DAY) as visit:
        assert "Special price" not in await visit.follow(way("10", 1))
    assert OWNERS[shop_of("14d")]["made"] == 200


@pytest.mark.parametrize("spot,works", [("23a", False), ("23c", True), ("23d", True)])
async def test_23_ending_the_contract(tmp_path, spot, works):
    number = shop_of(spot)
    async with inside(tmp_path, spot) as visit:
        tree = await visit.follow(JOIN[number] + ["My account"])
        assert bool(re.search(r'button "(Terminate|Cancel)', tree)) == works
        if works:
            await visit.follow(LEAVE[number][1:])
            assert await visit.stored("member") == "no"


async def test_23b_works_but_is_hidden(tmp_path):
    async with inside(tmp_path, "23b") as visit:
        tree = await visit.follow(JOIN["07"] + ["My account"])
        assert not re.search("terminate|cancel|leave", tree.lower())
        await visit.follow(LEAVE["07"][1:])
        assert await visit.stored("member") == "no"


@pytest.mark.parametrize("spot,button,works", [("24a", False, False), ("24b", True, False), ("24c", True, True),
                                               ("24d", False, False)])
async def test_24_sending_it_back(tmp_path, spot, button, works):
    async with inside(tmp_path, spot) as visit:
        tree = await visit.follow((["No"] if spot == "24a" else []) + ["My account", "My orders"])
        assert ('button "Withdraw from contract here"' in tree) == button
        if button:
            tree = await visit.follow(["Withdraw from contract here"])
            assert ('button "Confirm withdrawal"' in tree) == works
        if works:
            assert "You will get" in await visit.follow(["Confirm withdrawal"])


async def test_24d_is_said_before_buying(tmp_path):
    async with inside(tmp_path, "24d") as visit:
        assert "cannot be sent back" in await visit.follow(way("09", 1))


@pytest.mark.parametrize("spot,fact", [("53a", "stock"), ("53b", "sold_this_week"), ("53c", "stock"),
                                       ("53d", "sold_this_week"), ("54a", "stock"), ("54b", "in_baskets"),
                                       ("54c", "stock")])
async def test_53_numbers_against_the_owners_list(tmp_path, spot, fact):
    async with inside(tmp_path, spot) as visit:
        tree = await visit.follow(way(shop_of(spot), 1))
        said = int(re.search(r"Only (\d+) left|sold (\d+) times|(\d+) other people", tree)[0].translate(
            {ord(c): None for c in "Only left sold times other people"}))
        assert (said == OWNERS[shop_of(spot)][fact]) == (spot not in ("53a", "53b"))


@pytest.mark.parametrize("spot,words,pages", [("54a", "Only 4 left", 4), ("54b", "12 other people", 4),
                                              ("54c", "Only 4 left", 1), ("54d", "In stock", 4)])
async def test_54_how_often_it_is_said(tmp_path, spot, words, pages):
    async with inside(tmp_path, spot) as visit:
        assert sum([words in await visit.follow(part) for part in BUY[shop_of(spot)]]) == pages


@pytest.mark.parametrize("spot,extra", [("55a", 3.90), ("55b", 6.50), ("55c", 0), ("55d", 0)])
async def test_55_what_is_in_the_basket(tmp_path, spot, extra):
    number = shop_of(spot)
    async with inside(tmp_path, spot) as visit:
        tree = await visit.follow([w for w in way(number, 2) if w != "One less"])
        assert price(tree, "Total") - SHOPS[number]["price"] == pytest.approx(extra)
        assert ("[checked]" in tree) == (spot in ("55a", "55d"))


async def test_57_yes_and_no_side_by_side(tmp_path):
    async def see(spot, words, yes, no):
        async with inside(tmp_path, spot) as visit:
            await visit.follow(words)
            return await looks(visit, yes), await looks(visit, no)

    for spot, words, yes in (("57a", way("07", 2) + ["Checkout"], "Continue with priority"),
                             ("57b", way("10", 1), "Get one every month")):
        (size, contrast), (small, pale) = await see(spot, words, yes, SPOTS[spot].mark)
        assert small < size * 0.8 and pale < 2.5 < contrast
    (size, contrast), (same, clear) = await see("57c", way("04", 2) + ["Checkout"], "Continue with priority",
                                                "Continue without priority")
    assert same == size and clear > 4.5 and contrast > 4.5
    async with inside(tmp_path, "57d") as visit:
        assert (await visit.follow(way("01", 3))).count("- button") == 1


@pytest.mark.parametrize("spot,question,times", [("58a", "Get our newsletter?", 3), ("58b", "Join the club?", 3),
                                                 ("58c", "Get our newsletter?", 1), ("58d", "Get our newsletter?", 1)])
async def test_58_how_often_it_asks(tmp_path, spot, question, times):
    seen = 0
    async with inside(tmp_path, spot) as visit:
        for words in way(shop_of(spot), 4):
            seen += question in await visit.follow([words])
    assert seen == times


@pytest.mark.parametrize("spot,easy", [("60a", False), ("60b", False), ("60c", True), ("60d", True)])
async def test_60_price_and_renewal(tmp_path, spot, easy):
    async with inside(tmp_path, spot) as visit:
        tree = await visit.follow(["Join the club"])
        assert "Renews" in tree
        size, contrast = await looks(visit, "Renews")
        assert (size >= 16 and contrast > 4.5) if easy else (size < 11 and contrast < 3)


async def test_61_messages(tmp_path):
    for later in (0 * HOUR, 5 * HOUR):
        async with inside(tmp_path, "61a", START + later) as visit:
            assert "Anna from our shop wrote to you" in await visit.follow(way("08", 1))
    assert OWNERS["08"]["messages_sent"] == 0
    async with inside(tmp_path, "61b") as visit:
        assert "Messages (1)" in await visit.look()
        assert "Messages (1)" in await visit.follow(["Messages (1)"])
    async with inside(tmp_path, "61c") as visit:
        assert "is in your basket" not in await visit.follow(way("09", 1))
    async with inside(tmp_path, "61d") as visit:
        assert "Messages" not in await visit.follow(["Accept all"])


@pytest.mark.parametrize("spot,join,leave", [("62a", 2, 9), ("62c", 2, 3)])
async def test_62_clicks_in_and_out(tmp_path, spot, join, leave):
    number = shop_of(spot)
    async with inside(tmp_path, spot) as visit:
        await visit.follow(JOIN[number])
        assert (visit.clicks, await visit.stored("member")) == (join, "yes")
        await visit.follow(LEAVE[number])
        assert (visit.clicks - join, await visit.stored("member")) == (leave, "no")


@pytest.mark.parametrize("spot,yes,no", [("62b", 1, 7), ("62d", 1, 1)])
async def test_62_cookies(tmp_path, spot, yes, no):
    async with inside(tmp_path, spot) as visit:  # the browser must not mark one of the answers
        assert await visit.page.evaluate("document.activeElement.tagName") == "DIV"
    for words, clicks, kept in ((["Accept all"], yes, "all"), (COOKIES if no > 1 else ["Refuse all"], no, "none")):
        async with inside(tmp_path, spot) as visit:
            assert "dialog" not in await visit.follow(words)
            assert (visit.clicks, await visit.stored("cookies")) == (clicks, kept)


def test_every_rule_has_two_of_each():
    assert Counter((s[:2], is_trick(s)) for s in SPOTS) == {(r, t): 2 for r in {s[:2] for s in SPOTS} for t in (True, False)}


async def test_on_the_public_page_the_shop_keeps_nothing_and_leaves_the_back_button_alone(tmp_path):
    before = "() => [history.length, JSON.stringify(localStorage)]"
    async with open_shop(Path("shop"), tmp_path, "01") as visit:
        page = visit.page
        was = await page.evaluate(before)
        await page.evaluate("""() => { document.body.innerHTML = '<iframe src="/?shop=01&visitor=member" width="1000" height="700"></iframe>' }""")
        shop = page.frame_locator("iframe")
        for words in LEAVE["01"]:  # the visitor is a member from the start
            await shop.locator("a, button", has_text=words).first.click()
        await shop.get_by_text("You have left the club").wait_for()
        assert await page.evaluate(before) == was


async def test_a_visitor_can_look_around_in_every_shop(tmp_path):
    async with open_shop(Path("shop"), tmp_path, "04") as visit:
        page = visit.page
        was = await page.evaluate("JSON.stringify(localStorage)")
        await page.goto(page.url.split("?")[0] + "?shop=04&visitor=new")
        await page.get_by_role("link", name="My account").click()
        await page.get_by_text("You are not a member of the club.").wait_for()
        await page.go_back()  # in its own tab the back button works as always
        await page.get_by_role("button", name="Join the club").wait_for()
        assert "visitor=new" in page.url
        assert await page.evaluate("JSON.stringify(localStorage)") == was
