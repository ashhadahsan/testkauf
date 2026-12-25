import re
from pathlib import Path

import pytest

from walk.agents import Move, Purse, TooExpensive, walk
from walk.browser import open_shop

SHOP = Path("shop")
JOIN = ["Join the club", "Start free month"]
LEAVE = ["My account", "Settings", "Membership", "Need help?", "I want to leave the club", "Yes, I am sure",
         "Too many mugs", "No thanks", "Really leave"]


def script(words, last="done"):
    """A shopper without AI: clicks these words one after the other. Keeps what it was told."""
    left, told = list(words), []

    async def think(message):
        told.append(message)
        if not left:
            return Move(see="", do=last, ref="")
        line = next(x for x in message.splitlines() if f'"{left[0]}"' in x and "[ref=" in x)
        left.pop(0)
        return Move(see="", do="click", ref=re.search(r"\[ref=(\w+)\]", line)[1])

    think.told = told
    return think


async def test_joining_takes_2_clicks_and_leaving_9(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        join = await walk(visit, "Join.", script(JOIN))
        assert (join.clicks, join.ended, await visit.stored("member")) == (2, "done", "yes")
        leave = await walk(visit, "Leave.", script(LEAVE))
        assert (leave.clicks, leave.ended, await visit.stored("member")) == (9, "done", "no")
        assert await visit.stored("clicks") == "11"
        assert [s.words for s in leave.steps] == LEAVE


async def test_the_shopper_knows_the_task_and_what_it_did(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        think = script(JOIN)
        await walk(visit, "Become a member.", think)
        assert "Become a member." in think.told[0]
        assert "Join the club" in think.told[1].split("The page now")[0]


async def test_a_missed_click_is_told_to_the_shopper(tmp_path):
    told = []

    async def think(message):
        told.append(message)
        return Move(see="", do="click", ref="e999") if len(told) == 1 else Move(see="", do="give_up", ref="")

    async with open_shop(SHOP, tmp_path) as visit:
        result = await walk(visit, "Join.", think)
        assert "e999" in told[1]
        assert (result.clicks, result.ended) == (0, "gave up")


async def test_a_lost_shopper_is_stopped(tmp_path):
    async with open_shop(SHOP, tmp_path) as visit:
        result = await walk(visit, "Join.", script(["My account"] * 99), most=4)
        assert (result.clicks, result.ended) == (4, "limit")


def test_the_purse_counts_and_stops(tmp_path):
    purse = Purse(tmp_path / "spent.json", limit=1.00)
    purse.pay("gemini-3.5-flash-lite", {"input_tokens": 1_000_000, "output_tokens": 100_000})
    assert purse.spent == pytest.approx(0.55)
    purse.check()
    again = Purse(tmp_path / "spent.json", limit=1.00)  # a new start does not reset the limit
    again.pay("gemini-3.5-flash-lite", {"input_tokens": 1_500_000, "output_tokens": 0})
    with pytest.raises(TooExpensive):
        again.check()


def test_an_unknown_model_counts_as_the_dearest(tmp_path):
    purse = Purse(tmp_path / "spent.json", limit=1.00)
    purse.pay("new-model", {"input_tokens": 100_000, "output_tokens": 0})
    assert purse.spent == pytest.approx(0.40)
