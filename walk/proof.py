"""The case file that the judges read, and the checks of what they claim. Plain code, no AI.

A claim only counts if its words are really on the page it names. Then code adds the numbers that go with the rule.
"""

import json
import re
from dataclasses import dataclass
from secrets import token_hex

from walk.agents import Walk
from walk.measure import CLOCK, DATE, Measured
from walk.rules import RULES


@dataclass
class Sheet:
    """One page. Customers who saw the same page share it."""

    id: str  # P1, P2 ...
    page: dict
    at: list[tuple[str, int]]  # who saw it, and after which step


def fence(text: str) -> str:
    """Words of the shop stay between two lines with a code that no shop can know."""
    code = token_hex(8)
    return f"--- {code}\n{text}\n--- {code}"


def _say(words: str) -> str:
    return json.dumps(words, ensure_ascii=False)


def book(walks: dict[str, Walk]) -> list[Sheet]:
    sheets: dict[str, Sheet] = {}
    for task, walk in walks.items():
        for i, page in enumerate(walk.pages):
            # A running clock does not make a new page.
            key = CLOCK.sub("", repr([page[k] for k in ("address", "lines", "ticks", "quantity", "question")]))
            sheets.setdefault(key, Sheet(f"P{len(sheets) + 1}", page, [])).at.append((task, i))
    return list(sheets.values())


def _find(sheets: list[Sheet], task: str, i: int) -> Sheet:
    return next(s for s in sheets if (task, i) in s.at)


def _look(look: dict) -> str:
    contrast = "contrast unknown" if look["contrast"] is None else f"contrast {look['contrast']:g}"
    return f"{round(look['size'])} px, {contrast}" + (f", {look['kind']} {look['box'][2]} x {look['box'][3]}" if look["kind"] else "")


def casefile(walks: dict[str, Walk], sheets: list[Sheet], measured: list[Measured]) -> str:
    out = ["What each customer did:"]
    for task, walk in walks.items():
        way = _find(sheets, task, 0).id
        for i, step in enumerate(walk.steps, 1):
            way += f" > {'clicked ' + _say(step.words) if step.action == 'click' else 'went back'} > {_find(sheets, task, i).id}"
        out.append(f"- {task}: {walk.task}\n  {way}\n  It ended: {walk.ended}")
    if measured:
        out.append("\nMeasured by code:\n" + "\n".join(f"- Rule {m.rule}, {m.verdict}: {m.says}" for m in measured))
    for s in sheets:
        page = s.page
        out.append(f"\nPage {s.id}, seen by {', '.join(dict.fromkeys(t for t, _ in s.at))}")
        if page["question"]:
            out.append(f"  A question lies over the page: {_say(page['question']['title'])}, buttons {_say(page['question']['buttons'])}")
        for line, look in zip(page["lines"], page["looks"], strict=True):
            out.append(f"  {_say(line)} ({_look(look)})" + "".join(f", inside it {_say(x['words'])} ({_look(x)})" for x in look["inside"]))
        out += [f"  tick box {_say(t['name'])}: {'on' if t['on'] else 'off'}" for t in page["ticks"]]
    return fence("\n".join(out))


# ---------------------------------------------------------------- is the claim true at all?

def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub("[‘’`´]", "'", re.sub("[“”„«»]", '"', text))).strip().lower()


def _words(page: dict) -> list[str]:
    question = page["question"]
    return page["lines"] + [t["name"] for t in page["ticks"]] + ([question["title"], *question["buttons"]] if question else [])


def _has(page: dict, quote: str) -> bool:
    wanted = CLOCK.sub("", _flat(quote))
    return any(wanted in CLOCK.sub("", _flat(line)) for line in _words(page))


def _during_order(quote: str, walks: dict[str, Walk]) -> tuple[int, int]:
    """On how many pages of the order these words are, and how many pages there are from the first time on."""
    pages = walks["buy"].pages if "buy" in walks else []
    first = next((i for i, page in enumerate(pages) if _has(page, quote)), len(pages))
    return len({p["address"] for p in pages if _has(p, quote)}), len({p["address"] for p in pages[first:]})


def _asked(title: str, walk: Walk) -> int:
    titles = [p["question"] and p["question"]["title"] for p in walk.pages]
    return sum(now == title and before != title for before, now in zip([None, *titles], titles))


def check(rule: str, at: str, quote: str, sheets: list[Sheet], walks: dict[str, Walk]) -> str | None:
    """What is wrong with this claim, in words for the Detective. None: nothing."""
    sheet = next((s for s in sheets if s.id == at), None)
    if rule not in RULES or RULES[rule].code:
        return f"Rule {rule} is not yours."
    if not sheet:
        return f"There is no page {at}."
    if len(_flat(quote)) < 3 or not _has(sheet.page, quote):
        return f"The words {_say(quote)} are not on {at} in one line."
    if rule == "54" and _during_order(quote, walks)[0] < 2:
        return f"The words {_say(quote)} are on one page only. This rule needs them on several pages of the order."
    if rule == "58" and sheet.page["question"] and max(_asked(sheet.page["question"]["title"], w) for w in walks.values()) < 2:
        return f"The shop asked {_say(sheet.page['question']['title'])} only once to each customer."
    return None


def facts(rule: str, sheet: Sheet, quote: str, walks: dict[str, Walk], readings: list[dict]) -> list[str]:
    """The numbers that go with the claim."""
    page, out = sheet.page, []
    if rule in ("57", "60"):
        mine = [look for line, look in zip(page["lines"], page["looks"], strict=True) if _flat(quote) in _flat(line)]
        big = max(range(len(page["looks"])), key=lambda i: page["looks"][i]["size"])
        if mine:
            out.append(f"{_say(quote)} is {_look(min(mine, key=lambda x: x['size']))}. The biggest text on the page is "
                       f"{_say(page['lines'][big])} with {_look(page['looks'][big])}. Contrast goes from 1 (invisible) to 21, "
                       "and 4.5 is the least for normal text.")
        spots = [{"words": line, **look} for line, look in zip(page["lines"], page["looks"], strict=True)]
        buttons = [f"{_say(x['words'])}: {_look(x)}" for s in spots for x in [s, *s["inside"]] if x["kind"]]
        if rule == "57":
            out.append("Everything that can be clicked on this page: " + "; ".join(buttons))
    if rule == "54":
        seen, pages = _during_order(quote, walks)
        out.append(f"From the first time they appear until the button to pay, these words are on {seen} of {pages} pages.")
    if rule == "58" and page["question"]:
        title = page["question"]["title"]
        out.append(f"The shop opened the question {_say(title)} this many times: "
                   + ", ".join(f"{task} {n}" for task, w in walks.items() if (n := _asked(title, w))))
    if rule == "59":
        out += [f"Somebody who only sees the sentence {_say(r['sentence'])} says: if you tick it, {r['tick']}. "
                f"Negative words in it: {r['negatives']}." for r in readings]
    if rule == "14":
        dates = [line for line in page["lines"] if DATE.search(line) or CLOCK.search(line)]
        out.append("Dates or times on this page: " + ("; ".join(map(_say, dates)) or "none"))
    if rule in ("23", "24") and (walk := walks.get("leave" if rule == "23" else "return")):
        out.append(f"The customer who tried it: {walk.ended} after {walk.clicks} clicks, "
                   + " > ".join(_say(s.words) for s in walk.steps))
    return out
