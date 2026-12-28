"""어디까지 읽었는지 적는 표시를 옛 코드와 견준다."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest

from tests.areas.naver.samples import runner
from tests.areas.naver.test_twin_c3 import HERE, KST, MARK, YESTERDAY, _save, _setting
from tests.support.naver_twin import DB, NOW, pair

VALUES = [None, {}, [], "글자", {"last_success_to": None}, {"last_success_to": ""}, {"last_success_to": "깨진 값"},
          {"last_success_to": 7}, {"last_success_to": "2026-09-15T09:00:00"}, {"last_success_to": "2026-09-15T00:00:00+00:00"},
          {"last_success_to": "2026-09-15T09:00:00+09:00", "last_summary": {"changed": 1}, "last_error": "지난 오류"}]


@pytest.mark.parametrize("value", VALUES, ids=str)
def test_window_from_every_saved_value(twin, value):
    if value is not None:
        _save(MARK, value)
    for name in ["read_state", "read_watermark"]:
        twin.same(runner(f"watermark:{name}", [lambda function, session: function(session)]), DB)
    seen = twin.same(runner("watermark:resolve_window", [
        lambda function, session: function(session, now=HERE),
        lambda function, session: function(session, now=HERE.replace(tzinfo=None)),
        lambda function, session: function(session, now=NOW, lookback=dt.timedelta(hours=2))]), DB)
    assert seen.result[0][1] == HERE - dt.timedelta(minutes=1)


@pytest.mark.parametrize("value", VALUES, ids=str)
@pytest.mark.parametrize("options", [
    {"success_to": HERE}, {"success_to": HERE.replace(tzinfo=None), "summary": {"changed": 2}, "now": HERE},
    {"success_to": dt.datetime(2026, 9, 15, 9, tzinfo=KST), "summary": {}},
    {"success_to": dt.datetime(2026, 9, 15, 8, 59, tzinfo=KST), "now": HERE},
    {"success_to": dt.datetime(2026, 9, 15, 9, 0, 1, tzinfo=KST), "now": YESTERDAY},
    {"success_to": NOW}, {"success_to": dt.datetime(2026, 9, 14, 23, 59, tzinfo=dt.UTC)},
], ids=["지금", "시간대 없음", "같은 때", "뒤로", "조금 앞", "다른 시간대", "다른 시간대로 뒤"])
def test_watermark_only_moves_forward(twin, value, options):
    if value is not None:
        _save(MARK, value)
    twin.same("watermark:advance", DB, **options)
    before = value.get("last_success_to") if isinstance(value, dict) else None
    known = str(before).startswith("2026")
    until = options["success_to"] if options["success_to"].tzinfo else options["success_to"].replace(tzinfo=KST)
    moved = not known or until > dt.datetime(2026, 9, 15, 9, tzinfo=KST)
    row = _setting(MARK)
    assert row.version == (1 if value is None else 4 if moved else 3)
    if moved:
        assert row.setting_value["last_success_to"] == until.isoformat()
        assert row.setting_value["last_run_at"] == options.get("now", HERE).isoformat()


@pytest.mark.parametrize("value", VALUES, ids=str)
@pytest.mark.parametrize("options", [{"error": "고장", "now": YESTERDAY}, {"error": "가" * 3000}], ids=["짧음", "긺"])
def test_failure_note(twin, value, options):
    if value is not None:
        _save(MARK, value)
    twin.same(runner("watermark:record_failure", [lambda function, session: function(session, **options)]), DB)
    state = _setting(MARK).setting_value
    assert state["last_error"] == options["error"][:2000]
    assert state["last_run_at"] == options.get("now", HERE).isoformat()
    assert state.get("last_success_to") == (value.get("last_success_to") if isinstance(value, dict) else None)


def test_two_notes_before_one_commit(twin):
    def both_notes(fail: Callable, forward: Callable) -> Callable:
        def run(session: Any) -> None:
            fail(session, error="고장", now=HERE)
            forward(session, success_to=HERE, now=HERE)
        return run
    fails, forwards = pair("watermark:record_failure"), pair("watermark:advance")
    twin.same((both_notes(fails[0], forwards[0]), both_notes(fails[1], forwards[1])), DB)
    row = _setting(MARK)
    assert row.version == 2 and row.setting_value["last_error"] is None
