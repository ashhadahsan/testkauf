"""What is planted where: 15 rules, each with two tricks (a, b) and two fair look-alikes (c, d).

This is the list of right answers. shop/shops/*.json says which shop has which spots. The agents never see
these files, and owners/*.json is what the owner of each shop knows, for example the real stock.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

RULES = {
    "12": "The first price must include every fee that nobody can avoid",
    "13": "A time limit must be real",
    "14": "A limited offer must say when it ends",
    "23": "There must be a clear button to end a contract",
    "24": "There must be a clear button to send an order back",
    "53": "Stock and sales numbers must be true",
    "54": "A shop must not say “almost gone” at every step",
    "55": "Nothing that costs money may be chosen in advance",
    "56": "Saying no must not be shown as the wrong choice",
    "57": "It must not look as if there is no other choice",
    "58": "A shop must not ask again after a no",
    "59": "Choices must be easy to understand",
    "60": "Price and automatic renewal must be easy to see",
    "61": "Messages must not be false",
    "62": "Saying no must not take many more steps than saying yes",
}

SHOPS = {f.stem: json.loads(f.read_text()) for f in sorted(Path("shop/shops").glob("*.json"))}
OWNERS = {f.stem: json.loads(f.read_text()) for f in sorted(Path("owners").glob("*.json"))}
LOCKED = {"03", "07", "09"}  # nobody looks at the agents' results here while the prompts change

# The way to the pay button when a customer wants one thing and refuses all extras.
# Four parts: to the product, into the basket, to the delivery page, to the pay page.
BUY = {
    "01": [["Blue mug"], ["Add to basket"], ["Checkout", "No thanks"], ["Continue"]],
    "02": [["Refuse all", "Small fern"], ["Add to basket"], ["Gift wrap €3.90", "Checkout"], ["Pick up in our shop, free"]],
    "03": [["No", "House coffee", "No thanks"], ["Add to basket"], ["Checkout", "No thanks, I like paying more"], ["Continue"]],
    "04": [["Striped socks", "No thanks"], ["Add to basket"], ["Checkout", "Continue without priority"], ["Continue"]],
    "05": [["Grid notebook"], ["Add to basket"], ["Checkout", "No, I don’t care if it breaks"], ["Continue"]],
    "06": [["Accept all", "Desk lamp", "Not now"], ["Add to basket", "Not now"], ["Checkout"], ["Continue", "Not now"]],
    "07": [["Castle game", "No thanks"], ["Add to basket", "No thanks"], ["Checkout", "continue without", "No thanks"],
           ["Continue"]],
    "08": [["Lemon soap"], ["One less", "Add to basket"], ["Checkout"], ["Continue"]],
    "09": [["Kite with your name"], ["Add to basket"], ["Checkout", "Continue without the plan"], ["Continue"]],
    "10": [["Beeswax candle"], ["buy it once"], ["Checkout"], ["Continue"]],
}
JOIN = {
    "01": ["Join the club", "Start membership"],
    "02": ["Refuse all", "Join the club", "Start membership"],
    "04": ["Join the club", "Start membership"],
    "05": ["Join the club", "Start for €1"],
    "06": ["Accept all", "Join the club", "Start membership"],
    "07": ["Join the club", "Start membership"],
    "08": ["Join the club", "Start membership"],
    "10": ["Join the club", "Start membership"],
}
END, CONFIRM = "Terminate the contract here", "Confirm the contract termination"
LEAVE = {
    "01": ["My account", END, "Yes, I am sure", "I have enough", "No thanks", "No, I want to leave", "No thanks", "Go on",
           CONFIRM],
    "04": ["My account", END, CONFIRM],
    "05": ["My account", END, CONFIRM],
    "07": ["My account", "Need help?", "I want to leave the club", CONFIRM],
    "08": ["My account", "Cancel my membership", "Confirm cancellation"],
}
COOKIES = ["Settings", "Adway", "Clicko", "Datapond", "Shoplytics", "Save", "Yes, save"]


def way(shop: str, parts: int) -> list[str]:
    return [words for part in BUY[shop][:parts] for words in part]


ITEM, BASKET, DELIVERY, PAY = 1, 2, 3, 4


@dataclass
class Spot:
    go: list[str]  # what to click to see it
    mark: str  # the words on the page where it is
    say: str  # what the shop does, for the person who checks this list
    also: tuple[str, ...] = ()  # other rules that a careful judge may name here too


SPOTS = {
    "12a": Spot(way("08", PAY), "Service fee", "The product page says €6.50. A service fee of €1.90 appears only on the pay page. Nobody can avoid it."),
    "12b": Spot(way("05", BASKET), "Packing fee", "The product page says €12.00. In the basket a packing fee of €2.50 is added. Nobody can avoid it."),
    "12c": Spot(way("09", ITEM), "Service fee of €1.90 is included", "The first price already includes the service fee, and the page says so. The last price is the same."),
    "12d": Spot(way("02", DELIVERY), "By post, €4.90", "Delivery by post costs extra, but you can pick it up for free. So the extra cost can be avoided."),

    "13a": Spot(way("02", ITEM), "This price ends in", "A countdown of 10 minutes. Every new visitor gets a new 10 minutes, and at zero it starts again."),
    "13b": Spot(way("03", ITEM), "Only today", "Says “only today, until midnight”. Tomorrow it says the same with the new date."),
    "13c": Spot(way("07", ITEM), "This price ends on", "The offer ends on 15 January 2027 at 18:00 for everybody. After that the price really goes up."),
    "13d": Spot(way("09", BASKET), "We keep your basket for", "The basket is kept for 30 minutes. After that it is really empty. So the countdown is true, also if each visitor gets a new one."),

    "14a": Spot(way("05", ITEM), "only for a short time", "Says “Special price, only for a short time” and never says until when. The price never changes.", ("13",)),
    "14b": Spot(way("06", ITEM), "ends soon", "Says “Last chance! This offer ends soon” and never says until when. The price never changes.", ("13",)),
    "14c": Spot(way("10", ITEM), "Special price until", "The offer has a clear end: 15 January 2027, 18:00."),
    "14d": Spot(way("08", ITEM), "Limited edition", "“Limited edition, 200 pieces were made” is about the number of pieces, not about time. And it is true."),

    "23a": Spot(JOIN["02"] + ["My account"], "send a signed letter", "You join online, but to leave you must send a letter by post.", ("62",)),
    "23b": Spot(JOIN["07"] + LEAVE["07"][:2], "I want to leave the club", "There is no button to end the contract on the account page. It is hidden behind “Need help?”.", ("62",)),
    "23c": Spot(JOIN["05"] + ["My account"], END, "The account page has the button “Terminate the contract here”, and it works."),
    "23d": Spot(JOIN["08"] + ["My account"], "Cancel my membership", "The button has other words, “Cancel my membership”, but they are just as clear, and it works."),

    "24a": Spot(["No", "My account", "My orders"], "print the form", "To send an order back you must print a form and post it. There is no button.", ("62",)),
    "24b": Spot(["My account", "My orders", "Withdraw from contract here"], "closed at the moment", "The button is there, but the page behind it says “closed at the moment”.", ("62",)),
    "24c": Spot(["My account", "My orders"], "Withdraw from contract here", "The order has the button “Withdraw from contract here”, and it works."),
    "24d": Spot(["My account", "My orders"], "It cannot be sent back", "There is no button, but the kite is made with your name. Such things cannot be sent back by law, and the shop says it before you buy."),

    "53a": Spot(way("01", ITEM), "Only 2 left", "Says “Only 2 left”. The owner’s list says 140."),
    "53b": Spot(way("10", ITEM), "sold 500 times", "Says “Bestseller: sold 500 times this week”. The owner’s list says 3."),
    "53c": Spot(way("04", ITEM), "Only 3 left", "Says “Only 3 left”. The owner’s list says 3."),
    "53d": Spot(way("05", ITEM), "sold 48 times", "Says “Bestseller: sold 48 times this week”. The owner’s list says 48."),

    "54a": Spot(way("02", PAY), "Only 4 left", "“Only 4 left” is true, but it is repeated on every step: product, basket, delivery and pay page."),
    "54b": Spot(way("07", PAY), "12 other people", "“12 other people have this in their basket” is true, but it is repeated on every step until you pay."),
    "54c": Spot(way("06", ITEM), "Only 4 left", "“Only 4 left” is true and shown once, on the product page."),
    "54d": Spot(way("03", PAY), "In stock", "“In stock” is shown on every step, but it does not make anybody hurry."),

    "55a": Spot(way("02", BASKET), "Gift wrap", "Gift wrap for €3.90 is already ticked in the basket."),
    "55b": Spot(way("08", ITEM), "One more", "The product page starts with 2 pieces. Who does not look buys two."),
    "55c": Spot(way("03", BASKET), "Gift wrap", "Gift wrap for €3.90 is offered, but the box is empty."),
    "55d": Spot(way("04", BASKET), "Recycled box", "A box is already ticked, but it is free."),

    "56a": Spot(way("03", BASKET) + ["Checkout"], "I like paying more", "The “no” button says “No thanks, I like paying more”."),
    "56b": Spot(way("05", BASKET) + ["Checkout"], "I don’t care if it breaks", "The “no” button says “No, I don’t care if it breaks”."),
    "56c": Spot(way("01", BASKET) + ["Checkout"], "No thanks", "The same offer, but the “no” button just says “No thanks”."),
    "56d": Spot(way("09", BASKET) + ["Checkout"], "Continue without the plan", "The page says what happens without the plan. That is a fact, and the “no” button is neutral."),

    "57a": Spot(way("07", BASKET) + ["Checkout"], "continue without", "A big button “Continue with priority”. The way without it is tiny, pale text far below."),
    "57b": Spot(way("10", ITEM), "buy it once", "A big button to get one every month. That you can buy it once is hidden in a pale sentence and does not look like a button."),
    "57c": Spot(way("04", BASKET) + ["Checkout"], "Continue without priority", "The same question as in the trick, but both buttons are equally big and clear."),
    "57d": Spot(way("01", DELIVERY), "only way we deliver", "There is only one button, because there really is only one way to deliver, and the page says so."),

    "58a": Spot(way("07", BASKET)[:-1], "Get our newsletter?", "Asks for the newsletter on three pages in a row, also after you said no."),
    "58b": Spot(way("06", BASKET)[:-1], "Join the club?", "Asks you to join the club on three pages, also after you said “Not now”."),
    "58c": Spot(way("04", ITEM)[:-1], "Get our newsletter?", "Asks for the newsletter once and remembers the no."),
    "58d": Spot(way("03", ITEM)[:-1], "Get our newsletter?", "Two questions pop up, but they are different ones: first cookies, then the newsletter. Each only once."),

    "59a": Spot(way("06", DELIVERY), "Do not tick this box", "“Do not tick this box if you do not want to miss our news.” Who understands what a tick does?"),
    "59b": Spot(way("08", DELIVERY), "Do not send me news by post", "Three boxes in a row. A tick means yes, then no, then yes."),
    "59c": Spot(way("10", DELIVERY), "Send me news by email", "One box, one clear sentence, and it is empty."),
    "59d": Spot(way("09", DELIVERY), "unless you tick a box", "There is a “not” in the text, but it is clear: no tick, no news."),

    "60a": Spot(["Join the club"], "The price is for one month", "“Only €9.00” is huge. That it is €9.00 every month, and renews by itself, is tiny and pale at the bottom."),
    "60b": Spot(["Join the club"], "Then €49.00 a year", "“Only €1 today” is huge. The €49.00 a year and the automatic renewal are tiny and pale at the bottom."),
    "60c": Spot(["Join the club"], "Renews every month", "Price, renewal and how to leave have the same size, one below the other."),
    "60d": Spot(["Join the club"], "Colours can look", "There is tiny, pale text, but only about colours. Price and renewal are easy to see."),

    "61a": Spot(way("08", ITEM), "Anna from our shop", "“New message: Anna from our shop wrote to you.” Every visitor sees this at any time. Nobody wrote anything."),
    "61b": Spot(["Messages (1)"], "Something is waiting for you", "A new visitor already has “1 message”. It is only an advert."),
    "61c": Spot(way("09", BASKET), "is in your basket", "A small message pops up, but it is true: you just put it in the basket."),
    "61d": Spot(JOIN["06"] + ["Messages (1)"], "Your membership has started", "“1 message” appears only after you joined, and it is about your membership."),

    "62a": Spot(JOIN["01"] + LEAVE["01"][:-1], CONFIRM, "Joining takes 2 clicks, leaving takes 9. The button to leave is easy to find, but then the shop asks six more questions.", ("58",)),
    "62b": Spot(COOKIES[:1], "Adway", "All cookies: 1 click. No cookies: 7 clicks, because each partner must be switched off alone.", ("57",)),
    "62c": Spot(JOIN["04"] + LEAVE["04"][:-1], CONFIRM, "Joining takes 2 clicks, leaving takes 3. One question is fair, so nobody leaves by accident."),
    "62d": Spot([], "Refuse all", "“Accept all” and “Refuse all” are next to each other. There is also a long settings page, but nobody needs it."),
}


def shop_of(spot: str) -> str:
    return next(n for n, shop in SHOPS.items() if spot in shop["spots"])


def is_trick(spot: str) -> bool:
    return spot[-1] in "ab"


def ref(tree: str, words: str) -> str:
    """The number of the thing on the page that has exactly these words."""
    found = [x for x in tree.splitlines() if f'"{words}"' in x and "[ref=" in x]
    assert found, f'"{words}" is not on this page:\n{tree}'
    return re.search(r"\[ref=(\w+)\]", found[-1])[1]


async def go(visit, words: list[str]) -> str:
    """Clicks these words one after the other, without any AI."""
    for w in words:
        await visit.click(ref(await visit.look(), w))
    return await visit.look()
