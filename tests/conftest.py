from contextlib import nullcontext

import pytest_asyncio

import walk.browser


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def one_browser():
    """Starting a browser takes longer than most tests, so they share one. Each visit is still a new customer."""
    start = walk.browser.open_browser
    async with start() as browser:
        walk.browser.open_browser = lambda: nullcontext(browser)
        yield
    walk.browser.open_browser = start
