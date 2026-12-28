"""Step 1 of the plan: can one AI shopper join and leave the demo shop, 5 times out of 5, and what does it cost?

    GOOGLE_API_KEY=... uv run python -m evals.first gemini-3.5-flash-lite

The shop decides if it worked and counts the clicks for itself. The shopper's own word is not enough.
"""

import asyncio
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

from walk.agents import Purse, shopper, walk
from walk.browser import open_shop
from walk.desk import WHOLE

RUNS = Path("runs")
TASKS = [("Join", "Become a member of the club.", "yes"), ("Leave", "End your membership of the club.", "no")]


async def visit_once(number: int, model: str, purse: Purse) -> list[dict]:
    rows = []
    async with open_shop(Path("shop"), RUNS / f"first-{model}" / str(number)) as visit:
        for name, task, member in TASKS:
            start = time.monotonic()
            done = await walk(visit, task, shopper(model, purse))
            rows.append({"visit": number, "task": name, "ended": done.ended, "clicks": done.clicks,
                         "right": done.ended == "done" and await visit.stored("member") == member,
                         "count_right": visit.clicks == int(await visit.stored("clicks") or 0),
                         "looks": len(done.thoughts), "seconds": round(time.monotonic() - start, 1),
                         "steps": [asdict(s) for s in done.steps], "thoughts": done.thoughts})
    return rows


async def main(model: str, times: int = 5) -> None:
    purse = Purse(RUNS / "spent.json", WHOLE)
    before = purse.spent
    found = await asyncio.gather(*(visit_once(n + 1, model, purse) for n in range(times)), return_exceptions=True)
    rows = [row for one in found if isinstance(one, list) for row in one]
    for problem in (x for x in found if isinstance(x, BaseException)):
        print("A visit broke:", type(problem).__name__, str(problem)[:200])
    for r in rows:
        print(f"{r['visit']}  {r['task']:6}{'right' if r['right'] else 'WRONG':7}{r['clicks']:2} clicks  "
              f"{r['seconds']:5}s  count {'right' if r['count_right'] else 'WRONG'}  {r['ended']}")
    looks, usd = sum(r["looks"] for r in rows), purse.spent - before
    print(f"\n{model}: {sum(r['right'] for r in rows)} of {times * len(TASKS)} walks right, ${usd:.4f} for {looks} moves, "
          f"${usd / max(looks, 1):.5f} each. Spent in total: ${purse.spent:.3f} of ${purse.limit:.2f}")
    (RUNS / f"first-{model}.json").write_text(json.dumps({"model": model, "usd": usd, "rows": rows}, indent=1))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
