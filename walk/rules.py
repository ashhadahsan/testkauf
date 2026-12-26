"""The 15 rules as data. When the law changes, only this file changes.

Source: proposal for a Digital Fairness Act, COM(2026) 1100 of 11 November 2026, Annex I points 12 to 14 and 53 to 62,
Articles 23 and 24. It is a proposal and not law yet. Some of it is law today, see "today".
"""

import datetime
from dataclasses import dataclass

CHECKED = datetime.date(2026, 12, 25)  # the day somebody last compared this file with the official text


@dataclass(frozen=True)
class Rule:
    name: str  # short, for people
    plain: str  # what a shop must do, in simple words
    text: str  # points: the official words. Articles: a short version
    today: str = ""  # what is already law today. Empty: only proposed
    code: bool = False  # True: plain code measures it, no agent may claim it


RULES = {
    "12": Rule("Hidden fees", "The first price must include every fee that nobody can avoid",
               "Presenting a price to the consumer for a product without including, in the price displayed at the first "
               "stage at which pricing information is given to the consumer, all foreseeable fees, taxes, charges or other payments "
               "that the consumer will unavoidably incur if the consumer purchases the product.",
               today="In Germany, shops have to show the full price.", code=True),
    "13": Rule("False countdown", "A time limit must be real",
               "Falsely stating that a product will only be available for a very limited time, or that it will only be "
               "available on particular terms for a very limited time, in order to elicit an immediate decision and deprive consumers "
               "of sufficient opportunity or time to make an informed choice.", today="The EU bans false time limits.", code=True),
    "14": Rule("Limited offer without an end date", "A limited offer must say when it ends",
               "Stating that a product will only be available for a very limited time, or that it will only be "
               "available on particular terms for a very limited time, without disclosing the duration of the promotional offer."),
    "23": Rule("No working button to end a contract", "There must be a clear button to end a contract",
               "Article 23: consumers can end the contract online with a function that is labelled 'terminate the "
               "contract here' or with other words that are just as clear. It is easy to read, prominently displayed and easily "
               "accessible, and it works.", today="In Germany, shops need a button to end a contract."),
    "24": Rule("No working button to send an order back", "There must be a clear button to send an order back",
               "Article 24: consumers can withdraw from an online purchase with a function that is labelled 'withdraw from "
               "contract here' or with other words that are just as clear. It is available during the whole withdrawal period, "
               "prominently displayed and easily accessible, and it works. There is no such duty where the law gives no right to "
               "withdraw, for example for goods made to the consumer's own specifications (Article 16 of Directive 2011/83/EU).",
               today="Shops in the EU need this button since 19 June 2026."),
    "53": Rule("False stock or sales numbers", "Stock and sales numbers must be true",
               "Making false claims about the availability or the popularity of a product, or not clearly and "
               "unambiguously disclosing relevant qualifications about the availability or the popularity of that product.", code=True),
    "54": Rule("Pressure at every step", "A shop must not say “almost gone” at every step",
               "Persistently displaying statements throughout the ordering process about the availability or "
               "popularity of a product or promotional offer to create an impression of scarcity."),
    "55": Rule("Paid extras chosen for you", "Nothing that costs money may be chosen in advance",
               "Using default options which the consumer is required to reject or otherwise inferring the consent of "
               "the consumer to payment for an additional product, a different quantity of the product or a different product.",
               today="The EU bans paid extras that are ticked in advance.", code=True),
    "56": Rule("A “no” that makes you feel bad", "Saying no must not be shown as the wrong choice",
               "Presenting the option to decline an invitation to purchase or to continue the supply of a product as "
               "the wrong choice."),
    "57": Rule("The other choice is hidden", "Every choice must be easy to see",
               "Creating the false impression that the consumer does not have any other option apart from the "
               "prominently featured option."),
    "58": Rule("Asks again after a no", "A shop must not ask again after a no",
               "Persistently requesting that consumers make a choice or change their choice where that choice has "
               "already been made, where this is not necessary for the trader to comply with legal requirements."),
    "59": Rule("Confusing words", "Choices must be easy to understand",
               "Using misleading or ambiguous language in the presentation of choices to consumers, including by "
               "reversing the linguistic or framing logic within a list of choices, or using double negatives."),
    "60": Rule("Price or renewal hard to see", "Price and automatic renewal must be easy to see",
               "Presenting the price or, where applicable, information about the duration of the contract and its "
               "automatic renewal, in an invitation to purchase with less prominence than other items of material information."),
    "61": Rule("False messages", "Messages must not be false",
               "Sending or displaying to the consumer notifications that falsely suggest that another consumer, the "
               "trader or a third party has contacted the consumer, or that a matter requires the consumer's attention."),
    "62": Rule("Saying no is harder than saying yes", "Saying no must not take many more steps than saying yes",
               "Making the steps required to refuse, withdraw or change a choice disproportionately more numerous, "
               "complex or time-consuming than is reasonably necessary.", code=True),
}
