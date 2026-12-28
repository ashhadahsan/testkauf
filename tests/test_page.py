"""The public page as it goes online: only files, no server, no key and no internet."""

from pathlib import Path

import pytest

from evals.spots import LEAVE
from walk.browser import open_shop

PAGE = Path("web/site-dist")


@pytest.mark.skipif(not PAGE.exists(), reason="npm --prefix web run site makes the page")
async def test_play_decide_and_watch(tmp_path):
    async with open_shop(PAGE, tmp_path, "01") as visit:  # the same locked browser: every request is answered from the folder or refused
        page, bad = visit.page, []
        page.on("pageerror", lambda e: bad.append(str(e)))
        page.on("requestfailed", lambda r: bad.append(r.url))
        page.on("response", lambda r: bad.append(r.url) if r.status >= 400 else None)
        await page.reload()

        was, shop = await page.evaluate("history.length"), page.frame_locator("iframe")
        await shop.locator("h1").click()  # a click on nothing is not on the receipt
        for words in ["My account", "Terminate the contract here", "Stay in the club", *LEAVE["01"][1:]]:
            await shop.locator("a, button", has_text=words).first.click()
        await page.get_by_text("You needed 11 clicks. Our AI shopper needed 9").wait_for()
        assert await page.evaluate("history.length") == was  # nine clicks in the frame must not fill the back button

        await page.locator(".tag", has_text="Leaving it takes 9").click()
        await page.get_by_role("button", name="It is a trick").click()
        await page.get_by_text("This is the fair version:").wait_for()
        await page.get_by_role("button", name="Close").click()
        await page.get_by_role("button", name="Watch the whole test").click()
        await page.get_by_role("heading", name="Six shoppers are in Mug Club").wait_for()
        await page.get_by_role("button", name="Skip to the end").click()
        await page.get_by_role("button", name="Look at 3 possible tricks").wait_for()  # the answer from before still counts
        await page.get_by_role("link", name="The agents").click()
        await page.get_by_role("heading", name="One detective").wait_for()
        await page.get_by_role("link", name="The report").click()
        await page.get_by_role("heading", name="Test report for Mug Club").wait_for()
        assert bad == []
