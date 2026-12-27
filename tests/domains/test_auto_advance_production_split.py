"""밤 자동 넘김 — 날짜 나눔 주문은 묶음마다(설계서 2026-12-17-split-date-production §6 · §13).

DB 없이 :func:`foms.services.production.auto_advance.advance_one` 의 판단만 본다(잠금 · 전이 · 쓰기 엔진은 가짜로 갈아 끼운다 —
넘기기 전체는 PG 레인 ``tests/postgres/test_auto_advance_production_pg.py``). 6385 꼴(제품 넷 12/16 · 둘 12/17)을 기준으로,
음성 대조(한 날 주문 · 스위치 끔 · 다른 날 제품이 모두 취소)는 옛 길 그대로 넘어가는지 본다.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from db import db_session
from foms.areas.production_steps.service import auto_advance as new_aa
from foms.areas.production_steps.service import auto_advance_early as new_early
from foms.services.production import auto_advance as aa
from foms.services.production import auto_advance_early as early
from foms.services.production.date_groups import date_done_map, date_groups
from foms.services.production.part_constants import MARK_STATE_DONE, MARK_STATE_NEED, PRODUCTION_PART_KEYS
from models import Order
from tests.support.production_factory_seed import factory_user, put_mark
from tests.support.production_part_claim_seed import make_order
from tests.support.production_steps_read import answer_and_rows

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
BATCH = "advance-2026-12-16"
ACTOR = SimpleNamespace(id=7, name="자동넘김")
U1, U2, U3, U4, U5, U6 = (f"00000000-0000-4000-8000-{n:012d}" for n in range(1, 7))


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐
    monkeypatch.setenv(aa.WAIT_FACTORY_ENV, "1")  # 공장이 하는 중 규칙을 켠 채로 본다(처음 값은 꺼짐, 2026-12-17)


def _item(uid, name, date, **extra):
    return {"uid": uid, "product_name": name, "construction_date": date, **extra}


def _file(key, *uids):
    entry = {"key": key, "filename": f"{key}.png"}
    if uids:
        entry["item_uids"] = list(uids)
    return entry


def _sd_6385(**day17_extra):
    items = [_item(U1, "붙박이장", "2026-12-16"), _item(U2, "신발장", "2026-12-16"),
             _item(U3, "화장대", "2026-12-16"), _item(U4, "책상", "2026-12-16"),
             _item(U5, "드레스룸", "2026-12-17", **day17_extra), _item(U6, "수납장", "2026-12-17", **day17_extra)]
    files = [_file("k1", U1), _file("k2", U2, U3), _file("k3", U5), _file("k4", U6), _file("k9")]
    return {"workflow": {"stage": "PRODUCTION"}, "items": items, "drawing_current_files": files,
            "schedule": {"construction": {"date": "2026-12-16,2026-12-17"}}}


def _marks(*keys, state=MARK_STATE_DONE):
    return [SimpleNamespace(part=p, drawing_key=k, state=state, picked_by_name=None)
            for k in keys for p in PRODUCTION_PART_KEYS]


class _Db:
    def __init__(self):
        self.events = []

    def add(self, row):
        self.events.append(row)


@pytest.fixture
def engine(monkeypatch):
    """잠금 · 전이 · 쓰기 엔진을 가짜로 — 주문을 담은 상자(``box``)와 부른 기록(``calls``)을 돌려준다."""
    box = SimpleNamespace(order=None, marks=[], calls=[])
    monkeypatch.setattr(aa, "lock_order_row", lambda db, oid: box.order)
    monkeypatch.setattr(aa, "order_marks", lambda db, oid: box.marks)
    monkeypatch.setattr(aa, "flag_modified", lambda *_a, **_k: None)

    def fake_mutation(db, *, mutation, order_ids, **_kw):
        mutation(db, [box.order])
        box.order.mutation_version += 1
        box.calls.append("mutation")

    def fake_transition(db, **kw):
        box.order.erp_stage_code = "CONSTRUCTION"
        box.order.structured_data = {**box.order.structured_data, "workflow": {"stage": "CONSTRUCTION"}}
        box.calls.append("transition")
        return SimpleNamespace(event_id=1)

    monkeypatch.setattr(aa, "execute_order_mutation", fake_mutation)
    monkeypatch.setattr(aa, "transition_order", fake_transition)
    monkeypatch.setattr(aa, "_apply_complete_side_effects", lambda *a, **k: box.calls.append("side_effects"))
    monkeypatch.setattr(aa, "_merge_event_payload", lambda *a, **k: None)
    return box


def _put(box, sd, marks=()):
    box.order = SimpleNamespace(id=1, status="PRODUCTION", deleted_at=None, structured_data=sd, as_axis_status=None,
                                is_erp_order=True, erp_stage_code="PRODUCTION", mutation_version=0)
    box.marks = list(marks)
    return box.order


def _advance(box, limit, notes=None):
    return aa.advance_one(_Db(), 1, ACTOR, batch=BATCH, limit=limit, notes=notes)


def _table(order):
    return ((order.structured_data.get("production") or {}).get("date_done")) or {}


def test_first_day_marks_only_that_group(engine):
    order = _put(engine, _sd_6385())
    notes: list[str] = []
    assert _advance(engine, "2026-12-16", notes) == aa.DATES_MARKED
    assert order.erp_stage_code == "PRODUCTION" and "transition" not in engine.calls   # 주문은 생산 그대로
    table = _table(order)
    assert list(table) == ["2026-12-16"]
    assert table["2026-12-16"]["source"] == "auto" and table["2026-12-16"]["batch"] == BATCH
    assert table["2026-12-16"]["uids"] == [U1, U2, U3, U4]
    assert notes == ["advanced_date:2026-12-16"]
    assert order.mutation_version == 1


def test_last_day_moves_order_after_first_day_run(engine):
    order = _put(engine, _sd_6385())
    assert _advance(engine, "2026-12-16") == aa.DATES_MARKED
    notes: list[str] = []
    assert _advance(engine, "2026-12-17", notes) == aa.ADVANCED
    assert order.erp_stage_code == "CONSTRUCTION" and engine.calls[-2:] == ["transition", "side_effects"]
    assert notes == ["advanced_date:2026-12-17"]
    assert set(_table(order)) == {"2026-12-16", "2026-12-17"}
    assert _table(order)["2026-12-17"]["batch"] == BATCH


def test_both_days_due_in_one_run_marks_both_then_moves(engine):
    order = _put(engine, _sd_6385())
    notes: list[str] = []
    assert _advance(engine, "2026-12-17", notes) == aa.ADVANCED
    assert notes == ["advanced_date:2026-12-16", "advanced_date:2026-12-17"]
    assert order.erp_stage_code == "CONSTRUCTION"


def test_group_in_progress_is_skipped(engine):
    order = _put(engine, _sd_6385(), _marks("k1", state=MARK_STATE_NEED))   # 12/16 몫 도면 k1 에 카드를 시작한 기록
    notes: list[str] = []
    assert _advance(engine, "2026-12-16", notes) == "production_in_progress"
    assert notes == ["skip_date:2026-12-16:production_in_progress"]
    assert _table(order) == {} and engine.calls == []
    # 12/17 이 되어도 12/16 은 하는 중이라 17 묶음만 쓰고 주문은 안 넘긴다
    notes = []
    assert _advance(engine, "2026-12-17", notes) == aa.DATES_MARKED
    assert notes == ["skip_date:2026-12-16:production_in_progress", "advanced_date:2026-12-17"]
    assert list(_table(order)) == ["2026-12-17"] and order.erp_stage_code == "PRODUCTION"


def test_group_in_progress_advances_when_wait_switch_off(engine, monkeypatch):
    """스위치 꺼짐(처음 값, 2026-12-17) — 카드를 쓰다 만 묶음도 날짜만 보고 표시하고 주문을 넘긴다."""
    monkeypatch.delenv(aa.WAIT_FACTORY_ENV, raising=False)
    order = _put(engine, _sd_6385(), _marks("k1", state=MARK_STATE_NEED))
    notes: list[str] = []
    assert _advance(engine, "2026-12-17", notes) == aa.ADVANCED
    assert notes == ["advanced_date:2026-12-16", "advanced_date:2026-12-17"]
    assert order.erp_stage_code == "CONSTRUCTION"


def test_finished_group_with_other_group_untouched_is_not_in_progress(engine):
    order = _put(engine, _sd_6385(), _marks("k1", "k2"))   # 12/16 도면은 모두 끝, 17 몫은 손도 안 댐
    assert _advance(engine, "2026-12-16") == aa.DATES_MARKED
    assert list(_table(order)) == ["2026-12-16"]


def test_group_blocked_drawing_is_skipped_per_group(engine, monkeypatch):
    order = _put(engine, _sd_6385())
    monkeypatch.setattr(aa, "blocked_entries", lambda sd, block=None: [{"key": "k3"}])   # 17 몫 도면 하나가 고치는 중
    monkeypatch.setattr(aa, "complete_blocked", lambda sd, block=None: True)
    notes: list[str] = []
    assert _advance(engine, "2026-12-17", notes) == aa.DATES_MARKED
    assert notes == ["advanced_date:2026-12-16", "skip_date:2026-12-17:drawing_revising"]
    assert order.erp_stage_code == "PRODUCTION"


def test_future_only_group_waits(engine):
    order = _put(engine, _sd_6385())
    order.structured_data["production"] = {"date_done": {}}
    assert _advance(engine, "2026-12-15") == aa.DATE_WAITING
    assert _table(order) == {} and engine.calls == []


def test_whole_order_reasons_still_first(engine):
    order = _put(engine, _sd_6385())
    order.structured_data["production"] = {"hold": {"active": True, "reason": "x"}}
    assert _advance(engine, "2026-12-17") == "on_hold"
    assert engine.calls == []


def test_flag_off_is_todays_whole_order_path(engine, monkeypatch):
    monkeypatch.setenv(FLAG, "0")
    order = _put(engine, _sd_6385())
    notes: list[str] = []
    assert _advance(engine, "2026-12-16", notes) == aa.ADVANCED     # 옛 길 — 주문 통째, 날짜 표시 없음
    assert "date_done" not in (order.structured_data.get("production") or {}) and notes == []
    assert "mutation" not in engine.calls


def test_flag_off_in_progress_blocks_whole_order(engine, monkeypatch):
    monkeypatch.setenv(FLAG, "0")
    _put(engine, _sd_6385(), _marks("k3", state=MARK_STATE_NEED))
    assert _advance(engine, "2026-12-17") == "production_in_progress"
    assert engine.calls == []


def test_single_date_order_unchanged(engine):
    sd = _sd_6385()
    for item in sd["items"]:
        item["construction_date"] = "2026-12-16"
    order = _put(engine, sd)
    assert date_groups(sd) == []
    notes: list[str] = []
    assert _advance(engine, "2026-12-16", notes) == aa.ADVANCED
    assert "mutation" not in engine.calls and notes == [] and "date_done" not in (order.structured_data.get("production") or {})


def test_later_group_all_cancelled_moves_on_first_day(engine):
    sd = _sd_6385(cancel={"reason": "other"})   # 17 몫 제품이 모두 취소 → 나눔 주문이 아님
    order = _put(engine, sd)
    assert date_groups(sd) == []
    assert _advance(engine, "2026-12-16") == aa.ADVANCED
    assert order.erp_stage_code == "CONSTRUCTION" and "mutation" not in engine.calls


def test_without_limit_keeps_old_path(engine):
    _put(engine, _sd_6385())
    assert aa.advance_one(_Db(), 1, ACTOR, batch=BATCH) == aa.ADVANCED   # limit 을 안 주면 옛 호출 그대로
    assert "mutation" not in engine.calls


def test_revert_removes_only_this_batch_auto_marks(engine):
    order = _put(engine, _sd_6385())
    assert _advance(engine, "2026-12-16") == aa.DATES_MARKED
    sd = copy.deepcopy(order.structured_data)
    sd["production"]["date_done"]["2026-12-17"] = {**sd["production"]["date_done"]["2026-12-16"],
                                                   "source": "button", "batch": None}        # 사람이 쓴 표시
    sd["production"]["date_done"]["2026-12-18"] = {"source": "auto", "batch": "advance-2026-12-10"}   # 다른 배치
    assert aa.revert_date_marks(sd, BATCH) == ["2026-12-16"]
    assert set(sd["production"]["date_done"]) == {"2026-12-17", "2026-12-18"}
    assert aa.revert_date_marks(sd, BATCH) == []
    assert aa.revert_date_marks({}, BATCH) == []
    after = date_done_map(order.structured_data)
    assert after["2026-12-16"] is not None and after["2026-12-17"] is None   # 되돌리기 전 사본은 그대로


def test_candidate_widening_finds_item_date_earlier_than_order_column(monkeypatch):
    """주문 칸 첫 날은 12/20 인데 제품 날이 12/16 인 주문 — 옛 거르기는 놓치고 넓힌 읽기가 잡는다."""
    sd = _sd_6385()
    sd["schedule"]["construction"]["date"] = "2026-12-20"

    class _Q:
        def __init__(self, rows):
            self.rows = rows

        def filter(self, *a, **k):
            return self

        def order_by(self, *a):
            return self

        def all(self):
            return self.rows

    rows = iter([[], [(5, sd, False, None), (6, {"workflow": {"stage": "PRODUCTION"}}, False, None)]])  # id · sd · 지방 · 상차일
    db = SimpleNamespace(query=lambda *cols: _Q(next(rows)))
    import datetime
    assert aa.candidate_ids(db, today=datetime.date(2026, 12, 16), days_ahead=0) == [5]
    monkeypatch.setenv(FLAG, "0")
    rows = iter([[], [(5, sd, False, None)]])
    db = SimpleNamespace(query=lambda *cols: _Q(next(rows)))
    assert aa.candidate_ids(db, today=datetime.date(2026, 12, 16), days_ahead=0) == []


# ── 옛 코드와 새 코드(foms/areas/production_steps)가 진짜 DB 에서 같은 답을 하고 같은 것을 남기는지 ──
_DAY_16, _DAY_17 = "2026-12-16", "2026-12-17"
_FIXED = [{"key": key, "label": key, "done": key == "cut"} for key in ("cut", "edge", "assemble", "inspect")]
#: 이름: (주문에 얹을 내용, 주문 칸, 도면 k1·k2·k3·k4 의 표시, [넘길 날], 기다리는 스위치 값, 답)
_NIGHTS = {
    "첫날": ({}, {}, "", [_DAY_16], "1", ["dates_marked"]),
    "첫날 다음 둘째 날": ({}, {}, "", [_DAY_16, _DAY_17], "1", ["dates_marked", "advanced"]),
    "두 날을 한 번에": ({}, {}, "", [_DAY_17], "1", ["advanced"]),
    "아직 날이 안 됨": ({}, {}, "", ["2026-12-15"], "1", ["date_waiting"]),
    "같은 밤 두 번": ({}, {}, "", [_DAY_16, _DAY_16], "1", ["dates_marked", "date_waiting"]),
    "날짜를 안 봄": ({}, {}, "", [None], "1", ["advanced"]),
    "만드는 중": ({}, {}, "N", [_DAY_16, _DAY_17], "1", ["production_in_progress", "dates_marked"]),
    "만드는 중 · 앞뒤 빈칸": ({}, {}, "N", [_DAY_16], " 1 ", ["production_in_progress"]),
    "만드는 중 · 안 기다림": ({}, {}, "N", [_DAY_17], "0", ["advanced"]),
    "만드는 중 · 스위치 다른 값": ({}, {}, "N", [_DAY_17], "true", ["advanced"]),
    "만드는 중 · 스위치 없음": ({}, {}, "N", [None], None, ["advanced"]),
    "만드는 중 · 날짜를 안 봄": ({}, {}, "N", [None], "1", ["production_in_progress"]),
    "첫날 도면만 끝남": ({}, {}, "DD", [_DAY_16], "1", ["dates_marked"]),
    "공정 칸만 씀": ({"production": {"steps": _FIXED}}, {}, "", [_DAY_16], "1", ["production_in_progress"]),
    "둘째 날 도면을 고치는 중": ({"drawing_fix": {"fixing": {"file:k3": {"by_name": "김철수"}}}}, {}, "", [_DAY_17, None], "1",
                       ["dates_marked", "drawing_revising"]),
    "도면을 통째로 고치는 중": ({"drawing_status": "RETURNED"}, {}, "", [_DAY_17, None], "1", ["drawing_revising"] * 2),
    "보류": ({"production": {"hold": {"active": True, "reason": "가짜 까닭"}}}, {}, "", [_DAY_17, None], "1", ["on_hold"] * 2),
    "보류 상태": ({}, {"status": "ON_HOLD"}, "", [_DAY_17], "1", ["on_hold"]),
    "초안": ({"meta": {"draft": True}}, {}, "", [_DAY_17, None], "1", ["draft"] * 2),
    "초안 상태": ({}, {"status": "DRAFT"}, "", [_DAY_17], "1", ["draft"]),
    "AS": ({}, {"status": "AS_RECEIVED"}, "", [_DAY_17, None], "1", ["as"] * 2),
    "AS 표시": ({}, {"as_axis_status": "RECEIVED"}, "", [_DAY_17], "1", ["as"]),
    "지운 주문": ({}, {"status": "DELETED"}, "", [_DAY_17, None], "1", ["gone"] * 2),
    "다른 단계": ({"workflow": {"stage": "CONFIRM"}}, {"erp_stage_code": "CONFIRM"}, "", [_DAY_17, None], "1", ["stage_changed"] * 2),
}


def _night_order(who, extra, columns, states) -> int:
    seed = make_order(4)
    order = db_session.get(Order, seed.id)
    order.structured_data = {**_sd_6385(), **copy.deepcopy(extra)}
    for name, value in columns.items():
        setattr(order, name, value)
    db_session.commit()
    marks = SimpleNamespace(id=seed.id, keys=("k1", "k2", "k3", "k4"))
    for number, state in enumerate(states):
        for part in PRODUCTION_PART_KEYS:
            put_mark(marks, number, part, {"D": MARK_STATE_DONE, "N": MARK_STATE_NEED}[state], who)
    return seed.id


@pytest.mark.parametrize("name", _NIGHTS)
def test_new_code_advances_the_same(client, monkeypatch, name):
    extra, columns, states, limits, wait, answers = _NIGHTS[name]
    if wait is None:
        monkeypatch.delenv(aa.WAIT_FACTORY_ENV)
    else:
        monkeypatch.setenv(aa.WAIT_FACTORY_ENV, wait)
    who = factory_user("자동넘김", role="ADMIN", team="CS")
    oid = _night_order(who, extra, columns, states)

    def nights(module):
        notes: list[str] = []
        return [module.advance_one(db_session, oid, who, batch=BATCH, limit=limit, notes=notes) for limit in limits], notes

    old, new = (answer_and_rows(monkeypatch, lambda m=module: nights(m)) for module in (aa, new_aa))
    assert new == old
    assert new[0][0] == answers and new[2] is any(answer in (aa.ADVANCED, aa.DATES_MARKED) for answer in answers)


@pytest.mark.parametrize("stage,extra,columns,answer", [
    ("DRAWING", {}, {}, "moved"), ("CONFIRM", {}, {}, "moved"), ("PRODUCTION", {}, {}, "stage_changed"),
    ("DRAWING", {"drawing_fix": {"fixing": {"file:k3": {"by_name": "김철수"}}}}, {}, "moved"),
    ("DRAWING", {"production": {"hold": {"active": True, "reason": "가짜 까닭"}}}, {}, "on_hold"),
    ("DRAWING", {"workflow": {"stage": "DRAWING", "hold": {"active": True}}}, {}, "on_hold"), ("CONFIRM", {"meta": {"draft": True}}, {}, "draft"),
    ("CONFIRM", {}, {"as_axis_status": "RECEIVED"}, "as"), ("DRAWING", {}, {"status": "DELETED"}, "gone"),
    ("DRAWING", {"shipment": {"logistics_status": "SCHEDULED"}}, {}, "moved"),
])
def test_new_code_moves_early_orders_the_same(client, monkeypatch, stage, extra, columns, answer):
    who = factory_user("자동넘김", role="ADMIN", team="CS")
    oid = _night_order(who, {"workflow": {"stage": stage}, **extra}, {"status": stage, "erp_stage_code": stage, **columns}, "")
    old, new = (answer_and_rows(monkeypatch, lambda m=module: m.move_early_one(db_session, oid, who, batch=BATCH))
                for module in (early, new_early))
    assert new == old and new[0] == answer and new[2] is (answer == "moved")


def test_new_code_answers_missing_orders_the_same(client, monkeypatch):
    who = factory_user("자동넘김", role="ADMIN", team="CS")
    for call in ("advance_one", "move_early_one"):
        old, new = (answer_and_rows(monkeypatch, lambda m=module: getattr(m, call)(db_session, 999999, who, batch=BATCH))
                    for module in ((aa, new_aa) if call == "advance_one" else (early, new_early)))
        assert new == old and new[0] == "gone"
