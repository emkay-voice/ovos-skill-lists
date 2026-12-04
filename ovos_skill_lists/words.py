"""Words, without OpenVoiceOS: the items in a sentence, a list's name as said, a list read aloud."""
from __future__ import annotations

import re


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
