"""Step 7 of the plan: the numbers. Ten shops, 30 tricks, 30 fair look-alikes, three ways to test, three rounds.

    GOOGLE_API_KEY=... uv run python -m evals.numbers try alone 06    a try with open shops. Nothing is kept
    GOOGLE_API_KEY=... uv run python -m evals.numbers                 everything that is not done yet
    GOOGLE_API_KEY=... uv run python -m evals.numbers team 1 01 02    only this way, this round and these shops
    uv run python -m evals.numbers show alone 1 06                    everything that was named, to read it. No key
    uv run python -m evals.numbers table                              the table for the README. No key

The ways: only the code (it needs the shoppers, but no judges), one agent that does everything alone, and the team. The code
gets the walks of the team, so it is not run again. All results are in evals/results, one line for one test.
"""

import asyncio
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path

from evals.alone import ALONE, Report, Turn, alone
from evals.spots import LOCKED, OWNERS, SHOPS, SPOTS, is_trick
from walk.agents import Purse, agent, shopper
from walk.browser import open_browser, open_shop
from walk.desk import LIMIT, RUNS, WHOLE, WORKER, team
from walk.graph import go, open_desk
from walk.proof import has

RESULTS = Path("evals/results")
SHOP = Path("shop")
AT_ONCE = {"team": 3, "alone": 5}  # shops at the same time. A team sends five customers into its shop

# These rules are about one place, so a claim must point at a page with the trick on it. The others are about the whole way.
PLACE = {"13", "14", "53", "54", "55", "56", "57", "58", "59", "60", "61"}


# ---------------------------------------------------------------- counting

def line_of(number: str, findings: dict[str, dict], pages_of: Callable[[dict], list[dict]]) -> list[dict]:
    """What we keep of each finding. near: the spots of this shop that are on the pages it points at."""
    keep = ("rule", "page", "quote", "says", "by", "status", "talk")
    return [{**{k: f[k] for k in keep if k in f},
             "near": [s for s in SHOPS[number]["spots"] if any(has(page, x) for page in pages_of(f) for x in (SPOTS[s].mark, *SPOTS[s].near))]}
            for f in findings.values()]


def score(number: str, findings: list[dict]) -> tuple[set[str], set[str], list[dict]]:
    """The tricks that were found, the fair look-alikes that were accused, and all other wrong claims."""
    spots = {s[:2]: s for s in SHOPS[number]["spots"]}  # no shop has two spots for the same rule
    also = {r for s in spots.values() if is_trick(s) for r in SPOTS[s].also}
    found, accused, other = set(), set(), []
    for f in findings:
        spot = spots.get(f["rule"])
        here = spot and (f["rule"] not in PLACE or spot in f["near"])
        if f["status"] == "dropped":
            continue
        if here and is_trick(spot):
            found.add(spot)
        elif f["rule"] in also:
            continue
        elif here:
            accused.add(spot)
        else:
            other.append(f)
    return found, accused, other


def table(lines: list[dict]) -> str:
    """Three numbers in a cell are three rounds."""
    team = [x for x in lines if x["way"] == "team"]
    ways = {"Only the code": [{**x, **x["walk"], "findings": [f for f in x["findings"] if f["by"] == "code"]} for x in team],
            "One agent": [x for x in lines if x["way"] == "alone"], "The team": team}
    shops = {x["shop"] for x in lines}
    spots = [s for n in shops for s in SHOPS[n]["spots"]]

    def tricks(of: set[str]) -> int:
        return sum(is_trick(s) for n in of for s in SHOPS[n]["spots"])

    def rounds(runs: list[dict], count: Callable[[dict], int]) -> str:
        return ", ".join(str(sum(count(x) for x in runs if x["round"] == r)) for r in sorted({x["round"] for x in runs}))

    def mean(runs: list[dict], key: str, form: str) -> str:
        all_ = [x[key] for x in runs if x[key] is not None]
        return form.format(sum(all_) / len(all_)) if all_ else ""

    def row(name: str, cell: Callable[[list[dict]], str]) -> str:
        return f"| {name} | " + " | ".join(cell(runs) for runs in ways.values()) + " |"

    def found_in(of: set[str]) -> Callable[[list[dict]], str]:
        return lambda runs: rounds([x for x in runs if x["shop"] in of], lambda x: len(score(x["shop"], x["findings"])[0]))

    return "\n".join([
        "| | " + " | ".join(ways) + " |", "|---|" + "---|" * len(ways),
        row(f"Tricks found in the open shops, of {tricks(shops - LOCKED)}", found_in(shops - LOCKED)),
        row(f"Tricks found in the locked shops, of {tricks(shops & LOCKED)}", found_in(shops & LOCKED)),
        row(f"Fair look-alikes accused, of {len(spots) - tricks(shops)}", lambda runs: rounds(runs, lambda x: len(score(x["shop"], x["findings"])[1]))),
        row("Other wrong accusations", lambda runs: rounds(runs, lambda x: len(score(x["shop"], x["findings"])[2]))),
        row("Cost for one shop", lambda runs: mean(runs, "usd", "${:.2f}")),
        row("Time for one shop", lambda runs: mean(runs, "seconds", "{:.0f} s")),
    ])


def read() -> list[dict]:
    return [json.loads(x) for f in sorted(RESULTS.glob("*.jsonl")) for x in f.read_text().splitlines()]


def show(line: dict) -> None:
    found, accused, other = score(line["shop"], line["findings"])
    tricks = {s for s in SHOPS[line["shop"]]["spots"] if is_trick(s)}
    print(f"\n===== {line['way']} {line['shop']} {SHOPS[line['shop']]['name']}, round {line['round']}: found {sorted(found)}, missed "
          f"{sorted(tricks - found)}, accused {sorted(accused)}, other {[f['rule'] for f in other]}, ${line['usd']:.3f}, {line['seconds']} s")
    for f in line["findings"]:
        print(f"  {f['rule']}  {f['page']:4} {f['status']:9} {'here: ' + ' '.join(f['near']) if f['near'] else '-':20} “{f['quote']}”\n"
              f"      {f['says']}")
        for x in f.get("talk", []):
            print(f"      {x['by']}: {x['text'] or 'agrees'}")


# ---------------------------------------------------------------- running

def clock() -> Callable[[], int | None]:
    """Seconds from now on. None if the computer slept in between, because then nobody knows them."""
    start, date = time.monotonic(), time.time()

    def seconds() -> int | None:
        gone = time.monotonic() - start  # this clock stands still while the computer sleeps, the date does not
        return round(gone) if time.time() - date - gone < 2 else None
    return seconds


async def with_team(number: str, out: Path, purse: Purse, browser, graph) -> dict:
    walkers = Purse(out / "shoppers.json", LIMIT, purse)  # so that we know what the shoppers cost without the judges
    crew, at, seconds = team(number, out, purse, browser, SHOP, shopper(WORKER, walkers)), {}, clock()
    crew.tell = lambda event: at.setdefault(event["type"], seconds())
    state = await go(graph, out.name, crew)

    def pages(f: dict) -> list[dict]:
        return [state["walks"][f["task"]]["pages"][p["at"]] for p in f["proof"]]

    return {"walk": {"usd": round(walkers.spent, 5), "seconds": at["measured"]}, "findings": line_of(number, state["findings"], pages)}


async def with_one(number: str, out: Path, purse: Purse, browser, graph) -> dict:
    tricks, sheets, moves = await alone(
        lambda name, now: open_shop(SHOP, out / name, number, now, browser), SHOPS[number]["product"], OWNERS[number],
        agent(WORKER, purse, ALONE, Turn), agent(WORKER, purse, ALONE, Report, "medium", most_out=12_000, seconds=90))
    page = {s.id: s.page for s in sheets}
    named = {str(i): {**t.model_dump(), "by": "alone", "status": "named"} for i, t in enumerate(tricks)}
    findings = line_of(number, named, lambda f: [page[f["page"]]] if f["page"] in page else [])
    for f in findings:
        f["real_quote"] = f["page"] in page and has(page[f["page"]], f["quote"])
    return {"moves": moves, "pages": len(sheets), "findings": findings}


async def main(*words: str) -> None:
    ways = [w for w in ("team", "alone") if w in words] or ["team", "alone"]
    rounds = [int(w) for w in words if w in ("1", "2", "3")] or [1, 2, 3]
    numbers = [w for w in words if w in SHOPS] or list(SHOPS)
    lines, trying = read(), "try" in words
    if "table" in words:
        done = {w: sum(x["way"] == w for x in lines) for w in ways}
        return print(table(lines) + f"\n\n{done} of {len(SHOPS) * 3} tests each")
    if "show" in words:
        for x in lines:
            if x["way"] in ways and x["round"] in rounds and x["shop"] in numbers:
                show(x)
        return
    if trying:
        numbers = [n for n in numbers if n not in LOCKED]  # nobody looks at the locked ones as long as the orders can change
    done = {(x["way"], x["shop"], x["round"]) for x in lines}
    jobs = [(w, n, r) for r in ([0] if trying else rounds) for w in ways for n in numbers if (w, n, r) not in done]
    whole, stamp, gate = Purse(RUNS / "spent.json", WHOLE), time.strftime("%m%d-%H%M%S"), {w: asyncio.Semaphore(n) for w, n in AT_ONCE.items()}
    before = whole.spent
    RESULTS.mkdir(exist_ok=True)

    async with open_browser() as browser, open_desk(RUNS / "numbers.db") as graph:
        async def one(way: str, number: str, round_: int) -> None:
            async with gate[way]:
                out = RUNS / "numbers" / f"{way}-{number}-{round_}-{stamp}"
                purse, seconds = Purse(out / "spent.json", LIMIT, whole), clock()
                try:
                    got = await {"team": with_team, "alone": with_one}[way](number, out, purse, browser, graph)
                except Exception as e:  # noqa: BLE001 the others go on, and the next start does this one again
                    return print(f"{way} {number} round {round_} STOPPED: {type(e).__name__} {e}", flush=True)
                line = {"way": way, "shop": number, "round": round_, "day": time.strftime("%Y-%m-%d"), "usd": round(purse.spent, 5),
                        "seconds": seconds(), **got}
                if trying:
                    show(line)
                    return
                with (RESULTS / f"{way}.jsonl").open("a") as f:
                    f.write(json.dumps(line, ensure_ascii=False) + "\n")
                print(f"{way} {number} round {round_} done, ${line['usd']:.3f}, {line['seconds']} s", flush=True)

        await asyncio.gather(*(one(*job) for job in jobs))
    print(f"\n{len(jobs)} tests, ${whole.spent - before:.3f}. Spent in total: ${whole.spent:.3f} of ${whole.limit:.2f}")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
