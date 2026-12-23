"""Lists by voice: the shopping list and any other, wherever they are kept.

"Put milk and bread on the shopping list", "what's on it?", "take milk off",
"make a wish list for Mathias". The lists themselves are
ovos-PHAL-plugin-calendar's (the ``ovos.lists.*`` contract): your own, the
house's, or a service's such as Home Assistant - this skill only speaks, and
knows none of them by name. A list lives in one place. Emkay asks when there
is more than one right answer: where a new list goes, and which one is meant.
Without a list named, it is the shopping list; that is asked about once.
"""
from __future__ import annotations

from typing import Optional

from ovos_bus_client.message import Message
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

from .words import capital, find_phrase, in_place, join, kind_of_list, list_name, pick, split_items, without

TIMEOUT = 8                     # a service away is found out in 4 seconds, the house's in 6
#: what the shopping list is called where nobody gave it a name (Home Assistant's own)
OTHER_NAMES = ["shopping"]
#: a manager from before places were told keeps new lists itself
OWN_PLACE = [{"id": "", "title": "", "kind": "here"}]


class ListsSkill(OVOSSkill):

    # ---- the contract ---------------------------------------------------------------
    def _ask(self, message: Message, msg_type: str, data: dict) -> Optional[dict]:
        """A request on the contract; None when nobody keeps lists here (said already)."""
        reply = self.bus.wait_for_response(message.forward(msg_type, data), msg_type + ".response", TIMEOUT)
        if reply is None:
            self.speak_dialog("no_lists_here")
            return None
        return reply.data

    def _words(self, name: str) -> list[str]:
        return self.voc_list(name) or []

    def _and(self) -> str:
        return (self._words("and") or ["and"])[0]

    def _or(self) -> str:
        return (self._words("or") or ["or"])[0]

    def _shopping(self) -> str:
        return (self._words("shopping") or ["shopping"])[0]

    def _trouble(self, answer: dict, title: str = "") -> None:
        """Say why it didn't work: somebody away, a list for reading only, else just trouble."""
        error = answer.get("error") or {}
        if error.get("away"):
            self.speak_dialog("away", {"who": join(error["away"], self._and())})
        elif error.get("code") == "read_only" and title:
            self.speak_dialog("read_only", {"list": title})
        else:
            self.speak_dialog("lists_trouble")

    # ---- what was said -----------------------------------------------------------------
    def _kind(self, message: Message, text: str = "") -> Optional[tuple[str, str]]:
        """A wish list or a gift list in the sentence: (its name to look for, its title), else None.

        "på ønskelisten til mathias" -> ("ønskelisten mathias", "Ønskeliste til Mathias")"""
        text = text or message.data.get("utterance") or ""
        kinds = self._words("kinds")
        span = find_phrase(text, kinds + self._words("kinds_the")) if kinds else None
        if span is None:
            return None
        said, kind = text[span[0]:span[1]], kind_of_list(text[span[0]:span[1]], kinds)
        who = (message.data.get("who") or "").strip(" .,!?")
        at = find_phrase(text, [who]) if who else None
        if at is None:
            rest = message.data.get("list") or ""
            in_rest = find_phrase(rest, [said])
            return f"{said} {without(rest, in_rest) if in_rest else rest}".strip(), capital(kind)
        whose = capital(who) if " " not in who else who
        title = f"{kind}{text[span[1]:at[0]]}{whose}" if at[0] > span[0] else f"{whose}{text[at[1]:span[0]]}{kind}"
        return f"{said} {who}", capital(title)

    def _said_list(self, message: Message) -> tuple[str, str]:
        """(the list's name to look for, the title a new one gets); ("", "") for the shopping list."""
        kind = self._kind(message)
        if kind:
            return kind
        said = message.data.get("list") or ""
        name = list_name(said, self._words("article"), self._words("list_word")) if said else ""
        return ("", "") if name in self._words("shopping") else (name, capital(name))

    # ---- places and choices --------------------------------------------------------------
    def _where(self, kind: str, title: str) -> str:
        """A place as said: "her hos mig", "i huset", "i Home Assistant"."""
        words = self._words(kind) if kind in ("here", "house") else []
        return words[0] if words else in_place(title, self._words("in"))[0]

    def _named(self, names: list[str], text: str) -> list[str]:
        """Those of the services that are named in the text."""
        return [n for n in names if find_phrase(text, [n, n.replace(" ", "")])]

    def _choose(self, dialog: str, field: str, options: list[tuple[str, str]], away: list[str] = (),
                **data) -> Optional[int]:
        """Ask which of the options (as said, more words for it); None when it wasn't answered,
        or the answer is a service that can't be reached now."""
        said = join([o[0] for o in options], self._or())
        for _ in range(2):
            reply = self.get_response(dialog, {field: said, **data}, num_retries=0)
            if not reply:
                break
            gone = self._named(away, reply)
            if gone:
                self.speak_dialog("away", {"who": join(gone, self._and())})
                return None
            found = pick(reply, [" ".join(o) for o in options], self._words("in"))
            if found is not None:
                return found
        self.speak_dialog("not_made")
        return None

    def _labels(self, lists: list[dict]) -> list[str]:
        """The lists as said: by title, and by where they are when the title isn't enough."""
        titles = [self._title(li).casefold() for li in lists]
        where = [self._where(li.get("where_kind") or "", li.get("where") or li.get("source") or "") for li in lists]
        if len(set(titles)) == 1 and len(lists) > 1:
            return where
        return [self._title(li) if titles.count(t) == 1 else f"{self._title(li)} {w}"
                for li, t, w in zip(lists, titles, where)]

    def _which(self, lists: list[dict]) -> Optional[dict]:
        found = self._choose("which_list", "lists", [(label, "") for label in self._labels(lists)])
        return None if found is None else lists[found]

    def _place(self, title: str, places: list[dict], away: list[str] = ()) -> Optional[dict]:
        """Where a new list goes; only asked when there is more than one place."""
        if len(places) == 1:
            return places[0]
        found = self._choose("where_new", "places", [
            (self._where(p["kind"], p["title"]), " ".join(self._words(p["kind"])) if p["kind"] in ("here", "house") else "")
            for p in places], away, list=title)
        return None if found is None else places[found]

    def _place_said(self, text: str, places: list[dict]) -> tuple[Optional[dict], str]:
        """A place in the sentence, and the sentence without it."""
        ins = self._words("in")
        for p in places:
            names = self._words(p["kind"]) if p["kind"] in ("here", "house") else \
                [n for t in (p["title"], p["title"].replace(" ", "")) if t for n in in_place(t, ins)]
            span = find_phrase(text, names)
            if span:
                return p, without(text, span)
        return None, text

    def _make(self, message: Message, title: str, place: dict) -> Optional[dict]:
        made = self._ask(message, "ovos.lists.add", {"title": title, **({"source": place["id"]} if place["id"] else {})})
        if made is None:
            return None
        if made.get("ok") is False:
            self._trouble(made)
            return None
        return made["list"]

    def _list(self, message: Message, create: bool = False) -> Optional[dict]:
        """The list said (else the shopping list) with its items; made when asked to."""
        said, title = self._said_list(message)
        name = said or self._shopping()
        ask = {"list": name, "ask": True}
        if not said:
            ask.update(default=True, names=OTHER_NAMES)
        got = self._ask(message, "ovos.lists.items.get", ask)
        if got is None or got.get("ok") is not False:
            return got
        error = got.get("error") or {}
        if error.get("code") == "ambiguous":
            li = self._which(error["lists"])
            if li is None:
                return None
            if not said:                             # asked once: this is the shopping list from now on
                self._ask(message, "ovos.lists.default.set", {"list": li["id"]})
            got = self._ask(message, "ovos.lists.items.get", {"list": li["id"]})
            if got is not None and got.get("ok") is False:
                self._trouble(got, self._title(li))
                return None
            return got
        # with somebody away it may well be there: never make another in its place
        if error.get("code") != "not_found" or error.get("away"):
            self._trouble(got)
            return None
        title = title or capital(name)
        if not create:
            self.speak_dialog("no_such_list", {"list": title if said else name})
            return None
        if said and self.ask_yesno("make_list", {"list": title}) != "yes":
            self.speak_dialog("not_made")
            return None
        there = self._ask(message, "ovos.lists.get", {})
        place = self._place(title, there.get("places") or OWN_PLACE) if there else None
        li = self._make(message, title, place) if place else None
        if li is None:
            return None
        if not said and len(there.get("places") or []) > 1:
            self._ask(message, "ovos.lists.default.set", {"list": li["id"]})
        return {"list": li, "items": []}

    def _title(self, li: dict) -> str:
        return li.get("title") or self._shopping()

    # ---- intents -------------------------------------------------------------------
    @intent_handler("create.intent")
    def handle_create(self, message: Message):
        there = self._ask(message, "ovos.lists.get", {})
        if there is None:
            return
        text = message.data.get("utterance") or ""
        away = there.get("away") or []
        gone = self._named(away, text)
        if gone:
            return self.speak_dialog("away", {"who": join(gone, self._and())})
        places = there.get("places") or OWN_PLACE
        place, text = self._place_said(text, places)
        for slot in ("title", "who"):
            if message.data.get(slot):
                message.data[slot] = self._place_said(message.data[slot], places)[1]
        kind = self._kind(message, text)
        title = kind[1] if kind else capital((message.data.get("title") or "").strip(" .,!?"))
        if not title:
            title = capital((self.get_response("what_name", num_retries=1) or "").strip(" .,!?"))
            if not title:
                return self.speak_dialog("not_made")
        same = [li for li in there.get("lists") or [] if li.get("writable", True)
                and self._title(li).casefold() == title.casefold()]
        if place:
            same = [li for li in same if (li.get("where"), li.get("where_kind")) == (place["title"], place["kind"])]
        for li in same:
            where = self._where(li.get("where_kind") or "here", li.get("where") or "")
            others = [p for p in places if (p["title"], p["kind"]) != (li.get("where"), li.get("where_kind"))]
            if place or not others:
                return self.speak_dialog("already", {"list": self._title(li), "where": where})
            answer = self.ask_yesno("exists", {"list": self._title(li), "where": where})
            if answer != "no":
                return self.speak_dialog("already" if answer == "yes" else "not_made",
                                         {"list": self._title(li), "where": where})
            places = others
        place = place or self._place(title, places, away)
        li = self._make(message, title, place) if place else None
        if li:
            self.speak_dialog("made", {"list": self._title(li), "where": self._where(place["kind"], place["title"])})

    @intent_handler("add.intent")
    def handle_add(self, message: Message):
        items = split_items(message.data.get("item", ""), self._words("and"))
        if not items:
            return self.speak_dialog("what_to_add")
        got = self._list(message, create=True)
        if got is None:
            return
        li = got["list"]
        added = []
        for item in items:
            r = self._ask(message, "ovos.lists.item.add", {"list": li["id"], "text": item})
            if r is None:
                return
            if r.get("ok") is False:
                return self._trouble(r, self._title(li))
            added.append(item)
        self.speak_dialog("added", {"items": join(added, self._and()), "list": self._title(li)})

    @intent_handler("read.intent")
    def handle_read(self, message: Message):
        got = self._list(message)
        if got is None:
            return
        todo = [i["text"] for i in got["items"] if not i.get("done")]
        if not todo:
            return self.speak_dialog("empty", {"list": self._title(got["list"])})
        self.speak_dialog("on_the_list", {"list": self._title(got["list"]), "items": join(todo, self._and()),
                                   "count": len(todo)})

    @intent_handler("remove.intent")
    def handle_remove(self, message: Message):
        items = split_items(message.data.get("item", ""), self._words("and"))
        got = self._list(message) if items else None
        if got is None:
            return
        li = got["list"]
        gone, missing = [], []
        for item in items:
            r = self._ask(message, "ovos.lists.item.remove", {"list": li["id"], "said": item})
            if r is None:
                return
            if r.get("ok") is False:
                if (r.get("error") or {}).get("code") != "not_found":
                    return self._trouble(r, self._title(li))
                missing.append(item)
            else:
                gone.append(r["item"]["text"])
        if gone:
            self.speak_dialog("removed", {"items": join(gone, self._and()), "list": self._title(li)})
        if missing:
            self.speak_dialog("not_on_list", {"items": join(missing, self._and()), "list": self._title(li)})

    @intent_handler("clear.intent")
    def handle_clear(self, message: Message):
        got = self._list(message)
        if got is None:
            return
        li = got["list"]
        if not li.get("writable", True):
            return self.speak_dialog("read_only", {"list": self._title(li)})
        for item in got["items"]:
            r = self._ask(message, "ovos.lists.item.remove", {"list": li["id"], "id": item["id"]})
            if r is None:
                return
            if r.get("ok") is False and (r.get("error") or {}).get("code") != "not_found":
                return self._trouble(r, self._title(li))
        self.speak_dialog("cleared", {"list": self._title(li)})

    @intent_handler("lists.intent")
    def handle_lists(self, message: Message):
        got = self._ask(message, "ovos.lists.get", {})
        if got is None:
            return
        lists = [li for li in got.get("lists", []) if li.get("title")]
        away = got.get("away") or []
        if away:
            self.speak_dialog("away", {"who": join(away, self._and())})
        titles = [li["title"] for li in lists]
        if len(set(titles)) < len(titles):           # two of the same name: say where they are
            titles = [f"{li['title']} {self._where(li.get('where_kind') or '', li.get('where') or '')}"
                      if titles.count(li["title"]) > 1 else li["title"] for li in lists]
        if not titles:
            return None if away else self.speak_dialog("no_lists")
        self.speak_dialog("your_lists", {"lists": join(titles, self._and()), "count": len(titles)})
