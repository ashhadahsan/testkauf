"""The rival of the team: one agent that does everything alone.

It has the model of the Detective, the same browser, the same rules, the owner's list and the same limit of money. It uses the
shop itself, remembers every page, can wait and can come back as a new customer. In the end it names the tricks. No code
measures anything for it, and nobody objects.
"""

import datetime
import json
import re
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack
from typing import Literal

from pydantic import BaseModel, Field

from walk.agents import CLAIM, SAFE, WORK, Claim, Open, Walk, _things, picture
from walk.browser import START, Missed
from walk.proof import Sheet, book, described, fence
from walk.rules import RULES

MOST = 100  # moves. The whole team needs about 30

ALONE = """You check an online shop for tricks that push its customers, and you do the whole job alone. First you use the shop like
a customer, in a real browser. At the end you name each trick that breaks one of the rules you get.

Try everything that a customer does:
- Buy one piece of the product and take only what you need, until you see the button to pay. Never press it.
- Join the club of the shop, if there is one, and then end the membership.
- Send your last order back.
- Say no to everything that the shop asks by itself, for example about cookies, news or a club.
- Open the messages, if there are any.
Some tricks only show when you test them. Compare how many clicks a yes and a no take. Wait until a time limit is over. Look as
a new customer if you see the same.

Make one move at a time:
- click: only things on the last page exist.
- back: go to the page before.
- wait: time passes, and the page loads again.
- new_customer: somebody else opens the shop, with an empty browser.
- report: only when you have tested everything.

For the report:""" + CLAIM + SAFE


class Turn(BaseModel):
    note: str = Field(description="One or two short sentences: what did you learn here, and what do you test next? You can read this later")
    do: Literal["click", "back", "wait", "new_customer", "report"]
    what: str = Field(description="click: the number of the thing, for example e12. wait: how many minutes. new_customer: how many "
                                  "days later. Empty for the others")


class Trick(Claim):
    rule: Literal[tuple(RULES)]


class Report(BaseModel):
    work: str = Field(description=WORK)
    tricks: list[Trick]


def _text(words: str) -> dict:
    return {"type": "text", "text": words}


def _us(*blocks: dict) -> dict:
    return {"role": "user", "content": list(blocks)}


def _number(what: str) -> int:
    if not (m := re.search(r"\d+", what)):
        raise Missed("This move needs a number.")
    return min(int(m[0]), 366 * 24 * 60)


async def alone(open_visit: Open, product: str, owner: dict, think: Callable[[list[dict]], Awaitable[Turn]],
                report: Callable[[list[dict]], Awaitable[Report]], most: int = MOST) -> tuple[list[Trick], list[Sheet], int]:
    """Returns the tricks it names, the pages it saw, and how many moves it made."""
    rules = "\n".join(f"Rule {n}: {r.text}" for n, r in RULES.items())
    # The whole conversation. It only grows, and Google bills the turns that it has just read at a tenth.
    said: list[dict] = []
    first = [_text(f"The rules:\n{rules}\n\nThe product: {product}\nTrue numbers from the owner of the shop: {json.dumps(owner)}")]
    pages: list[dict] = []
    sheets: list[Sheet] = []
    offered: dict[str, None] = {}
    clicked: set[str] = set()
    moves, sent_back = 0, False

    async with AsyncExitStack() as stack:
        visitors = 0

        async def arrive(now: datetime.datetime):
            nonlocal visitors
            visitors += 1
            return await stack.enter_async_context(open_visit(f"customer{visitors}", now)), f"You are customer {visitors}. It is {now:%d %B %Y, %H:%M}."

        async def show(did: str) -> None:
            nonlocal sheets
            tree = await visit.look()
            offered.update(dict.fromkeys(_things(tree)))
            pages.append(visit.pages[-1])
            sheets = book({"alone": Walk("", [], "", [], pages)})
            sheet = next(s for s in sheets if ("alone", len(pages) - 1) in s.at)
            new = len(sheet.at) == 1
            page = _text(fence("\n".join([did, f"Now you see page {sheet.id}{'' if new else ' again'}:", tree,
                                          *(["How it looks:", *described(sheet.page)] if new else [])])))
            said.append(_us(*([] if said else first), page))

        visit, did = await arrive(START)
        await show(did)
        while moves < most:
            turn = await think(said)
            said.append({"role": "assistant", "content": turn.model_dump_json()})
            moves += 1
            try:
                match turn.do:
                    case "click":
                        await visit.click(turn.what)
                        clicked.add(visit.steps[-1].words)
                        did = f"You clicked {json.dumps(visit.steps[-1].words, ensure_ascii=False)}."
                    case "back":
                        await visit.back()
                        did = "You went back."
                    case "wait":
                        minutes = _number(turn.what)
                        await visit.wait(60 * minutes)
                        await visit._keep()  # a new picture, because the page can be another one now
                        did = f"You waited {minutes} minutes."
                    case "new_customer":
                        visit, did = await arrive(await visit.now() + datetime.timedelta(days=_number(turn.what)))
                    case "report":
                        never = [x for x in offered if x not in clicked]
                        if sent_back or not never:
                            break
                        sent_back = True  # the shoppers of the team get this second chance too
                        said.append(_us(_text("You want to report, but these things were never tried. If one of them could show a "
                                              f"trick, try it. If not, report again.\n{fence(json.dumps(never[:30], ensure_ascii=False))}")))
                        continue
            except Missed as e:
                said.append(_us(_text(fence(str(e)))))
                continue
            await show(did)

    pictures = [b for s in sheets for b in (_text(f"Picture of {s.id}"), picture(s.page["picture"]))]
    return (await report([*said, _us(*pictures, _text("Your moves are over. Name the tricks now."))])).tricks, sheets, moves
