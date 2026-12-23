"""Checks that run without OpenVoiceOS running: `pytest`.

The skill talks to ovos-PHAL-plugin-calendar's lists; here both are on one
fake bus, so what is said is what a person would hear.
"""
import json
import sys
from pathlib import Path

import pytest
from ovos_bus_client.message import Message
from ovos_utils.fakebus import FakeBus

ROOT = Path(__file__).parent.parent
PACKAGE = ROOT / "ovos_skill_lists"
sys.path.insert(0, str(ROOT))
import ovos_skill_lists as pkg  # noqa: E402
from ovos_skill_lists.words import join, list_name, split_items  # noqa: E402

SKILL_ID = "ovos-skill-lists.emkay-voice"
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]


# ---- words ---------------------------------------------------------------------------

def test_items_in_a_sentence():
    assert split_items("milk, bread and eggs", ["and"]) == ["milk", "bread", "eggs"]
    assert split_items("mælk og rugbrød", ["og"]) == ["mælk", "rugbrød"]
    assert split_items("  ", ["and"]) == []


@pytest.mark.parametrize("said,lang,name", [
    ("the shopping list", "en-US", "shopping"),
    ("my shopping list", "en-US", "shopping"),
    ("indkøbslisten", "da-DK", "indkøb"),
    ("min indkøbsliste", "da-DK", "indkøb"),
    ("ønskelisten", "da-DK", "ønske"),
    ("die einkaufsliste", "de-DE", "einkauf"),
    ("la lista de la compra", "es-ES", "compra"),
    ("la liste de courses", "fr-FR", "courses"),
    ("de boodschappenlijst", "nl-NL", "boodschappen"),
    ("la lista della spesa", "it-IT", "spesa"),
])
def test_a_lists_name_as_said(said, lang, name):
    words = lambda f: (PACKAGE / "locale" / lang / f"{f}.voc").read_text().split("\n")
    assert list_name(said, words("article"), words("list_word")) == name


def test_read_aloud():
    assert join(["milk", "bread", "eggs"], "and") == "milk, bread and eggs"
    assert join(["milk"], "and") == "milk"


# ---- languages ---------------------------------------------------------------------------

def test_every_language_has_the_same_files():
    first = sorted(f.name for f in (PACKAGE / "locale" / LANGS[0]).iterdir())
    for lang in LANGS[1:]:
        assert sorted(f.name for f in (PACKAGE / "locale" / lang).iterdir()) == first, lang


def test_every_shopping_word_is_found_in_its_language():
    """The default list's name as said must be its own name after the words are taken off."""
    for lang in LANGS:
        words = lambda f: (PACKAGE / "locale" / lang / f"{f}.voc").read_text().split("\n")
        shop = words("shopping")[0]
        assert list_name(shop, words("article"), words("list_word")) == shop, lang


def test_golden_utterances_are_for_this_skill():
    for f in (ROOT / "test" / "end2end").glob("golden_utterances_*.jsonl"):
        for line in f.read_text().splitlines():
            if line.strip():
                assert json.loads(line)["skill_id"] == SKILL_ID, f.name


# ---- the skill with the lists ------------------------------------------------------------

@pytest.fixture
def talk(tmp_path):
    from ovos_phal_plugin_calendar import CalendarPlugin
    bus = FakeBus()
    lists = CalendarPlugin(bus=bus, config={"data_dir": str(tmp_path), "lang": "en-us", "poll": 3600})
    spoken = []
    bus.on("speak", lambda m: spoken.append((Message.deserialize(m) if isinstance(m, str) else m).data))
    skill = pkg.ListsSkill(bus=bus, skill_id=SKILL_ID)

    def say(handler, **data):
        spoken.clear()
        getattr(skill, handler)(Message("intent", dict(data, lang="en-US")))
        return [s["meta"]["dialog"] for s in spoken], [s["utterance"] for s in spoken]
    yield say
    skill.shutdown()
    lists.shutdown()


def test_the_shopping_list_by_voice(talk):
    dialogs, said = talk("handle_add", item="milk and bread")
    assert dialogs == ["added"] and "milk and bread" in said[0] and "Shopping" in said[0]
    dialogs, said = talk("handle_read", list="the shopping list")
    assert dialogs == ["on_the_list"] and "milk and bread" in said[0]
    dialogs, said = talk("handle_remove", item="milk", list="my shopping list")
    assert dialogs == ["removed"]
    dialogs, said = talk("handle_remove", item="cheese")
    assert dialogs == ["not_on_list"]
    assert talk("handle_lists")[0] == ["your_lists"]
    assert talk("handle_clear")[0] == ["cleared"]
    assert talk("handle_read")[0] == ["empty"]


def test_a_list_that_isnt_there(talk):
    assert talk("handle_read", list="the holiday list")[0] == ["no_such_list"]


def test_without_lists_it_says_so():
    bus = FakeBus()
    spoken = []
    bus.on("speak", lambda m: spoken.append((Message.deserialize(m) if isinstance(m, str) else m).data))
    skill = pkg.ListsSkill(bus=bus, skill_id=SKILL_ID)
    pkg.TIMEOUT = 0.2
    try:
        skill.handle_read(Message("intent", {"lang": "en-US"}))
        assert spoken[-1]["meta"]["dialog"] == "no_lists_here"
    finally:
        pkg.TIMEOUT = 5
        skill.shutdown()
