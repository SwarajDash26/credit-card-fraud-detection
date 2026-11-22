"""The four fraud types. Each returns new labeled transactions for one victim card.

Used by the simulator to build the dataset, and by the dashboard's scenario page
to launch an attack on demand.
"""


def card_testing(card, start_time, merchants, rng):
    """Bot: 5–20 online charges of $0.50–$5 within ~30 minutes, many declined, then 1–3 larger ones."""
    raise NotImplementedError


def stolen_card(card, start_time, merchants, rng):
    """3–10 in-person purchases within hours, far from home: electronics, gift cards, gas, jewelry."""
    raise NotImplementedError


def online_stolen_number(card, start_time, merchants, rng):
    """Online purchases from a new device, ZIP mismatch, shipping elsewhere, easy-to-resell goods."""
    raise NotImplementedError


def account_takeover(card, start_time, merchants, rng):
    """Address and device change, then larger purchases over 2–8 days shipped to the new address. 2023+ only."""
    raise NotImplementedError


ATTACKS = {
    "card_testing": card_testing,
    "stolen_card": stolen_card,
    "online_stolen_number": online_stolen_number,
    "account_takeover": account_takeover,
}


def inject_fraud(legit, cardholders, merchants, economy, config, rng):
    """Pick victims and dates by each type's monthly mix, add the attacks, set report dates."""
    raise NotImplementedError
