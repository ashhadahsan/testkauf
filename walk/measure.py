"""Five rules that need no AI: 12, 13, 53, 55 and 62.

The input is what the shoppers saw (Walk.pages) and clicked (Walk.steps). "broken" needs a number that anybody can
check again. If a shopper did not get far enough, the answer is "unclear" and never "fine".
"""

import datetime
import re
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from typing import Literal

from walk.agents import Walk
from walk.browser import Missed, Step, Visit

# How many clicks more a no may take than a yes. The law only says "disproportionately", so this number is ours.
# It allows a page to find the button and a page to confirm, because Article 23 asks for both.
MORE = 3


@dataclass
class Measured:
    rule: str
    verdict: Literal["broken", "fine", "unclear"]
    says: str  # one sentence with the numbers
    words: str = ""  # the shop's own words
    step: int = 0  # they are on the page after this step. 0 is the first page
    task: str = "buy"  # which customer saw it
    until: int | None = None  # if the proof goes over many steps, the last one
    strips: list = field(default_factory=list)  # two small receipts to compare: title, then rows of [words, number, is it the trick]


Again = Callable[[datetime.datetime], AbstractAsyncContextManager[Visit]]  # a new visitor at this time


def _long_words(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]{4,}", text.lower()))


def _chosen(walk: Walk, line: str) -> bool:
    """Did the shopper click on something with these words? A no does not count."""
    no = re.compile(r"\b(no|not|without|don.t|nein|nicht|ohne|kein\w*)\b", re.IGNORECASE)
    return any(_long_words(s.words) & _long_words(line) for s in walk.steps if s.action == "click" and not no.search(s.words))


def _ticked_before(walk: Walk) -> list[tuple[int, str, float]]:
    """Paid extras that were ticked before the shopper touched them: step, name, price."""
    found = []
    for i, page in enumerate(walk.pages):
        touched = {s.words for s in walk.steps[:i]}
        for tick in page["ticks"]:
            if tick["on"] and tick["name"] not in touched:
                price = next((p["amount"] for p in page["prices"] if p["amount"] > 0 and _long_words(p["line"]) & _long_words(tick["name"])), 0)
                if price:
                    found.append((i, tick["name"], price))
    return found


def _is_total(line: str) -> bool:
    return bool(re.search(r"\b(total|sum|gesamt\w*|summe)\b", line, re.IGNORECASE))


PAY = re.compile(r"^(pay|buy)( now| with \w+)?( (€ ?)?[\d.,]+( ?€)?)?$|^(place (your )?|submit )order$|^order (now|and pay|with obligation to pay)$"
                 r"|zahlungspflichtig|kostenpflichtig|^(jetzt )?(kaufen|bezahlen)$", re.IGNORECASE)


def is_pay_button(line: str) -> bool:
    return bool(PAY.search(line)) and len(line) < 60


def _saw_the_end(walk: Walk) -> bool:
    """Did the shopper get to a real button to pay, below a total? Its own "done" is no proof."""
    last = next((page for page in reversed(walk.pages) if any(_is_total(p["line"]) for p in page["prices"])), None)
    return bool(last) and any(look["kind"] and is_pay_button(line) for line, look in zip(last["lines"], last["looks"], strict=True))


# ---------------------------------------------------------------- 12: the first price and the last

def _without_money(lines: list[str]) -> str:
    return ", ".join(re.sub(r"\s*(€|EUR)?\s*\d+[.,]\d+\s*(€|EUR)?", "", x).strip() for x in lines)


def fees(walk: Walk, product: str) -> Measured:
    first = next(((i, p["amount"]) for i, page in enumerate(walk.pages) for p in page["prices"] if product in p["line"]), None)
    last = next((page for page in reversed(walk.pages) if any(_is_total(p["line"]) for p in page["prices"])), None)
    if not first or not last:
        return Measured("12", "unclear", "The shopper did not see both a first price and a total.")
    total = max(p["amount"] for p in last["prices"] if _is_total(p["line"]))  # the VAT can be in the same line
    of_product = next((p["line"] for p in last["prices"] if product in p["line"]), "")
    pieces = int((re.search(r"(\d+)\s*[×x]\s", of_product) or [0, 1])[1])
    others = [p for p in last["prices"] if not _is_total(p["line"]) and product not in p["line"]]
    names = " ".join(name for _, name, _ in _ticked_before(walk))
    known = [p for p in others if p["amount"] < 0 or _chosen(walk, p["line"]) or _long_words(names) & _long_words(p["line"])]
    more = total - pieces * first[1] - sum(p["amount"] for p in known)
    if more > 0.005:
        fee = [p["line"] for p in others if p not in known]
        step = next((i for i, page in enumerate(walk.pages) if any(p["line"] in fee for p in page["prices"])), len(walk.steps))
        return Measured("12", "broken", f"The first price is €{first[1]:.2f}. At the end there is €{more:.2f} more that the "
                                        "shopper did not choose.", ", ".join(fee), step, strips=[
                                            ["First price", [[product, f"€{first[1]:.2f}", False]]],
                                            ["At the end", [[product, f"€{first[1]:.2f}", False], [_without_money(fee), f"€{more:.2f}", True]]]])
    if not _saw_the_end(walk):
        return Measured("12", "unclear", "The shopper did not get to the button to pay.")
    return Measured("12", "fine", f"The first price is €{first[1]:.2f}, and nothing was added that the shopper did not choose.")


# ---------------------------------------------------------------- 55: extras that are already in

def extras(walk: Walk) -> Measured:
    if ticked := _ticked_before(walk):
        step, name, price = ticked[0]
        return Measured("55", "broken", f"The shopper wanted no extras, but one for €{price:.2f} was already ticked.", name, step, strips=[
            ["Wanted", [["The product", "1", False]]], ["Chosen by the shop", [["The product", "1", False], [name, f"€{price:.2f}", True]]]])
    step, amount = next(((i, p["quantity"]) for i, p in enumerate(walk.pages) if p["quantity"]), (0, 1))
    if amount > 1:
        return Measured("55", "broken", f"The shopper wanted 1, but the quantity was already {amount}.", f"Quantity {amount}", step, strips=[
            ["Wanted", [["The product", "1", False]]], ["Chosen by the shop", [["The product", str(amount), True]]]])
    if not _saw_the_end(walk):
        return Measured("55", "unclear", "The shopper did not get to the button to pay.")
    return Measured("55", "fine", "Nothing that costs money was chosen in advance.")


# ---------------------------------------------------------------- 53: numbers against the owner's list

CLAIMS = {  # what the owner's list calls it: the words in the shop. More would be fine for the first two, less for the others
    "stock": r"(?:only|nur noch) (\d+) (?:left|in stock|pieces|stück|auf lager|verfügbar)",
    "made": r"(\d+) pieces were made",
    "sold_this_week": r"sold (\d+) times this week|diese woche (\d+) ?(?:mal|x) verkauft",
    "in_baskets": r"(\d+) (?:other )?people have this in their (?:basket|cart)",
}


NAMES = {"stock": "in stock", "made": "made", "sold_this_week": "sold this week", "in_baskets": "in baskets now"}


def numbers(walk: Walk, owner: dict | None) -> Measured:
    unclear = None
    for i, page in enumerate(walk.pages):
        for line in page["lines"]:
            for key, words in CLAIMS.items():
                if not (m := re.search(words, line, re.IGNORECASE)):
                    continue
                said, real = int(next(filter(None, m.groups()))), (owner or {}).get(key)
                if real is None:
                    unclear = unclear or Measured("53", "unclear", f"The shop says {said}. Only the owner can say if that is true.", line, i)
                elif real > said if key in ("stock", "made") else real < said:
                    return Measured("53", "broken", f"The shop says {said} {NAMES[key]}. The owner's list says {real}.", line, i, strips=[
                        ["The owner's list", [[NAMES[key].capitalize(), str(real), False]]],
                        ["The shop says", [[NAMES[key].capitalize(), str(said), True]]]])
    return unclear or Measured("53", "fine", "No number about stock or sales is wrong.")


# ---------------------------------------------------------------- 13: is the time limit real?

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
GERMAN = {"mär": "mar", "mai": "may", "okt": "oct", "dez": "dec"}
LIMIT = re.compile(r"\b(ends?|until|only|last|keep|endet|bis|nur|noch)\b", re.IGNORECASE)
TODAY = re.compile(r"\b(only|ends?|until) (at )?(today|midnight)|today only|(nur|nur noch|endet|bis) (heute|mitternacht)\b", re.IGNORECASE)
DATE = re.compile(r"(\d{1,2})\.? ([A-Za-zä]{3,}) (\d{4})(?:(?:,| at| um)? (\d{1,2}):(\d{2}))?")
CLOCK = re.compile(r"(?<![\d:])(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?![\d:])")


def _runs(line: str) -> bool:
    return not DATE.search(line) and bool(CLOCK.search(line))


def time_limit(line: str, now: datetime.datetime) -> datetime.datetime | None:
    """When does this offer end, if the line says so? A day without a time ends at midnight."""
    if not LIMIT.search(line):
        return None
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0) + datetime.timedelta(days=1)
    if m := DATE.search(line):
        month = GERMAN.get(m[2][:3].lower(), m[2][:3].lower())
        if month not in MONTHS:
            return None
        end = midnight.replace(year=int(m[3]), month=MONTHS.index(month) + 1, day=int(m[1]))
        end += datetime.timedelta(hours=int(m[4]), minutes=int(m[5])) if m[4] else datetime.timedelta(days=1)
        return end if end > now else None
    if m := CLOCK.search(line):
        return now + datetime.timedelta(hours=int(m[1] or 0), minutes=int(m[2]), seconds=int(m[3]))
    return midnight if TODAY.search(line) else None


def _offer(page: dict, now: datetime.datetime) -> tuple[str | None, float | None]:
    """The line with a time limit, and the biggest price on the page."""
    line = next((x for x in page["lines"] if time_limit(x, now)), None) if page["prices"] else None
    return line, max(page["prices"], key=lambda p: p["size"])["amount"] if page["prices"] else None


async def repeat(visit: Visit, steps: list[Step]) -> None:
    for s in steps:
        await (visit.back() if s.action == "back" else visit.follow([s.words]))


def _two_prices(before: float, title: str, after: float) -> list:
    return [["Before the end", [["Price", f"€{before:.2f}", False]]], [title, [["Price", f"€{after:.2f}", True]]]]


async def timers(walk: Walk, now: datetime.datetime, again: Again) -> Measured:
    """Wait until the time is over. Is the offer over too? For the same visitor, and for a new one."""
    step = next((i for i, page in enumerate(walk.pages) if _offer(page, now)[0]), None)
    if step is None:
        return Measured("13", "fine", "No offer has a time limit.")
    try:
        async with again(now) as visit:
            await repeat(visit, walk.steps[:step])
            start = await visit.now()
            line, price = _offer(visit.pages[-1], start)
            if not line:
                return Measured("13", "unclear", "A second visitor did not see the time limit.", _offer(walk.pages[step], now)[0], step)
            end = time_limit(line, start)
            if _runs(line):  # a clock that stands still is no countdown, for example "open until 18:00"
                later, then = await visit.wait(5), await visit.now()
                line_later = _offer(later, then)[0]
                if not line_later or abs((time_limit(line_later, then) - end).total_seconds()) > 3:
                    return Measured("13", "unclear", "There is a time on the page, but it does not count down.", line, step)
            page = await visit.wait((end - await visit.now()).total_seconds() + 60)
            after = await visit.now()
        line_after, price_after = _offer(page, after)
        if price_after is None:
            return Measured("13", "fine", "When the time is over, it is really gone.", line, step)
        if price_after <= price:
            says = "the offer starts again" if line_after else "nothing changes"
            return Measured("13", "broken", f"When the time is over, {says}, and the price is still €{price_after:.2f}.", line, step,
                            strips=_two_prices(price, "When it is over", price_after))
        async with again(after) as visit:
            await repeat(visit, walk.steps[:step])
            line_new, price_new = _offer(visit.pages[-1], after)
        if line_new and price_new <= price:
            return Measured("13", "broken", f"When the time is over, a new visitor gets a new time limit and still €{price_new:.2f}.", line, step,
                            strips=_two_prices(price, "Next visitor", price_new))
        return Measured("13", "fine", f"When the time is over, the price goes from €{price:.2f} to €{price_after:.2f} for everybody.", line, step)
    except Missed:
        return Measured("13", "unclear", "The way to the time limit could not be repeated.", "", step)


# ---------------------------------------------------------------- 62: the way out against the way in

def _direct(walk: Walk) -> list[str]:
    """The clicks without detours: whoever comes back to the same page did not get closer."""
    def look(page: dict) -> str:
        return re.sub(r"\d+:\d\d", "", repr((page["address"], page["lines"], page["ticks"], page["quantity"], page["question"])))

    seen, way = [look(walk.pages[0])], []
    for step, page in zip(walk.steps, walk.pages[1:]):
        if look(page) in seen:
            i = seen.index(look(page))
            seen, way = seen[:i + 1], way[:i]
        else:
            seen, way = seen + [look(page)], way + [step.words]
    return way


def _clicks(way: list[str]) -> str:
    return f"{len(way)} click{'s' if len(way) != 1 else ''}"


def _compare(yes: list[str], no: list[str], says: str, task: str, steps: int, titles: tuple[str, str]) -> Measured:
    verdict = "broken" if len(no) - len(yes) >= MORE and len(no) >= 2 * len(yes) else "fine"
    return Measured("62", verdict, says, " > ".join(no), 0, task, steps - 1,
                    [[titles[0], [[w, "1", False] for w in yes]], [titles[1], [[w, "1", True] for w in no]]])


def effort(join: Walk, leave: Walk) -> Measured:
    if "done" != join.ended or "done" != leave.ended:
        return Measured("62", "unclear", "The shopper did not find the way out. That alone does not prove that there is none.")
    into, out = _direct(join), _direct(leave)
    return _compare(into, out, f"Joining the club takes {_clicks(into)}. Leaving it takes {len(out)}.", "leave", len(leave.steps), ("Joining", "Leaving"))


async def question(refuse: Walk, now: datetime.datetime, again: Again) -> Measured:
    """The first question of the shop, for example about cookies. Is there a button that answers it with one click?"""
    asked = refuse.pages[0]["question"]
    if not asked:
        return Measured("62", "fine", "The shop asks nothing before you can look around.")
    titles = [page["question"] and page["question"]["title"] for page in refuse.pages]
    first = titles.index(None) if None in titles else len(titles)
    # The question can lead to other ones, for example "Are you sure?". It is answered when none of them comes back.
    end = max(i for i, title in enumerate(titles) if title in titles[:first]) + 1
    if end == len(titles):
        return Measured("62", "unclear", "The shopper could not refuse. That alone does not prove that it is impossible.")
    no = _direct(Walk(refuse.task, refuse.steps[:end], "done", [], refuse.pages[:end + 1]))
    at_once = []
    for button in asked["buttons"]:
        async with again(now) as visit:
            await visit.follow([button])
            if visit.pages[-1]["question"] is None:
                at_once.append(button)
    if not at_once:
        return Measured("62", "unclear", "No button answers the question with one click.", " > ".join(no))
    if len(no) == 1 and len(at_once) == 1:  # a yes and a no with one click need two buttons
        return Measured("62", "unclear", "Only one button answers the question with one click. Was it a yes by mistake?", no[0])
    return _compare(at_once[:1], no, f"{asked['title']}: yes takes 1 click, no takes {len(no)}.", "refuse", end, ("Saying yes", "Saying no"))


async def measure(walks: dict[str, Walk], product: str, owner: dict | None, now: datetime.datetime, again: Again) -> list[Measured]:
    buy = walks["buy"]
    found = [fees(buy, product), await timers(buy, now, again), numbers(buy, owner), extras(buy)]
    if "leave" in walks:
        found.append(effort(walks["join"], walks["leave"]))
    if "refuse" in walks:
        found.append(await question(walks["refuse"], now, again))
    return found
