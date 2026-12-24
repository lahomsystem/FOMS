"""출고 준비 상태 판정 — 설계서 docs/specs/2026-12-03-mobile-shipment-my-schedule_SPEC.md §3 · §7 · §8.1(사장님 답).

판정 표 줄마다(단계 여덟 · 까닭 다섯 + 실측 전 · 마감 당일은 늦음 아님 · 지방 상차일 기준 · 보류 · 2공장 한 공장만 완료 ·
패킹 1공장/공장 꼴/저장 없음 · 출발은 그날만 · AS · 외주 · 모르는 단계)와 생산 화면과 같은 글, 판정 쿼리 0(엔진 리스너 + 음성 대조군).
날짜는 늘 get_today_kst() 에서 센다(CI 는 UTC 라 date.today() 를 쓰면 밤에 깨진다).
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from foms.services.common.business_calendar import add_business_days
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.schedule_row_kind import ROW_IS_AS_ATTR
from foms.services.shipment.readiness import (
    READY_LABELS,
    attach_ship_readiness,
    departed_day,
    is_outsourced,
    ready_detail,
    ship_readiness,
)
from foms.services.shipment.separate_install import SeparateView

TODAY = get_today_kst()
OWNER = [{"name": "가짜도면"}]


def _iso(day: datetime.date) -> str:
    return day.isoformat()


def _sd(stage: str, day: datetime.date, **extra) -> dict:
    sd = {"workflow": {"stage": stage}, "schedule": {"construction": {"date": _iso(day)}},
          "parties": {"customer": {"name": "가짜준비"}, "manager": {"name": "가짜영업"}},
          "items": [{"product_name": "가짜장", "spec_width": "1200"}, {"product_name": "가짜서랍", "spec_width": "600"}],
          "drawing_assignees": OWNER}
    sd.update(extra)
    return sd


def _order(stage: str = "CONSTRUCTION", day: datetime.date | None = None, *, erp: bool = True, regional: bool = False,
           loading: str | None = None, **extra) -> SimpleNamespace:
    day = day or TODAY
    return SimpleNamespace(id=1, is_erp_order=erp, erp_stage_code=stage, status=stage, structured_data=_sd(stage, day, **extra),
                           is_regional=regional, shipping_scheduled_date=loading, partner_org_id=None, manager_name="가짜영업")


def _key(order, day=None, **kw):
    ready = ship_readiness(order, day=_iso(day or TODAY), today=TODAY, **kw)
    return ready["key"] if ready else None


def _packing(items: list[dict], **extra) -> dict:
    return {"shipment": {"packing": {"items": items, **extra}}}


def _checked(n: int, total: int) -> list[dict]:
    return [{"key": f"item{i}_body", "label": "가짜", "checked": i < n} for i in range(total)]


# --------------------------------------------------------------------------- #
# 단계 여덟 · 모르는 단계
# --------------------------------------------------------------------------- #
LATE_DAY = TODAY  # 그날 시공 = 마감(앞 2영업일)이 이미 지났다
CALM_DAY = add_business_days(TODAY, 6)


@pytest.mark.parametrize("stage,day,key", [
    ("RECEIVED", LATE_DAY, "draw"), ("주문접수", LATE_DAY, "draw"),
    ("MEASURE", LATE_DAY, "draw"), ("실측", LATE_DAY, "draw"),  # 실측 전은 마감이 지나도 빨강 없음(답 8)
    ("DRAWING", CALM_DAY, "draw"), ("DRAWING", LATE_DAY, "late"), ("도면", LATE_DAY, "late"),
    ("CONFIRM", CALM_DAY, "draw"), ("CONFIRM", LATE_DAY, "late"),
    ("PRODUCTION", LATE_DAY, "make"), ("생산", CALM_DAY, "make"),
    ("CONSTRUCTION", LATE_DAY, "made"), ("시공", LATE_DAY, "made"),
    ("CS", LATE_DAY, "go"), ("COMPLETED", LATE_DAY, "go"), ("완료", LATE_DAY, "go"),  # 시공 끝남 = 출발(답 10)
])
def test_단계마다_배지(stage, day, key):
    order = _order(stage, day)
    ready = ship_readiness(order, day=_iso(day), today=TODAY)
    assert ready["key"] == key, (stage, day)
    assert ready["label"] == READY_LABELS[key]
    assert ready["step"] == ("draw" if key == "late" else key)
    assert ready["pre"] is (stage in ("RECEIVED", "주문접수", "MEASURE", "실측"))


def test_배지_글은_사장님_말():
    assert READY_LABELS == {"draw": "도면 중", "make": "제작 중", "made": "제작 완료", "ready": "출고 준비 완료",
                            "go": "출발", "late": "도면 늦음"}


@pytest.mark.parametrize("order", [
    _order("SHIPMENT"), _order(""), _order("AS"), _order("CONSTRUCTION", erp=False),
], ids=["모르는 코드", "빈 단계", "AS 상태 코드", "옛 주문"])
def test_모르는_단계는_배지_없음(order):
    assert ship_readiness(order, day=_iso(TODAY), today=TODAY) is None


def test_AS_줄과_외주_시공은_배지_없음():
    as_row = _order("CONSTRUCTION")
    setattr(as_row, ROW_IS_AS_ATTR, True)
    assert ship_readiness(as_row, day=_iso(TODAY), today=TODAY) is None
    setattr(as_row, ROW_IS_AS_ATTR, False)
    assert _key(as_row) == "made"  # 대조군 — 같은 주문의 시공 줄은 배지가 붙는다
    assert ship_readiness(_order("CONSTRUCTION"), day=_iso(TODAY), today=TODAY, outsourced=True) is None
    # 외주 시공 = 별도 묶음이고 우리가 안 만듦. 지방 상차 · 협력사 시공은 우리가 만든다(답 "협력사 것만 만듭니다").
    assert is_outsourced(SeparateView(counted=False, separate=True, kinds=("outsource",), made_by_us=False))
    assert not is_outsourced(SeparateView(counted=False, separate=True, kinds=("partner",), made_by_us=True))
    assert not is_outsourced(SeparateView(counted=False, separate=True, kinds=("load",)))
    assert not is_outsourced(SeparateView(kinds=("outsource",), our_names=("가짜우리",)))  # 같이 든 주문은 우리 줄
    assert not is_outsourced(None)


# --------------------------------------------------------------------------- #
# 도면 마감 · 늦음
# --------------------------------------------------------------------------- #
def test_마감_당일은_늦음_아니고_세부_창만_주황():
    """마감이 오늘(그날 시공 앞 2영업일이 오늘)이면 빠듯 — 목록은 '도면 중', 세부 창 마감 줄만 주황(답 7)."""
    today = add_business_days(TODAY, 1)  # 늘 영업일 — 주말 · 휴일에 돌려도 '마감이 오늘'이 성립한다(12-05 토요일에 깨짐)
    day = add_business_days(today, 2)
    order = _order("CONFIRM", day)
    ready = ship_readiness(order, day=_iso(day), today=today)
    assert ready["key"] == "draw"
    line = {ln["k"]: ln for ln in ready_detail(order, [], False, today=today, ready=ready)["lines"]}["마감"]
    assert line["mod"] == "soon" and line["v"].startswith("마감 오늘")
    # 하루 지나면(마감 < 오늘) 빨강 — 같은 주문의 음성 대조
    later = add_business_days(today, 1)
    assert ship_readiness(order, day=_iso(day), today=later)["key"] == "late"


def test_지방은_상차_예정일로_마감을_센다():
    """지방 주문은 상차 예정일이 기준 출고일(생산 화면과 같은 ship_dates) — 시공일은 여유여도 상차일 마감이 지나면 늦음."""
    regional = _order("DRAWING", CALM_DAY, regional=True, loading=_iso(TODAY))
    assert _key(regional, CALM_DAY) == "late"
    assert _key(_order("DRAWING", CALM_DAY, regional=False, loading=_iso(TODAY)), CALM_DAY) == "draw"  # 지방 아님 = 시공일


def test_시공일이_여럿이면_내일_이후_가까운_날로_센다():
    """시공일이 여럿인 주문(생산 화면 due_day) — 오늘 줄이 있어도 남은 날(여유)로 세면 늦음이 아니다."""
    order = _order("DRAWING", TODAY)
    order.structured_data["schedule"]["construction"]["date"] = f"{_iso(TODAY)}, {_iso(CALM_DAY)}"
    assert _key(order, TODAY) == "draw"


# --------------------------------------------------------------------------- #
# 패킹 · 출발
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("extra,key,text", [
    ({}, "made", "0/6 — 아직 시작 전이에요"),  # 한 번도 안 연 주문 = 제작 완료(답 1), 수는 기본 목록(품목마다 3줄)
    (_packing(_checked(0, 3)), "made", "0/3 — 아직 시작 전이에요"),
    (_packing(_checked(2, 3)), "made", "2/3"),
    (_packing(_checked(3, 3)), "ready", "3/3 완료"),
    (_packing([]), "made", "0/0 — 아직 시작 전이에요"),  # 줄이 없으면 다 끝난 것이 아니다
])
def test_패킹_1공장(extra, key, text):
    order = _order("CONSTRUCTION", **extra)
    ready = ship_readiness(order, day=_iso(TODAY), today=TODAY)
    assert ready["key"] == key
    lines = ready_detail(order, [], False, today=TODAY, ready=ready)["lines"]
    assert lines == [{"k": "패킹", "v": text, "mod": ""}]


def _two_factory(stage: str, *, done1: bool = False) -> dict:
    files = [{"key": f"orders/x/drawing/rd_{j}.png", "filename": f"가짜-{j}.png", "sheet_id": f"rd-s{j}"} for j in range(3)]
    extra = {"drawing_current_files": files, "drawing_factory": {"sheets": {"rd-s2": 2}, "files": {}}}
    if done1:
        extra["production"] = {"factory_done": {"1": {"keys": [f["key"] for f in files[:2]], "at": "2026-12-01T00:00:00+00:00"}}}
    return extra


def test_패킹_공장_꼴():
    from foms.services.shipment.packing_factory import factory_lines

    order = _order("CONSTRUCTION", **_two_factory("CONSTRUCTION"))
    assert _key(order) == "made"  # 저장 없음
    lines = factory_lines(order.structured_data)
    order.structured_data["shipment"] = {"packing": {"items": [{"key": ln["key"], "checked": True} for ln in lines[:-1]],
                                                     "layout": "factory"}}
    assert _key(order) == "made"  # 한 줄 남음
    order.structured_data["shipment"]["packing"]["items"].append({"key": lines[-1]["key"], "checked": True})
    ready = ship_readiness(order, day=_iso(TODAY), today=TODAY)
    assert ready["key"] == "ready"
    assert ready_detail(order, [], False, today=TODAY, ready=ready)["lines"][0]["v"].startswith("1공장 ")


DEPARTED = "2026-12-02T15:30:00+00:00"  # 한국 12/3 0시 30분 — UTC 날짜(12/2)와 다르다


def test_출발은_보고한_날_줄에만():
    """출발 보고(한국 날짜)가 그 줄 날짜일 때만 '출발', 다른 날 줄은 패킹 상태대로(답 11)."""
    order = _order("CONSTRUCTION", **_packing(_checked(3, 3), departed_at=DEPARTED, departed_by_name="가짜기사"))
    assert departed_day(order.structured_data) == datetime.date(2026, 12, 3)
    assert ship_readiness(order, day="2026-12-03", today=TODAY)["key"] == "go"
    assert ship_readiness(order, day="2026-12-02", today=TODAY)["key"] == "ready"  # UTC 날짜로 읽으면 틀린다(음성 대조)
    assert ship_readiness(order, day="2026-12-04", today=TODAY)["key"] == "ready"
    assert ship_readiness(order, day="2026-12-01", day_to="2026-12-05", today=TODAY)["key"] == "go"  # 기간 보기 = 그 안
    assert ship_readiness(order, day=None, today=TODAY)["key"] == "ready"
    ready = ship_readiness(order, day="2026-12-03", today=TODAY)
    assert ready_detail(order, [], False, today=TODAY, ready=ready, day="2026-12-03")["lines"] == [
        {"k": "출발", "v": "가짜기사님이 오전 12시 30분에 출발 보고를 했어요", "mod": ""}]
    cs = _order("CS", **_packing([], departed_at="2026-12-01T23:12:00+00:00"))
    done = ship_readiness(cs, day="2026-12-03", today=TODAY)
    assert done["key"] == "go"
    assert ready_detail(cs, [], False, today=TODAY, ready=done, day="2026-12-03")["lines"][0]["v"] == \
        "12/2 오전 8시 12분에 출발 보고를 했어요"
    plain = _order("COMPLETED")
    assert ready_detail(plain, [], False, today=TODAY, ready=ship_readiness(plain, day=None, today=TODAY))["lines"] == [
        {"k": "단계", "v": "완료 단계예요", "mod": ""}]


def test_attach_는_줄_날짜와_외주_판정을_쓴다():
    a = _order("CONSTRUCTION", **_packing(_checked(3, 3), departed_at=DEPARTED))
    b = _order("CONSTRUCTION")
    b.shipment_separate = SeparateView(counted=False, separate=True, kinds=("outsource",), made_by_us=False)
    c = _order("CONSTRUCTION")
    c.shipment_separate = SeparateView(counted=False, separate=True, kinds=("load",), load_mark="상차 12/3")
    attach_ship_readiness([a, b, c], today=TODAY, target_date="2026-12-03")
    assert a.ship_ready["key"] == "go" and b.ship_ready is None and c.ship_ready["key"] == "made"
    attach_ship_readiness([a], today=TODAY, date_from="2026-12-04", date_to="2026-12-10")
    assert a.ship_ready["key"] == "ready"


# --------------------------------------------------------------------------- #
# 세부 창 — 생산 화면과 같은 글
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("extra,key", [
    ({"drawing_status": "TRANSFERRED"}, "sales_check"),
    ({"drawing_status": "CONFIRMED"}, "final"),
    ({"drawing_assignees": []}, "no_owner"),
    ({"drawing_status": "RETURNED"}, "fixing"),
    ({"drawing_status": "IN_PROGRESS"}, "drawing"),
])
def test_까닭_다섯은_생산_화면_글(extra, key):
    from foms.services.production.drawing_arrival import drawing_blocker

    order = _order("CONFIRM", CALM_DAY, **extra)
    blocker = drawing_blocker(order.structured_data)
    assert blocker["key"] == key
    ready = ship_readiness(order, day=_iso(CALM_DAY), today=TODAY)
    lines = {ln["k"]: ln for ln in ready_detail(order, [], False, today=TODAY, ready=ready)["lines"]}
    expected = blocker["label"] + (" · 가짜도면" if key in ("drawing", "final") else "")  # 도면팀 차례면 도면 담당 이름
    assert lines["까닭"]["v"] == expected
    if key == "no_owner":
        assert lines["까닭"]["v"] == "도면 담당 없음"  # 답 9 — 생산 화면 글 그대로


def test_실측_전과_마감_글은_생산_화면과_같다():
    from foms.services.production.drawing_arrival import sheet_wait_view
    from foms.services.production.pre_measure import PRE_MEASURE_LABEL
    from foms.services.production.ship_dates import ship_fields

    for stage, day in (("DRAWING", LATE_DAY), ("CONFIRM", add_business_days(TODAY, 2)), ("DRAWING", CALM_DAY)):
        order = _order(stage, day)
        ready = ship_readiness(order, day=_iso(day), today=TODAY)
        lines = {ln["k"]: ln for ln in ready_detail(order, [], False, today=TODAY, ready=ready)["lines"]}
        prod = sheet_wait_view(order.structured_data, ship_fields(order, TODAY)["ship_due"], "가짜영업", TODAY)
        assert lines["마감"]["v"] == prod["deadline"]["text"], (stage, day)
        assert lines["마감"]["mod"] == {"late": "late", "soon": "soon"}.get(prod["deadline"]["state"], "")
    pre = _order("MEASURE", LATE_DAY)
    lines = {ln["k"]: ln for ln in ready_detail(pre, [], False, today=TODAY,
                                                ready=ship_readiness(pre, day=None, today=TODAY))["lines"]}
    assert lines["까닭"]["v"] == PRE_MEASURE_LABEL == "실측 전"
    assert lines["마감"]["mod"] == "" and "지났어요" in lines["마감"]["v"]  # 실측 전은 빨강 없음(답 8)
    assert "내가 할 일" not in lines


def test_내가_할_일은_그_주문_영업에게만():
    order = _order("CONFIRM", CALM_DAY, drawing_status="TRANSFERRED")
    ready = ship_readiness(order, day=None, today=TODAY)
    mine = {ln["k"]: ln for ln in ready_detail(order, [], False, today=TODAY, ready=ready, mine=True)["lines"]}
    assert mine["내가 할 일"] == {"k": "내가 할 일", "v": "도면을 확인해 주세요", "mod": "todo"}
    others = {ln["k"] for ln in ready_detail(order, [], False, today=TODAY, ready=ready, mine=False)["lines"]}
    assert "내가 할 일" not in others


def test_제작_중_세부_창_공정_보류_공장():
    from foms.services.production_home_read_model import production_home_stage, production_home_steps

    steps = [{"key": "cut", "done": True}, {"key": "assemble", "done": False}]
    order = _order("PRODUCTION", production={"steps": steps, "hold": {"active": True, "reason": "가짜 자재 대기"}})
    ready = ship_readiness(order, day=None, today=TODAY)
    assert ready["key"] == "make"  # 보류여도 '제작 중' 그대로(답 10)
    view = ready_detail(order, [], True, today=TODAY, ready=ready)
    assert [(p["label"], p["word"]) for p in view["proc"]] == [("재단", "완료"), ("조립", "작업 중"), ("검수", "미완료")]
    lines = {ln["k"]: ln for ln in view["lines"]}
    big = production_home_stage("PRODUCTION", True, production_home_steps(order.structured_data, mark_now=True), False)[0]
    assert lines["생산"]["v"] == big == "조립 작업 중"
    assert lines["보류"] == {"k": "보류", "v": "가짜 자재 대기", "mod": "hold"}
    # 생산 회차가 없으면 생산 첫 화면 '제작 대기', 작업 중 칸 없음
    idle = ready_detail(order, [], False, today=TODAY, ready=ready)
    assert {ln["k"]: ln["v"] for ln in idle["lines"]}["생산"] == "제작 대기"
    assert all(p["state"] != "doing" for p in idle["proc"])


def test_2공장_한_공장만_끝나면_제작_중_그대로():
    order = _order("PRODUCTION", **_two_factory("PRODUCTION", done1=True))
    ready = ship_readiness(order, day=None, today=TODAY)
    assert ready["key"] == "make"  # 답 12
    lines = {ln["k"]: ln["v"] for ln in ready_detail(order, [], True, today=TODAY, ready=ready)["lines"]}
    assert lines["공장"] == "1공장 제작 완료 · 2공장 제작 중"


def test_단계_띠_다섯():
    order = _order("DRAWING", LATE_DAY)
    view = ready_detail(order, [], False, today=TODAY, ready=ship_readiness(order, day=None, today=TODAY))
    assert [(s["label"], s["state"]) for s in view["steps"]] == [
        ("도면 늦음", "now"), ("제작 중", "todo"), ("제작 완료", "todo"), ("출고 준비 완료", "todo"), ("출발", "todo")]
    made = _order("CONSTRUCTION")
    view = ready_detail(made, [], False, today=TODAY, ready=ship_readiness(made, day=None, today=TODAY))
    assert [s["state"] for s in view["steps"]] == ["done", "done", "now", "todo", "todo"]


# --------------------------------------------------------------------------- #
# 쿼리 0 — 엔진 리스너 + 음성 대조군
# --------------------------------------------------------------------------- #
def test_판정은_쿼리_0(app):
    from db import db_session, engine
    from models import Order, OrderScheduleDate

    with app.app_context():
        day = _iso(TODAY)
        sd = _sd("DRAWING", TODAY, **_packing(_checked(1, 3)))
        order = Order(received_date=day, customer_name="가짜쿼리", phone="010-0000-0000", address="가짜시 1",
                      product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                      structured_data=sd, erp_stage_code="DRAWING", scheduled_date=day)
        db_session.add(order)
        db_session.flush()
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))
        db_session.commit()
        loaded = db_session.query(Order).filter(Order.id == order.id).one()
        _ = (loaded.structured_data, loaded.is_regional, loaded.shipping_scheduled_date, loaded.partner_org_id)
        seen: list[str] = []

        def _before(conn, cursor, statement, params, context, executemany):
            seen.append(statement)

        event.listen(engine, "before_cursor_execute", _before)
        try:
            for stage in ("DRAWING", "PRODUCTION", "CONSTRUCTION", "CS"):
                loaded.erp_stage_code = stage
                ready = ship_readiness(loaded, day=day, today=TODAY)
                ready_detail(loaded, [], False, today=TODAY, ready=ready, day=day)
            attach_ship_readiness([loaded], today=TODAY, target_date=day)
            assert seen == [], seen
            _ = loaded.schedule_dates  # 음성 대조 — 안 실린 관계를 읽으면 리스너가 잡는다
            assert seen, "리스너가 쿼리를 못 잡는다"
        finally:
            event.remove(engine, "before_cursor_execute", _before)
            db_session.rollback()


def test_고객컨펌_끝난_주문은_최종_도면_기다림_영업_할_일_없음():
    # 사장님 12-20: 영업이 [고객컨펌 완료]를 누른 주문(CONFIRMED)은 고객이 아니라 도면팀 최종 도면을 기다린다.
    order = _order("CONFIRM", CALM_DAY, drawing_status="CONFIRMED")
    ready = ship_readiness(order, day=None, today=TODAY)
    mine = {ln["k"]: ln for ln in ready_detail(order, [], False, today=TODAY, ready=ready, mine=True)["lines"]}
    assert mine["까닭"]["v"].startswith("최종 도면 기다림")
    assert mine["내가 할 일"]["v"] == "없어요"
