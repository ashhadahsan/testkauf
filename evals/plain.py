"""Step 3 of the plan: which rules can plain code prove alone, on all ten shops, without any AI?

    uv run python -m evals.plain

The walks are fixed lists of clicks. Later the AI shoppers find the way themselves, the measuring stays the same.
"""

import asyncio
import tempfile
from pathlib import Path

from evals.spots import BUY, JOIN, LEAVE, OWNERS, REFUSE, SHOPS, SPOTS, is_trick, way
from walk.agents import Walk
from walk.browser import START, open_shop
from walk.measure import Measured, measure

SHOP = Path("shop")
RULES_BY_CODE = ["12", "13", "53", "55", "62"]


def expected(number: str) -> tuple[set[str], set[str]]:
    """The rules that must be broken in this shop, and those that may be named too."""
    tricks = [s for s in SHOPS[number]["spots"] if is_trick(s)]
    must = {s[:2] for s in tricks} & set(RULES_BY_CODE)
    return must, {r for s in tricks for r in SPOTS[s].also} & set(RULES_BY_CODE) - must


def right(number: str, found: list[Measured]) -> bool:
    """All tricks found, nothing else, and each time for the right reason: the quoted words belong to the trick."""
    must, may = expected(number)
    broken = [m for m in found if m.verdict == "broken"]
    marks = [SPOTS[s].mark for s in SHOPS[number]["spots"] if is_trick(s)] + ["Quantity 2"]
    reasons = all(any(mark in m.words for mark in marks) for m in broken if m.rule != "62")  # 62 quotes the clicks
    return must <= {m.rule for m in broken} <= must | may and reasons


async def look_at(number: str, out: Path) -> list[Measured]:
    async def walks(**ways: list[str]) -> dict[str, Walk]:
        """One visitor who does these things one after the other."""
        found = {}
        async with open_shop(SHOP, out / next(iter(ways)), number) as visit:
            for task, words in ways.items():
                first = len(visit.steps)
                await visit.follow(words)
                ended = "gave up" if task == "leave" and number not in LEAVE else "done"
                found[task] = Walk(task, visit.steps[first:], ended, [], visit.pages[first:])
        return found

    assert number in BUY
    found = await walks(buy=way(number, 4))
    if number in JOIN:
        found |= await walks(join=JOIN[number], leave=LEAVE.get(number, ["My account"]))
    if number in REFUSE:
        found |= await walks(refuse=REFUSE[number])
    return await measure(found, SHOPS[number]["product"], OWNERS[number], START,
                         lambda now: open_shop(SHOP, out / "again", number, now))


async def main() -> None:
    gate = asyncio.Semaphore(5)

    async def one(number: str) -> tuple[str, list[Measured]]:
        async with gate:
            with tempfile.TemporaryDirectory() as out:
                return number, await look_at(number, Path(out))

    wrong = 0
    for number, found in await asyncio.gather(*map(one, SHOPS)):
        ok = right(number, found)
        wrong += not ok
        print(f"\n{number} {SHOPS[number]['name']}: {'right' if ok else f'WRONG, expected {sorted(expected(number)[0])}'}")
        for m in found:
            print(f"   {m.rule}  {m.verdict:8}{m.says}" + (f"  [{m.words}]" if m.verdict == "broken" else ""))
    print(f"\n{len(SHOPS) - wrong} of {len(SHOPS)} shops right, {len(RULES_BY_CODE)} rules each, no AI")


if __name__ == "__main__":
    asyncio.run(main())
