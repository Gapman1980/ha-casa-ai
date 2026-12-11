"""Simple commands done at once by Home Assistant, without AI: instant, and they work even with no quota left."""
from __future__ import annotations

import re

from homeassistant.util import dt as dt_util

from .access import Item, norm

VERBS = {
    "it": {"accendi": "turn_on", "spegni": "turn_off", "apri": "open", "alza": "open", "chiudi": "close", "abbassa": "close"},
    "en": {"turn on": "turn_on", "switch on": "turn_on", "turn off": "turn_off", "switch off": "turn_off",
           "open": "open", "raise": "open", "close": "close", "lower": "close"},
}
ARTICLES = {
    "it": r"\b(il|lo|la|i|gli|le|l|un|una|del|dello|della|dei|degli|delle|dell|di|in|nel|nella|per favore|per piacere|grazie)\b",
    "en": r"\b(the|a|an|of|in|my|please|thanks)\b",
}
TIME = {
    "it": (r"(che ore sono|che ora e)", r"(che giorno e( oggi)?)"),
    "en": (r"(what time is it|what s the time)", r"(what day is it( today)?|what s the date)"),
}
DAYS_IT = ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")
MONTHS_IT = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
             "ottobre", "novembre", "dicembre")


def quick_answer(text: str, lang: str) -> str | None:
    """The time and the date."""
    if lang not in TIME:
        return None
    now, sentence = dt_util.now(), norm(text)
    hour, day = TIME[lang]
    if re.fullmatch(hour, sentence):
        return f"Sono le {now:%H:%M}." if lang == "it" else f"It's {now:%H:%M}."
    if re.fullmatch(day, sentence):
        if lang == "it":
            return f"Oggi è {DAYS_IT[now.weekday()]} {now.day} {MONTHS_IT[now.month - 1]}."
        return f"Today is {now:%A, %B} {now.day}."
    return None


def quick_command(text: str, lang: str, items: dict[str, Item]) -> tuple[Item, str] | None:
    """"turn on the kitchen light": only when one single, safe device has exactly that name."""
    if lang not in VERBS:
        return None
    sentence = norm(text)
    for verb, action in VERBS[lang].items():
        if sentence.startswith(verb + " "):
            rest = sentence[len(verb) + 1:]
            break
    else:
        return None

    def key(value: str) -> tuple[str, ...]:
        return tuple(sorted(re.sub(ARTICLES[lang], " ", norm(value)).split()))

    wanted = key(rest)
    if not wanted:
        return None
    domains = ("cover",) if action in ("open", "close") else ("light", "switch", "fan", "input_boolean")
    found = []
    for item in items.values():
        # `item.domain in domains` keeps out anything that is not a plain light, switch, fan or shutter
        if item.domain not in domains:
            continue
        names = {item.name, *item.aliases}
        if item.area:
            names |= {f"{n} {item.area}" for n in names}
        if any(key(n) == wanted for n in names):
            found.append(item)
    if len(found) != 1 or found[0].sensitive or not found[0].control:
        return None
    return found[0], action
