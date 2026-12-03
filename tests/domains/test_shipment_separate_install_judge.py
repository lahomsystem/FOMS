"""별도 시공 판정 — 설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §4.2 표 줄마다 · §2.1 사장님 답마다.

판정 함수(``foms/services/shipment/separate_install.py``)는 순수 함수다 — 날짜는 모두 고정 날짜(CI 는 UTC, 오늘에 기대지 않는다).
마지막 두 시험은 ORM 주문 판정 중 쿼리 0 (엔진 리스너, 음성 대조군 하나).
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from foms.services.production.ship_dates import build_only_days, loaded_build_days, loading_day
from foms.services.shipment.separate_install import (
    KIND_LABELS,
    SEPARATE_KIND_LOAD,
    SeparateView,
    judge,
    judge_order,
    load_mark_text,
    separate_map,
)

D1, D2, D3 = datetime.date(2026, 12, 1), datetime.date(2026, 12, 3), datetime.date(2026, 12, 5)
UID_A = "00000000-0000-4000-8000-00000000000a"
UID_B = "00000000-0000-4000-8000-00000000000b"
UID_C = "00000000-0000-4000-8000-00000000000c"

SETTINGS = {
    "separate_installers": [
        {"name": "가짜부산지사", "kind": "partner"},
        {"name": " 가짜행거외주 ", "kind": "outsource"},
        {"name": "버릴줄", "kind": "load"},  # 상자 종류는 둘뿐 — 버려진다
    ],
}


def _item(uid: str | None, width: str, date: str | None = None, *, cancel: bool = False) -> dict:
    it: dict = {"product_name": "가짜장", "spec_width": width}
    if uid:
        it["uid"] = uid
    if date:
        it["construction_date"] = date
    if cancel:
        it["cancel"] = {"reason": "가짜취소"}
    return it


def _sd(workers: list, *, date: str = "2026-12-03", items: list | None = None, marks: list | None = None) -> dict:
    shipment: dict = {"construction_workers": workers}
    if marks is not None:
        shipment["separate_items"] = marks
    return {"schedule": {"construction": {"date": date}}, "shipment": shipment,
            "items": items if items is not None else [_item(UID_A, "2700"), _item(UID_B, "2100")]}


def _order(sd: dict, *, regional: bool = False, loading: str | None = None, stage: str = "PRODUCTION"):
    return SimpleNamespace(structured_data=sd, is_regional=regional, shipping_scheduled_date=loading,
                           erp_stage_code=stage, is_erp_order=True, scheduled_date=None)


SEP = separate_map(SETTINGS)


# --------------------------------------------------------------------------- #
# 설정 → 지도
# --------------------------------------------------------------------------- #
def test_separate_map_normalizes_names_and_drops_bad_kinds() -> None:
    assert SEP == {"가짜부산지사": "partner", "가짜행거외주": "outsource"}
    assert separate_map({}) == {} and separate_map(None) == {} and separate_map({"separate_installers": "x"}) == {}
    assert separate_map({"separate_installers": [{"name": "Hanger", "kind": "outsource"}]}) == {"hanger": "outsource"}
    assert KIND_LABELS == {"load": "지방 상차", "partner": "협력사 시공", "outsource": "외주 시공"}


# --------------------------------------------------------------------------- #
# §4.2 ④ 별도 이름 없음 — 지금 그대로(음성 대조군)
# --------------------------------------------------------------------------- #
def test_plain_order_counts_all_units_like_now() -> None:
    view = judge_order(_order(_sd(["가짜우리"])), D2, SEP)
    assert view == SeparateView(counted=True, separate=False, kinds=(), our_units=16.0, separate_units=0.0,
                                our_names=("가짜우리",), separate_names=(), load_mark=None, made_by_us=True,
                                needs_item_marks=False)
    # 설정 어디에도 없는 직접 쓴 이름 = 우리 이름(§12-6 답 대기 — 권함 안 1)
    assert judge_order(_order(_sd(["설정에없는가짜"])), D2, SEP).counted is True
    # 시공자 없음 · 별도 상자가 비었을 때도 그대로
    assert judge_order(_order(_sd([])), D2, SEP).our_units == 16.0
    assert judge_order(_order(_sd(["가짜부산지사"])), D2, {}).counted is True


# --------------------------------------------------------------------------- #
# §4.2 ② 이름이 모두 별도 상자 이름
# --------------------------------------------------------------------------- #
def test_all_separate_names_leave_the_count() -> None:
    view = judge_order(_order(_sd(["가짜행거외주"])), D2, SEP)
    assert (view.counted, view.separate, view.kinds) == (False, True, ("outsource",))
    assert (view.our_units, view.separate_units) == (0.0, 16.0)
    assert view.made_by_us is False and view.our_names == () and view.separate_names == ("가짜행거외주",)
    # 이름 견주기는 앞뒤 공백 · 대소문자 무시(출고 화면 시공자 견주기와 같은 규칙)
    partner = judge_order(_order(_sd([" 가짜부산지사 "])), D2, SEP)
    assert partner.separate and partner.kinds == ("partner",) and partner.made_by_us is True


def test_two_separate_names_are_one_row_with_two_kinds() -> None:
    """답 "별도 1건 · 배지 둘" — 협력사 지방 시공이 하나라도 끼면 우리 공장에서 만든다."""
    view = judge_order(_order(_sd(["가짜행거외주", "가짜부산지사"])), D2, SEP)
    assert (view.counted, view.separate) == (False, True)
    assert view.kinds == ("outsource", "partner") and view.made_by_us is True
    assert view.separate_names == ("가짜행거외주", "가짜부산지사")


# --------------------------------------------------------------------------- #
# §4.2 ③ 같이 든 주문 — 세되 자수는 우리 것만
# --------------------------------------------------------------------------- #
def test_mixed_order_counts_and_subtracts_only_our_items() -> None:
    view = judge_order(_order(_sd(["가짜우리", "가짜행거외주"], marks=[UID_B])), D2, SEP)
    assert (view.counted, view.separate, view.kinds) == (True, False, ("outsource",))
    assert (view.our_units, view.separate_units) == (9.0, 7.0)
    assert view.our_names == ("가짜우리",) and view.separate_names == ("가짜행거외주",)
    assert view.needs_item_marks is False and view.made_by_us is True


def test_mixed_order_without_marks_needs_item_marks() -> None:
    """답 "'품목 표시 필요' 띄우기" — 자수는 전부 우리 것으로 센다."""
    view = judge_order(_order(_sd(["가짜우리", "가짜부산지사"])), D2, SEP)
    assert view.counted and view.needs_item_marks is True
    assert (view.our_units, view.separate_units) == (16.0, 0.0)
    # 표시가 남아 있어도 그날 보이는 품목이 아니면 표시 없음과 같다
    other_day = _sd(["가짜우리", "가짜부산지사"], marks=[UID_C],
                    items=[_item(UID_A, "2700"), _item(UID_C, "2100", "2026-12-05")])
    assert judge_order(_order(other_day), D2, SEP).needs_item_marks is True


def test_mixed_order_all_items_marked_is_count_one_units_zero() -> None:
    """§12-4 답 대기 — 권함 안 1: 건수 1 · 우리 자수 0."""
    view = judge_order(_order(_sd(["가짜우리", "가짜행거외주"], marks=[UID_A, UID_B])), D2, SEP)
    assert view.counted is True and view.separate is False
    assert (view.our_units, view.separate_units) == (0.0, 16.0)


def test_items_with_their_own_dates_are_split_by_day() -> None:
    """품목마다 시공일이 다른 주문 — 그날 보이는 품목만 센다(``visible_items_for_dates``)."""
    sd = _sd(["가짜우리", "가짜행거외주"], date="2026-12-03,2026-12-05", marks=[UID_B],
             items=[_item(UID_A, "2700", "2026-12-03"), _item(UID_B, "2100", "2026-12-05")])
    on_3 = judge_order(_order(sd), D2, SEP)
    on_5 = judge_order(_order(sd), D3, SEP)
    assert (on_3.our_units, on_3.separate_units, on_3.needs_item_marks) == (9.0, 0.0, True)
    assert (on_5.our_units, on_5.separate_units, on_5.needs_item_marks) == (0.0, 7.0, False)


def test_cancelled_items_are_not_counted() -> None:
    sd = _sd(["가짜우리"], items=[_item(UID_A, "2700"), _item(UID_B, "2100", cancel=True)])
    assert judge_order(_order(sd), D2, SEP).our_units == 9.0
    sep_sd = _sd(["가짜행거외주"], items=[_item(UID_A, "2700"), _item(UID_B, "2100", cancel=True)])
    assert judge_order(_order(sep_sd), D2, SEP).separate_units == 9.0


# --------------------------------------------------------------------------- #
# §4.2 ① 지방 상차(저절로) — 생산 탭과 같은 술어
# --------------------------------------------------------------------------- #
def test_regional_build_day_after_loading_is_separate() -> None:
    order = _order(_sd(["가짜우리"]), regional=True, loading="2026-12-01", stage="CONSTRUCTION")
    view = judge_order(order, D2, SEP, today=D2)
    assert (view.counted, view.separate, view.kinds) == (False, True, (SEPARATE_KIND_LOAD,))
    assert (view.our_units, view.separate_units) == (0.0, 16.0)
    assert view.load_mark == "상차 12/1 함"
    # 답 "그래도 별도" — 우리 시공자 이름이 있어도 자동 판정이 앞선다. 이름은 우리 이름으로 그대로 싣는다.
    assert view.our_names == ("가짜우리",)


def test_regional_loading_same_day_as_build_is_separate_too() -> None:
    """답 "별도로 세고 둘 다 적기" — 생산 알림 줄(``build_only_days``)은 그날을 빼지만 별도 판정은 넣는다."""
    sd = _sd(["가짜우리"])
    order = _order(sd, regional=True, loading="2026-12-03")
    assert build_only_days(sd, regional=True, loading_date="2026-12-03") == []
    view = judge_order(order, D2, SEP, today=D2)
    assert view.separate is True and view.counted is False and view.load_mark == "상차 12/3"


def test_regional_without_loading_or_loading_after_first_build_is_ours() -> None:
    """상차 예정일 없음 · 날짜 꼴 아님 · 첫 시공일보다 뒤(잘못 적힘) = 생산 탭처럼 우리 시공(대조군)."""
    for loading in (None, "미정", "12/1", "2026-12-04"):
        view = judge_order(_order(_sd(["가짜우리"]), regional=True, loading=loading), D2, SEP)
        assert view.counted is True and view.separate is False and view.load_mark is None, loading
    # 지방 주문 표시가 없으면 상차 예정일이 있어도 우리 시공
    assert judge_order(_order(_sd(["가짜우리"]), regional=False, loading="2026-12-01"), D2, SEP).counted is True


def test_regional_rule_matches_production_build_only_days() -> None:
    """생산 탭 '시공만' 알림 줄 날 + 상차일과 같은 시공일 = 별도 시공 '지방 상차' 날(같은 술어 하나)."""
    sd = _sd(["가짜우리"], date="2026-12-01,2026-12-03,2026-12-05")
    loading = "2026-12-01"
    assert loaded_build_days(sd, regional=True, loading_date=loading) == [D1, D2, D3]
    only = build_only_days(sd, regional=True, loading_date=loading)
    assert only == [D2, D3]
    assert sorted({*only, loading_day(loading)}) == loaded_build_days(sd, regional=True, loading_date=loading)
    for day in (D1, D2, D3):
        assert judge_order(_order(sd, regional=True, loading=loading), day, SEP).separate is True
    # 시공일이 아닌 날은 지방 상차 판정 밖(이름 규칙만)
    assert judge_order(_order(sd, regional=True, loading=loading), datetime.date(2026, 12, 2), SEP).separate is False


def test_regional_with_separate_name_shows_both_kinds() -> None:
    view = judge_order(_order(_sd(["가짜부산지사"]), regional=True, loading="2026-12-01"), D2, SEP)
    assert view.kinds == (SEPARATE_KIND_LOAD, "partner") and view.separate_names == ("가짜부산지사",)


@pytest.mark.parametrize(
    ("stage", "today", "expected"),
    [
        ("CONSTRUCTION", D2, "상차 12/1 함"),     # 지났고 제작 완료(시공 단계)
        ("COMPLETED", D2, "상차 12/1 함"),
        ("PRODUCTION", D2, "상차 12/1 지남"),     # 지났는데 아직 생산 중
        ("PRODUCTION", D1, "상차 12/1"),          # 오늘
        ("PRODUCTION", datetime.date(2026, 11, 30), "상차 12/1"),  # 앞날
        ("CONSTRUCTION", None, "상차 12/1"),      # 오늘을 안 넘기면 날만
    ],
)
def test_load_mark_words(stage, today, expected) -> None:
    assert load_mark_text(D1, stage, today) == expected


# --------------------------------------------------------------------------- #
# 협력사가 맡긴 주문 · AS 줄 — 특별 취급 없음(답 "시공자 칸에 별도 이름이 있을 때만" · "지금처럼 'AS n'")
# --------------------------------------------------------------------------- #
def test_partner_owned_order_and_as_row_have_no_special_case() -> None:
    owned = _order(_sd(["가짜우리"]))
    owned.partner_org_id = 7
    assert judge_order(owned, D2, SEP).counted is True
    as_row = _order(_sd(["가짜부산지사"]))
    as_row.status = "AS_RECEIVED"
    view = judge_order(as_row, D2, SEP)
    assert view.separate_names == ("가짜부산지사",) and view.kinds == ("partner",)


def test_judge_accepts_plain_fields_and_iso_day() -> None:
    """생산 행(사전)도 같은 ``judge`` 를 부른다 — 칸을 직접 넘긴다."""
    sd = _sd(["가짜행거외주"])
    view = judge(sd, regional=False, loading_date=None, stage_code="PRODUCTION", day="2026-12-03",
                 items=sd["items"], sep_map=SEP)
    assert view.separate is True and view.separate_units == 16.0
    assert judge({}, regional=True, loading_date="2026-12-01", stage_code=None, day=D2, items=[], sep_map={}) == SeparateView()


# --------------------------------------------------------------------------- #
# 판정 중 쿼리 0 — 이미 읽은 주문 칸만 쓴다
# --------------------------------------------------------------------------- #
def _count_queries(fn):
    from db import engine

    seen: list[str] = []

    def _before(conn, cursor, statement, params, context, executemany):  # noqa: ANN001
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", _before)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return result, seen


def _db_order(sd: dict, **cols):
    from db import db_session
    from models import Order

    order = Order(received_date="2026-12-01", customer_name="쿼리가짜", phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status="CONSTRUCTION", is_erp_order=True, erp_stage_code="CONSTRUCTION",
                  erp_construction_date="2026-12-03", structured_data=sd, **cols)
    db_session.add(order)
    db_session.commit()
    return db_session, order


def test_judging_loaded_orders_runs_no_query(app) -> None:
    session, regional = _db_order(_sd(["가짜우리"]), is_regional=True, shipping_scheduled_date="2026-12-01")
    _s, mixed = _db_order(_sd(["가짜우리", "가짜행거외주"], marks=[UID_B]))
    for order in (regional, mixed):
        session.refresh(order)  # 칸을 다 읽어 둔다(출고 화면 행 칸 목록에 두 칸을 더하는 ② 단계와 같은 전제)
    views, seen = _count_queries(lambda: [judge_order(o, D2, SEP, today=D2) for o in (regional, mixed)])
    assert seen == []
    assert views[0].separate is True and views[1].our_units == 9.0


def test_query_listener_sees_lazy_loads(app) -> None:
    """음성 대조군 — 칸을 버린(expire) 주문을 판정하면 다시 읽는 쿼리가 잡힌다(리스너가 실제로 센다)."""
    session, order = _db_order(_sd(["가짜우리"]), is_regional=True, shipping_scheduled_date="2026-12-01")
    session.expire(order)
    view, seen = _count_queries(lambda: judge_order(order, D2, SEP))
    assert len(seen) >= 1 and view.separate is True
