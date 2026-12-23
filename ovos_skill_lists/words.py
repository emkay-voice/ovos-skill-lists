"""Words, without OpenVoiceOS: the items in a sentence, a list's name as said, a list read aloud."""
from __future__ import annotations

import re
from os.path import commonprefix
from typing import Optional


def split_items(text: str, ands: list[str]) -> list[str]:
    """ "milk, bread and eggs" -> ["milk", "bread", "eggs"] """
    text = (text or "").strip(" .,!?")
    if not text:
        return []
    words = [re.escape(a.strip()) for a in ands if a.strip()]
    pattern = r"\s*,\s*" + (r"|\s+(?:" + "|".join(words) + r")\s+" if words else "")
    return [p.strip(" .,") for p in re.split(pattern, text) if p and p.strip(" .,")]


def _longest_first(words: list[str]) -> list[str]:
    return sorted({w.casefold().strip() for w in words if w and w.strip()}, key=len, reverse=True)


def list_name(said: str, articles: list[str], list_words: list[str]) -> str:
    """The name of a list as said, without "the", "my" and "list":
    "the shopping list" -> "shopping", "indkøbslisten" -> "indkøb",
    "la lista de la compra" -> "compra"."""
    name = " ".join((said or "").casefold().split()).strip(" .,!?")
    articles, list_words = _longest_first(articles), _longest_first(list_words)
    changed = True
    while changed and name:
        changed = False
        for a in articles + list_words:              # in front: "the", "my", "la lista de"
            if name.startswith(a + " "):
                name, changed = name[len(a) + 1:].strip(), True
                break
        for w in list_words:                         # behind: "list", "-listen"
            if name.endswith(w) and len(name) > len(w):
                name, changed = name[: -len(w)].strip(" -"), True
                break
    return name


def join(items: list[str], word_and: str) -> str:
    """ ["milk", "bread", "eggs"] -> "milk, bread and eggs" """
    items = [i for i in items if i]
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + f" {word_and} " + items[-1]


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^\w]+", (text or "").casefold()) if t]


def _alike(a: str, b: str) -> bool:
    """The same word, give or take an ending: "sofie" and "sofies"."""
    short, long = sorted((a, b), key=len)
    return a == b or (len(short) >= 4 and long.startswith(short) and len(long) - len(short) <= 2)


def pick(reply: str, options: list[str], small: list[str] = ()) -> Optional[int]:
    """Which option an answer means, by the words only that option has; None when it can't be told.

    Small words ("in", "på", and those given) tell nothing: "i home assistant" isn't "i huset"."""
    skip = {t for w in small for t in _tokens(w)}
    told = lambda text: {t for t in _tokens(text) if len(t) > 2 and t not in skip}
    said = told(reply)
    words = [told(o) for o in options]
    scores = []
    for i, mine in enumerate(words):
        others = set().union(*(w for j, w in enumerate(words) if j != i))
        scores.append(sum(any(_alike(s, w) for w in mine - others) for s in said))
    best = max(scores, default=0)
    return scores.index(best) if best and scores.count(best) == 1 else None


def find_phrase(text: str, phrases: list[str]) -> Optional[tuple[int, int]]:
    """Where one of the phrases is in the text, as whole words, the longest first."""
    for p in _longest_first(phrases):
        found = re.search(r"(?<!\w)" + r"\s+".join(map(re.escape, p.split())) + r"(?!\w)", text, re.IGNORECASE)
        if found:
            return found.span()
    return None


def without(text: str, span: tuple[int, int]) -> str:
    return " ".join((text[:span[0]] + " " + text[span[1]:]).split())


def kind_of_list(said: str, kinds: list[str]) -> str:
    """The kind of list as it is written in a title: "ønskelisten" -> "ønskeliste"."""
    same = lambda k: len(commonprefix([said.casefold(), k.casefold()]))
    return max(kinds, key=same)


def in_place(title: str, words: list[str]) -> list[str]:
    """A service's name with "in", in every way it is said: "in Home Assistant", and where
    the language puts it behind ("-en"), "Home Assistant-en"."""
    return [n for w in words for n in ((title + w, title + w[1:]) if w.startswith("-") else (f"{w} {title}",))] + [title]


def capital(text: str) -> str:
    return text[:1].upper() + text[1:]
