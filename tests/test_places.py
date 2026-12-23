"""Where a new list goes, and which one is meant: the skill, the lists' manager and a service with lists."""
import json
from pathlib import Path

import pytest
from ovos_bus_client.message import Message
from ovos_bus_client.session import Session
from ovos_utils.fakebus import FakeBus

import ovos_skill_lists as pkg
from ovos_skill_lists.words import find_phrase, in_place, kind_of_list, pick

ROOT = Path(__file__).parent.parent
LOCALE = ROOT / "ovos_skill_lists" / "locale"
SKILL_ID = "ovos-skill-lists.emkay-voice"
LANGS = sorted(p.name for p in LOCALE.iterdir() if (p / "create.intent").exists())


def words(lang, name):
    return (LOCALE / lang / f"{name}.voc").read_text().split("\n")[:-1]


def test_an_answer_picks_one():
    options = ["her hos mig", "i huset", "i Home Assistant"]
    assert pick("den skal være i huset", options) == 1
    assert pick("home assistant tak", options) == 2
    assert pick("hos mig", options) == 0
    assert pick("det ved jeg ikke", options) is None
    assert pick("i home assistant", options[:2]) is None       # not "i huset", for the sake of an "i"
    assert pick("dans home assistant", ["ici avec moi", "dans la maison"], ["dans"]) is None
    assert pick("sofies", ["Ønskeliste til Mathias", "Ønskeliste til Sofie"]) == 1
    assert pick("ønskelisten", ["Ønskeliste til Mathias", "Ønskeliste til Sofie"]) is None


@pytest.mark.parametrize("lang", LANGS)
def test_every_place_is_understood_as_it_is_offered(lang):
    """What Emkay says when it asks, said back, picks that place."""
    service = in_place("Home Assistant", words(lang, "in"))[0]
    offered = [words(lang, "here")[0], words(lang, "house")[0], service]
    options = [" ".join(words(lang, "here")), " ".join(words(lang, "house")), service]
    assert [pick(o, options) for o in offered] == [0, 1, 2]


@pytest.mark.parametrize("lang", LANGS)
def test_a_kind_of_list_is_found_as_it_is_said(lang):
    kinds = words(lang, "kinds")
    for said in kinds + words(lang, "kinds_the"):
        assert find_phrase(f"x {said} y", kinds + words(lang, "kinds_the")), said
        assert kind_of_list(said, kinds) in kinds
    assert kind_of_list(words(lang, "kinds_the")[1 if len(words(lang, "kinds_the")) == 2 else -1], kinds) == kinds[1]


# ---- talking ---------------------------------------------------------------------------

@pytest.fixture
def home(tmp_path, monkeypatch):
    """Emkay with its own lists and Home Assistant's; answers are what a person says when asked."""
    from ovos_phal_plugin_calendar import CalendarPlugin
    from ovos_phal_plugin_calendar.source import CalendarSource, SourceError

    class Service(CalendarSource):
        name, display_name, lists_too = "homeassistant", "Home Assistant", True
        down = False

        def __init__(self):
            super().__init__()
            self.found, self.things = [], []

        def _up(self):
            if self.down:
                raise SourceError("source_unavailable")

        def list_places(self):
            self._up()
            return [{"id": "", "title": "Home Assistant", "kind": "service"}]

        def lists(self):
            self._up()
            return self.found

        def items(self, list_id):
            self._up()
            return [{"id": t, "text": t, "done": False} for li, t in self.things if li == list_id]

        def add_item(self, list_id, text):
            self._up()
            self.things.append((list_id, text))
            return {"id": text, "text": text, "done": False}

        def add_list(self, title):
            self.found.append({"id": title.casefold(), "title": title, "writable": True})
            return self.found[-1]

    bus = FakeBus()
    manager = CalendarPlugin(bus=bus, config={"data_dir": str(tmp_path), "lang": "da-dk", "poll": 3600})
    ha = Service()
    manager.manager.sources = {"my": manager.manager.sources["my"], "homeassistant": ha}
    spoken, asked, answers = [], [], []
    bus.on("speak", lambda m: spoken.append((Message.deserialize(m) if isinstance(m, str) else m).data))
    skill = pkg.ListsSkill(bus=bus, skill_id=SKILL_ID)

    def answer(dialog, data=None, **_):
        asked.append((dialog, dict(data or {})))
        return answers.pop(0) if answers else None
    monkeypatch.setattr(skill, "get_response", answer)
    monkeypatch.setattr(skill, "ask_yesno", answer)

    class Home:
        pass
    h = Home()
    h.ha, h.manager, h.asked = ha, manager.manager, asked

    def say(intent, utterance, *replies, **slots):
        spoken.clear()
        asked.clear()
        answers[:] = replies
        message = Message("intent", dict(slots, utterance=utterance, lang="da-DK"), {"lang": "da-DK"})
        message.context["session"] = Session("test", lang="da-DK").serialize()
        getattr(skill, "handle_" + intent)(message)
        return [s["meta"]["dialog"] for s in spoken], " ".join(s["utterance"] for s in spoken)
    h.say = say
    yield h
    skill.shutdown()
    manager.shutdown()


def test_a_wish_list_is_asked_where(home):
    dialogs, said = home.say("create", "opret en ønskeliste til mathias", "i home assistant", who="mathias")
    assert home.asked == [("where_new", {"places": "her hos mig eller i Home Assistant", "list": "Ønskeliste til Mathias"})]
    assert dialogs == ["made"] and "Ønskeliste til Mathias i Home Assistant" in said
    # the place said: nothing to ask, and it isn't part of the name
    dialogs, _ = home.say("create", "opret en gaveliste til mathias her hos mig", who="mathias her hos mig")
    assert dialogs == ["made"] and home.asked == []
    assert [(li["title"], li["source"]) for li in home.manager.lists()] == \
        [("Gaveliste til Mathias", "my"), ("Ønskeliste til Mathias", "homeassistant")]
    dialogs, _ = home.say("create", "opret en liste der hedder ferie i homeassistant", title="ferie i homeassistant")
    assert dialogs == ["made"] and home.ha.found[-1]["title"] == "Ferie"


def test_only_one_place_asks_nothing(home):
    del home.manager.sources["homeassistant"]
    dialogs, said = home.say("create", "opret en liste der hedder ferie", title="ferie")
    assert dialogs == ["made"] and home.asked == [] and "Ferie her hos mig" in said


def test_the_same_name_somewhere_else(home):
    home.ha.add_list("Ønskeliste til Mathias")
    dialogs, _ = home.say("create", "opret en ønskeliste til mathias", "yes", who="mathias")
    assert home.asked[0][0] == "exists" and dialogs == ["already"] and len(home.manager.lists()) == 1
    dialogs, _ = home.say("create", "opret en ønskeliste til mathias", "no", who="mathias")
    assert dialogs == ["made"] and home.manager.lists()[0]["source"] == "my"
    # now there are two of that name: which one is asked, by where they are
    dialogs, _ = home.say("add", "sæt lego på ønskelisten til mathias", "den i home assistant", item="lego", who="mathias")
    assert home.asked == [("which_list", {"lists": "her hos mig eller i Home Assistant"})]
    assert dialogs == ["added"] and home.ha.things == [("ønskeliste til mathias", "lego")]
    assert "Ønskeliste til Mathias her hos mig" in home.say("lists", "hvilke lister har jeg")[1]


def test_whose_wish_list(home):
    home.ha.add_list("Ønskeliste til Mathias")
    home.ha.add_list("Ønskeliste til Sofie")
    dialogs, _ = home.say("add", "sæt lego på ønskelisten", "mathias", item="lego")
    assert dialogs == ["added"] and home.ha.things == [("ønskeliste til mathias", "lego")]
    dialogs, _ = home.say("add", "sæt bog på ønskelisten til sofie", item="bog", who="sofie")
    assert dialogs == ["added"] and home.asked == [] and home.ha.things[-1][0] == "ønskeliste til sofie"
    dialogs, _ = home.say("read", "hvad står der på ønskelisten", "det ved jeg ikke", "aner det ikke")
    assert dialogs == ["not_made"] and len(home.asked) == 2


def test_the_shopping_list_is_asked_about_once(home):
    dialogs, _ = home.say("add", "sæt mælk på indkøbslisten", "home assistant", item="mælk")
    assert home.asked[0][0] == "where_new" and dialogs == ["added"] and home.ha.found[0]["title"] == "Indkøb"
    home.manager.add_list("Indkøb", "my")
    dialogs, _ = home.say("add", "sæt smør på indkøbslisten", item="smør")
    assert home.asked == [] and home.ha.things[-1] == ("indkøb", "smør")


def test_home_assistants_own_shopping_list(home):
    home.ha.add_list("Shopping List")
    dialogs, _ = home.say("add", "vi mangler mælk", item="mælk")
    assert dialogs == ["added"] and home.asked == [] and home.ha.things == [("shopping list", "mælk")]


def test_somebody_away_is_said_and_no_list_made(home):
    home.say("add", "sæt mælk på indkøbslisten", "home assistant", item="mælk")
    home.ha.down = True
    dialogs, said = home.say("add", "sæt smør på indkøbslisten", item="smør")
    assert dialogs == ["away"] and "Home Assistant" in said and home.manager.lists() == []
    assert home.say("create", "opret en ønskeliste i home assistant")[0] == ["away"]


def test_answering_with_somebody_away(home):
    from ovos_phal_plugin_calendar.my import MySource
    house = MySource({}, {}, home.manager.sources["my"].state_dir / "house", None)
    house.name, house.display_name, house.list_places = "house", "The house", lambda: [{"id": "", "title": "The house", "kind": "house"}]
    home.manager.sources["house"] = house
    home.ha.down = True
    dialogs, _ = home.say("create", "opret en ønskeliste til sofie", "i home assistant", who="sofie")
    assert home.asked == [("where_new", {"places": "her hos mig eller i huset", "list": "Ønskeliste til Sofie"})]
    assert dialogs == ["away"] and home.manager.lists() == []


def test_nothing_answered_makes_nothing(home):
    assert home.say("create", "opret en ønskeliste til mathias", who="mathias")[0] == ["not_made"]
    assert home.say("create", "lav en ny liste")[0] == ["not_made"] and home.manager.lists() == []


def test_golden_sentences_are_there_for_a_new_list():
    for lang in LANGS:
        rows = [json.loads(x) for x in (ROOT / f"test/end2end/golden_utterances_{lang}.jsonl").read_text().splitlines() if x]
        assert any(r["intent_label"] == "create.intent" for r in rows), lang
