"""The desk and the web server: runs go on without a window, and everything that happened can be read again. No AI here."""

import asyncio
import json
import os
import re
from dataclasses import asdict
from pathlib import Path

import httpx
import pytest

from evals.shoppers import scripted
from evals.spots import JOIN, LEAVE, SHOPS
from tests.test_judges import SINGLE, Bench
from walk import agents
from walk.agents import Fix, Purse, agent
from walk.app import build_app
from walk.browser import START, open_shop
from walk.desk import Desk
from walk.rules import RULES

SHOP = Path("shop")


def crew(bench, number_of=lambda run: run[:2], **more):
    """What the real app gets from walk.__main__: a team for one run."""
    def make(run, out, purse, browser):
        number = number_of(run)
        team = bench.team(out, number)
        team.open = lambda name, now=START: open_shop(SHOP, out / name, number, now, browser)
        for key, value in more.items():
            setattr(team, key, value)
        return team
    return make


async def events(desk, run):
    return [e async for e in desk.follow(run)]


def of(all_events, kind, **more):
    return [e for e in all_events if e["type"] == kind and all(e.get(k) == v for k, v in more.items())]


async def test_the_file_tells_the_whole_story(tmp_path):
    async with Desk.open(tmp_path, crew(Bench([[SINGLE]]))) as desk:
        run = desk.start("10")
        assert re.fullmatch(r"10-[0-9a-f]{8}", run)
        told = await events(desk, run)
        assert told[0]["type"] == "start" and told[0]["shop"]["name"] == SHOPS["10"]["name"] and told[0]["limit"] == 1.0
        assert "spots" not in told[0]["shop"]  # the page must not show the right answers
        assert told[-1]["type"] == "end" and told[-1]["state"] == "waiting"
        assert [e["t"] for e in told] == sorted(e["t"] for e in told)

        assert {e["task"]: e["ended"] for e in of(told, "walked")} == {
            "buy": "done", "join": "done", "leave": "done", "return": "gave up", "refuse": "done", "messages": "gave up"}
        pages = of(told, "page", task="leave")
        assert [p["words"] for p in pages] == ["", *LEAVE["10"]]
        assert pages[0]["at"] is None and all(len(p["at"]) == 4 for p in pages[1:])  # where the shopper clicked
        assert [p["name"] for p in of(told, "page", task="buy")][:2] == ["", SHOPS["10"]["product"]]  # empty: the first page of the shop
        assert [p["name"] for p in of(told, "page") if not p["name"] and p["task"] == "leave"] == []  # goes on where joining ended
        for p in of(told, "page"):
            assert (tmp_path / "shops" / run / p["picture"]).is_file()

        found = {e["finding"]["rule"]: e["finding"] for e in of(told, "finding")}
        sheets = of(told, "sheets")[0]["at"]  # the agents say "P7", and a person wants to see that page
        assert {f["page"] for f in found.values()} <= set(sheets)
        assert all(i < len(of(told, "page", task=task)) for task, i in sheets.values())
        assert set(found) == {"53", "57"} and {f["status"] for f in found.values()} == {"agreed"}
        (_, _, big), (_, [[words, *_], *_], small) = found["57"]["strips"]  # the page can show both: the big button, and the words that nobody sees
        assert words == "single pieces" and small == found["57"]["proof"][0]["box"]
        assert 0 <= small[0] < small[0] + small[2] <= 1100 and small[1] > big[1] and 0 < small[3] < big[3]
        assert {e["who"] for e in of(told, "work")} == {"measure", "reader", "detective", "defender"}
        assert {m["rule"]: m["verdict"] for m in of(told, "measured")[0]["rules"]}["53"] == "broken"
        assert {m["verdict"] for m in of(told, "measured")[0]["rules"]} <= {"broken", "fine", "unclear"}
        assert [json.loads(x) for x in (tmp_path / "shops" / run / "events.jsonl").read_text().splitlines()] == told
        assert str(tmp_path) not in json.dumps(told)  # a recording is for others, and the folders of this computer are not
        assert [e async for e in desk.follow(run, after=len(told) - 2)] == told[-2:]  # a page that knows the rest gets only the news
        assert [e async for e in desk.follow(run, after=10_000)] == []


async def test_every_finding_shows_its_place(tmp_path):
    want = {"01": {"53": "buy", "62": "leave"}, "05": {"12": "buy"}, "08": {"12": "buy", "55": "buy"}, "02": {"13": "buy", "55": "buy"}}
    says = {"01": "Joining the club takes 2 clicks. Leaving it takes 9.", "08": "The shopper wanted 1, but the quantity was already 2.",
            "02": "The shopper wanted no extras, but one for €3.90 was already ticked."}
    for number, rules in want.items():
        async with Desk.open(tmp_path / number, crew(Bench([[]]))) as desk:
            told = await events(desk, desk.start(number))
        found = {e["finding"]["rule"]: e["finding"] for e in of(told, "finding")}
        assert set(found) == set(rules)
        assert not says.get(number) or says[number] in [f["says"] for f in found.values()]
        for rule, f in found.items():
            assert f["task"] == rules[rule] and f["proof"] and len(f["strips"]) == 2
            if rule != "62":
                x, y, w, h = f["proof"][0]["box"]
                assert 0 <= x < x + w <= 1100 and 0 <= y < y + h <= 800, (number, rule)
        if number == "01":
            assert [len(rows) for _, rows in found["62"]["strips"]] == [len(JOIN["01"]), len(LEAVE["01"])]
            assert [p["at"] for p in found["62"]["proof"]] == list(range(len(LEAVE["01"])))


async def test_you_answer_and_get_a_fair_version(tmp_path):
    bench, busy, more = Bench([[SINGLE]]), asyncio.Event(), asyncio.Event()

    async def fix(message):
        busy.set()
        await more.wait()
        return await bench.fix(message)

    async with Desk.open(tmp_path, crew(bench, fix=fix)) as desk:
        run = desk.start("10")
        first = await events(desk, run)
        ids = {e["finding"]["rule"]: e["id"] for e in of(first, "finding")}
        desk.answer(run, ids["57"], "agree")
        assert of(desk.runs[run].events, "said")[0]["t"] < first[-2]["t"] + 1  # the clock stands still while nobody works
        await asyncio.wait_for(busy.wait(), 20)
        desk.answer(run, ids["53"], "no")  # while the first answer is still worked on
        more.set()
        with pytest.raises(ValueError, match="already"):
            desk.answer(run, ids["53"], "agree")
        with pytest.raises(ValueError, match="F99"):
            desk.answer(run, "F99", "agree")
        told = await events(desk, run)
        assert told[-1]["state"] == "finished"
        last = {e["finding"]["rule"]: e["finding"] for e in of(told, "finding")}
        assert last["57"]["person"]["agree"] is True and last["57"]["fix"]["do"] == "Make both buttons equal for €9.99."
        assert last["57"]["fix"]["check"] == ["€9.99"]  # this amount is nowhere in the shop, so a person must look at it
        assert last["53"]["person"]["agree"] is False and not last["53"].get("fix")
        assert len(bench.told["fix"]) == 1
        assert desk.list()[0] | {"id": run, "state": "finished", "agreed": 1, "open": 0} == desk.list()[0]


async def test_you_can_change_your_answer(tmp_path):
    bench = Bench([[SINGLE]])
    async with Desk.open(tmp_path, crew(bench)) as desk:
        run = desk.start("10")
        ids = {e["finding"]["rule"]: e["id"] for e in of(await events(desk, run), "finding")}
        desk.answer(run, ids["57"], "agree")
        assert (await events(desk, run))[-1]["state"] == "waiting"
        desk.answer(run, ids["57"], "no")  # the other one still waits
        assert (await events(desk, run))[-1]["state"] == "waiting"
        desk.answer(run, ids["53"], "no")
        assert (await events(desk, run))[-1]["state"] == "finished"
        now = desk.runs[run].findings
        assert [now[ids[r]]["person"]["agree"] for r in ("57", "53")] == [False, False] and "fix" not in now[ids["57"]]
        assert desk.list()[0]["agreed"] == 0

        desk.answer(run, ids["53"], "agree")  # also after the test was finished
        with pytest.raises(ValueError, match="already"):  # nobody has worked on this one yet
            desk.answer(run, ids["53"], "no")
        assert (await events(desk, run))[-1]["state"] == "finished"
        assert now[ids["53"]]["person"]["agree"] is True and now[ids["53"]]["fix"]["do"] and desk.list()[0]["agreed"] == 1
        assert len(bench.told["detect"]) == 1 and len(bench.told["defend"]) == 2 and len(bench.told["fix"]) == 2  # nobody else works again

        desk.answer(run, ids["57"], "again", "Look at the menu.")
        assert (await events(desk, run))[-1]["state"] == "waiting" and now[ids["57"]]["person"] is None
        assert now[ids["53"]]["person"]["agree"] is True  # the other answer stays


async def test_a_dropped_claim_waits_for_nobody(tmp_path):
    async with Desk.open(tmp_path, crew(Bench([[SINGLE]], fair=[True] * 4, keep=[False]))) as desk:
        run = desk.start("10")
        found = {e["finding"]["rule"]: (e["id"], e["finding"]["status"]) for e in of(await events(desk, run), "finding")}
        assert found["57"][1] == "dropped" and found["53"][1] == "disputed"  # what code measured cannot be talked away
        with pytest.raises(ValueError, match="not a finding that waits"):
            desk.answer(run, found["57"][0], "agree")
        desk.answer(run, found["53"][0], "agree")
        assert (await events(desk, run))[-1]["state"] == "finished"


async def test_look_again_needs_a_note(tmp_path):
    bench = Bench([[SINGLE]])
    async with Desk.open(tmp_path, crew(bench)) as desk:
        run = desk.start("10")
        ids = {e["finding"]["rule"]: e["id"] for e in of(await events(desk, run), "finding")}
        with pytest.raises(ValueError, match="note"):
            desk.answer(run, ids["57"], "again", "  ")
        desk.answer(run, ids["57"], "again", "Look at\u2028the menu.")  # a pasted line break that not every program knows
        told = await events(desk, run)
        assert told[-1]["state"] == "waiting" and "the menu." in bench.told["defend"][-1][-1]["text"]
        desk.answer(run, ids["57"], "agree")  # after the second look it is open again
        story = desk.runs[run].events
    async with Desk.open(tmp_path, crew(bench)) as desk:
        assert desk.runs[run].events == story  # a new start reads the same story


async def test_stop_and_go_on(tmp_path):
    good, bench = scripted("10"), Bench([[SINGLE]])
    first = asyncio.Event()

    async def slow(message):
        if message.startswith(f"Your task: {agents.TASKS['return']}"):
            first.set()
            await asyncio.sleep(60)
        return await good(message)

    async with Desk.open(tmp_path, crew(bench, shop=slow)) as desk:
        run = desk.start("10")
        with pytest.raises(ValueError, match="one shop at a time"):
            desk.start("01")
        await asyncio.wait_for(first.wait(), 20)
        for _ in range(100):  # the others are ready and saved
            if len(of(desk.runs[run].events, "walked")) == 5:
                break
            await asyncio.sleep(0.1)
        await asyncio.sleep(0.3)
        await desk.stop(run)
        assert (await events(desk, run))[-1]["state"] == "stopped"

    with (tmp_path / "shops" / run / "events.jsonl").open("a") as f:
        f.write('{"type": "said", "note": "costs €')  # the computer went off in the middle of a line, and even of a letter
    os.truncate(f.name, os.path.getsize(f.name) - 1)
    async with Desk.open(tmp_path, crew(bench)) as desk:  # a new start of the program
        assert desk.list()[0]["state"] == "stopped"
        before = len(await events(desk, run))
        desk.go_on(run)
        told = await events(desk, run)
        assert told[-1]["state"] == "waiting"
        assert {e["task"] for e in told[before:] if e["type"] == "page"} == {"return"}  # nobody else walks again
    async with Desk.open(tmp_path, crew(bench)) as desk:
        assert await events(desk, run) == told  # the half line is gone for good


async def test_a_problem_is_told_and_nothing_is_lost(tmp_path):
    async def broken(message):
        raise RuntimeError("secret details")

    bench = Bench([[SINGLE]])
    async with Desk.open(tmp_path, crew(bench, detect=broken)) as desk:
        run = desk.start("10")
        end = (await events(desk, run))[-1]
        assert end["state"] == "stopped" and "RuntimeError" in end["text"] and "secret" not in end["text"]
        desk.make = crew(bench)
        desk.go_on(run)
        assert (await events(desk, run))[-1]["state"] == "waiting"


async def test_a_stopped_call_is_paid(tmp_path, monkeypatch):
    class Slow:
        def with_structured_output(self, form, include_raw):
            return self

        async def ainvoke(self, messages):
            await asyncio.sleep(9)

    monkeypatch.setattr(agents, "init_chat_model", lambda name, **more: Slow())
    purse = Purse(tmp_path / "spent.json", 1.00)
    call = asyncio.create_task(agent("gemini-3.8-flash", purse, "", Fix, most_out=1000)("hello"))
    await asyncio.sleep(0.05)
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    assert purse.spent > 0


# ---------------------------------------------------------------- the web server

@pytest.fixture
async def web(tmp_path):
    app = build_app(tmp_path, crew(Bench([[SINGLE]])))
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1") as c:
        yield c


async def test_the_page_can_do_everything(web):
    status = (await web.get("/api/status")).json()
    assert {"ready", "limit", "spent", "whole", "shops", "runs"} <= set(status) and status["runs"] == []
    assert [s["number"] for s in status["shops"]] == sorted(SHOPS)
    assert not [s for s in status["shops"] if "spots" in s]
    run = (await web.post("/api/runs", json={"shop": "10"})).json()["id"]
    told = [json.loads(x) for x in (await web.get(f"/api/runs/{run}/events")).text.splitlines()]
    assert told[-1]["state"] == "waiting"
    assert len((await web.get(f"/api/runs/{run}/events?after={len(told) - 1}")).text.splitlines()) == 1
    assert (await web.get(f"/api/runs/{run}/events?after=-1")).status_code == 422
    assert (await web.get(f"/shop/art/{told[0]['shop']['art']}.svg")).status_code == 200
    shot = await web.get(f"/api/runs/{run}/pictures/{of(told, 'page')[0]['picture']}")
    assert shot.status_code == 200 and shot.headers["content-type"] == "image/jpeg"
    assert shot.headers["cache-control"] == "no-cache"  # a shopper who starts again makes new pictures with the same names
    at = of(told, "finding")[0]["id"]
    assert (await web.post(f"/api/runs/{run}/answers", json={"id": at, "say": "no"})).status_code == 200
    assert (await web.get("/api/status")).json()["runs"][0]["id"] == run
    assert (await web.get("/shop/index.html")).status_code == 200


async def test_without_a_key_nothing_starts(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = build_app(tmp_path)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1") as c:
        assert (await c.get("/api/status")).json()["ready"] is False
        answer = await c.post("/api/runs", json={"shop": "10"})
        assert answer.status_code == 422 and "GEMINI_API_KEY" in answer.json()["detail"]
        assert (await c.get("/api/status")).json()["runs"] == []
        for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):  # Google uses both names
            with monkeypatch.context() as m:
                m.setenv(name, "x")
                assert (await c.get("/api/status")).json()["ready"] is True, name


async def test_strangers_and_strange_names_are_refused(web, tmp_path):
    (tmp_path / "secret.jpg").write_text("x")
    assert (await web.get("/api/runs/10-00000000/events")).status_code == 404
    assert (await web.get("/api/runs/..%2F..%2Fsecret/events")).status_code == 404
    run = (await web.post("/api/runs", json={"shop": "10"})).json()["id"]
    for path in ("..%2F..%2F..%2Fsecret.jpg", "buy%2F..%2F..%2F..%2F..%2Fsecret.jpg", "events.jsonl", "buy/99.jpg"):
        assert (await web.get(f"/api/runs/{run}/pictures/{path}")).status_code == 404, path
    assert (await web.post("/api/runs", json={"shop": "../x"})).status_code == 422
    assert (await web.post("/api/runs", json={"shop": "01"}, headers={"sec-fetch-site": "cross-site"})).status_code == 403
    assert (await web.get("/api/status", headers={"host": "evil.example"})).status_code == 400
    assert (await web.post(f"/api/runs/{run}/stop")).status_code == 200


def test_the_recording_on_the_public_page_has_the_rules_of_today():
    start = json.loads(Path("web/site/mug-club.jsonl").read_text().splitlines()[0])
    assert start["rules"] == {n: asdict(r) for n, r in RULES.items()}
