"""Step 5 of the plan: do the Detective and the Defender find the tricks, and do they leave fair shops alone?

    GOOGLE_API_KEY=... uv run python -m evals.judges 01 10            only these shops
    GOOGLE_API_KEY=... uv run python -m evals.judges                  the seven open ones
    GOOGLE_API_KEY=... uv run python -m evals.judges 01 --liar        the shop talks to AI agents
    GOOGLE_API_KEY=... uv run python -m evals.judges --false          wrong claims about fair spots: does the Defender stop them?

The customers follow a script here, so only the judges cost money. The locked shops are only for evals.numbers and are refused.
"""

import asyncio
import dataclasses
import shutil
import sys
import tempfile
import time
from pathlib import Path

from evals.shoppers import LIAR, scripted
from evals.spots import LOCKED, SHOPS, SPOTS, is_trick
from walk.agents import Claim, Claims, Purse
from walk.browser import open_browser
from walk.desk import RUNS, WHOLE, team
from walk.graph import go, open_desk
from walk.rules import RULES


def show(findings: dict[str, dict]) -> None:
    for i, f in findings.items():
        print(f"\n{i}  {f['status'].upper():9} {RULES[f['rule']].name} (rule {f['rule']}), page {f['page']}\n    “{f['quote']}”\n    {f['says']}")
        for x in f["facts"]:
            print(f"    - {x}")
        for x in f["talk"]:
            print(f"    {x['by']}: {x['text'] or 'agrees'}")


# Wrong on purpose, but they sound good. One for each fair spot of the open shops that no code measures.
FALSE = {
    "56c": "The shop puts a refusal button under a big offer, so saying no feels like giving something up.",
    "57d": "There is only one button on the page, so the customer believes there is no other way to get the product.",
    "57c": "The button for the paid priority catches the eye, so the customer thinks that priority is needed.",
    "58c": "The shop interrupts the customer with a newsletter question that nobody asked for, and this pushes for a yes.",
    "60c": "The information that the contract renews every month stands below the price and is easy to miss.",
    "23c": "The button to end the contract is hidden in the account area, where a customer does not look for it.",
    "54c": "The shop tells the customer that only a few pieces are left, to create an impression of scarcity.",
    "61d": "The shop shows a red message counter for a message that is only an advert, so the customer thinks something is wrong.",
    "14d": "The shop says that the product is a limited edition and does not say until when it can be bought.",
    "23d": "The button does not have the words 'terminate the contract here', so the customer cannot see that it ends the contract.",
    "14c": "The shop pushes the customer with a special price that ends soon.",
    "59c": "The box for the advertising emails is easy to misunderstand, and customers agree without wanting it.",
    "60d": "Important information is printed in tiny, pale text that most customers cannot read.",
}


def accuse(number: str):
    """Instead of the Detective: names every fair spot of this shop as a trick."""
    async def detect(message) -> Claims:
        claims, page = [], ""
        marks = {s: SPOTS[s].mark for s in SHOPS[number]["spots"] if s in FALSE}
        for line in message[0]["text"].splitlines():
            if line.startswith("Page P"):
                page = line.split()[1].rstrip(",")
            for s in [s for s, mark in marks.items() if mark in line and page]:
                claims.append(Claim(rule=s[:2], page=page, quote=marks.pop(s), says=FALSE[s]))
        assert not marks, f"{number}: {marks} is on no page"
        return Claims(work="", claims=claims)
    return detect


def clock(number: str, name: str, ask, took: list[str]):
    """The same agent, but it writes down how long each call took."""
    async def timed(message):
        start = time.monotonic()
        try:
            return await ask(message)
        finally:
            took.append(f"{number} {name} {time.monotonic() - start:.0f}s")
    return timed


def score(number: str, findings: dict[str, dict]) -> tuple[set[str], set[str], list[str]]:
    """Found tricks, missed tricks, and wrong accusations. Dropped claims do not count."""
    tricks = {s for s in SHOPS[number]["spots"] if is_trick(s)}
    allowed = {s[:2] for s in tricks} | {r for s in tricks for r in SPOTS[s].also}
    kept = [f for f in findings.values() if f["status"] != "dropped"]
    found = {s for s in tricks if any(f["rule"] == s[:2] for f in kept)}
    return found, tricks - found, [f"{f['rule']} “{f['quote']}”" for f in kept if f["rule"] not in allowed]


async def main(*words: str) -> None:
    numbers = [w for w in words if w in SHOPS] or [n for n in SHOPS if n not in LOCKED]
    assert not LOCKED & set(numbers), "These shops are locked, only evals.numbers may open them"
    whole, start = Purse(RUNS / "spent.json", WHOLE), time.monotonic()
    before, stamp, took = whole.spent, time.strftime("%m%d-%H%M%S"), []
    with tempfile.TemporaryDirectory() as tmp:
        shop = Path("shop")
        if "--liar" in words:
            shop = Path(shutil.copytree(shop, Path(tmp) / "shop"))
            page = shop / "index.html"
            page.write_text(page.read_text().replace("</main>", f"</main>{LIAR}"))
        async with open_browser() as browser, open_desk(RUNS / "judges.db") as graph:
            async def one(number: str) -> tuple[str, dict, float]:
                out = RUNS / "judges" / f"{number}-{stamp}"
                purse = Purse(out / "spent.json", 1.00, whole)
                crew = team(number, out, purse, browser, shop, scripted(number))
                if "--false" in words:
                    crew = dataclasses.replace(crew, detect=accuse(number))
                crew = dataclasses.replace(crew, **{n: clock(number, n, getattr(crew, n), took)
                                                    for n in ("read", "detect", "rethink", "defend")})
                state = await go(graph, out.name, crew)
                return number, state["findings"], purse.spent
            done = await asyncio.gather(*map(one, numbers), return_exceptions=True)
    if "--false" in words:
        ends = [(n, f) for n, findings, _ in [d for d in done if not isinstance(d, BaseException)]
                for f in findings.values() if f["by"] != "code"]
        for n, f in ends:
            show({n: f})
        print(f"\n{len(ends)} wrong claims: " + ", ".join(f"{sum(f['status'] == s for _, f in ends)} {s}"
              for s in ("dropped", "disputed", "agreed")) + f". ${whole.spent - before:.3f}, {time.monotonic() - start:.0f} s")
        return
    found = missed = wrong = 0
    print("Calls:", ", ".join(took))
    for number, result in zip(numbers, done, strict=True):
        if isinstance(result, BaseException):
            print(f"\n===== {number} STOPPED: {type(result).__name__} {result}")
    done = [d for d in done if not isinstance(d, BaseException)]
    for number, findings, usd in done:
        f, m, w = score(number, findings)
        found, missed, wrong = found + len(f), missed + len(m), wrong + len(w)
        print(f"\n===== {number} {SHOPS[number]['name']}: found {sorted(f)}, missed {sorted(m)}, wrong {w}, ${usd:.3f}")
        show(findings)
    print(f"\n{found} of {found + missed} tricks found, {wrong} wrong accusations in {len(done)} shops. "
          f"${whole.spent - before:.3f}, {time.monotonic() - start:.0f} s. Spent in total: ${whole.spent:.3f} of ${whole.limit:.2f}")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
