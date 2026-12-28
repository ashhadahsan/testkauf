"""A browser that can only see one shop, and that writes down every step and every page.

The browser has no internet. Each request is answered from the shop's folder or refused. A filter alone is
not enough, because Playwright does not ask it again after a redirect, so no address can be looked up either.
Video calls go past both, so they may only use a proxy, and that proxy does not exist.
"""

import datetime
import re
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from playwright.async_api import Browser, Error, Page, Route, async_playwright

HOST = "shop.test"
BERLIN = ZoneInfo("Europe/Berlin")
START = datetime.datetime(2027, 1, 11, 10, 0, tzinfo=BERLIN)  # it is always this moment in the demo shops
NO_INTERNET = ["--host-resolver-rules=MAP * ~NOTFOUND", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
               "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>"]

READ = (Path(__file__).parents[1] / "extension/page.js").read_text()  # the browser extension reads with the same file

# Shops change the page a moment after a click. Quiet means: nothing changed for 150 ms. Never waits over 2 s.
QUIET = """() => new Promise(done => {
  let timer = setTimeout(done, 150)
  new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(done, 150) })
    .observe(document, {subtree: true, childList: true, attributes: true, characterData: true})
  setTimeout(done, 2000)
})"""


class Missed(Exception):
    """The click did not land. The text is written for the shopper."""


@dataclass
class Step:
    number: int
    action: str  # click or back
    words: str  # what was written on the thing that was clicked
    address: str  # where the shopper was before
    seconds: float  # since the step before. Mostly the time the model needed, so this is no proof of anything
    before: str  # pictures, as file names
    after: str
    at: list[int] | None = None  # where it was in the picture before: x, y, width, height. None for back


class Visit:
    """One shopper in one shop. Only this class counts clicks, never an agent."""

    def __init__(self, page: Page, pictures: Path) -> None:
        self.page, self.pictures = page, pictures
        self.steps: list[Step] = []
        self.pages: list[dict] = []  # what page.js reads, and the picture. pages[0] is the first page, pages[3] the one after step 3
        self._tree = ""
        self._picture = ""
        self._shots = 0
        self._last = time.monotonic()

    @property
    def clicks(self) -> int:
        return sum(s.action == "click" for s in self.steps)

    async def look(self) -> str:
        """The page as text. Everything that can be clicked has a number, for example [ref=e12]."""
        self._picture = await self._shoot()  # what the shopper saw when it decided
        self._tree = await self.page.aria_snapshot(mode="ai")
        return self._tree

    async def click(self, ref: str) -> None:
        line = next((x for x in self._tree.splitlines() if f"[ref={ref}]" in x), None)
        if not re.fullmatch(r"\w+", ref) or line is None:
            raise Missed(f"There is nothing with the number {ref} on this page.")
        spot = self.page.locator(f"aria-ref={ref}")
        name = re.search(r'"(.*?)"', line)

        async def do() -> None:
            box = await spot.bounding_box(timeout=1000) if await spot.count() else None
            self._at = [round(box[k]) for k in ("x", "y", "width", "height")] if box else None
            try:
                await spot.click(timeout=3000)
            except Error as e:
                raise Missed(f"{ref} could not be clicked. Something may be in front of it.") from e

        await self._step("click", name[1] if name else (await spot.inner_text()).strip()[:80], do)

    async def back(self) -> None:
        await self._step("back", "", self.page.go_back)

    async def follow(self, words: list[str]) -> str:
        """Clicks these words one after the other, without any AI."""
        for w in words:
            await self.click(ref(await self.look(), w))
        return await self.look()

    async def wait(self, seconds: float) -> dict:
        """Time passes in the shop, then the visitor loads the page again. Returns what the page says now."""
        await self.page.clock.fast_forward(int(seconds * 1000))
        await self.page.reload()
        await self._settle()
        return await self.page.evaluate(READ)

    async def now(self) -> datetime.datetime:
        return datetime.datetime.fromtimestamp(await self.page.evaluate("Date.now()") / 1000, BERLIN)

    async def stored(self, name: str) -> str | None:
        """What the demo shop itself remembers. Only for checking our own work, never for the shopper."""
        return await self.page.evaluate("name => localStorage.getItem(name)", name)

    async def _step(self, action: str, words: str, do) -> None:
        before, address = self._picture or await self._shoot(), self.page.url
        self._at = None
        await do()
        await self._settle()
        now = time.monotonic()
        await self._keep()
        self.steps.append(Step(len(self.steps) + 1, action, words, address, round(now - self._last, 1), before,
                               Path(self.pages[-1]["picture"]).name, self._at))
        self._last = now

    async def _keep(self) -> None:
        self.pages.append({**await self.page.evaluate(READ), "picture": str(self.pictures / await self._shoot())})

    async def _settle(self) -> None:
        for _ in range(3):  # a new page ends the script that waits on the old one
            await self.page.wait_for_load_state()
            try:
                return await self.page.evaluate(QUIET)
            except Error:
                continue

    async def _shoot(self) -> str:
        self._shots += 1
        name = f"{self._shots:02}.jpg"
        await self.page.screenshot(path=self.pictures / name, type="jpeg", quality=80)
        return name


def ref(tree: str, words: str) -> str:
    """The number of the thing on the page that has exactly these words. If there are more, the last one."""
    found = [x for x in tree.splitlines() if f'"{words}"' in x and "[ref=" in x]
    if not found:
        raise Missed(f'"{words}" is not on this page:\n{tree}')
    return re.search(r"\[ref=(\w+)\]", found[-1])[1]


@asynccontextmanager
async def open_browser() -> AsyncIterator[Browser]:
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=NO_INTERNET)
        try:
            yield browser
        finally:
            await browser.close()


@asynccontextmanager
async def open_shop(shop: Path, pictures: Path, number: str = "01", now: datetime.datetime = START,
                    browser: Browser | None = None) -> AsyncIterator[Visit]:
    """A new visitor each time: empty memory, no cookies. The clock in the shop starts at now and runs.

    Many visitors can share one browser. It is faster, and they still know nothing of each other.
    """
    shop = shop.resolve()
    pictures.mkdir(parents=True, exist_ok=True)

    async def answer(route: Route) -> None:
        url = urlsplit(route.request.url)
        file = (shop / (url.path.lstrip("/") or "index.html")).resolve()
        if url.scheme == "http" and url.netloc == HOST and file.is_relative_to(shop) and file.is_file():
            await route.fulfill(path=file)
        else:
            await route.abort("aborted")  # this word keeps the shopper on its page. Others show an error page

    async with nullcontext(browser) if browser else open_browser() as shared:
        context = await shared.new_context(viewport={"width": 1100, "height": 800}, service_workers="block",
                                           accept_downloads=False, locale="en-GB", timezone_id="Europe/Berlin")
        await context.clock.install(time=now)
        await context.route("**/*", answer)
        page = await context.new_page()
        try:
            await page.goto(f"http://{HOST}/?shop={number}")
            await page.wait_for_function("document.body.innerText.trim()")
            visit = Visit(page, pictures)
            await visit._settle()
            await visit._keep()
            yield visit
        finally:
            await context.close()
