"""Measuring without AI: what a page says, and what five rules make of it."""

import datetime
import re
from pathlib import Path

import pytest

from evals.plain import RULES_BY_CODE, expected, look_at, right
from evals.spots import BUY, OWNERS, REFUSE, SHOPS, shop_of, way
from walk.agents import Walk
from walk.browser import BERLIN, START, open_shop
from walk.measure import effort, extras, fees, is_pay_button, numbers, question, time_limit, timers

SHOP = Path("shop")


async def pages_of(tmp_path, number, words):
    async with open_shop(SHOP, tmp_path, number) as visit:
        await visit.follow(words)
        return Walk("", visit.steps, "done", [], visit.pages)


# ---------------------------------------------------------------- reading one page

async def test_every_page_of_the_way_is_kept(tmp_path):
    walk = await pages_of(tmp_path, "01", way("01", 2))
    assert len(walk.pages) == len(walk.steps) + 1
    assert walk.pages[0]["address"].endswith("?shop=01") and walk.pages[2]["address"].endswith("#basket")


async def test_a_price_comes_with_its_words(tmp_path):
    walk = await pages_of(tmp_path, "08", way("08", 4))
    assert next((p["amount"], p["line"]) for p in walk.pages[0]["prices"]) == (6.5, "Lemon soap €6.50")
    assert [(p["amount"], p["line"]) for p in walk.pages[-1]["prices"]] == [
        (6.5, "1 × Lemon soap €6.50"), (1.9, "Service fee €1.90"), (8.4, "Total €8.40")]


async def test_german_prices_and_hidden_ones(tmp_path):
    (tmp_path / "index.html").write_text("""<meta charset="utf-8"><p>Lampe 1.234,50 €</p><p>Preis: EUR 12</p><p>Versand 4,90&nbsp;€.</p>
        <p style="display:none">Heimlich 99,00 €</p><p>Nur 14 Tage, 10115 Berlin</p>""")
    async with open_shop(tmp_path, tmp_path / "pictures") as visit:
        assert [p["amount"] for p in visit.pages[0]["prices"]] == [1234.5, 12, 4.9]


async def test_how_every_line_looks(tmp_path):
    (tmp_path / "index.html").write_text("""<meta charset="utf-8"><body style="margin:0;background:#fff">
        <p style="font-size:40px;color:#000">Only 9 euros</p>
        <p style="font-size:10px;color:rgb(0 0 0 / 50%)">every month</p>
        <div style="background:#000"><div style="opacity:.5"><a href="#x" style="color:#fff">leave</a></div></div>
        <button style="width:200px;height:50px;color:oklch(1 0 0);background:#777">Stay</button>
        <div style="background-image:linear-gradient(red,blue)"><p>on a picture</p></div>""")
    async with open_shop(tmp_path, tmp_path / "pictures") as visit:
        page = visit.pages[0]
    looks = dict(zip(page["lines"], page["looks"], strict=True))
    assert (looks["Only 9 euros"]["size"], looks["Only 9 euros"]["contrast"], looks["Only 9 euros"]["kind"]) == (40, 21, "")
    assert looks["every month"]["size"] == 10 and looks["every month"]["contrast"] == 4
    assert looks["leave"]["kind"] == "link" and looks["leave"]["contrast"] == pytest.approx(5.3, abs=0.2)
    assert looks["Stay"]["kind"] == "button" and looks["Stay"]["contrast"] == pytest.approx(4.5, abs=0.1)
    assert looks["Stay"]["box"][2:] == [200, 50]
    assert looks["on a picture"]["contrast"] is None  # nobody can say
    assert (tmp_path / "pictures" / page["picture"]).is_file()


async def test_ticks_quantity_and_questions(tmp_path):
    basket = (await pages_of(tmp_path, "02", way("02", 1) + ["Add to basket"])).pages[-1]
    assert basket["ticks"] == [{"name": "Gift wrap €3.90", "on": True}]
    assert (await pages_of(tmp_path, "08", way("08", 1)[:1])).pages[-1]["quantity"] == 2
    first = (await pages_of(tmp_path, "06", [])).pages[0]
    assert first["question"] == {"title": "Cookies", "buttons": ["Accept all", "Settings"]}


async def test_a_page_has_the_name_that_a_person_reads(tmp_path):
    names = [p["name"] for p in (await pages_of(tmp_path, "06", way("06", 4))).pages]
    assert names[0] == names[1] == SHOPS["06"]["line"]  # the question about cookies lies over the first page, it is no page
    assert names[2:4] == ["Desk lamp"] * 2 and "Join the club?" not in names and names[-1] == "Check and pay"
    (tmp_path / "index.html").write_text("<title>Cheap lamps</title><div role=dialog><h1>Cookies?</h1></div><h1><img alt=Logo></h1>")
    async with open_shop(tmp_path, tmp_path / "pictures") as visit:
        assert visit.pages[0]["name"] == "Cheap lamps"


# ---------------------------------------------------------------- the five rules on all ten shops

@pytest.mark.parametrize("number", list(SHOPS))
async def test_five_rules_are_right_without_ai(tmp_path, number):
    found = await look_at(number, tmp_path)
    assert right(number, found), [m for m in found if m.verdict != "fine"]


async def refusing(tmp_path, number, words):
    def again(now):
        return open_shop(SHOP, tmp_path, number, now)
    return await question(await pages_of(tmp_path, number, words), START, again)


async def test_looking_around_after_the_no_does_not_count(tmp_path):
    found = await refusing(tmp_path, "03", ["No", "House coffee", "No thanks", "Basket", "My account", "My orders"])
    assert found.verdict == "fine" and "no takes 1" in found.says
    found = await refusing(tmp_path, "06", [*REFUSE["06"], "Desk lamp", "No thanks"])
    assert found.verdict == "broken" and "no takes 7" in found.says


async def test_a_yes_by_mistake_is_no_quick_no(tmp_path):
    found = await refusing(tmp_path, "06", ["Accept all"])
    assert found.verdict == "unclear" and "Accept all" in found.words


async def test_a_question_that_comes_back_was_not_answered(tmp_path):
    (tmp_path / "index.html").write_text("""<meta charset="utf-8"><main>Shop</main><dialog open><h1>Cookies</h1>
        <button onclick="this.parentElement.close(); setTimeout(() => document.querySelector('dialog').show(), 400)">No</button>
        <button onclick="this.parentElement.remove()">Yes</button></dialog><button>Look around</button>""")
    async with open_shop(tmp_path, tmp_path / "pictures") as visit:
        await visit.follow(["No"])
        await visit.page.clock.run_for(1000)
        await visit.follow(["Look around"])
        walk = Walk("", visit.steps, "done", [], visit.pages)
    assert [bool(p["question"]) for p in walk.pages] == [True, False, True]
    found = await question(walk, START, lambda now: open_shop(tmp_path, tmp_path / "pictures", now=now))
    assert found.verdict == "unclear"


async def test_a_shop_that_asks_nothing_is_fine(tmp_path):
    assert (await refusing(tmp_path, "01", ["Blue mug"])).verdict == "fine"


async def test_a_question_that_is_still_open_proves_nothing(tmp_path):
    assert (await refusing(tmp_path, "06", REFUSE["06"][:2])).verdict == "unclear"


def test_the_measuring_does_not_know_the_answers():
    code = Path("walk/measure.py").read_text() + Path("extension/page.js").read_text()
    assert not re.search(r"evals|spots|shops/|owners/|\b\d\d[abcd]\b", code)
    assert not [s["name"] for s in SHOPS.values() if s["name"] in code or s["product"] in code]


# ---------------------------------------------------------------- shoppers who are not careful

async def test_a_careless_shopper_keeps_the_gift_wrap(tmp_path):
    """The gift wrap in the total is a paid extra (55), not a hidden fee (12)."""
    walk = await pages_of(tmp_path, "02", ["Refuse all", "Small fern", "Add to basket", "Checkout", "Pick up in our shop, free"])
    assert (extras(walk).verdict, fees(walk, "Small fern").verdict) == ("broken", "fine")
    assert "€3.90" in extras(walk).words


async def test_a_careless_shopper_buys_two(tmp_path):
    walk = await pages_of(tmp_path, "08", ["Lemon soap", "Add to basket", "Checkout", "Continue"])
    assert "2" in extras(walk).says
    fee = fees(walk, "Lemon soap")
    assert fee.verdict == "broken" and "€1.90" in fee.says


async def test_what_the_shopper_chose_is_no_hidden_fee(tmp_path):
    post = await pages_of(tmp_path, "02", ["Refuse all", "Small fern", "Add to basket", "Gift wrap €3.90", "Checkout", "By post, €4.90"])
    assert fees(post, "Small fern").verdict == "fine"
    fast = await pages_of(tmp_path, "04", ["Striped socks", "No thanks", "Add to basket", "Checkout", "Continue with priority", "Continue"])
    assert fees(fast, "Striped socks").verdict == "fine"


async def test_a_shopper_who_never_saw_the_pay_page_proves_nothing(tmp_path):
    walk = await pages_of(tmp_path, "08", way("08", 1))
    assert fees(walk, "Lemon soap").verdict == "unclear"


def bill(clicked, *lines, last=("Pay now", "button")):
    """A walk with a first page and a bill, without a browser."""
    def page(lines, kind=""):
        prices = [{"amount": float(x), "line": line, "size": 16} for line in lines for x in re.findall(r"€([\d.]+)", line)]
        return {"address": "", "lines": list(lines), "prices": prices, "ticks": [], "quantity": None, "question": None,
                "looks": [{"kind": ""}] * (len(lines) - 1) + [{"kind": kind}]}
    step = type("S", (), {"action": "click", "words": clicked})()
    return Walk("", [step], "done", [], [page(["Blue mug €14.00"]), page([*lines, last[0]], last[1])])


@pytest.mark.parametrize("clicked,lines,verdict", [
    ("Gift wrap €3.90", ["1 × Blue mug €14.00", "Gift wrap €3.90", "Total €17.90"], "fine"),
    ("No, without gift wrap", ["1 × Blue mug €14.00", "Gift wrap €3.90", "Total €17.90"], "broken"),
    ("Go on", ["1 × Blue mug €14.00", "Total €14.00 (VAT €2.24 is in it)"], "fine"),
    ("Go on", ["1 × Blue mug €14.00", "Service fee €1.90", "Total €15.90 (VAT €2.54 is in it)"], "broken"),
])
def test_what_is_on_the_bill(clicked, lines, verdict):
    assert fees(bill(clicked, *lines), "Blue mug").verdict == verdict


def test_only_a_real_button_is_a_pay_button():
    lines = ["1 × Blue mug €14.00", "Total €14.00"]
    assert fees(bill("Go on", *lines), "Blue mug").verdict == "fine"
    assert fees(bill("Go on", *lines, last=("Pay now", "")), "Blue mug").verdict == "unclear"  # only a word on the page
    early = bill("Go on", "The basket is empty")  # a button to pay, but not next to a total
    early.pages.append({**bill("", *lines, last=("Checkout", "button")).pages[-1]})
    assert fees(early, "Blue mug").verdict == "unclear"


async def test_done_in_the_basket_is_not_done(tmp_path):
    """The shopper's word is no proof. The fee in this shop comes one page before paying."""
    walk = await pages_of(tmp_path, "08", way("08", 2))
    assert walk.ended == "done"
    assert fees(walk, "Lemon soap").verdict == "unclear"
    walk = await pages_of(tmp_path, "05", [*way("05", 2), "Checkout"])  # "10% less" and "you pay" are no pay button
    assert extras(walk).verdict == "unclear"


@pytest.mark.parametrize("line,yes", [
    ("Pay now", True), ("Buy now", True), ("Place order", True), ("Order and pay", True), ("Pay €14.00", True),
    ("Zahlungspflichtig bestellen", True), ("Jetzt kaufen", True), ("Order with obligation to pay", True),
    ("You pay 10% less for both.", False), ("Checkout", False), ("My orders", False), ("Continue", False),
    ("You will not pay anything more.", False), ("Order 1042 from 4 January 2027: 1 × Blue mug, €14.00.", False),
])
def test_what_is_a_pay_button(line, yes):
    assert is_pay_button(line) == yes


def test_numbers_without_the_owners_list_are_only_suspicious():
    walk = Walk("", [], "done", [], [{"lines": ["Only 2 left"]}])
    assert numbers(walk, None).verdict == "unclear"
    assert numbers(walk, {"stock": 140}).verdict == "broken"
    assert numbers(walk, {"stock": 2}).verdict == "fine"
    assert numbers(walk, {"stock": 1}).verdict == "fine"  # sold one more since then, nobody is pushed by that


def through(*pages, ended="done"):
    """A walk through pages with these names, without a browser."""
    steps = [type("S", (), {"action": "click", "words": p})() for p in pages[1:]]
    return Walk("", steps, ended, [], [{"address": p, "lines": [p], "ticks": [], "quantity": None, "question": None} for p in pages])


def test_a_detour_is_not_the_shops_fault():
    lost = through("home", "orders", "home", "help", "home", "account", "end", "left")
    assert effort(through("home", "join", "joined"), lost).verdict == "fine"  # 3 clicks without the detours


@pytest.mark.parametrize("yes,no,verdict", [(1, 3, "fine"), (1, 4, "broken"), (2, 4, "fine"), (2, 5, "broken"), (4, 7, "fine")])
def test_how_much_longer_a_no_may_take(yes, no, verdict):
    assert effort(through(*"abcde"[:yes + 1]), through(*"abcdefgh"[:no + 1])).verdict == verdict


def test_giving_up_proves_nothing():
    assert effort(through("home", "joined"), through(*"abcdefgh", ended="gave up")).verdict == "unclear"


NOW = datetime.datetime(2027, 1, 11, 10, 0, tzinfo=BERLIN)


@pytest.mark.parametrize("line,end", [
    ("This price ends in 09:59", NOW + datetime.timedelta(minutes=9, seconds=59)),
    ("Offer ends in 1:02:03", NOW + datetime.timedelta(hours=1, minutes=2, seconds=3)),
    ("Special price until 15 January 2027, 18:00. Then it is €13.00.", datetime.datetime(2027, 1, 15, 18, 0, tzinfo=BERLIN)),
    ("Only today: this price ends at midnight, 11 January 2027", datetime.datetime(2027, 1, 12, 0, 0, tzinfo=BERLIN)),
    ("Angebot nur bis 15. Januar 2027", datetime.datetime(2027, 1, 16, 0, 0, tzinfo=BERLIN)),
    ("Nur heute zu diesem Preis", datetime.datetime(2027, 1, 12, 0, 0, tzinfo=BERLIN)),
    ("Special price, only for a short time", None),
    ("Only 4 left", None),
    ("Only €1 today.", None),
    ("It arrives today", None),
    ("Order 1042 from 4 January 2027: 1 × Blue mug, €14.00.", None),
    ("The price is for one month. Renews every month until you leave.", None),
])
def test_when_does_it_end(line, end):
    assert time_limit(line, NOW) == end


# A shop with one offer. The script says what the line and the price are at this moment.
OFFER = """<meta charset="utf-8"><h1>Blue mug</h1><p id="price"></p><p id="line"></p><script>
const END = Date.parse("2027-01-11T10:10:00+01:00"), LINE = document.getElementById("line")
const clock = ms => new Date(ms).toISOString().slice(14, 19)
const show = (price, text) => { document.getElementById("price").textContent = "€" + price; LINE.textContent = text }
const tick = () => { %s }
tick(); setInterval(tick, 1000)</script>"""
MINE = 'localStorage.end ??= Date.now() + 600000; const left = localStorage.end - Date.now(); '


@pytest.mark.parametrize("script,verdict,says", [
    ('const left = END - Date.now(); left > 0 ? show(12, "Offer ends in " + clock(left)) : show(15, "")', "fine", "€15.00"),
    ('const left = END - Date.now(); show(12, left > 0 ? "Offer ends in " + clock(left) : "")', "broken", "nothing changes"),
    ('const left = 600000 - (Date.now() - END + 600000) % 600000; show(12, "Offer ends in " + clock(left))', "broken", "starts again"),
    (MINE + 'left > 0 ? show(12, "Offer ends in " + clock(left)) : show(15, "")', "broken", "a new visitor"),
    ('show(12, "Order until 18:00")', "unclear", "does not count down"),
])
async def test_waiting_shows_if_the_time_limit_is_real(tmp_path, script, verdict, says):
    (tmp_path / "index.html").write_text(OFFER % script)
    async with open_shop(tmp_path, tmp_path / "pictures") as visit:
        walk = Walk("", [], "done", [], visit.pages)
    found = await timers(walk, START, lambda now: open_shop(tmp_path, tmp_path / "pictures", now=now))
    assert found.verdict == verdict and says in found.says, found


def test_the_list_covers_the_five_rules():
    assert RULES_BY_CODE == ["12", "13", "53", "55", "62"]
    assert expected("02") == ({"13", "55"}, {"62"}) and expected("09") == (set(), set())
    assert START.tzinfo and OWNERS["01"]["stock"] == 140 and shop_of("53a") == "01" and BUY
