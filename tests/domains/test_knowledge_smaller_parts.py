"""길던 함수를 나누거나 바탕의 설정 문으로 바꾼 곳이 옛것과 같은 답을 내는지, 옛것과 새것에 같은 것을 넣어 견준다."""

from __future__ import annotations

import dataclasses
import datetime
import importlib
import itertools
import types
from decimal import Decimal
from typing import Any

import pytest

from db import db_session
from foms.core.ai import VOYAGE_KEY_ENV
from models import SecurityLog, SystemSetting, User
from tests.support.brain_support import NOW

NEW = "foms.areas.knowledge.service"


def pair(home: str, name: str) -> tuple[Any, Any]:
    """(옛 모듈, 새 모듈)."""
    return importlib.import_module(f"foms.services.brain.{name}"), importlib.import_module(f"{NEW}.{home}.{name}")


def outcome(call: Any) -> Any:
    """답, 아니면 오류의 이름과 속성."""
    try:
        return call()
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 옛것과 같은지 견준다
        return type(exc).__name__, str(exc), dict(vars(exc))


# 액션 → 서비스

ACTIONS = ("propose_edit", "propose_retire", "propose_delete", "item_rollback", "apply", "edit_apply", "reject", "unsure",
           "reopen", "answer_question", "bulk_apply", "group_decide", "group_undo", "recheck", "release_rollback",
           "recheck_link", "learned_seen", "learned_fix", "learned_undo", "merge_undo", "bundle_undo", "link_pick", "모르는 것")
HANDLERS = ("_propose_edit", "_propose_retire", "_propose_delete", "_item_rollback", "_apply", "_reject", "_unsure", "_reopen",
            "_answer", "_bulk", "_group", "_group_undo", "_recheck", "_release_rollback", "_pick", "decide_link")
SERVICES = {"learned": ("mark_seen", "fix", "undo"), "merge_apply": ("undo_merge",), "bundle_apply": ("undo_bundle",)}


@pytest.mark.parametrize("name", ACTIONS)
def test_an_action_reaches_the_same_service(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    heard = []
    for module in pair("inbox", "action_runner"):
        calls: list[Any] = []

        def note(called: str) -> Any:
            return lambda *args, **kw: calls.append((called, args, {k: v for k, v in kw.items() if k != "host"},
                                                     kw.get("host") is module.engine)) or called
        for handler in HANDLERS:
            monkeypatch.setattr(module, handler, note(handler))
        for service, names in SERVICES.items():
            monkeypatch.setattr(module, service, types.SimpleNamespace(**{one: note(f"{service}.{one}") for one in names}))
        body = {key: key for key in ("kind", "from", "to", "version", "answer", "view_ms", "change_id", "after")}
        heard.append((outcome(lambda: module._dispatch(name, "세션", "사람", body, NOW)), calls))
    assert heard[0] == heard[1]
    assert len(heard[0][1]) == (name != "모르는 것")


# 카드의 물음

def test_a_card_asks_the_same_question() -> None:
    old, new = pair("inbox", "card_ask")
    ops = ("create", "update", "retire", "delete", "link_add", "link_remove", "다른 것")
    bins = (old.BIN_MARK, old.BIN_NAMES, old.BIN_CONTENT, old.BIN_DECIDE)
    fields = (None, {"payload": {"before": {"pref_label": "헌 이름"}, "after": {"pref_label": "새 이름"}}},
              {"payload": {"before": {"aliases": []}, "after": {"aliases": ["다른 이름"]}}},
              {"text": {"before": "1,000원", "after": "2,000원"}}, {"name": {"before": "가", "after": "나"}})
    views = ({}, {"link": {"from_label": "가", "to_label": "나"}}, {"link": {"from_label": "가", "question": "맞나요?"}})
    asked = set()
    for op, bin_, field, view, back, recheck in itertools.product(ops, bins, fields, views, (None, 0, 2), (False, True)):
        change = types.SimpleNamespace(op=op, fields=field, link_kind="applies_to", rollback_of_version=back, item_type="term",
                                       item_key="가/나", evidence=[], action=None)
        was = outcome(lambda: old._question(bin_, change, view, "이름", recheck))
        assert outcome(lambda: new._question(bin_, change, view, "이름", recheck)) == was
        asked.add(str(was))
    assert len(asked) >= 12


# 다시 볼 연결 뽑기

@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("size, named", [(0, 0), (1, 0), (5, 2), (10, 3), (40, 10), (200, 100), (3, 5)])
def test_the_same_links_are_picked(seed: int, size: int, named: int) -> None:
    old, new = pair("links", "link_recheck")
    picks = []
    for module in (old, new):
        cards = [module.Candidate(n, "applies_to", f"a{n}", f"b{n}", f"묶음{n * n % 5}", n % 3 == 0, n % 7) for n in range(60)]
        picks.append([card.change_id for card in module.sample(cards, size=size, named=named, seed=seed)])
    assert picks[0] == picks[1]


# 설정

def _settings(key: str) -> list[tuple[Any, ...]]:
    db_session.flush()
    db_session.expire_all()
    return [(row.setting_value, row.description, row.version) for row in db_session.query(SystemSetting).filter_by(setting_key=key)]


def _logs() -> list[tuple[Any, ...]]:
    return [(row.action, row.message, row.detail, row.timestamp) for row in db_session.query(SecurityLog).order_by(SecurityLog.id)]


def _both(modules: tuple[Any, Any], key: str, story: Any, start: list[Any]) -> tuple[Any, Any]:
    """설정 한 줄을 ``start`` 로 놓고(빈 목록이면 줄 없음) 옛것과 새것에 같은 일을 시킨다."""
    heard = []
    for module in modules:
        db_session.query(SystemSetting).filter_by(setting_key=key).delete()
        db_session.query(SecurityLog).delete()
        if start:
            db_session.add(SystemSetting(setting_key=key, setting_value=start[0], version=4, description="처음"))
        db_session.commit()
        heard.append((story(module), _settings(key), _logs()))
    return heard[0], heard[1]


STARTS = ([], [None], [["목록"]], [{}], [{"kinds": "글"}], [{"kinds": {"about": {"off": True, "at": "2026-01-02T03:04:05"}}, "남": 1}])


@pytest.mark.parametrize("start", STARTS)
def test_turning_a_link_kind_off_and_on_leaves_the_same_row(app: Any, start: list[Any]) -> None:
    def story(module: Any) -> Any:
        seen = [module.off_kinds(db_session), module.since_of(db_session, "about")]
        module.turn_off(db_session, "broader", now=NOW, wrong=3)
        seen.append(module.off_kinds(db_session))
        module.turn_on(db_session, "broader", now=NOW)
        return [*seen, module.off_kinds(db_session), module.since_of(db_session, "broader")]
    old, new = _both(pair("links", "auto_switch"), "brain_auto_lane", story, start)
    assert old == new


@pytest.mark.parametrize("start", ([], [None], [["목록"]], [{"groups": []}]))
def test_the_weekly_gaps_row_is_the_same(app: Any, start: list[Any]) -> None:
    def story(module: Any) -> Any:
        before = module.latest_gaps(db_session)
        module._store(db_session, {"groups": [1]})
        module._store(db_session, {"groups": [2]})
        return before, module.latest_gaps(db_session)
    old, new = _both(pair("ask", "chat_gaps"), "brain_chat_gaps", story, start)
    assert old == new


@pytest.mark.parametrize("version", [None, 0, 4, 5, True, "4"])
@pytest.mark.parametrize("start", ([], [None], [["목록"]], [{"daily_cap_usd": "3", "effort": "없는 것"}]))
def test_ask_settings_are_kept_the_same(app: Any, start: list[Any], version: Any) -> None:
    def story(module: Any) -> Any:
        def save(changes: Any, seen: Any) -> Any:
            return outcome(lambda: dataclasses.asdict(module.save_chat_settings(
                db_session, actor_id=1, changes=changes, version=seen, now=NOW)))
        first = dataclasses.asdict(module.read_chat_settings(db_session))
        return [first, save({"daily_cap_usd": "7"}, version), save({"daily_cap_usd": "7"}, None), save({"모르는 칸": 1}, None),
                save({}, None), dataclasses.asdict(module.read_chat_settings(db_session))]
    old, new = _both(pair("ask", "chat_settings"), "brain_chat_settings", story, start)
    assert old == new


@pytest.mark.parametrize("value", [None, "", "  ", " 2.5 ", "0", "-1", "nan", "글"])
def test_the_money_ceiling_is_read_the_same(value: str | None, monkeypatch: pytest.MonkeyPatch) -> None:
    old, new = pair("ask", "chat_settings")
    given = {} if value is None else {old.CAP_ENV: value}
    monkeypatch.delenv(old.CAP_ENV, raising=False)
    for name, text in given.items():
        monkeypatch.setenv(name, text)
    assert old.env_cap() == new.env_cap() == old.env_cap(given) == new.env_cap(given)


CASE_STARTS = ([], [None], [{"day": "2026-01-01", "done": True}], [{"day": "2026-11-03", "done": True}],
               [{"day": "2026-11-03", "lease": "2026-11-03T12:30:00+09:00", "tried": [1, True, "2"], "calls": 5}],
               [{"day": "2026-11-03", "lease": "깨진 글", "tried": None, "calls": True}])


@pytest.mark.parametrize("start", CASE_STARTS)
def test_the_day_table_of_case_links_is_the_same(app: Any, start: list[Any]) -> None:
    """판 번호는 보지 않는다 — 옛것은 이 줄의 번호를 올리지 않았고, 읽는 곳도 없다."""
    modules = pair("links", "case_link")
    now = datetime.datetime(2026, 11, 3, 12, 0, tzinfo=modules[0].KST)

    def story(module: Any) -> Any:
        first = module._claim(db_session, "2026-11-03", now)
        again = module._claim(db_session, "2026-11-03", now)
        module._finish(db_session, "2026-11-03", [7, 1, 7], done=False, calls=2)
        middle = _settings(module.STORE_KEY)[0][:2]
        module._finish(db_session, "2026-11-03", [8], done=False, calls=module.DAY_CALLS)
        return first, again, middle
    old, new = _both(modules, modules[0].STORE_KEY, story, start)
    assert old[0] == new[0]
    assert [row[:2] for row in old[1]] == [row[:2] for row in new[1]]


@pytest.mark.parametrize("start", ([], [None], [["목록"]], [{"total": 3}]))
def test_the_summary_of_unknown_questions_is_the_same(app: Any, start: list[Any]) -> None:
    modules = pair("links", "case_link")
    now = datetime.datetime(2026, 11, 3, 12, 0, tzinfo=modules[0].KST)

    def story(module: Any) -> Any:
        return module.read_summary(db_session), module.refresh_summary(db_session, now), module.read_summary(db_session)
    old, new = _both(modules, modules[0].SUMMARY_KEY, story, start)
    assert old[0] == new[0]
    assert [row[:2] for row in old[1]] == [row[:2] for row in new[1]]


QUESTIONS = {"questions": [{"id": "q1", "q": "합성 질문", "expect": ["a/b"], "layer": "common", "role": "ADMIN", "team": None}]}


@pytest.mark.parametrize("start", ([], [None], [["목록"]], [{"questions": "글"}], [QUESTIONS]))
def test_evaluation_questions_are_kept_the_same(app: Any, start: list[Any]) -> None:
    def story(module: Any) -> Any:
        before = [dataclasses.asdict(q) for q in module.stored_questions(db_session)]
        put = outcome(lambda: module.store_questions(db_session, module.parse_questions(QUESTIONS)))
        return before, put, [dataclasses.asdict(q) for q in module.stored_questions(db_session)]
    old, new = _both(pair("propose", "eval_set"), "brain_eval_set", story, start)
    assert old == new


@pytest.mark.parametrize("start", ([], [None], [["목록"]], [{"나": 1, "가": 2}]))
def test_settings_that_an_item_points_at_are_read_the_same(app: Any, start: list[Any]) -> None:
    refs = ["setting:synth_rules", "setting:synth_rules.가", "setting:synth_none"]

    def story(module: Any) -> Any:
        assert module.setting_parts(refs[0])[0] == "synth_rules"
        return [module._setting_rows(db_session, refs, values=values) for values in (False, True)], module._setting_rows(db_session, [])
    old, new = _both(pair("items", "external"), "synth_rules", story, start)
    assert old == new


# 의미 찾기 · AI 부르기

def test_the_borrowed_embedder_is_put_back(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(*_args: Any) -> Any:
        return [], 0
    seen = []
    for module in pair("ask", "embeddings"):
        monkeypatch.setenv(VOYAGE_KEY_ENV, " ")
        steps = [module._embedder()]
        with module.embedder_source(fake), module.embedder_source(fake):
            steps.append(module._embedder() is fake)
        steps.append(module._embedder())
        monkeypatch.setenv(VOYAGE_KEY_ENV, "합성")
        with module.embedder_source(module.voyage_embedder):
            steps.append(module._embedder() is module.voyage_embedder)
        seen.append([*steps, module._embedder() is module.voyage_embedder])
    assert seen[0] == seen[1] == [None, True, None, True, True]


class _Api:
    closed = 0

    def close(self) -> None:
        self.closed += 1


@pytest.mark.parametrize("home, name, call", [("ask", "chat_model", "call_model"), ("change", "change_request_model", "call")])
@pytest.mark.parametrize("stop, given, cap", itertools.product(("end_turn", "refusal", "max_tokens"), (False, True), (None, "2")))
def test_asking_the_ai_goes_the_same_way(home: str, name: str, call: str, stop: str, given: bool, cap: str | None,
                                         monkeypatch: pytest.MonkeyPatch) -> None:
    heard = []
    for module in pair(home, name):
        asker = importlib.import_module(module.ask_within.__module__) if hasattr(module, "ask_within") else module
        steps: list[Any] = []
        api, session = _Api(), types.SimpleNamespace(commit=lambda: steps.append("commit"))
        response = types.SimpleNamespace(stop_reason=stop, model="답한 모델")

        def send(_api: Any, params: Any, **how: Any) -> Any:
            steps.append(("send", _api is api, params, {k: v if k != "cfg" else (v.get("realtime_timeout_s"),
                                                                                  v.get("realtime_retries")) for k, v in how.items()
                                                         if k != "session"}))
            return response, 12, Decimal(1)
        monkeypatch.setattr(asker, "brain", types.SimpleNamespace(
            _check_environment=lambda need_key: steps.append(("env", need_key)), _default_client=lambda: api, _send=send))
        monkeypatch.setattr(asker, "check_budget", lambda _s, **how: steps.append(("budget", how)))
        monkeypatch.setattr(asker, "settle_spend", lambda _s, *cost, **how: steps.append(("settle", cost, how)))
        monkeypatch.setattr(asker, "prompt", types.SimpleNamespace(usage_cost=lambda *_a, **_k: (0, Decimal("0.5")),
                                                                   answer_text=lambda _r: "답"))
        cfg = module.ChatSettings({"daily_cap_usd": cap, "change_daily_cap_usd": cap, "timeout_s": 20})
        answer = outcome(lambda: dataclasses.asdict(getattr(module, call)(session, {"model": "m"}, cfg=cfg, now=NOW,
                                                                          client=api if given else None)))
        heard.append((answer, steps, api.closed))
    assert heard[0] == heard[1]


def test_the_instructions_to_the_ai_are_untouched() -> None:
    old, new = pair("ask", "chat_prompt")
    assert old.SYSTEM == new.SYSTEM


def test_every_name_a_module_lists_exists() -> None:
    for home, name in (("plan", "plan_labels"), ("ask", "chat_team_ask"), ("change", "change_request")):
        _old, new = pair(home, name)
        assert all(hasattr(new, one) for one in new.__all__)


# 자동 승인에 이름을 남길 관리자 · 값의 원본이 계산기인가


def test_the_same_admin_signs_the_automatic_lane(app: Any) -> None:
    old, new = pair("links", "auto_lane")
    people = [("직원", "STAFF", "CS", True), ("쉬는 관리자", "ADMIN", "CS", False), ("관리자", "admin", "DRAWING", True), ("새 관리자", "ADMIN", None, True)]
    seen = []
    for count in range(len(people) + 1):
        db_session.query(User).delete()
        db_session.add_all([User(username=f"signer{at}", password="x", name=name, role=role, team=team, is_active=active)
                            for at, (name, role, team, active) in enumerate(people[:count])])
        db_session.flush()
        was, now = (module.admin_viewer(db_session) for module in (old, new))
        assert (was and dataclasses.asdict(was)) == (now and dataclasses.asdict(now))
        seen.append(now and now.team)
    db_session.rollback()
    assert seen == [None, None, None, "DRAWING", "DRAWING"]


def test_the_same_items_come_from_the_calculator() -> None:
    old, new = pair("inbox", "question_answer")
    session = types.SimpleNamespace(execute=lambda _query: types.SimpleNamespace(first=lambda: None))
    seen = set()
    for item_type, basis, ref in itertools.product(("door", *new.CALC_TYPES), ("calc", "owner", None), ("calc:1", "doc:1", None)):
        row = types.SimpleNamespace(item_type=item_type, item_key="가", payload={"basis": basis}, evidence_ref=ref)
        was, now = (module.calc_sourced(session, row) for module in (old, new))
        assert was is now
        seen.add((ref, now))
    assert ("calc:1", True) in seen and ("doc:1", False) in seen
