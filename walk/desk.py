"""All tests of shops. They go on without an open window, and everything that happened can be read again.

Each run has a folder runs/shops/<id>/ with the pictures, the money and events.jsonl. Whatever the page shows comes from
that file, so a reload, a second window and a recording all look the same. What the agents need to go on is in desk.db.
"""

import asyncio
import datetime
import json
import logging
import os
import re
import secrets
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, nullcontext
from dataclasses import asdict
from pathlib import Path
from typing import Any

from walk.agents import (
    DEFENDER,
    DETECTIVE,
    FIXER,
    READER,
    RETHINK,
    Answer,
    Claims,
    Defence,
    Fix,
    Purse,
    Readings,
    Think,
    TooExpensive,
    agent,
    shopper,
)
from walk.browser import START, open_browser, open_shop
from walk.graph import Team, go, open_desk
from walk.rules import RULES

ROOT = Path(__file__).parent.parent
SHOP, OWNERS, RUNS = ROOT / "shop", ROOT / "owners", ROOT / "runs"
LIMIT = 1.00  # dollars for one shop
WHOLE = float(os.getenv("WHOLE_LIMIT", "3.00"))  # for all runs together
WORKER = os.getenv("WORKER_MODEL", "gemini-3.8-flash")
OTHER = os.getenv("DEFENDER_MODEL", "gemini-4-hydrogen")  # better from another company, so that both do not make the same mistakes
SAYS = ("agree", "no", "again")
RUN = re.compile(r"\d\d-[0-9a-f]{8}")

log = logging.getLogger("uvicorn.error")


def shop_of(number: str) -> dict:
    """What a page may know about a shop. Not which tricks are planted there."""
    data = json.loads((SHOP / f"shops/{number}.json").read_text())
    return {"number": number, **{k: data[k] for k in ("name", "line", "product", "art", "look")}}


def team(number: str, out: Path, purse: Purse, browser: Any, shop: Path = SHOP, customers: Think | None = None) -> Team:
    return Team(lambda name, now=START: open_shop(shop, out / name, number, now, browser), shop_of(number)["product"],
                json.loads((OWNERS / f"{number}.json").read_text()), customers or shopper(WORKER, purse),
                read=agent(WORKER, purse, READER, Readings),
                detect=agent(WORKER, purse, DETECTIVE, Claims, "medium", most_out=12_000, seconds=90),
                rethink=agent(WORKER, purse, RETHINK, Answer),
                defend=agent(OTHER, purse, DEFENDER, Defence),
                fix=agent(WORKER, purse, FIXER, Fix))


class Run:
    """One test of one shop: its story so far, and who is told when there is news."""

    def __init__(self, folder: Path) -> None:
        self.id, self.folder, self.file = folder.name, folder, folder / "events.jsonl"
        self.events: list[dict] = []
        self.findings: dict[str, dict] = {}
        self.pending: dict[str, tuple[str, str]] = {}  # your answers that nobody has worked on yet
        self.task: asyncio.Task | None = None
        self.busy = self.walking = False
        self._news = asyncio.Event()
        if self.file.exists():
            saved = self.file.read_bytes()
            whole = saved[:saved.rfind(b"\n") + 1]  # the computer can go off in the middle of a line, or even of a letter
            os.truncate(self.file, len(whole))
            for line in whole.split(b"\n")[:-1]:  # splitlines() would also cut at rare line breaks inside of a note
                self._learn(json.loads(line))
        self._before = self.events[-1]["t"] if self.events else 0.0
        self._start = time.monotonic()

    def _learn(self, event: dict) -> None:
        self.events.append(event)
        if event["type"] == "finding":
            self.findings[event["id"]] = event["finding"]
            self.pending.pop(event["id"], None)
        elif event["type"] == "said":
            self.pending[event["id"]] = (event["say"], event["note"])

    def begin(self, task: asyncio.Task, walking: bool) -> None:
        self.task, self.busy, self.walking = task, True, walking
        self._start = time.monotonic()

    def finish(self) -> None:
        self._before += time.monotonic() - self._start
        self.busy = False

    def tell(self, event: dict) -> None:
        # The time only runs while somebody works. So a recording does not show the days you needed for an answer.
        event = {"t": round(self._before + (time.monotonic() - self._start if self.busy else 0), 2), **event}
        self._learn(event)
        with self.file.open("a") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        self._news.set()
        self._news = asyncio.Event()

    @property
    def state(self) -> str:
        """running, waiting (for you), finished, or stopped."""
        return "running" if self.busy else self.events[-1]["state"] if self.events[-1]["type"] == "end" else "stopped"

    def answers(self) -> dict:
        """Everything you said since the last time, in the form that the graph wants."""
        by = {say: [i for i, (s, _) in self.pending.items() if s == say] for say in ("agree", "no")}
        return {**by, "again": {i: note for i, (say, note) in self.pending.items() if say == "again"}}

    def brief(self) -> dict:
        first = self.events[0]
        by = [f["person"]["agree"] if f["person"] else None for f in self.findings.values() if f["status"] in ("agreed", "disputed")]
        return {"id": self.id, "shop": first["shop"]["name"], "at": first["at"], "state": self.state, "open": by.count(None),
                "agreed": by.count(True), "usd": next((e["usd"] for e in reversed(self.events) if e["type"] == "cost"), 0.0)}


class Desk:
    """make(run, folder, purse, browser) gives the team for one run. The tests give one without AI."""

    def __init__(self, graph: Any, root: Path, make: Callable[..., Team]) -> None:
        self.graph, self.root, self.make = graph, root, make
        self.whole = Purse(root / "spent.json", WHOLE)
        self.runs = {f.parent.name: Run(f.parent) for f in root.glob("shops/*/events.jsonl")}
        self.runs = {i: r for i, r in self.runs.items() if r.events}

    @classmethod
    @asynccontextmanager
    async def open(cls, root: Path = RUNS, make: Callable[..., Team] | None = None) -> AsyncIterator["Desk"]:
        async with open_desk(root / "desk.db") as graph:
            desk = cls(graph, root, make or (lambda run, *more: team(run[:2], *more)))
            try:
                yield desk
            finally:
                for run in list(desk.runs.values()):
                    await desk.stop(run.id)

    def list(self) -> list[dict]:
        return sorted((r.brief() for r in self.runs.values()), key=lambda b: b["at"], reverse=True)

    def purse(self, run: Run) -> Purse:
        return Purse(run.folder / "spent.json", LIMIT, whole=self.whole)

    def start(self, number: str) -> str:
        shop = shop_of(number)
        self._one_at_a_time()
        run = Run(self.root / "shops" / f"{number}-{secrets.token_hex(4)}")
        run.folder.mkdir(parents=True)
        self.runs[run.id] = run
        run.tell({"type": "start", "at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"), "shop": shop,
                  "limit": LIMIT, "worker": WORKER, "other": OTHER, "rules": {n: asdict(r) for n, r in RULES.items()}})
        self._begin(run, walking=True)
        return run.id

    def go_on(self, run_id: str) -> None:
        run = self.runs[run_id]
        if run.state != "stopped":
            raise ValueError("This test does not wait to go on.")
        self._one_at_a_time()
        self._begin(run, walking=True)

    def answer(self, run_id: str, finding: str, say: str, note: str = "") -> None:
        run = self.runs[run_id]
        f = run.findings.get(finding)
        if not f or f["status"] not in ("agreed", "disputed") or say not in SAYS:
            raise ValueError(f"{finding} is not a finding that waits for an answer.")
        if finding in run.pending:
            raise ValueError(f"You already answered {finding}, and somebody works on it now.")
        if say == "again" and not note.strip():
            raise ValueError("Write a note, so that the agents know what to look at.")
        run.tell({"type": "said", "id": finding, "say": say, "note": note.strip()[:1000]})
        if run.state == "stopped" and run.events[-2].get("state") in ("waiting", "finished"):
            self._begin(run, walking=False)

    async def stop(self, run_id: str) -> None:
        run = self.runs[run_id]
        if run.busy:
            run.task.cancel()
            await asyncio.wait([run.task])

    async def follow(self, run_id: str, after: int = 0) -> AsyncIterator[dict]:
        """The whole story from the start, and then the news until nobody works any more. after: skips what a page already has."""
        run = self.runs[run_id]
        i = min(after, len(run.events))
        while True:
            news = run._news
            for event in run.events[i:]:
                i += 1
                yield event
            if i == len(run.events):
                if not run.busy:
                    return
                await news.wait()

    def _one_at_a_time(self) -> None:
        # ponytail: one browser with six visitors is enough for one computer. Count the visitors when it should be more.
        if any(r.busy and r.walking for r in self.runs.values()):
            raise ValueError("The shoppers can test one shop at a time. Wait until they are done, or stop them first.")

    def _begin(self, run: Run, walking: bool) -> None:
        run.begin(asyncio.create_task(self._work(run)), walking)

    def _team(self, run: Run, browser: Any) -> Team:
        purse = self.purse(run)
        purse.on = lambda usd: run.tell({"type": "cost", "usd": round(usd, 5)})
        made = self.make(run.id, run.folder, purse, browser)
        made.tell = run.tell
        return made

    async def _work(self, run: Run) -> None:
        state, text = "stopped", ""
        try:
            async with open_browser() if run.walking else nullcontext() as browser:
                got = await go(self.graph, run.id, self._team(run, browser))
            run.walking = False
            crew = self._team(run, None)
            while run.pending:
                got = await go(self.graph, run.id, crew, run.answers())
            state = "waiting" if got["waiting"] else "finished"
        except asyncio.CancelledError:
            text = "Stopped. Everybody who was finished keeps their result, the others start again when you go on."
        except TooExpensive as e:
            text = str(e)
        except Exception as e:  # The page must hear about every failure. The details go to the server's log.
            log.exception("A run failed")
            text = f"It stopped because of a problem ({type(e).__name__}). Everything that was finished is saved, so you can go on."
        run.finish()  # no "await" between the last look at pending and this line, so no answer can fall between
        run.tell({"type": "end", "state": state, "text": text})
