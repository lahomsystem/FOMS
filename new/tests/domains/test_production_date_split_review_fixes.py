"""나눠 시공 검토에서 나온 결함 되막이(설계서 2026-12-17-split-date-production §6 · §13).

1. 날짜 표시가 다 살아 있어도 주문 통째로 공장이 하는 중이면 밤 자동 넘김이 주문을 넘기지 않는다([수정 제작]으로 다시 연 카드 ·
   단계를 생산으로 되돌린 뒤 다시 하는 중). 단계 되돌리기 · 제작 시작 취소는 날짜 완료 표시도 지운다.
2. 앞 날 묶음에 제 도면이 한 장도 없으면 나눔 주문으로 보지 않는다(옛 길 그대로).
3. 날짜 완료 단추는 그 날 줄 카드에만 · 밤 이벤트 칸은 단추 길과 같은 이름 · 나눔 후보 읽기가 깨져도 밤 단계는 이어 간다.
"""
from __future__ import annotations

import copy
import datetime
from pathlib import Path


from foms.services.production import auto_advance as aa
from foms.services.production.date_complete import clear_dates_for_keys
from foms.services.production.date_groups import (
    SOURCE_FINAL,
    clear_date_done,
    date_groups,
    is_date_split,
    row_finish,
    write_date_done,
)
from foms.services.production.part_constants import MARK_STATE_NONE, MARK_STATE_NEED
from foms.services.production.part_progress import complete_ready
from tests.domains.test_auto_advance_production_split import (  # noqa: F401  # engine 은 fixture
    ACTOR,
    U1,
    _Db,
    _advance,
    _flag_on,
    _marks,
    _put,
    _sd_6385,
    _table,
    engine,
)
from tests.support import production_words_complete as complete_words

ROOT = Path(__file__).resolve().parents[2]


def _all_marked(sd):
    for group in date_groups(sd):
        write_date_done(sd, group, ACTOR, source=SOURCE_FINAL)
    return sd


# ── 1. 주문 통째 검사 ──

def test_alive_marks_but_factory_restarted_is_not_advanced(engine):
    sd = _all_marked(_sd_6385())
    marks = _marks("k1", "k2", "k3", "k4", "k9")
    marks[0].state = "WORKING"   # 단계를 생산으로 되돌린 뒤 k1 재단을 다시 하는 중
    order = _put(engine, sd, marks)
    assert not complete_ready(sd, marks)
    assert _advance(engine, "2026-12-17") == "production_in_progress"
    assert order.erp_stage_code == "PRODUCTION" and "transition" not in engine.calls


def test_rework_reopened_first_group_is_not_advanced(engine):
    sd = _all_marked(_sd_6385())
    assert clear_dates_for_keys(sd, ["k1", "k2"]) == ["2026-12-16"]
    marks = _marks("k3", "k4", "k9") + _marks("k1", "k2", state=MARK_STATE_NONE)   # [수정 제작]으로 12/16 카드를 다시 엶
    order = _put(engine, sd, marks)
    assert not complete_ready(sd, marks)
    assert _advance(engine, "2026-12-17") == "production_in_progress"
    assert order.erp_stage_code == "PRODUCTION" and "transition" not in engine.calls


def test_all_done_split_order_still_advances(engine):
    order = _put(engine, _all_marked(_sd_6385()), _marks("k1", "k2", "k3", "k4", "k9"))
    assert _advance(engine, "2026-12-17") == aa.ADVANCED
    assert order.erp_stage_code == "CONSTRUCTION"


def test_clear_date_done_does_not_touch_shell_copied_original():
    original = _all_marked(_sd_6385())
    before = copy.deepcopy(original["production"])
    shell = dict(original)   # 단계 바꾸기는 얕게 복사한 sd 를 고친다
    assert clear_date_done(shell) == ["2026-12-16", "2026-12-17"]
    assert shell["production"]["date_done"] == {}
    assert original["production"] == before


def test_stage_override_and_start_cancel_clear_date_marks():
    override = (ROOT / "foms/services/orders/stage_override.py").read_text(encoding="utf-8")
    assert "factories_reopened = clear_factory_marks(sd)" in override
    after = override.split("factories_reopened = clear_factory_marks(sd)", 1)[1].splitlines()[1]
    assert "clear_date_done(sd)" in after
    api = (ROOT / "foms/api/production/orders.py").read_text(encoding="utf-8")
    body = api.split("def _apply_cancel_side_effects", 1)[1] if "def _apply_cancel_side_effects" in api else api
    lines = body.splitlines()
    pos = next(i for i, line in enumerate(lines) if "clear_factory_marks(sd)  # 2공장" in line)
    assert "clear_date_done(sd)" in lines[pos + 1]


# ── 2. 앞 날 묶음에 제 도면이 없으면 나눔 아님 ──

def test_no_linked_drawings_is_not_split(engine):
    sd = _sd_6385()
    for entry in sd["drawing_current_files"]:
        entry.pop("item_uids", None)
    assert date_groups(sd) == [] and not is_date_split(sd)
    order = _put(engine, sd, _marks("k1", state=MARK_STATE_NEED))
    assert _advance(engine, "2026-12-16") == "production_in_progress"   # 옛 길 — 하는 중이면 안 넘김
    assert _table(order) == {}


def test_first_group_without_own_drawing_is_not_split():
    sd = _sd_6385()
    for entry in sd["drawing_current_files"]:
        if set(entry.get("item_uids") or ()) & {U1, "00000000-0000-4000-8000-000000000002", "00000000-0000-4000-8000-000000000003"}:
            entry.pop("item_uids")
    assert date_groups(sd) == []


def test_normal_split_still_groups():
    groups = date_groups(_sd_6385())
    assert [g.day for g in groups] == ["2026-12-16", "2026-12-17"]
    assert groups[0].need_keys == ("k1", "k2")


# ── 3. 날짜 완료 단추 · 이벤트 칸 · 후보 읽기 ──

def test_row_finish_only_on_that_day_row():
    fin = {"order_id": 1, "date": "2026-12-16", "run": f"12/16 {complete_words.COMPLETE}"}
    assert row_finish({"date_group": {"day": "2026-12-16"}}, fin) == {"finish": fin, "group_day": "2026-12-16"}
    assert row_finish({"date_group": {"day": "2026-12-17"}}, fin) == {"finish": None, "group_day": "2026-12-17"}
    whole = {"order_id": 1, "factory": None, "run": complete_words.COMPLETE}
    assert row_finish({"date_group": {"day": "2026-12-17"}}, whole)["finish"] == whole
    assert row_finish({"id": 1}, fin) == {"finish": fin, "group_day": ""}   # 나눔 줄이 아니면 그대로


def test_finish_js_checks_row_day():
    js = (ROOT / "static/js/production/foms-production-parts-finish.js").read_text(encoding="utf-8")
    assert "data-pp-gday" in js
    tpl = (ROOT / "templates/production/partials/home_parts.html").read_text(encoding="utf-8")
    assert 'data-pp-gday="{{ c.group_day }}"' in tpl


def test_night_event_payload_matches_button_keys(engine):
    _put(engine, _sd_6385())
    db = _Db()
    assert aa.advance_one(db, 1, ACTOR, batch="advance-2026-12-16", limit="2026-12-16") == aa.DATES_MARKED
    [event] = [e for e in db.events if getattr(e, "event_type", "") == aa.DATE_COMPLETED_EVENT]
    payload = event.payload
    assert payload["date"] == "2026-12-16" and "day" not in payload
    assert payload["uids"] and payload["keys"] == ["k1", "k2"]


class _BrokenSplitDb:
    def __init__(self):
        self.rolled_back = False
        self.calls = 0

    def query(self, *_cols):
        self.calls += 1
        return _Query(fail=self.calls > 1)

    def rollback(self):
        self.rolled_back = True


class _Query:
    def __init__(self, fail):
        self.fail = fail

    def filter(self, *_a):
        return self

    def order_by(self, *_a):
        return self

    def all(self):
        if self.fail:
            raise RuntimeError("boom")
        return [(5,)]


def test_candidate_split_query_failure_keeps_going(caplog):
    db = _BrokenSplitDb()
    with caplog.at_level("ERROR"):
        ids = aa.candidate_ids(db, today=datetime.date(2026, 12, 16), days_ahead=1)
    assert ids == [5] and db.rolled_back
    assert any("split candidates failed" in r.getMessage() for r in caplog.records)
