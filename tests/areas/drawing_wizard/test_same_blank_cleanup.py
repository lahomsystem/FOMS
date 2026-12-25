"""그림 없는 도면을 찾고 · 치우고 · 되돌리는 일을 옛 함수와 새 함수에 똑같이 시키고 결과를 견준다.

견주는 것: 돌려준 것 · 새로 생긴 모든 줄(주문 문서와 기록) · 잠금과 커밋의 차례 · 남긴 기록.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import logging
from contextlib import ExitStack
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

import app as _app  # noqa: F401 — 앱을 먼저 불러와야 서로 물고 돌지 않는다
import foms.areas.drawing_wizard.service.blank_cleanup as new
import foms.services.orders.drawing_blank_cleanup as old
from db import db_session
from models import Order
from tests.areas.drawing_wizard.test_same_pending import (  # noqa: F401 — 뒤의 둘은 저절로 도는 준비물이다
    _far_order_numbers,
    _last_ids,
    _new_rows,
    _remember_hashes,
    _shown,
)
from tests.areas.drawing_wizard.world import order as make_order
from tests.areas.drawing_wizard.world import person

SIDES = [old, new]
LINE = [{"id": "o1", "type": "line", "pts": [0, 0, 10, 10]}]
PRESET_ONLY = [{"id": "t1", "type": "text", "text": "[SR]\n"}]
MIXED = {"a": LINE, "b": PRESET_ONLY, "c": LINE, "d": []}


def _key(oid: int, name: str) -> str:
    return f"orders/{oid}/drawing_wizard/exports/{name}.png"


def _seed(case: dict[str, Any]) -> int:
    """``sheets`` 의 시트가 차례대로 지금 도면이 된 주문."""
    stage = case.get("stage", "PRODUCTION")
    oid = make_order({}, name="CLAUDE-TEST-손님", status=stage, erp_stage_code=stage)
    sheets = case.get("sheets", MIXED)
    files = [{"key": _key(oid, name), "filename": f"{name}.png", "sheet_id": name} for name in sheets]
    found: Any = {
        "workflow": {"stage": stage}, "drawing_status": "CONFIRMED",
        "drawing_wizard": {"v": 1, "sheets": [{"id": n, "name": f"{n} 이름", "objects": o} for n, o in sheets.items()]},
        "drawing_current_files": [*files, *copy.deepcopy(case.get("more", []))],
        "items": [{"product_name": "붙박이장", "drawing_file_key": _key(oid, "a")}],
    }
    found.update(copy.deepcopy(case.get("put", {})))
    if case.get("as_text"):
        found = json.dumps(found, ensure_ascii=False)
    db_session.get(Order, oid).structured_data = case["whole"] if "whole" in case else found
    db_session.commit()
    return oid


CASES = {
    "빈 장 둘": {},
    "모두 그림 있음": {"sheets": {"a": LINE}},
    "모두 빈 장": {"sheets": {"a": [], "b": PRESET_ONLY}},
    "끝난 주문": {"stage": "COMPLETED", "more": [{"key": "k"}]},
    "AS 가 끝난 주문": {"stage": "AS_COMPLETED"},
    "상태만 끝남": {"order": {"status": "COMPLETED"}},
    "지운 주문": {"order": {"deleted_at": "2026-03-02"}},
    "자리 없는 줄": {"more": [{"key": " ", "sheet_id": "a"}]},
    "끝났고 자리도 없음": {"stage": "COMPLETED", "more": [{"filename": "x"}]},
    "손으로 올린 파일": {"more": [{"key": " k1 ", "sheet_id": " "}, {"key": "k2", "sheet_id": "없음"}, "글"]},
    "손으로 올린 파일뿐": {"sheets": {}, "more": [{"key": "k1"}]},
    "도면 없음": {"put": {"drawing_current_files": None}},
    "도면 꼴이 틀림": {"put": {"drawing_current_files": {"key": "k"}}},
    "마법사 자료 꼴이 틀림": {"put": {"drawing_wizard": "글"}},
    "시트 꼴이 틀림": {"put": {"drawing_wizard": {"sheets": {"a": 1}}}},
    "시트에 엉터리": {"put": {"drawing_wizard": {"sheets": ["글", {"name": "번호 없음"}, {"id": "a"}, {"id": "b", "objects": LINE}]}}},
    "글자로 든 문서": {"as_text": True},
    "읽을 수 없는 문서": {"whole": "{"},
    "목록으로 든 문서": {"whole": [1]},
    "앞서 뺀 도면이 있음": {"put": {"drawing_excluded_files": [{"key": "옛것", "excluded_batch": "다른 묶음"}, "글"]}},
}


@pytest.fixture
def seeded() -> Any:
    """주문을 넣고 번호를 준다."""
    def make(case: dict[str, Any]) -> int:
        oid = _seed(case)
        row = db_session.get(Order, oid)
        for name, value in case.get("order", {}).items():
            setattr(row, name, value)
        db_session.commit()
        return oid
    return make


@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_scan_is_the_same(app, seeded, case):
    """같은 주문을 훑으면 판정 · 줄 · 까닭 · 요약이 같고 아무것도 바뀌지 않는다."""
    oid = seeded(case)
    seen = []
    for side in SIDES:
        one = side.scan_order(db_session.get(Order, oid))
        scans = side.preview(db_session, [str(oid), oid, 123])
        seen.append(_shown([dataclasses.asdict(one), one.will_apply, [dataclasses.asdict(s) for s in scans],
                            side.summarize(scans), side.is_finished(db_session.get(Order, oid))], oid, {}))
        assert not db_session.dirty
    assert seen[1] == seen[0]


def test_scan_says_why(app, seeded):
    """까닭 셋과 뺄 자리가 실제로 갈린다."""
    def scan(name: str) -> Any:
        return new.scan_order(db_session.get(Order, seeded(CASES[name])))
    assert [t.rsplit("/", 1)[1] for t in scan("빈 장 둘").targets] == ["b.png", "d.png"]
    assert [scan(n).skip for n in ("모두 빈 장", "끝난 주문", "상태만 끝남", "지운 주문", "자리 없는 줄", "끝났고 자리도 없음")] == \
        ["zero_left", "order_finished", "order_finished", "order_finished", "keyless_file", "order_finished"]


def test_whole_table_is_the_same(app, seeded):
    """번호를 안 주면 모든 주문을 번호 차례로, 빈 목록을 주면 아무것도 훑지 않는다."""
    for name in ("모두 빈 장", "빈 장 둘", "끝난 주문", "손으로 올린 파일", "모두 그림 있음", "자리 없는 줄"):
        seeded(CASES[name])
    for ids in (None, [], (900_003, 900_001)):
        seen = [side.preview(db_session, ids) for side in SIDES]
        assert [dataclasses.asdict(s) for s in seen[1]] == [dataclasses.asdict(s) for s in seen[0]]
        assert new.summarize(seen[1]) == old.summarize(seen[0])
        assert [s.order_id for s in seen[1]] == {None: [900_001, 900_002, 900_003, 900_004, 900_006]}.get(
            ids if ids is None else 0, sorted(ids or []))


def test_names_are_the_same():
    """화면과 도구가 읽는 값은 글자 그대로다."""
    for name in ("BATCH_FIELD", "CSV_FIELDS", "EXCLUDE_REASON_BLANK_SHEET", "FINISHED_STATUSES", "TRIGGER_BLANK_SHEET", "NOTES"):
        assert getattr(new, name) == getattr(old, name)


def _change_after(oid: int) -> None:
    """치운 뒤에 다른 사람이 도면을 더한 것처럼 만든다."""
    row = db_session.get(Order, oid)
    found = copy.deepcopy(row.structured_data)
    found["drawing_current_files"].append({"key": "새것"})
    row.structured_data = found
    db_session.commit()


def _run(monkeypatch: Any, caplog: Any, seeded: Any, side: Any, case: dict[str, Any], user: Any) -> dict[str, str]:
    """치우고, 정했으면 되돌린다. 겉으로 드러난 것을 모두 모은다."""
    before = _last_ids()
    oid = seeded(case)
    events: list[Any] = []
    caplog.clear()
    lock, write = side.lock_order_row, side.execute_single_order_write

    def locked(session: Any, number: int) -> Any:
        events.append("잠금")
        if case.get("gone"):
            return None
        row = lock(session, number)
        if case.get("changed_before"):
            row.structured_data = {**row.structured_data, "drawing_current_files": []}
        return row

    def written(*args: Any, **sent: Any) -> Any:
        events.append(["저장", sent["policy_id"], sent["actor_user_id"], sent["payload"]])
        found = write(*args, **sent)
        if events.count("잠금") == case.get("crash_at"):
            raise RuntimeError("하다가 넘어짐")
        return found

    with monkeypatch.context() as patch, caplog.at_level(logging.WARNING), ExitStack() as after:
        patch.setattr(side, "lock_order_row", locked)
        patch.setattr(side, "execute_single_order_write", written)
        now = db_session()
        for name, word in (("after_commit", "커밋"), ("after_rollback", "되돌림")):
            def listen(_session: Any, word: str = word) -> None:
                events.append(word)
            event.listen(now, name, listen)
            after.callback(event.remove, now, name, listen)
        done = side.apply(db_session, user, [oid], case.get("batch", "묶음-1"))
        middle = _new_rows(before)
        undone = None
        if case.get("revert", True):
            if case.get("changed_after"):
                _change_after(oid)
            undone = side.revert(db_session, user, case.get("doc") or json.loads(json.dumps(done)))
    db_session.rollback()
    db_session.expire_all()
    logs = [[r.levelname, r.getMessage(), bool(r.exc_info)] for r in caplog.records if r.name.startswith("foms")]
    seen = {"done": done, "undone": undone, "middle": middle, "rows": _new_rows(before), "events": events, "logs": logs}
    return {name: _shown(value, oid, before) for name, value in seen.items()}


RUNS = {
    **{name: case for name, case in CASES.items() if name not in ("읽을 수 없는 문서", "목록으로 든 문서")},
    "치우다 넘어짐": {"crash_at": 1},
    "되돌리다 넘어짐": {"crash_at": 2},
    "그 사이 사라짐": {"gone": True},
    "그 사이 비워짐": {"changed_before": True},
    "치운 뒤 바뀜": {"changed_after": True},
    "같은 묶음의 다른 도면": {"put": {"drawing_excluded_files": [{"key": "옛것", "excluded_batch": "묶음-1"}]}},
    "되돌릴 것이 없는 문서": {"doc": {"batch_id": None}},
}


@pytest.mark.parametrize("case", RUNS.values(), ids=RUNS)
def test_apply_and_revert_are_the_same(app, monkeypatch, caplog, seeded, case):
    """치운 결과 · 되돌린 결과 · 저장한 줄 · 커밋 차례 · 기록이 같다."""
    user = person("ADMIN", None)
    seen = [_run(monkeypatch, caplog, seeded, side, case, user) for side in SIDES]
    assert seen[1] == seen[0]


def test_really_clears_and_restores(app, monkeypatch, caplog, seeded):
    """빈 장만 까닭과 묶음 이름을 달고 빠졌다가, 되돌리면 처음 목록 그대로 돌아온다."""
    user = person("ADMIN", None)
    seen = {k: json.loads(v) for k, v in _run(monkeypatch, caplog, seeded, new, {}, user).items()}
    middle, last = (seen[name]["orders"][0]["structured_data"] for name in ("middle", "rows"))
    assert [f["sheet_id"] for f in middle["drawing_current_files"]] == ["a", "c"]
    assert [(e["excluded_reason"], e["excluded_batch"]) for e in middle["drawing_excluded_files"]] == [("blank_sheet", "묶음-1")] * 2
    assert [f["sheet_id"] for f in last["drawing_current_files"]] == ["a", "b", "c", "d"]
    assert "drawing_excluded_files" not in last
    assert seen["undone"] == {"reverted": ["<주문 번호>"], "changed": [], "failed": []}


def test_one_failure_does_not_stop_the_rest(app, monkeypatch, seeded):
    """한 주문이 막혀도 나머지는 치우고 되돌린다."""
    user = SimpleNamespace(id=person("ADMIN", None).id)
    for side in SIDES:
        first, second = seeded({}), seeded({})
        write = side.execute_single_order_write

        def fail_first(session: Any, *, order_id: int, first: int = first, real: Any = write, **sent: Any) -> Any:
            if order_id == first:
                raise RuntimeError("막힘")
            return real(session, order_id=order_id, **sent)

        with monkeypatch.context() as patch:
            patch.setattr(side, "execute_single_order_write", fail_first)
            done = side.apply(db_session, user, [second, first])
        assert done["failed"] == [{"order_id": first, "error": "RuntimeError"}]
        assert [one["order_id"] for one in done["orders"]] == [second]
        assert done["batch_id"].startswith("blank-") and len(done["batch_id"]) == 18
        assert side.revert(db_session, user, done) == {"reverted": [second], "changed": [], "failed": []}
