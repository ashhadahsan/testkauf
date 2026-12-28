"""The big test: the one agent that does everything alone, and how all results are counted. No AI here."""

import json
import re
from pathlib import Path

import pytest

from evals import numbers
from evals.alone import Report, Trick, Turn, _number, alone
from evals.numbers import PLACE, line_of, score, table
from evals.shoppers import scripted
from evals.spots import OWNERS, SHOPS, SPOTS, is_trick
from tests.test_judges import SINGLE, Bench
from walk.agents import send
from walk.browser import open_shop, ref
from walk.graph import go, open_desk
from walk.proof import has

SHOP = Path("shop")


# ---------------------------------------------------------------- one agent, everything alone

class Loner:
    """Makes these moves, one after the other, and keeps what it was told."""

    def __init__(self, *moves, tricks=()):
        self.moves, self.tricks, self.told, self.asked = list(moves), list(tricks), [], []

    async def think(self, message):
        self.told.append(list(message))
        do, what = self.moves.pop(0)
        if do == "click" and not what.startswith("e"):
            what = ref(text(message[-1:]), what[1:])
        return Turn(note=f"note {len(self.told)}", do=do, what=what)

    async def report(self, message):
        self.asked.append(list(message))
        return Report(work="", tricks=self.tricks)

    async def use(self, tmp_path, number, **more):
        return await alone(lambda name, now: open_shop(SHOP, tmp_path / name, number, now), SHOPS[number]["product"],
                           OWNERS[number], self.think, self.report, **more)


def text(turns):
    return "\n".join(b.get("text", "") for t in turns if t["role"] == "user" for b in t["content"])


async def test_one_agent_waits_and_comes_back_as_somebody_else(tmp_path):
    fern = Trick(rule="13", page="P3", quote="This price ends in", says="It starts again.")
    one = Loner(("click", "=Refuse all"), ("click", "=Small fern"), ("wait", "11"), ("new_customer", "3"), ("report", ""),
                ("report", ""), tricks=[fern])
    tricks, sheets, moves = await one.use(tmp_path, "02")
    assert tricks == [fern] and moves == 6
    assert "This price ends in" in " ".join(next(s for s in sheets if s.id == "P3").page["lines"])

    for before, after in zip(one.told, one.told[1:]):
        assert after[:len(before)] == before  # it forgets nothing, and what it already read costs only a tenth
    assert [t["role"] for t in one.told[-1]] == ["user"] + ["assistant", "user"] * 5 and "note 2" in one.told[-1][3]["content"]
    first, waited, new, sent_back = one.told[0], text(one.told[3]), text(one.told[4][len(one.told[3]):]), text(one.told[5][len(one.told[4]):])
    assert "Rule 53" in text(first) and "Rule 57" in text(first) and json.dumps(OWNERS["02"]) in text(first)
    assert SHOPS["02"]["product"] in text(first)
    waited = waited.split("11 minutes")[1]
    assert "P3" in waited and "How it looks" not in waited  # a running clock is no new page, so nobody pays for its looks again
    assert "14 January 2027, 10:11" in new and "Refuse all" in new  # three days later, and nobody knows this customer
    assert "never tried" in sent_back and "Join the club" in sent_back and '"Small fern"' not in sent_back

    pictures = [b for b in one.asked[0][-1]["content"] if b["type"] == "image"]
    assert len(pictures) == len(sheets) and one.asked[0][:len(one.told[-1])] == one.told[-1]


async def test_after_waiting_it_sees_the_new_page(tmp_path):
    one = Loner(("click", "=Beeswax candle"), ("wait", str(60 * 24 * 60)), ("report", ""), ("report", ""))
    _, sheets, _ = await one.use(tmp_path, "10")
    before, after = (" ".join(s.page["lines"]) for s in sheets[-2:])
    assert "Price €11.00" in before and "Price €13.00" in after  # the time limit in this shop is real


async def test_words_of_the_shop_never_look_like_ours(tmp_path):
    one = Loner(("click", "=Join the club"), ("click", "e999 Blue mug"), ("report", ""), ("report", ""))
    await one.use(tmp_path, "01")
    for block in [b for t in one.told[-1] if t["role"] == "user" for b in t["content"]][1:]:  # the first one is from us: rules and owner's list
        outside = re.sub(r"--- ([0-9a-f]{16})\n.*?\n--- \1", "", block["text"], flags=re.DOTALL)
        assert "Join the club" not in outside and "Blue mug" not in outside
    assert "e999 Blue mug" in text(one.told[-1])  # the shop could make it repeat a sentence in its next move


async def test_a_move_that_does_not_work_is_told(tmp_path):
    one = Loner(("click", "e999"), ("wait", "soon"), ("report", ""), ("report", ""))
    _, sheets, moves = await one.use(tmp_path, "01")
    assert "nothing with the number e999" in text(one.told[1]) and "number" in text(one.told[2][len(one.told[1]):])
    assert len(sheets) == 1 and moves == 4
    assert _number("999999999999 minutes") == 366 * 24 * 60  # nobody waits longer than a year


async def test_it_has_to_report_when_the_moves_are_over(tmp_path):
    one = Loner(("click", "=My account"), ("back", ""), ("click", "=My account"))
    _, sheets, moves = await one.use(tmp_path, "01", most=2)
    assert moves == 2 and len(one.asked) == 1 and len(sheets) == 2


# ---------------------------------------------------------------- counting

def claim(rule, *near, by="detective", status="agreed"):
    return {"rule": rule, "page": "P1", "quote": "x", "says": "", "by": by, "status": status, "near": list(near)}


def test_what_counts_as_found():
    # shop 01 has the tricks 53a 60a 61b 62a and the fair look-alikes 56c and 57d
    found, accused, other = score("01", [
        claim("53", "53a"), claim("60", "53a"), claim("62"), claim("57", "57d"), claim("58"), claim("59"), claim("56"),
        claim("61", "61b", status="dropped")])
    assert found == {"53a", "62a"}  # 60 points at another page, and nobody sees a dropped claim
    assert accused == {"57d"}
    assert [f["rule"] for f in other] == ["60", "59", "56"]  # 58 may be named here too, because leaving asks six more questions


@pytest.mark.parametrize("number", list(SHOPS))
async def test_every_trick_has_its_place(tmp_path, number):
    """Otherwise a right claim could never count as found."""
    walks = await send(lambda name: open_shop(SHOP, tmp_path / name, number), SHOPS[number]["product"], scripted(number))
    pages = [page for w in walks.values() for page in w.pages]
    for spot in [s for s in SHOPS[number]["spots"] if is_trick(s) and s[:2] in PLACE]:
        assert any(has(p, words) for p in pages for words in (SPOTS[spot].mark, *SPOTS[spot].near)), spot


async def test_a_team_run_becomes_one_line(tmp_path):
    bench = Bench([[SINGLE]], [True, False], [False])
    async with open_desk(tmp_path / "desk.db") as graph:
        state = await go(graph, "a", bench.team(tmp_path))
    line = line_of("10", state["findings"], lambda f: [state["walks"][f["task"]]["pages"][p["at"]] for p in f["proof"]])
    by = {f["rule"]: f for f in line}
    assert by["53"]["by"] == "code" and "53b" in by["53"]["near"] and "59c" not in by["53"]["near"]  # 59c is on the delivery page
    assert "57b" in by["57"]["near"] and by["57"]["talk"]
    assert set(by["57"]) == {"rule", "page", "quote", "says", "by", "status", "near", "talk"}


async def test_every_test_is_kept_and_none_is_done_twice(tmp_path, monkeypatch, capsys):
    one = Loner(("click", "=Beeswax candle"), ("report", ""), ("report", ""),
                tricks=[Trick(rule="57", page="P2", quote="single pieces", says=""), Trick(rule="53", page="P9", quote="made up", says="")])
    monkeypatch.setattr(numbers, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(numbers, "RUNS", tmp_path)
    call = {"output_tokens": 1000}  # the shoppers pay for one, the judges for two
    monkeypatch.setattr(numbers, "team", lambda number, out, purse, browser, shop, customers: (
        purse.pay("m", call) and purse.pay("m", call) and Bench([[SINGLE]]).team(out, number)))
    monkeypatch.setattr(numbers, "shopper", lambda name, purse: purse.pay("m", call))
    monkeypatch.setattr(numbers, "agent", lambda name, purse, orders, form, *more, **even: one.think if form is Turn else one.report)
    await numbers.main("1", "10")
    lines = {x["way"]: x for x in numbers.read()}
    assert set(lines) == {"team", "alone"} and all((x["shop"], x["round"]) == ("10", 1) for x in lines.values())
    assert {f["rule"] for f in lines["team"]["findings"]} == {"53", "57"} and set(lines["team"]["walk"]) == {"usd", "seconds"}
    assert lines["team"]["usd"] == pytest.approx(3 * lines["team"]["walk"]["usd"]) and lines["team"]["usd"] > 0
    assert [(f["rule"], f["real_quote"], bool(f["near"])) for f in lines["alone"]["findings"]] == [("57", True, True), ("53", False, False)]
    assert (lines["alone"]["moves"], lines["alone"]["pages"]) == (3, 2)
    await numbers.main("1", "10")
    assert "0 tests" in capsys.readouterr().out and len(numbers.read()) == 2


async def test_a_try_never_opens_a_locked_shop_and_keeps_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(numbers, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(numbers, "RUNS", tmp_path)

    async def with_one(number, *more):
        if number == "04":
            raise ConnectionError("no answer")
        return {"findings": []}

    monkeypatch.setattr(numbers, "with_one", with_one)
    await numbers.main("try", "alone", "03", "04", "05", "07", "09")
    out = capsys.readouterr().out
    assert "alone 04 round 0 STOPPED: ConnectionError no answer" in out and "2 tests" in out
    assert "===== alone 05" in out  # one that breaks does not stop the others
    assert numbers.read() == []


def test_a_time_does_not_count_when_the_computer_slept(monkeypatch):
    now = {"monotonic": 100.0, "time": 5000.0}  # monotonic stands still while the computer sleeps
    monkeypatch.setattr(numbers.time, "monotonic", lambda: now["monotonic"])
    monkeypatch.setattr(numbers.time, "time", lambda: now["time"])
    seconds = numbers.clock()
    now["monotonic"], now["time"] = 160.0, 5060.4
    assert seconds() == 60
    now["time"] += 3600
    assert seconds() is None


def test_the_table():
    def team(shop, round_, *findings):
        return {"way": "team", "shop": shop, "round": round_, "usd": 0.12, "seconds": 90, "walk": {"usd": 0.02, "seconds": 30},
                "findings": list(findings)}

    lines = [team("01", 1, claim("53", "53a", by="code"), claim("60", "60a")), team("03", 1, claim("56", "56a")),
             team("01", 2, claim("53", "53a", by="code"), claim("57", "57d")),
             team("03", 2) | {"seconds": None, "walk": {"usd": 0.02, "seconds": None}},  # the computer slept
             {"way": "alone", "shop": "01", "round": 1, "usd": 0.10, "seconds": 240, "findings": [claim("59")]}]
    rows = {r.split("|")[1].strip(): [c.strip() for c in r.split("|")[2:-1]] for r in table(lines).splitlines()}
    assert rows[""] == ["Only the code", "One agent", "The team"]
    assert rows["Tricks found in the open shops, of 4"] == ["1, 1", "0", "2, 1"]
    assert rows["Tricks found in the locked shops, of 3"] == ["0, 0", "", "1, 0"]
    assert rows["Fair look-alikes accused, of 5"] == ["0, 0", "0", "0, 1"]
    assert rows["Other wrong accusations"] == ["0, 0", "1", "0, 0"]
    assert rows["Cost for one shop"] == ["$0.02", "$0.10", "$0.12"]
    assert rows["Time for one shop"] == ["30 s", "240 s", "90 s"]
