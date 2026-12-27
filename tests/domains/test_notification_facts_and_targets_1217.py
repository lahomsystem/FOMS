"""생산 주문 변경 알림 — 사실 칸(facts) · 받는 사람 · 새 제목 꼴 · 폰 글(설계서 2026-12-17 §3-4 · §4-1 · §4-2 · §11).

- 종류마다 facts 가 찬다(시공일 · 도면 바로 반영 · 도면 다시 옴 · 수정 요청 · 품목 취소 · 주문 취소).
- 받는 사람: 도면 종류는 생산팀만, 시공일 · 품목 취소 · 주문 취소는 생산팀 + 그 주문 담당 영업 한 사람,
  라홈 · 협력사 주문은 CS, 담당을 못 찾으면 영업팀 전체. 관리자 · 시공팀은 안 받고, 0명이 되지 않는다.
- 60초 합치기는 ``facts.kind`` 로 맞추고, facts 없는 옛 줄은 제목 앞머리로 맞춘다.
- 도면 마감 · 공장 도면 요청 폰 글은 합니다체이고 ``고객 #번호 · …`` 로 시작한다.
"""
from __future__ import annotations

import datetime as dt

import pytest

from db import db_session
from foms.areas.production_base.service import production_change as new_production_change
from foms.services.notifications import production_change as old_production_change
from foms.services.notifications.production_change import (
    NOTIFICATION_TYPE,
    apply_production_change_alert,
)
from models import Notification, NotificationUserState, Order
from tests.support.drawing_deadline_seed import make_user
from tests.support.production_steps_read import answer_and_rows


def _order(*, manager: str = "영업김", partner: bool = False, customer: str = "김가짜") -> Order:
    sd = {"workflow": {"stage": "생산"}, "parties": {"customer": {"name": customer}, "manager": {"name": manager}}}
    if partner:
        sd["source"] = "PARTNER"
    order = Order(
        received_date="2026-12-01", customer_name=customer, phone="010-0000-0000", address="서울", product="붙박이장",
        status="PRODUCTION", manager_name=manager, is_erp_order=True, structured_data=sd, erp_stage_code="생산",
    )
    db_session.add(order)
    db_session.commit()
    return order


@pytest.fixture
def staff(app):
    """팀마다 직원 한 명 + 관리자 · 시공팀 대조군."""
    return {
        "prod": make_user("생산이", "PRODUCTION"),
        "owner": make_user("영업김", "SALES"),
        "other": make_user("영업박", "SALES"),
        "cs": make_user("씨에스", "CS"),
        "prod_admin": make_user("생산관리", "PRODUCTION", "ADMIN"),
        "sales_admin": make_user("영업관리", "SALES", "ADMIN"),
        "install": make_user("시공이", "CONSTRUCTION"),
    }


def _alert(order: Order, kind: str, detail: str = "", **kw):
    notifs, created = apply_production_change_alert(
        db_session, order, kind, detail, actor_user_id=None, actor_name="도면팀", **kw,
    )
    db_session.commit()
    return notifs, created


def _reached(notifs) -> set[int]:
    return {uid for (uid,) in db_session.query(NotificationUserState.user_id).filter(
        NotificationUserState.notification_id.in_([n.id for n in notifs]))}


# --------------------------------------------------------------------------- #
# facts — 종류마다 찬다
# --------------------------------------------------------------------------- #
def test_시공일_변경_facts_에_옛_날짜와_새_날짜가_찬다(staff):
    notifs, _ = _alert(_order(), "construction_date", "7/6 → 7/4")
    facts = notifs[0].facts
    assert facts["kind"] == "construction_date" and set(facts) >= {"date_from", "date_to"}
    assert facts["date_from"][5:] == "07-06" and facts["date_to"][5:] == "07-04"
    assert all(n.facts == facts for n in notifs)


def test_시공일_날짜를_직접_넘기면_그대로_쓴다(staff):
    notifs, _ = _alert(_order(), "construction_date", "", date_from="2026-12-20", date_to="2026-12-28")
    assert notifs[0].facts == {"kind": "construction_date", "date_from": "2026-12-20", "date_to": "2026-12-28"}


def test_도면_바로_반영_facts_에_도면_번호가_찬다(staff):
    notifs, _ = _alert(_order(), "drawing_hotfix", "도면팀 A 님이 고쳐", sheets=[2, 1, 2], merge=False)
    assert notifs[0].facts["kind"] == "drawing_hotfix" and notifs[0].facts["sheets"] == [1, 2]


def test_도면_다시_옴과_수정_요청_facts(staff):
    resent, _ = _alert(_order(), "drawing", "도면 재전달")
    asked, _ = _alert(_order(), "drawing", "수정 요청 접수", merge=False)
    assert resent[0].facts["kind"] == "drawing_resent"
    assert asked[0].facts["kind"] == "drawing_revision_requested"
    explicit, _ = _alert(_order(), "drawing_revision_requested", "", merge=False)
    assert explicit[0].facts["kind"] == "drawing_revision_requested"


def test_품목_취소와_주문_취소_facts(staff):
    item, _ = _alert(_order(), "item_cancel", "거실장 취소", merge=False, count=2)
    assert item[0].facts == {"kind": "item_cancelled", "count": 2}
    gone, _ = _alert(_order(), "cancelled", "")
    assert gone[0].facts == {"kind": "order_cancelled"}


def test_facts_를_못_만들어도_알림은_만들어진다(staff, monkeypatch):
    """facts 가 ValueError 로 실패해도 알림 만들기는 계속된다(facts=None)."""
    from foms.services.notifications import production_change as pc

    def boom(*a, **k):
        raise ValueError("모르는 칸")

    monkeypatch.setattr(pc, "make_facts", boom)
    notifs, created = _alert(_order(), "construction_date", "7/6 → 7/4")
    assert created and notifs and all(n.facts is None for n in notifs)


# --------------------------------------------------------------------------- #
# 받는 사람
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("kind,detail", [("drawing_hotfix", "고쳐"), ("drawing", "도면 재전달"), ("drawing", "수정 요청")])
def test_도면_종류는_생산팀만_받는다(staff, kind, detail):
    notifs, _ = _alert(_order(), kind, detail, merge=False)
    assert [n.target_team for n in notifs] == ["PRODUCTION"]
    assert _reached(notifs) == {staff["prod"]}


@pytest.mark.parametrize("kind,detail", [("construction_date", "7/6 → 7/4"), ("cancelled", ""), ("item_cancel", "거실장 취소")])
def test_시공일_품목취소_주문취소는_생산팀과_담당_영업_한_사람(staff, kind, detail):
    notifs, _ = _alert(_order(manager="영업김"), kind, detail, merge=False)
    assert _reached(notifs) == {staff["prod"], staff["owner"]}
    # 대조군: 같은 영업팀의 다른 사람 · CS · 관리자 · 시공팀은 안 받는다.
    for who in ("other", "cs", "prod_admin", "sales_admin", "install"):
        assert staff[who] not in _reached(notifs), who


def test_라홈_주문은_생산팀과_CS(staff):
    notifs, _ = _alert(_order(manager="라홈 직원"), "construction_date", "7/6 → 7/4")
    assert _reached(notifs) == {staff["prod"], staff["cs"]}
    assert staff["owner"] not in _reached(notifs)


def test_협력사_주문은_생산팀과_CS(staff):
    notifs, _ = _alert(_order(manager="영업김", partner=True), "cancelled", "")
    assert _reached(notifs) == {staff["prod"], staff["cs"]}


def test_담당을_못_찾으면_영업팀_전체(staff):
    notifs, _ = _alert(_order(manager="없는사람"), "construction_date", "7/6 → 7/4")
    assert _reached(notifs) == {staff["prod"], staff["owner"], staff["other"]}
    assert staff["cs"] not in _reached(notifs)


def test_받는_사람이_0명이_되지_않는다(app):
    """생산팀 직원도 영업 직원도 없고 관리자만 있어도 알림이 사라지지 않게 영업 · CS 팀 줄을 덧붙인다."""
    make_user("영업관리", "SALES", "ADMIN")
    cs = make_user("씨에스", "CS")
    notifs, created = _alert(_order(manager="없는사람"), "construction_date", "7/6 → 7/4")
    assert created and cs in _reached(notifs)


def test_도면_종류도_생산팀이_비면_영업_CS_로_되돌린다(app):
    sales = make_user("영업박", "SALES")
    notifs, _ = _alert(_order(), "drawing_hotfix", "고쳐", merge=False)
    assert sales in _reached(notifs)


# --------------------------------------------------------------------------- #
# 60초 합치기 — facts.kind 로
# --------------------------------------------------------------------------- #
def test_같은_종류는_합치고_다른_종류는_새_줄(staff):
    order = _order()
    first, c1 = _alert(order, "construction_date", "7/6 → 7/4")
    again, c2 = _alert(order, "construction_date", "7/4 → 7/2")
    assert c1 and not c2 and {n.id for n in first} == {n.id for n in again}
    assert again[0].facts["date_to"][5:] == "07-02"  # 합칠 때 facts 도 새 값으로
    other, c3 = _alert(order, "cancelled", "")
    assert c3 and {n.id for n in first}.isdisjoint({n.id for n in other})


def test_facts_없는_옛_줄은_제목_앞머리로_합친다(staff):
    order = _order()
    first, _ = _alert(order, "construction_date", "7/6 → 7/4")
    for n in first:
        n.facts = None  # 옛 줄 흉내
    db_session.commit()
    again, created = _alert(order, "construction_date", "7/4 → 7/2")
    assert not created and {n.id for n in first} == {n.id for n in again}
    other, created2 = _alert(order, "cancelled", "")
    assert created2 and {n.id for n in first}.isdisjoint({n.id for n in other})


def test_받는_곳이_다른_줄은_서로_합치지_않는다(staff):
    """같은 종류라도 담당 영업 줄과 생산팀 줄은 따로 합친다 — 줄 수가 늘지 않는다."""
    order = _order()
    _alert(order, "construction_date", "7/6 → 7/4")
    _alert(order, "construction_date", "7/4 → 7/2")
    rows = db_session.query(Notification).filter(
        Notification.order_id == order.id, Notification.notification_type == NOTIFICATION_TYPE).all()
    assert len(rows) == 2


# --------------------------------------------------------------------------- #
# 새 제목 꼴 — 도면 전달
# --------------------------------------------------------------------------- #
def test_제목_판정이_새_꼴을_알아본다():
    from foms.services.notifications import push_text
    from foms.services.notifications.type_catalog import HOTFIX_TITLE_HEAD, is_list_only

    assert HOTFIX_TITLE_HEAD == "도면 바로 반영"
    for title in ("도면 바로 반영 — 김가짜", "도면 바로 반영", "도면 바로 반영됨"):
        assert push_text._is_hotfix(title, {}) is True
        assert is_list_only("DRAWING_TRANSFERRED", title, None) is True
    # 대조군: 그냥 도면 전달은 종 목록에만 남기지 않는다.
    assert push_text._is_hotfix("도면 전달 — 김가짜", {}) is False
    assert is_list_only("DRAWING_TRANSFERRED", "도면 전달 — 김가짜", None) is False
    assert is_list_only("DRAWING_TRANSFERRED", "아무 글", {"kind": "drawing_hotfix"}) is True  # facts 가 정본


def test_도면_종류_알림_제목은_무슨_일_뒤에_고객_이름(staff):
    notifs, _ = _alert(_order(customer="김가짜"), "drawing_hotfix", "고쳐", merge=False, sheets=[2])
    assert notifs[0].title == "[생산] 도면 바뀜 — 김가짜"


# --------------------------------------------------------------------------- #
# 폰 글 — 합니다체 · 고객 #번호 · 맨 앞
# --------------------------------------------------------------------------- #
def test_도면_마감_폰_글(app):
    from foms.services.notifications.drawing_deadline_push import (
        TITLE_LATE, TITLE_MORNING, drawing_deadline_push_text,
    )

    assert drawing_deadline_push_text(TITLE_MORNING, 7, "김가짜") == (
        "오늘 도면 마감입니다", "김가짜 #7 · 오늘까지 도면이 생산으로 내려와야 합니다")
    assert drawing_deadline_push_text(TITLE_LATE, 7, "김가짜")[1] == "김가짜 #7 · 도면 마감이 지났습니다"
    # 이름이 없으면 주문 #번호 · 로 시작하고, 모르는 제목은 일반 글(알림 글은 싣지 않는다).
    assert drawing_deadline_push_text("아무 글 010-0000-0000", 7, "") == ("도면 마감 알림", "주문 #7 · 도면 마감 확인이 필요합니다")
    for text in (TITLE_MORNING, TITLE_LATE, "x"):
        body = drawing_deadline_push_text(text, 7, "김가짜")[1]
        assert body.endswith("니다") and not body.endswith(("요", "요."))  # 합니다체 — 해요체가 남지 않는다


def test_공장_도면_요청_폰_글(app):
    from foms.services.notifications.drawing_factory_request_push import (
        REJECTED_TYPE, REQUEST_TYPE, factory_request_push_text,
    )

    assert factory_request_push_text(REQUEST_TYPE, 5801, "정하늘") == (
        "공장 도면 수정 요청", "정하늘 #5801 · 공장 도면 수정 요청이 접수되었습니다")
    assert factory_request_push_text(REJECTED_TYPE, 5801, "정하늘") == (
        "도면 수정 요청 반려", "정하늘 #5801 · 도면 수정 요청이 반려되었습니다")
    assert factory_request_push_text(REQUEST_TYPE, 5801, "")[1].startswith("주문 #5801 · ")


# --------------------------------------------------------------------------- #
# 나머지 알림 제목 꼴(고객 이름이 뒤에)
# --------------------------------------------------------------------------- #
def test_주문_내용_변경_제목과_facts(app):
    from foms.services.notifications import drawing_order_change as doc

    sd = {"parties": {"customer": {"name": "김가짜"}}}
    assert doc._alert_title(sd) == "주문 내용 변경 — 김가짜"
    assert doc._alert_title({}) == "주문 내용 변경"
    facts = doc._alert_facts([
        {"path": "schedule.construction.date"}, {"path": "spec_rows"}, {"path": "memo.text"},
    ])
    assert facts == {"kind": "order_content_changed", "fields": ["치수", "시공일"]}  # 매핑 안 되는 줄은 뺀다
    assert doc._alert_facts([{"path": "memo.text"}]) == {"kind": "order_content_changed"}


def test_도면_한_장_빠짐과_넘김_제목에는_고객_이름이_붙는다():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "foms" / "services" / "notifications"
    for name, head in (("drawing_file_removed.py", "도면 한 장 빠짐"), ("drawing_handed_to_production.py", "생산으로 넘어감"),
                       ("drawing_handoff_due.py", "아직 생산으로 안 넘긴 주문")):
        text = (root / name).read_text(encoding="utf-8")
        assert head in text and " — " in text, name  # 알림 만드는 곳 — 제목 꼴은 호출 시험이 본다


def test_오늘_날짜_고르기는_가까운_해로(app):
    from foms.services.notifications import production_change as pc

    f, t = pc._parse_move("7/6 → 7/4")
    assert (f, t) != (None, None)
    year = dt.date.fromisoformat(f).year
    assert abs(year - dt.date.today().year) <= 1


# --------------------------------------------------------------------------- #
# 옛 코드와 새 코드가 같은 알림을 만든다
# --------------------------------------------------------------------------- #
_SAME_CALLS = {
    "시공일": [("construction_date", "7/6 → 7/4", {})],
    "시공일 날짜 넘김": [("construction_date", "", {"date_from": "2026-07-06", "date_to": "2026-07-04"})],
    "시공일 늘리기": [("construction_date", "7/9 추가", {"date": "2026-07-09"})],
    "도면 다시 옴": [("drawing", "도면 다시 옴", {})],
    "도면 수정 요청": [("drawing_revision_requested", "수정요청", {})],
    "도면 바로 반영": [("drawing_hotfix", "2번 도면", {"sheets": [2], "merge": False})],
    "품목 취소": [("item_cancel", "신발장", {"count": 1})],
    "주문 취소": [("cancelled", "", {})],
    "같은 종류 두 번": [("construction_date", "7/6 → 7/4", {}), ("construction_date", "7/4 → 7/8", {})],
    "합치지 않기": [("construction_date", "7/6 → 7/4", {"merge": False}), ("construction_date", "7/4 → 7/8", {"merge": False})],
    "다른 종류 두 번": [("construction_date", "7/6 → 7/4", {}), ("cancelled", "", {})],
}


def _same_alerts(monkeypatch, order_id: int, calls) -> tuple:
    """같은 주문에 옛 함수와 새 함수를 차례로 불러 답과 남은 줄을 돌려준다."""
    def run(module):
        out = []
        for kind, detail, more in calls:
            rows, created = module.apply_production_change_alert(
                db_session, db_session.get(Order, order_id), kind, detail, actor_user_id=None, actor_name="도면팀", **more)
            db_session.flush()
            out.append([[[n.title, n.message, n.facts, n.target_team, n.target_manager_name] for n in rows], created])
        return out

    return tuple(answer_and_rows(monkeypatch, lambda m=module: run(m))
                 for module in (old_production_change, new_production_change))


@pytest.mark.parametrize("case", _SAME_CALLS)
def test_new_code_makes_the_same_alert(staff, monkeypatch, case):
    old, new = _same_alerts(monkeypatch, _order().id, _SAME_CALLS[case])
    assert new == old and new[2] is True
    assert [created for _rows, created in new[0]] == ([True, False] if case == "같은 종류 두 번" else [True] * len(new[0]))


@pytest.mark.parametrize("case", ["시공일", "도면 바로 반영", "같은 종류 두 번"])
def test_new_code_falls_back_to_sales_and_cs_the_same(app, monkeypatch, case):
    old, new = _same_alerts(monkeypatch, _order(manager="").id, _SAME_CALLS[case])
    assert new == old
    assert [row[3] for row in new[0][0][0]][-2:] == ["SALES", "CS"]


def test_new_code_skips_orders_outside_production_the_same(staff, monkeypatch):
    order = _order()
    order.erp_stage_code = "DRAWING"
    db_session.commit()
    old, new = _same_alerts(monkeypatch, order.id, _SAME_CALLS["시공일"])
    assert new == old == ([[[], False]], new[1], False)
