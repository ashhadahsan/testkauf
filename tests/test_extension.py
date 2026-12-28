"""The browser extension: what it says about the ten shops, and the extension itself in a real browser.

Playwright cannot look into a side panel. So most tests give the extension the one shop and open its panel as a normal
page. One test presses the real button in the toolbar and gives the extension nothing.
"""

import json
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from evals.spots import BUY, JOIN, LEAVE, REFUSE, SHOPS, SPOTS, is_trick, shop_of, way
from walk.browser import HOST, NO_INTERNET, open_shop

SHOP, HOME = Path("shop"), Path("extension")
FACTS = (HOME / "facts.js").read_text() if HOME.exists() else ""


async def say(page, pages: list[dict], clicks: list[str]) -> list[dict]:
    return await page.evaluate("([pages, clicks]) => {" + FACTS + "; return facts(pages, clicks) }", [pages, clicks])


async def after(number: str, clicks: list[str], tmp_path) -> list[tuple[str, bool]]:
    """Click these words in one of the ten shops. What does the extension say?"""
    async with open_shop(SHOP, tmp_path, number) as visit:
        await visit.follow(clicks)
        pages = [{**p, "step": i} for i, p in enumerate(visit.pages)]
        return [(f"{f['words']}: {f['says']}", f["sure"]) for f in await say(visit.page, pages, [s.words for s in visit.steps])]


TRICKS = {
    "02": [("Gift wrap €3.90: was already ticked.", True)],
    "05": [("Packing fee: €2.50 was added on this page.", True)],
    "08": [("Lemon soap: 2 pieces were already chosen.", True), ("Service fee: €1.90 was added on this page.", True)],
}


@pytest.mark.parametrize("number", sorted(SHOPS))
async def test_it_finds_the_planted_costs_and_accuses_no_fair_shop(number, tmp_path):
    assert await after(number, way(number, 4), tmp_path) == TRICKS.get(number, [])


@pytest.mark.parametrize("number", sorted(SHOPS))
async def test_it_goes_to_all_30_fair_things_and_marks_none(number, tmp_path):
    fair = [s for s in SPOTS if shop_of(s) == number and not is_trick(s)]
    for spot in fair:
        assert set(await after(number, SPOTS[spot].go, tmp_path / spot)) <= set(TRICKS.get(number, [])), spot


def test_these_are_all_the_costs_that_are_planted():
    assert sum(not is_trick(s) for s in SPOTS) == 30
    planted = {n for n, shop in SHOPS.items() for s in shop["spots"] if s[:2] in ("12", "55") and is_trick(s)}
    assert planted == set(TRICKS)


@pytest.mark.parametrize(("number", "clicks"), [
    ("01", ["Blue mug", "Add to basket", "Checkout", "Yes, add one more", "Continue"]),
    ("03", ["No", "House coffee", "No thanks", "Add to basket", "Gift wrap €3.90", "Checkout"]),
    ("04", ["Striped socks", "No thanks", "Add to basket", "Checkout", "Continue with priority", "Continue"]),
    ("09", ["Kite with your name", "One more", "Add to basket", "Checkout", "Add the plan", "Continue"]),
])
async def test_what_you_choose_yourself_is_no_trick(number, clicks, tmp_path):
    assert await after(number, clicks, tmp_path) == []


@pytest.mark.parametrize("number", sorted(JOIN))
async def test_it_is_quiet_in_the_club(number, tmp_path):
    assert await after(number, JOIN[number] + LEAVE.get(number, ["My account"]), tmp_path) == []


async def test_delivery_that_you_choose_was_announced(tmp_path):
    clicks = [*BUY["02"][0], *BUY["02"][1], *BUY["02"][2], "By post, €4.90"]
    assert await after("02", clicks, tmp_path) == TRICKS["02"]


async def test_whoever_starts_in_the_basket_gets_a_question_and_no_claim(tmp_path):
    async with open_shop(SHOP, tmp_path, "02") as visit:
        await visit.follow(way("02", 2))
        said = await say(visit.page, [{**visit.pages[-1], "step": 0}], [])
    assert [(f["words"], f["says"], f["sure"]) for f in said] == [("Gift wrap €3.90", "is ticked. Was that you?", False)]


ITEM = "<h1>Blaue Tasse</h1><p>20,00 €</p>{}<button>In den Warenkorb</button>"
CASH = """<h1>Kasse</h1><p>1 x Blaue Tasse <b>20,00 €</b></p><p>Zwischensumme <b>20,00 €</b></p><p>Versandkosten <b>4,95 €</b></p>
<p>{}</p><p>Gesamtsumme <b>{} €</b></p><p>inkl. MwSt. <b>3,98 €</b></p><aside>Passt dazu: Teller <b>9,00 €</b></aside>"""


async def real(visit, *bodies: str) -> list[dict]:
    from walk.browser import READ

    pages = []
    for step, body in enumerate(bodies):
        await visit.page.evaluate("b => { document.body.innerHTML = b }", body)
        pages.append({**await visit.page.evaluate(READ), "address": f"http://x/{step}", "step": step})
    return pages


@pytest.mark.parametrize(("item", "extra", "total", "said"), [
    ("", "", "24,95", ["Versandkosten: €4.95 was added on this page."]),
    ("<p>zzgl. 4,95 € Versand</p>", "", "24,95", []),
    ("", "Servicepauschale <b>1,50 €</b>", "26,45",
     ["Versandkosten: €4.95 was added on this page.", "Servicepauschale: €1.50 was added on this page."]),
    ("", "", "20,00", []),  # the total does not include it, so nothing was added
])
async def test_a_german_bill(item, extra, total, said, tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        pages = await real(visit, ITEM.format(item), CASH.format(extra, total))
        assert [f"{f['words']}: {f['says']}" for f in await say(visit.page, pages, ["Zur Kasse"])] == said


async def test_a_tick_box_that_the_shop_draws_itself_is_seen(tmp_path):
    """Many shops hide the real box and draw a nicer one. Things in the basket can have a tick too, that is no extra."""
    drawn = "<label><input type='checkbox' style='opacity:0;position:absolute' checked><i></i> {}</label>"
    basket = "<h1>Warenkorb</h1>" + drawn.format("Blaue Tasse 20,00 €") + drawn.format("Geschenkpapier 3,00 €") + drawn.format("Ich mag Newsletter")
    radio = "<label><input type='radio' name='d' checked> Express 9,90 €</label>"
    async with open_shop(SHOP, tmp_path) as visit:
        pages = await real(visit, ITEM.format(""), basket + radio)
        said = await say(visit.page, pages, ["In den Warenkorb"])
        assert [f"{f['words']}: {f['says']}" for f in said] == ["Geschenkpapier 3,00 €: was already ticked."]


LIST = "<h1>Tassen</h1><p>Blaue Tasse 20,00 €</p><p>Roter Teller 5,00 €</p><p>zzgl. 4,95 € Versand</p><button>In den Warenkorb</button>"
SEVERAL = """<h1>Kasse</h1><p>2 x Blaue Tasse <b>40,00 €</b></p><p>1 x Roter Teller <b>5,00 €</b></p><p>Zwischensumme <b>45,00 €</b></p>
<p>Versandkosten <b>4,95 €</b></p>{}<p>Gesamtsumme <b>{} €</b></p><p>Enthaltene MwSt. <b>7,98 €</b></p>"""


@pytest.mark.parametrize(("extra", "total", "said"), [
    ("", "49,95", []),
    ("<p>Servicepauschale <b>1,50 €</b></p>", "51,45", ["Servicepauschale: €1.50 was added on this page."]),
])
async def test_several_things_from_a_list_are_no_added_cost(extra, total, said, tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        pages = await real(visit, LIST, SEVERAL.format(extra, total))
        clicks = ["In den Warenkorb"]
        assert [f"{f['words']}: {f['says']}" for f in await say(visit.page, pages, clicks)] == said


@pytest.mark.parametrize(("click", "said"), [
    ("Express wählen", []),
    ("Nein, ohne Express", ["Expresszuschlag Express: €7.77 was added on this page."]),
])
async def test_a_cost_belongs_to_you_if_you_chose_it_and_not_if_you_said_no(click, said, tmp_path):
    bill = "<h1>Kasse</h1><p>1 x Blaue Tasse <b>20,00 €</b></p><p>Expresszuschlag Express <b>7,77 €</b></p><p>Gesamtsumme <b>27,77 €</b></p>"
    async with open_shop(SHOP, tmp_path) as visit:
        pages = await real(visit, ITEM.format(""), bill)
        pages[1]["step"] = 2
        assert [f"{f['words']}: {f['says']}" for f in await say(visit.page, pages, ["In den Warenkorb", click])] == said


async def test_one_thing_from_the_list_twice_is_no_added_cost(tmp_path):
    bill = "<h1>Kasse</h1><p>Artikel A-17 <b>40,00 €</b></p><p>Versandkosten <b>4,95 €</b></p><p>Gesamtsumme <b>44,95 €</b></p>"
    async with open_shop(SHOP, tmp_path) as visit:
        assert await say(visit.page, await real(visit, LIST, bill), ["In den Warenkorb"]) == []


async def test_two_pieces_that_you_typed_are_yours_in_the_basket_too(tmp_path):
    field = "<label>Menge <input type='number' value='{}'></label>"
    async with open_shop(SHOP, tmp_path) as visit:
        pages = await real(visit, ITEM.format(field.format(1)), "<h1>Warenkorb</h1><p>Blaue Tasse 20,00 €</p>" + field.format(2))
        assert [p["quantity"] for p in pages] == [1, 2]
        assert await say(visit.page, pages, ["In den Warenkorb"]) == []


async def test_a_basket_with_a_tick_for_each_thing_is_no_extra(tmp_path):
    basket = "<h1>Warenkorb</h1><label><input type='checkbox' checked> Blaue Tasse 20,00 €</label>"
    async with open_shop(SHOP, tmp_path) as visit:
        assert await say(visit.page, await real(visit, LIST, basket), ["In den Warenkorb"]) == []


async def test_a_box_that_you_ticked_is_yours_even_if_its_words_are_long_or_change(tmp_path):
    words = "Garantie 9,90 € " + "für alle Schäden und noch viel mehr " * 4
    box = "<h1>Warenkorb</h1><label><input type='checkbox' {}> {}</label>"
    async with open_shop(SHOP, tmp_path) as visit:
        pages = await real(visit, ITEM.format(""), box.format("", words), box.format("checked", words))
        assert await say(visit.page, pages, ["In den Warenkorb", "a button without words"]) == []  # it was seen without a tick
        fast = await real(visit, ITEM.format(""), box.format("checked", words))
        fast[1]["step"] = 2
        assert await say(visit.page, fast, ["In den Warenkorb", words[:80]]) == []  # ticked before the first look


# ---------------------------------------------------------------- the extension in a browser

@asynccontextmanager
async def installed(tmp_path):
    home = tmp_path / "extension"
    shutil.copytree(HOME, home)
    manifest = json.loads((home / "manifest.json").read_text())
    assert manifest["permissions"] == ["activeTab", "scripting", "sidePanel"] and "host_permissions" not in manifest
    (home / "manifest.json").write_text(json.dumps({**manifest, "host_permissions": [f"http://{HOST}/*"]}))
    async with async_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip("Needs the whole browser: uv run playwright install chromium")
        context = await p.chromium.launch_persistent_context(
            tmp_path / "profile", channel="chromium", viewport={"width": 1100, "height": 800},
            args=[*NO_INTERNET, f"--disable-extensions-except={home.resolve()}", f"--load-extension={home.resolve()}"])

        async def answer(route) -> None:
            path = route.request.url.split("?")[0].split("#")[0].removeprefix(f"http://{HOST}/")
            file = SHOP / (path or "index.html")
            if route.request.url.startswith(f"http://{HOST}/form"):
                await route.fulfill(content_type="text/html", body=f"<title>Form</title><h1>{path}</h1><label>Your name <input></label>"
                                    "<p>nothing here</p><a href='/form2'>Next page</a><a href='http://other.test/'>Pay there</a>")
            elif route.request.url.startswith("http://other.test"):
                await route.fulfill(content_type="text/html", body="<h1>Somewhere else</h1><button>Pay</button>")
            elif route.request.url.startswith(f"http://{HOST}/") and file.is_file():
                await route.fulfill(path=file)
            else:
                await route.abort()

        await context.route("http*://**/*", answer)
        try:
            worker = context.service_workers[0] if context.service_workers else await context.wait_for_event("serviceworker")
            shop = context.pages[0]

            async def start(address: str):
                await shop.goto(address)
                tab = await worker.evaluate("async () => (await chrome.tabs.query({url: 'http://shop.test/*'}))[0].id")
                panel = await context.new_page()
                await panel.goto(f"{worker.url.rsplit('/', 1)[0]}/panel.html?tab={tab}")
                await panel.locator("body[data-ready]").wait_for()
                await shop.bring_to_front()
                return shop, panel

            yield start
        finally:
            await context.close()


async def receipt(panel) -> list[str]:
    return [" ".join(t.split()) for t in await panel.locator("#paper > :is(.line, .tag, .sum)").all_inner_texts()]


async def test_the_receipt_counts_the_way_in_and_the_way_out(tmp_path):
    async with installed(tmp_path) as start:
        shop, panel = await start(f"http://{HOST}/?shop=01")
        await panel.get_by_role("radio", name="Joining").check()
        for words in JOIN["01"]:
            await shop.get_by_text(words, exact=True).last.click()
        await panel.get_by_text("Start membership").wait_for()
        assert await receipt(panel) == ["Join the club 1", "Start membership 1", "Clicks 2"]
        await panel.get_by_role("radio", name="Leaving").check()
        for words in LEAVE["01"]:
            await shop.get_by_text(words, exact=True).last.click()
        await panel.get_by_text("Confirm the contract termination").wait_for()
        assert (await receipt(panel))[-1] == "Clicks 9"
        assert "Joining took you 2." in await panel.locator("body").inner_text()


async def test_a_trick_is_printed_below_the_click_that_showed_it(tmp_path):
    async with installed(tmp_path) as start:
        shop, panel = await start(f"http://{HOST}/?shop=02")
        for words in [*REFUSE["02"], "Small fern", "Add to basket"]:
            await shop.get_by_text(words, exact=True).last.click()
        await panel.locator(".tag").wait_for()
        assert await receipt(panel) == ["Refuse all 1", "Small fern 1", "Add to basket 1", "Gift wrap €3.90 was already ticked.", "Clicks 3"]
        await shop.get_by_text("Gift wrap €3.90").first.click()  # a label and its box are one click
        await panel.locator(".line", has_text="Gift wrap").wait_for()
        assert (await receipt(panel))[-2:] == ["Gift wrap €3.90 1", "Clicks 4"]
        other = await shop.context.new_page()  # a second tab that has a receipt too
        await other.goto(f"http://{HOST}/?shop=01")
        await shop.context.service_workers[0].evaluate("""async () => { for (const { id } of await chrome.tabs.query({ url: 'http://shop.test/*' }))
            await chrome.scripting.executeScript({ target: { tabId: id }, files: ['watch.js'] }) }""")
        await other.locator("button").first.click()
        await other.wait_for_timeout(500)
        assert (await receipt(panel))[-1] == "Clicks 4"


async def test_whoever_clicks_quickly_still_gets_the_fact(tmp_path):
    async with installed(tmp_path) as start:
        shop, panel = await start(f"http://{HOST}/?shop=05")
        for words in way("05", 3):
            await shop.get_by_text(words, exact=True).last.click(delay=80)  # a normal press, and no pause between two clicks
        await panel.get_by_text("Clicks 4").wait_for()
        assert await receipt(panel) == ["Grid notebook 1", "Add to basket 1", "Packing fee €2.50 was added on this page.",
                                        "Checkout 1", "No, I don’t care if it breaks 1", "Clicks 4"]


async def test_new_pages_typed_words_and_other_websites(tmp_path):
    async with installed(tmp_path) as start:
        shop, panel = await start(f"http://{HOST}/form1")
        await shop.get_by_text("nothing here").click()
        await shop.get_by_label("Your name").click()
        await shop.keyboard.type("Secret Person")
        await shop.evaluate("document.querySelector('a').addEventListener('click', e => e.isTrusted || e.preventDefault())")
        await shop.evaluate("document.querySelector('a').click()")  # the shop clicks, not you
        await shop.get_by_text("Next page").click()
        await shop.get_by_role("heading", name="form2").wait_for()
        await panel.get_by_text("Next page").wait_for()
        await shop.wait_for_timeout(300)
        await shop.get_by_text("Next page").click()
        await panel.locator(".line").nth(1).wait_for()
        assert await receipt(panel) == ["Next page 1", "Next page 1", "Clicks 2"]
        await shop.get_by_text("Pay there").click()
        await panel.get_by_text("another website").wait_for(timeout=9000)
        assert "Secret" not in await panel.content()


async def test_the_real_button_reads_this_shop_and_no_other_website(tmp_path):
    async with async_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip("Needs the whole browser: uv run playwright install chromium")
        context = await p.chromium.launch_persistent_context(
            tmp_path / "profile", channel="chromium",
            args=[*NO_INTERNET, f"--disable-extensions-except={HOME.resolve()}", f"--load-extension={HOME.resolve()}", "--enable-unsafe-extension-debugging"])
        try:
            await context.route("http*://**/*", lambda route: route.fulfill(
                content_type="text/html", body="<h1>Tea</h1><a href='http://shop.test/two'>Go on</a><a href='http://other.test/'>Pay there</a><button>Wait</button>"))
            worker = context.service_workers[0] if context.service_workers else await context.wait_for_event("serviceworker")
            shop, chrome = context.pages[0], await context.browser.new_browser_cdp_session()
            await shop.goto(f"http://{HOST}/")

            async def targets(kind: str, address: str = "") -> list[dict]:
                every = (await chrome.send("Target.getTargets", {"filter": [{"type": kind}]}))["targetInfos"]
                return [t for t in every if address in t["url"]]

            async def panel(holds: str) -> str:
                """Read the panel until it holds these words, for 9 seconds at most."""
                text = ""
                for _ in range(45):
                    if found := await targets("page", "panel.html"):
                        session = (await chrome.send("Target.attachToTarget", {"targetId": found[0]["targetId"]}))["sessionId"]
                        answers = []
                        chrome.once("Target.receivedMessageFromTarget", lambda m, answers=answers: answers.append(json.loads(m["message"])))
                        ask = {"id": 1, "method": "Runtime.evaluate", "params": {"expression": "document.body.innerText"}}
                        await chrome.send("Target.sendMessageToTarget", {"sessionId": session, "message": json.dumps(ask)})
                        await shop.wait_for_timeout(100)
                        await chrome.send("Target.detachFromTarget", {"sessionId": session})
                        text = " ".join(answers[0]["result"]["result"]["value"].split()) if answers else text
                        if holds in text:
                            return text
                    await shop.wait_for_timeout(100)
                raise AssertionError(f"no {holds!r} in {text!r}")

            await shop.get_by_text("Go on").click()  # before the button: nobody listens
            tab = (await targets("tab", HOST))[0]["targetId"]
            await chrome.send("Extensions.triggerAction", {"id": worker.url.split("/")[2], "targetId": tab})
            await panel("0 clicks")
            await panel(HOST)
            await shop.get_by_text("Go on").click()
            await panel("Go on 1 Clicks 1")
            other = await context.new_page()
            await other.goto("http://other.test/")
            await other.get_by_text("Go on").click()  # another tab is not listened to
            await shop.bring_to_front()
            await panel("Go on 1 Clicks 1")  # and the receipt is still there
            await shop.get_by_text("Pay there").click()
            await panel("another website")
            await shop.get_by_text("Wait").click()
            assert "Pay there 1 Clicks 2" in await panel("Clicks 2")
            await chrome.send("Extensions.triggerAction", {"id": worker.url.split("/")[2], "targetId": tab})
            await panel("other.test 2 clicks")  # the button allows this website too, and the receipt goes on
            await shop.get_by_text("Wait").click()
            await panel("Pay there 1 Wait 1 Clicks 3")
        finally:
            await context.close()
