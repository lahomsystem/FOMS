"""문구 목록 · 자재표 계산 규칙 · 그림 종류 기억의 새 주소가 옛 주소와 같은 답을 주고 같은 것을 남기는지 견준다."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from foms.api.drawing import wizard as old
from foms.services import drawing_wizard_bom_rules as old_rules
from foms.services import drawing_wizard_part_memory as old_memory
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from tests.areas.drawing_wizard import world
from tests.areas.drawing_wizard.asking import Asker, Broken, rows, said, without_settings
from tests.areas.drawing_wizard.test_same_part_memory import GOOD as MEMORY
from tests.areas.drawing_wizard.test_same_part_memory import KEY as MEMORY_KEY
from tests.areas.drawing_wizard.test_same_part_memory import _b64, _key, _remember, _vector
from tests.areas.drawing_wizard.test_same_state import ADMIN, CLOCK, DRAFTER, WHOLE
from tests.support.drawing_new_names import name_in

from foms.areas.drawing_wizard.queries import bom_rules as new_rules  # isort: skip
from foms.areas.drawing_wizard.routes import presets as new  # isort: skip

WORDS, RULES = "presets", "bom-rules"
SETTING = {WORDS: "drawing_wizard_presets", RULES: "drawing_wizard_bom_rules"}
READ = {WORDS: "api_get_drawing_wizard_presets", RULES: "api_get_drawing_wizard_bom_rules"}
SAVE = {WORDS: "api_post_drawing_wizard_presets", RULES: "api_post_drawing_wizard_bom_rules"}
FIELD = {WORDS: "presets", RULES: "rules"}
GOOD: dict[str, Any] = {WORDS: [{"label": " 서랍 ", "text": "[SR] 60*2440"}], RULES: {**old.BOM_DEFAULT_RULES, "rod_cut": 40}}
KEEP, MATCH = "part-memory", "part-memory/match"
MEMORY_NAMES = {KEEP: "api_post_drawing_wizard_part_memory", MATCH: "api_post_drawing_wizard_part_memory_match"}
PEOPLE = [DRAFTER, ADMIN, ("MANAGER", "CS"), ("STAFF", "PRODUCTION"), ("VIEWER", "DRAWING"), None]


@pytest.fixture
def ask(client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Any:
    asker = Asker(client, monkeypatch, caplog, new)
    asker.skip = without_settings
    asker.before.append(old_memory._INDEX.reset)
    yield asker
    old_memory._INDEX.reset()


@pytest.fixture
def both_break(monkeypatch: pytest.MonkeyPatch) -> Any:
    """두 쪽의 같은 이름을 넘어지는 것으로 바꾼다."""
    def patch(name: str, value: Any = None) -> None:
        def fail(*_args: Any, **_more: Any) -> None:
            raise RuntimeError("멎음")

        for module in (old, new):
            monkeypatch.setattr(module, name_in(module, name), value or fail)

    return patch


def _url(what: str) -> str:
    return next(str(rule) for rule in _rules() if rule.endpoint.endswith("." + READ[what]))


def _rules() -> Any:
    from flask import current_app

    return current_app.url_map.iter_rules()


@pytest.fixture
def setting(ask: Any, app: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """설정을 읽거나 저장한다. 방금 바뀐 때는 분까지만 적히니, 부르는 사이 분이 넘어가도 같게 고정한다."""

    def steady(when: Any, shape: str) -> str:
        just_now = abs(now_utc_naive() - when) < timedelta(minutes=5)
        return format_datetime_kst(CLOCK if just_now else when, shape)

    for module in (old_rules, new_rules):
        monkeypatch.setattr(module, "format_datetime_kst", steady)
    with app.app_context():
        urls = {what: _url(what) for what in READ}

    def run(what: str, who: Any = DRAFTER, **kwargs: Any) -> tuple[int, dict[str, Any]]:
        if not kwargs:
            return ask(READ[what], "GET", urls[what], who)
        return ask(SAVE[what], "POST", urls[what], who, **kwargs)

    return run


def _row(seen: dict[str, Any], what: str) -> Any:
    return next((row for row in rows(seen, "system_settings") if row["setting_key"] == SETTING[what]), None)


# ---- 함께 쓰는 설정 --------------------------------------------------------------------------------


@pytest.mark.parametrize("who", PEOPLE)
@pytest.mark.parametrize("what", [WORDS, RULES])
def test_who(setting: Any, what: str, who: Any) -> None:
    """읽기는 모두, 저장은 도면팀 직원과 관리자 · 매니저만."""
    allowed = who in (DRAFTER, ADMIN, ("MANAGER", "CS"))
    status, seen = setting(what, who)
    assert status == (302 if who is None else 200)
    if who and what == RULES:
        assert said(seen)["data"]["can_edit"] is allowed
    status, seen = setting(what, who, json={FIELD[what]: GOOD[what], "settings_version": 0})
    assert status == (302 if who is None else 200 if allowed else 403)
    assert (_row(seen, what) is not None) is allowed


@pytest.mark.parametrize("what", [WORDS, RULES])
def test_read_saved(setting: Any, what: str) -> None:
    world.store(SETTING[what], [{"label": "가", "text": "나"}] if what == WORDS else {"rules": GOOD[RULES], "label": "d2"}, version=4)
    status, seen = setting(what)
    assert status == 200 and said(seen)["data"]["version"] == 4


@pytest.mark.parametrize("what", [WORDS, RULES])
def test_read_fails(setting: Any, both_break: Any, what: str) -> None:
    both_break({WORDS: "load_wizard_presets", RULES: "load_bom_rules"}[what])
    status, seen = setting(what)
    assert status == 500 and seen["logs"][0][0] == "ERROR"


@pytest.mark.parametrize("asked", [
    {"headers": {"If-Match": "3"}}, {"headers": {"If-Match": ' "3" '}}, {"headers": {"If-Match": "세".encode().decode("latin-1")}},
    {"headers": {"If-Match": "3"}, "version": 9}, {"headers": {"If-Match": ""}, "version": 3}, {"version": "3"}, {"version": " 3 "},
    {"version": 3.0}, {"version": "글"}, {"version": True}, {"version": 2}, {"version": 0}, {"version": None}, {}])
@pytest.mark.parametrize("what", [WORDS, RULES])
def test_version(setting: Any, what: str, asked: dict[str, Any]) -> None:
    """저장된 판은 3 이다. 헤더가 먼저이고, 번호를 못 읽으면 저장하지 않는다."""
    world.store(SETTING[what], [], version=3)
    body = {FIELD[what]: GOOD[what], **({"settings_version": asked["version"]} if "version" in asked else {})}
    status, seen = setting(what, json=body, headers=asked.get("headers", {}))
    header = asked.get("headers", {}).get("If-Match", "").strip().strip('"')
    sent = header or str(asked.get("version")).strip()
    assert status == (200 if sent == "3" else 409 if sent in ("2", "0") else 428)
    assert _row(seen, what)["version"] == (4 if status == 200 else 3)
    if status == 409:
        assert said(seen)["current_version"] == 3


@pytest.mark.parametrize("what", [WORDS, RULES])
@pytest.mark.parametrize("value", [None, "글", 3, [], {}, [3], [{"text": 5}], {"rod_cut": "글"}, {"rod_cut": 9999}, {"모르는 칸": 1}])
def test_wrong_value(setting: Any, what: str, value: Any) -> None:
    status, seen = setting(what, json={FIELD[what]: value, "settings_version": 0})
    assert status in (200, 400) and (status == 200) is (_row(seen, what) is not None)


def test_some_wrong_values_are_refused(setting: Any) -> None:
    for what, value in ((WORDS, "글"), (RULES, {"rod_cut": 9999})):
        status, seen = setting(what, json={FIELD[what]: value, "settings_version": 0})
        assert status == 400 and set(said(seen)) == {"success", "data", "error", "message", "code"}


@pytest.mark.parametrize("what", [WORDS, RULES])
@pytest.mark.parametrize("kwargs", [{"json": []}, {"json": [1]}, {"json": "글"}, {"data": "{", "content_type": "application/json"},
                                    {"data": "글"}])
def test_wrong_body(ask: Any, app: Any, setting: Any, what: str, kwargs: dict[str, Any]) -> None:
    """몸이 목록이나 글이면 문구 저장은 넘어진다. 옛 코드가 그렇다."""
    ask.client.application.config["PROPAGATE_EXCEPTIONS"] = False
    status, seen = setting(what, headers={"If-Match": "0"}, **kwargs)
    assert _row(seen, what) is None and status == (500 if what == WORDS and kwargs.get("json") else 400)


@pytest.mark.parametrize(("body", "expected"), [(GOOD[WORDS], 200), ([{"label": "다름", "text": "다름"}], 409)])
def test_words_sent_again(setting: Any, ask: Any, monkeypatch: pytest.MonkeyPatch, body: Any, expected: int) -> None:
    """같은 번호로 다시 보낸 요청은 한 번만 저장하고, 내용이 다르면 거절한다."""
    who = world.person()
    head = {"Idempotency-Key": " 요청-1 "}
    status, first = setting(WORDS, who, json={"presets": GOOD[WORDS], "settings_version": 0}, headers=head)
    assert status == 200 and rows(first, "system_setting_receipts")[0]["idempotency_key"] == "요청-1"
    status, seen = setting(WORDS, who, json={"presets": body, "settings_version": 0}, headers=head)
    assert status == expected and _row(seen, WORDS)["version"] == 1


def test_empty_request_key(setting: Any) -> None:
    status, seen = setting(WORDS, json={"presets": GOOD[WORDS], "settings_version": 0}, headers={"Idempotency-Key": "  "})
    assert status == 200 and all(row["idempotency_key"] is None for row in rows(seen, "system_setting_receipts"))


@pytest.mark.parametrize("what", [WORDS, RULES])
def test_save_fails(setting: Any, both_break: Any, what: str) -> None:
    world.store(SETTING[what], [], version=3)
    both_break("get_db", lambda: Broken("commit"))
    status, seen = setting(what, json={FIELD[what]: GOOD[what], "settings_version": 3})
    assert status == 500 and _row(seen, what)["version"] == 3 and seen["logs"][0][0] == "ERROR"
    assert "되돌림" in seen["steps"]


# ---- 그림 종류 기억 --------------------------------------------------------------------------------


def _memory(ask: Any, what: str, oid: int, body: Any, who: Any = DRAFTER, **kwargs: Any) -> tuple[int, dict[str, Any]]:
    kwargs = kwargs or {"json": body}
    return ask(MEMORY_NAMES[what], "POST", f"/api/orders/{oid}/drawing-wizard/{what}", who, **kwargs)


def _new(oid: int, **changed: Any) -> dict[str, Any]:
    return {**MEMORY, "key": _key(oid, "a"), **changed}


def _seek(seed: int = 1, **changed: Any) -> dict[str, Any]:
    return {"id": "p1", "f": _b64(_vector(seed)), "fv": "f1", **changed}


@pytest.fixture
def remembered(app: Any) -> int:
    """닮은 그림 둘을 기억해 둔 주문."""
    oid = world.order(WHOLE)
    _remember(oid, "a", _vector(1), "사진")
    _remember(oid, "b", _vector(2, near=_vector(1), sim=0.99), "사진", src="ai")
    return oid


@pytest.mark.parametrize("who", PEOPLE)
@pytest.mark.parametrize("what", [KEEP, MATCH])
def test_memory_who(ask: Any, what: str, who: Any) -> None:
    status, _ = _memory(ask, what, world.order(WHOLE), {}, who)
    allowed = who in (DRAFTER, ADMIN, ("VIEWER", "DRAWING"))
    assert status == (302 if who is None else 403 if not allowed else 400 if what == KEEP else 200)


@pytest.mark.parametrize("what", [KEEP, MATCH])
def test_memory_no_order(ask: Any, what: str) -> None:
    for oid in (987654, world.order(WHOLE, is_erp_order=False)):
        status, seen = _memory(ask, what, oid, {})
        assert (status, said(seen)["error"]) == (404, old._MSG_NOT_FOUND)


@pytest.mark.parametrize(("more", "refused"), [(0, False), (1, True)])
@pytest.mark.parametrize("what", [KEEP, MATCH])
def test_memory_size(ask: Any, what: str, more: int, refused: bool) -> None:
    body = "{}" + " " * (old._PART_MEMORY_MAX_BODY - 2 + more)
    status, _ = _memory(ask, what, world.order(WHOLE), None, data=body, content_type="application/json")
    assert (status == 413) is refused


@pytest.mark.parametrize("body", [None, [], [1], "글", {}, {"items": []}, {"items": [3]}, {"items": "글"}])
def test_keep_wrong(ask: Any, body: Any) -> None:
    status, seen = _memory(ask, KEEP, world.order(WHOLE), body)
    assert status == 400 and said(seen)["error"] == said(seen)["message"]


def test_keep(ask: Any) -> None:
    oid, who = world.order(WHOLE), world.person()
    status, seen = _memory(ask, KEEP, oid, {"items": [_new(oid), {"key": _key(oid, "b"), "ai": "사진"}]}, who)
    assert status == 200 and said(seen)["data"] == {"enabled": True, "saved": 2, "missing": [_key(oid, "b")]}
    row, _ = rows(seen, "drawing_part_memory")
    assert (row["order_id"], row["asset_key"], row["label"]) == (oid, _key(oid, "a"), "사진") and who.id in row.values()


@pytest.mark.parametrize("what", [KEEP, MATCH])
def test_memory_turned_off(ask: Any, remembered: int, what: str) -> None:
    world.store(MEMORY_KEY, {"store": False, "follow": False, "spread": False})
    for mode in ("follow", "spread"):
        status, seen = _memory(ask, what, remembered, {"items": [_new(remembered)], "mode": mode})
        assert status == 200 and said(seen)["data"]["enabled"] is False


@pytest.mark.parametrize(("off", "mode", "enabled"), [("follow", "spread", True), ("spread", "follow", True), ("spread", "spread", False),
                                                      ("follow", "follow", False), ("store", "follow", True)])
def test_each_switch(ask: Any, remembered: int, off: str, mode: str, enabled: bool) -> None:
    world.store(MEMORY_KEY, {off: False})
    status, _ = _memory(ask, MATCH, remembered, {"mode": mode})
    assert status == (400 if enabled else 200)


@pytest.mark.parametrize("body", [{}, {"mode": None}, {"mode": "FOLLOW"}, {"mode": "store"}, [], None])
def test_match_unknown_mode(ask: Any, remembered: int, body: Any) -> None:
    status, seen = _memory(ask, MATCH, remembered, body)
    assert status == 200 and said(seen)["data"] == {"enabled": False}


def test_follow(ask: Any, remembered: int) -> None:
    status, seen = _memory(ask, MATCH, remembered, {"mode": "follow", "items": [_seek(), _seek(77, id="p2")]})
    found = said(seen)["data"]["items"]
    assert status == 200 and found["p1"]["label"] == "사진" and found["p2"] is None


def test_spread(ask: Any, remembered: int) -> None:
    body = {"mode": "spread", "key": _key(remembered, "a"), "label": "사진",
            "items": [{"id": "p2", "key": _key(remembered, "b"), "label": old._PART_LABELS[0]}]}
    status, seen = _memory(ask, MATCH, remembered, body)
    assert status == 200 and said(seen)["data"]["enabled"] is True


@pytest.mark.parametrize("body", [{"mode": "follow"}, {"mode": "follow", "items": [_seek(f="글")]}, {"mode": "spread"},
                                  {"mode": "spread", "key": "남", "label": "사진", "items": []}])
def test_match_wrong(ask: Any, remembered: int, body: Any) -> None:
    status, seen = _memory(ask, MATCH, remembered, body)
    assert status == 400 and said(seen)["error"] == said(seen)["message"]


@pytest.mark.parametrize("mode", ["follow", "spread"])
def test_match_fails(ask: Any, remembered: int, monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    def fail(*_args: Any, **_more: Any) -> None:
        raise RuntimeError("멎음")

    for module in (old, new):
        monkeypatch.setattr(module.part_memory, {"follow": "parse_follow_items", "spread": "parse_spread"}[mode], fail)
    status, seen = _memory(ask, MATCH, remembered, {"mode": mode})
    assert status == 500 and seen["logs"][0][0] == "ERROR"


def test_keep_fails(ask: Any, both_break: Any) -> None:
    oid = world.order(WHOLE)
    both_break("get_db", lambda: Broken("commit"))
    status, seen = _memory(ask, KEEP, oid, {"items": [_new(oid)]})
    assert status == 500 and rows(seen, "drawing_part_memory") == [] and seen["logs"][0][0] == "ERROR"


def test_words_are_kept() -> None:
    assert new._PART_MEMORY_MAX_BODY == old._PART_MEMORY_MAX_BODY
