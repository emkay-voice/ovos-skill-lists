"""Lists by voice: the shopping list and any other, yours or the house's.

"Put milk and bread on the shopping list", "what's on it?", "take milk off".
The lists themselves are ovos-PHAL-plugin-calendar's (the ``ovos.lists.*``
contract): your own follow you to all your devices with My Emkay, the
house's are shared by the family when the house lends them (peers) - this
skill only speaks. Without a list named, it is the shopping list.
"""
from __future__ import annotations

from typing import Optional

from ovos_bus_client.message import Message
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

from .words import join, list_name, split_items

TIMEOUT = 5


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

    def _shopping(self) -> str:
        return (self._words("shopping") or ["shopping"])[0]

    def _said_list(self, message: Message) -> str:
        said = message.data.get("list") or ""
        return list_name(said, self._words("article"), self._words("list_word")) if said else ""

    def _list(self, message: Message, create: bool = False) -> Optional[dict]:
        """The list said (else the shopping list) with its items; made when asked to."""
        said = self._said_list(message)
        name = said or self._shopping()
        got = self._ask(message, "ovos.lists.items.get", {"list": name})
        if got is None:
            return None
        if got.get("ok") is not False:
            return got
        if (got.get("error") or {}).get("code") != "not_found":
            self.speak_dialog("lists_trouble")
            return None
        if not create:
            self.speak_dialog("no_such_list", {"list": name})
            return None
        if said and self.ask_yesno("make_list", {"list": name}) != "yes":
            self.speak_dialog("not_made")
            return None
        made = self._ask(message, "ovos.lists.add", {"title": name[:1].upper() + name[1:]})
        if made is None:
            return None
        if made.get("ok") is False:
            self.speak_dialog("lists_trouble")
            return None
        return {"list": made["list"], "items": []}

    def _title(self, li: dict) -> str:
        return li.get("title") or self._shopping()

    # ---- intents -------------------------------------------------------------------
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
                code = (r.get("error") or {}).get("code")
                return self.speak_dialog("read_only" if code == "read_only" else "lists_trouble",
                                         {"list": self._title(li)})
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
                code = (r.get("error") or {}).get("code")
                if code == "read_only":
                    return self.speak_dialog("read_only", {"list": self._title(li)})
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
            if self._ask(message, "ovos.lists.item.remove", {"list": li["id"], "id": item["id"]}) is None:
                return
        self.speak_dialog("cleared", {"list": self._title(li)})

    @intent_handler("lists.intent")
    def handle_lists(self, message: Message):
        got = self._ask(message, "ovos.lists.get", {})
        if got is None:
            return
        titles = [li["title"] for li in got.get("lists", []) if li.get("title")]
        if not titles:
            return self.speak_dialog("no_lists")
        self.speak_dialog("your_lists", {"lists": join(titles, self._and()), "count": len(titles)})
