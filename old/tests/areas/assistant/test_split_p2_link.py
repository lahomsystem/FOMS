"""배운 지식 이어 붙이기의 하루 표와 붙이기 한 번(밤 · 낮)이 옛것과 새것에서 같은 답 · 같은 저장 · 같은 차례인지 견준다."""

from __future__ import annotations

import contextlib
import copy
import datetime
import itertools
import logging
from types import SimpleNamespace

import anthropic
import httpx
import pytest
import requests
from sqlalchemy.exc import IntegrityError

from db import db_session
from foms.areas.assistant.service.handoff_learning import day as new_day
from foms.areas.assistant.service.handoff_learning import link as new_link
from foms.areas.assistant.service.handoff_learning import run as new_night
from foms.areas.assistant.service.handoff_learning.call_sheet import LEASE, MAX_SENT, is_leased
from foms.core.settings import SavedSetting
from foms.services.cs_agent import (
    handoff_learning as old_night,
)
from foms.services.cs_agent import (
    handoff_learning_day as old_day,
)
from foms.services.cs_agent import (
    handoff_learning_link as old_link,
)
from foms.services.cs_agent.settings import read_settings
from models import SystemSetting
from tests.areas.assistant.old_and_new import outcome, plain
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import on
from tests.domains.test_cs_learn_link_day import DAY, DOOR, FACT, NOON, answer, approved, auto_learned, ln
from tests.support.brain_support import create
from tests.support.cs_agent_fakes import FakeAnthropic, at, keys  # noqa: F401 — keys 는 fixture

NIGHT = at(11, 23, 30)
LATER, EARLIER = [(NOON + datetime.timedelta(minutes=gap)).isoformat() for gap in (1, -1)]
SIDES = [(old_link, old_day, old_night), (new_link, new_day, new_night)]


@pytest.fixture(autouse=True)
def closed_network(monkeypatch):
    """바깥 요청이 하나라도 있으면 시험이 넘어진다."""
    def refuse(*args, **_kwargs):
        pytest.fail(f"바깥으로 나가려 했다: {args[-1:]}")
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)


class Session:
    """설정 표 한 장만 있는 세션. 줄을 잠그고 · 만들고 · 커밋하고 · 되돌린 차례와 그때 저장된 값을 적는다.

    잠그지 않고 읽은 것과 이미 잠근 줄을 다시 잠근 것은 적지 않는다. 새 코드의 설정 문은 그 횟수가 다르다.
    """

    def __init__(self, key, value, raced=False):
        self.rows = {} if value is None else {key: SystemSetting(setting_key=key, setting_value=copy.deepcopy(value), version=1)}
        self.key, self.raced, self.events, self.held, self.info = key, raced, [], set(), {}

    def get(self, _model, key, **how):
        if how.get("with_for_update") and key in self.rows and key not in self.held:
            self.held.add(key)
            self.events.append(("잠금", key))
        return self.rows.get(key)

    def add(self, row):
        self.events.append(("add", row.setting_key, copy.deepcopy(row.setting_value), row.description))
        self.rows[row.setting_key] = row

    def _made_by_other(self):
        if self.raced:
            self.raced = False
            raise IntegrityError("insert", {}, Exception("다른 쪽이 먼저 만들었다"))

    @contextlib.contextmanager
    def begin_nested(self):
        yield
        self._made_by_other()

    def get_bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))

    def connection(self):
        return SimpleNamespace(get_transaction=lambda: self)

    def flush(self):
        """고친 줄은 이미 rows 에 있다."""

    def commit(self):
        self._made_by_other()
        self.held.clear()
        self.events.append(("commit", self.saved()))

    def rollback(self):
        self.held.clear()
        self.events.append(("rollback",))

    def saved(self):
        return {key: copy.deepcopy(row.setting_value) for key, row in self.rows.items()}


# ── 하루 표 ─────────────────────────────────────────────────────────────
STORED = [
    None, {}, [], "글", {"day": DAY}, {"day": "2026-11-10", "calls": 3, "lease": LATER, "sent": ["a", 1], "done": True},
    {"day": DAY, "calls": True, "lease": 5, "sent": "a", "done": 1}, {"day": DAY, "calls": -2, "sent": None},
    {"day": DAY, "calls": "2", "sent": ["a", None, "b"]}, {"day": DAY, "calls": 2, "lease": LATER, "sent": ["a"]},
    {"day": DAY, "calls": 2, "lease": EARLIER, "sent": ["a", "b"]}, {"day": DAY, "calls": 2, "lease": NOON.isoformat()},
    {"day": DAY, "calls": 2, "lease": "때 아님"}, {"day": DAY, "calls": 1, "done": True}, {"day": DAY, "calls": 3},
    {"day": DAY, "sent": [f"s{n}" for n in range(400)]},
]


def sheets():
    """(옛 모듈, 새 표, 옛 넣기에 상한을 주는가)."""
    return [(old_link, new_link.SHEET, True), (old_day, new_day.SHEET, False)]


@pytest.mark.parametrize("value", STORED)
def test_the_day_row_is_read_the_same(value):
    for old, sheet, _capped in sheets():
        assert sheet.key == old.STORE_KEY
        for row, saved in ((None, SavedSetting(None, 0)), (SimpleNamespace(setting_value=value), SavedSetting(value, 1))):
            was, now = old._doc(row, DAY), sheet.doc(saved, DAY)
            assert list(was.items()) == list(now.items())
            assert outcome(old._leased, was, NOON) == outcome(is_leased, now, NOON)


@pytest.mark.parametrize("raced", [False, True])
@pytest.mark.parametrize("value", STORED)
def test_claiming_and_finishing_save_the_same(value, raced):
    for old, sheet, capped in sheets():
        for marks in ([], ["b"], ["s399", "새것", "새것"]):
            was, now = Session(old.STORE_KEY, value, raced), Session(old.STORE_KEY, value, raced)
            cap = (3,) if capped else ()
            assert outcome(old._claim, was, DAY, NOON, *cap, marks) == outcome(sheet.claim, now, DAY, NOON, 3, marks)
            assert was.events == now.events
            for done in (False, True):
                was, now = Session(old.STORE_KEY, value, raced), Session(old.STORE_KEY, value, raced)
                assert outcome(old._finish, was, DAY, marks, done=done) == outcome(sheet.finish, now, DAY, marks, done=done)
                assert was.events == now.events and now.saved()


def test_the_cap_is_the_one_given():
    for cap in (1, 2, 3):
        was, now = (Session(old_link.STORE_KEY, {"day": DAY, "calls": 2}) for _ in range(2))
        assert old_link._claim(was, DAY, NOON, cap, []) == new_link.SHEET.claim(now, DAY, NOON, cap, [])
        assert was.events == now.events


def test_the_moved_numbers_are_the_same():
    for old, _sheet, _capped in sheets():
        assert (old.MAX_SENT, old.LEASE) == (MAX_SENT, LEASE)
    assert (old_link.MAX_ITEMS, old_link.MAX_LINKS, old_link.MAX_FILED, old_link.MAX_CANDIDATES, old_link.LAST_TICK) == (
        new_link.MAX_ITEMS, new_link.MAX_LINKS, new_link.MAX_FILED, new_link.MAX_CANDIDATES, new_link.LAST_TICK)
    assert (old_day.DAY_CALLS, old_day.WINDOW) == (new_day.DAY_CALLS, new_day.WINDOW)


# ── 붙이기 한 번 — 부르는 차례와 넘기는 값 ─────────────────────────────────
def item(name):
    return SimpleNamespace(item_key=name, id=name, version=1, recorded_at=NOON, text=name)


def attached(module, how):
    """붙이기 알맹이 대신 — 숫자를 채우거나, 답이 끊겼다고 적거나, 부르기에 실패한다."""
    def run(_session, _picked, *, counts, **_kwargs):
        if how == "오류":
            raise ValueError("합성 오류")
        counts.update(items=4, ai=3, matched=5, auto=1, proposed=2, same=6, clash=7, cache_read=8, cache_write=9,
                      refused_lines=10, dropped={"repeat": 1, "cap": 2})
        if "born" in counts:
            counts["born"] = 11
        if how == "끊김":
            counts["halted"] = "incomplete"
        elif how == "실패":
            raise module.BrainError("cost_cap")
    return run


class Stage:
    """한쪽 모듈의 곁가지를 바꿔 끼우고, 불린 차례와 받은 값을 적는다."""

    def __init__(self, patch, session, names):
        self.patch, self.session, self.names = patch, session, names

    def put(self, module, name, answer):
        def call(*args, **kwargs):
            shown = {key: self.show(value) for key, value in kwargs.items()}
            self.session.events.append((name, [self.show(arg) for arg in args], shown))
            return answer(*args, **kwargs)
        self.patch.setattr(module, name, call, raising=False)

    def show(self, value):
        """세션 · 모듈처럼 두 쪽이 다를 수밖에 없는 것은 이름으로 적는다."""
        if value is self.session:
            return "세션"
        for name, thing in self.names.items():
            if value is thing:
                return name
        return copy.deepcopy([self.show(v) for v in value]) if isinstance(value, list) else copy.deepcopy(plain(value))


def told(caplog, module):
    """로그 줄의 틀 · 값 · 단계. 로거는 그 모듈의 것이어야 한다."""
    assert {record.name for record in caplog.records} <= {module.logger.name}
    out = [(record.levelno, record.msg, record.args, record.getMessage()) for record in caplog.records]
    caplog.clear()
    return out


def night_once(patch, caplog, side, value, how, amounts, **given):
    link, _day, _night = side
    own, wide, opened, extra, orphan = amounts
    session, host = Session(link.STORE_KEY, value), SimpleNamespace()
    stage = Stage(patch, session, {"이 모듈": link, "밤 모듈": host})
    more = [item(f"외톨이{n}") for n in range(orphan)]
    old = [item(f"옛{n}") for n in range(extra)]
    stage.put(link, "reading_done", lambda *_a: given.get("read", True))
    stage.put(link, "night_sources", lambda *_a: [item(f"밤{n}") for n in range(own)])
    stage.put(link, "wide_sources", lambda *_a, **_k: ([item(f"넓힘{n}") for n in range(wide)], 2))
    stage.put(link, "open_sources", lambda *_a, **_k: [item(f"카드{n}") for n in range(opened)])
    stage.put(link, "_attach", attached(link, how))
    for name, added, counts in (("back", old, {"back": extra, "back_held": 3}), ("orphans", more, {"orphan": orphan, "orphan_held": 4})):
        fake = SimpleNamespace()
        stage.put(fake, "extend", lambda _s, _d, picked, added=added, counts=counts, **_k: ([*picked, *added], counts))
        stage.put(fake, "remember", lambda *_a: None)
        patch.setattr(link, name, fake)
    patch.setattr(link, "_mark", lambda row: f"표지 {row.item_key}")
    cfg = {link.LINK_FIELD: given.get("on", True), link.LINK_CALLS_FIELD: given.get("calls", 3)}
    answer = outcome(link.run_link, session, DAY, now=NOON, cfg=cfg, host=host, client="모델")
    order = list(answer[1]) if answer[0] == "답" else None
    return answer, order, session.events, session.saved(), told(caplog, link)


def both(monkeypatch, caplog, once, *args, **given):
    caplog.set_level(logging.DEBUG)
    out = []
    for side in SIDES:
        with monkeypatch.context() as patch:
            out.append(once(patch, caplog, side, *args, **given))
    assert out[0] == out[1]
    return out[0]


HOW = ["됨", "끊김", "실패", "오류"]
AMOUNTS = [(0, 0, 0, 0, 0), (2, 0, 0, 0, 0), (1, 2, 0, 0, 0), (0, 0, 2, 0, 0), (1, 1, 1, 1, 2), (0, 0, 0, 2, 1), (20, 0, 0, 0, 0),
           (15, 3, 1, 0, 1)]


@pytest.mark.parametrize("how, amounts", itertools.product(HOW, AMOUNTS))
def test_a_night_run_makes_the_same_calls(monkeypatch, caplog, how, amounts):
    answer, _order, events, _saved, lines = both(monkeypatch, caplog, night_once, None, how, amounts)
    if not any(amounts):
        assert answer == ("답", {"off": "no_items"})
        return
    assert how == "오류" or (answer[1]["calls"], len(lines)) == (1, 1)
    asked = amounts[2] or amounts[4]
    assert bool([event for event in events if event[0] == "remember"]) == bool(how == "됨" and asked)


@pytest.mark.parametrize("value", STORED)
def test_a_night_run_reads_the_row_the_same(monkeypatch, caplog, value):
    both(monkeypatch, caplog, night_once, value, "됨", (2, 1, 1, 1, 1))


@pytest.mark.parametrize("given", [{"on": False}, {"on": 1}, {"read": False}, {"calls": 1}, {"calls": 0}, {"calls": True}, {"calls": None}])
@pytest.mark.parametrize("value", [None, {"day": DAY, "calls": 1}, {"day": DAY, "calls": 3}])
def test_the_night_switches_stop_it_the_same(monkeypatch, caplog, given, value):
    both(monkeypatch, caplog, night_once, value, "됨", (1, 0, 0, 0, 0), **given)


def day_once(patch, caplog, side, value, how, **given):
    link, day, _night = side
    session = Session(day.STORE_KEY, value)
    host = SimpleNamespace(in_window=lambda _now: given.get("window", False), day_id=lambda _now: DAY)
    stage = Stage(patch, session, {"밤 모듈": host})
    cfg = SimpleNamespace(values={day.CACHE_FIELD: True, "다른 칸": 1}, version=7, fallback_fields=())
    stage.put(day, "off_reason", lambda *_a: (given.get("off"), cfg))
    stage.put(day, "day_sources", lambda *_a: [item(f"낮{n}") for n in range(given.get("amount", 2))])
    stage.put(day, "worth_a_call", lambda *_a: given.get("worth", True))
    stage.put(link, "_attach", attached(link, how))
    fake = SimpleNamespace()
    stage.put(fake, "remember", lambda *_a: None)
    patch.setattr(day, "orphans", fake)
    patch.setattr(day, "host", host)
    patch.setattr(day, "mark", lambda row: f"표지 {row.item_key}")
    answer = outcome(day.run_link_day, session, now=NOON, client="모델")
    order = list(answer[1]) if answer[0] == "답" else None
    return answer, order, session.events, session.saved(), told(caplog, day)


@pytest.mark.parametrize("how, value", itertools.product(HOW, STORED))
def test_a_day_run_makes_the_same_calls(monkeypatch, caplog, how, value):
    both(monkeypatch, caplog, day_once, value, how)


@pytest.mark.parametrize("given, off", [({"off": "switch_off"}, "switch_off"), ({"window": True}, "night_window"),
                                        ({"amount": 0}, "no_items"), ({"worth": False}, "gathering")])
def test_the_day_switches_stop_it_the_same(monkeypatch, caplog, given, off):
    assert both(monkeypatch, caplog, day_once, None, "됨", **given)[0] == ("답", {"off": off})


@pytest.mark.parametrize("late", [{"day": DAY, "calls": 1, "lease": LATER}, {"day": DAY, "calls": 3}, {"day": DAY, "done": True}],
                         ids=["다른 쪽이 부르는 중", "상한", "닫음"])
@pytest.mark.parametrize("once, amounts", [(night_once, [(1, 0, 0, 0, 0)]), (day_once, [])], ids=["밤", "낮"])
def test_a_run_lost_while_picking_is_busy(monkeypatch, caplog, once, amounts, late):
    """고르는 동안 다른 쪽이 표를 바꿨으면 부르지 않는다."""
    class Late(Session):
        def get(self, model, key, **how):
            if how.get("with_for_update") and key in self.rows:
                self.rows[key].setting_value = dict(late)
            return super().get(model, key, **how)

    monkeypatch.setitem(globals(), "Session", Late)
    assert both(monkeypatch, caplog, once, None, "됨", *amounts)[0] == ("답", {"off": "busy"})


# ── 진짜 표에 저장된 것 ──────────────────────────────────────────────────
class Down(FakeAnthropic):
    """부르기가 늘 실패하는 가짜 모델."""

    def create(self, **_params):
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "http://localhost.invalid"))


LINKED = answer((FACT, ln("applies_to", DOOR)))


@pytest.mark.parametrize("make_client, called", [(lambda: FakeAnthropic(LINKED), True), (lambda: Down(LINKED), False)],
                         ids=["이음", "부르기 실패"])
@pytest.mark.parametrize("when", ["밤", "낮"])
def test_the_same_rows_are_saved(channel, when, make_client, called):  # noqa: F811
    out = []
    for link, day, night in SIDES:
        admin = start_over()
        create(db_session, admin, DOOR, name="합성 여닫이문")
        (auto_learned if when == "밤" else approved)(admin, FACT)
        on(**{old_link.LINK_FIELD: True, old_day.LINK_DAY_FIELD: True})
        client = make_client()
        if when == "밤":
            night.close_day(db_session, DAY)
            counts = link.run_link(db_session, DAY, now=NIGHT, cfg=read_settings(db_session, log=False), host=night, client=client)
        else:
            counts = day.run_link_day(db_session, now=NOON, client=client)
        out.append((counts, client.params, saved_rows()))
    assert out[0] == out[1]
    counts, _params, rows = out[0]
    assert (counts["halted"] is None) == called
    assert any(row["op"] == "link_add" for row in rows["brain_changes"]) == called
