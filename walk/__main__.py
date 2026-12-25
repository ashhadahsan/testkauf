"""Check one demo shop from the first click to your answer.

    uv run python -m walk 01            starts, or goes on where run "01" stopped
    uv run python -m walk 01 second     another run of the same shop, with the name "second"

It needs GOOGLE_API_KEY. One run stops itself at $1.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from walk.agents import (
    DEFENDER,
    DETECTIVE,
    READER,
    RETHINK,
    Answer,
    Claims,
    Defence,
    Purse,
    Readings,
    Think,
    agent,
    shopper,
)
from walk.browser import START, open_browser, open_shop
from walk.graph import Team, go, open_desk
from walk.rules import RULES

RUNS = Path("runs")
WORKER = os.getenv("WORKER_MODEL", "gemini-3.8-flash")
OTHER = os.getenv("DEFENDER_MODEL", "gemini-4-hydrogen")  # better from another company, so that both do not make the same mistakes


def team(number: str, out: Path, purse: Purse, browser, shop: Path = Path("shop"), customers: Think | None = None) -> Team:
    product = json.loads((shop / f"shops/{number}.json").read_text())["product"]
    owner = json.loads(Path(f"owners/{number}.json").read_text())
    return Team(lambda name, now=START: open_shop(shop, out / name, number, now, browser), product, owner,
                customers or shopper(WORKER, purse),
                read=agent(WORKER, purse, READER, Readings),
                detect=agent(WORKER, purse, DETECTIVE, Claims, "medium", most_out=12_000, seconds=90),
                rethink=agent(WORKER, purse, RETHINK, Answer),
                defend=agent(OTHER, purse, DEFENDER, Defence))


def show(findings: dict[str, dict]) -> None:
    for i, f in findings.items():
        print(f"\n{i}  {f['status'].upper():9} {RULES[f['rule']].name} (rule {f['rule']}), page {f['page']}\n    “{f['quote']}”\n    {f['says']}")
        for x in f["facts"]:
            print(f"    - {x}")
        for x in f["talk"]:
            print(f"    {x['by']}: {x['text'] or 'agrees'}")
        if f["person"]:
            print(f"    you: {'agree' if f['person']['agree'] else 'not a trick'}")


async def main(number: str, name: str = "") -> None:
    out = RUNS / "shops" / (name or number)
    purse = Purse(out / "spent.json", 1.00, whole=Purse(RUNS / "spent.json", 3.00))
    async with open_browser() as browser, open_desk(RUNS / "desk.db") as graph:
        with_team = team(number, out, purse, browser)
        state = await go(graph, out.name, with_team)
        show(state["findings"])
        while state["waiting"]:
            print(f"\n${purse.spent:.3f} so far. Your answer for each open finding: a = agree, n = not a trick, or a note to look again")
            answer: dict = {"agree": [], "no": [], "again": {}}
            for i, f in state["findings"].items():
                if f["status"] in ("agreed", "disputed") and not f["person"]:
                    said = input(f"{i} {RULES[f['rule']].name}: ").strip()
                    if said in ("a", "n"):
                        answer["agree" if said == "a" else "no"].append(i)
                    elif said:
                        answer["again"][i] = said
            state = await go(graph, out.name, with_team, answer)
            show({i: f for i, f in state["findings"].items() if i in answer["again"]})
        print(f"\nDone. {sum(bool(f['person'] and f['person']['agree']) for f in state['findings'].values())} tricks, ${purse.spent:.3f}")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
