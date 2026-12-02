"""생산 '불량' 탭 ②단계 — [처리했어요] · [처리 취소] API(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md``
§2-1-5 · §2-1-6 · §4-1 · §4-2 · §4-3 · §6 · §8-1 ②, 사장님 답 131 "누르면 흐리게" · 140 "흐린 줄에 늘 [처리 취소]" · 142 "반장 누구나 · 관리자").

길: ``POST /api/orders/<id>/production/defects/<defect_id>/resolve`` 몸 ``{done: true | false}``.
되돌리면 실패: 파트 계정 · 영업이 처리됨 · 다른 공장 반장이 막힘 · 처리가 주문 버전을 올림 · 감사 · 사건이 안 남거나 두 번 남음 ·
두 번째 처리가 처리한 사람을 덮어씀 · 처리한 사람 아닌 반장 · 하루 뒤 취소가 막힘 · 스위치가 꺼졌는데 처리됨 · 휴지통 주문 줄이 처리됨 ·
매니페스트 두 곳 · 감사 글 지도에 없음. 화면은 ``test_production_defect_board_resolve_screen.py``.
이름은 모두 지어낸 값이다(박반장 · 김반장 · 박엣지 · 서하나 · 정관리 · 윤봄 · 휴지통집).
"""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import defect_board, defect_write
from foms.services.production.defect_board_read import kst_day_start_utc
from models import Order, OrderEvent, ProductionDefect, SecurityLog
from tests.domains.test_production_flow_read import _order
from tests.support.production_factory_seed import factory_user
from tests.support.production_part_claim_seed import login, make_order, make_user

ROOT = Path(__file__).resolve().parents[2]
SWITCH = defect_board.SWITCH_ENV
EVENTS = ("PRODUCTION_DEFECT_RESOLVED", "PRODUCTION_DEFECT_UNRESOLVED")


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch):
    monkeypatch.setenv(SWITCH, "on")


def _defect(order_id: int, at: datetime.datetime | None = None, reason: str = "파손", **fields) -> int:
    values = dict(order_id=order_id, reason=reason, reported_at=at or (kst_day_start_utc(get_today_kst()) + datetime.timedelta(hours=1)),
                  reported_by_name="박엣지", reported_by_label="엣지", customer_name="스냅샷이름", product_label="스냅샷 품목")
    values.update(fields)
    row = ProductionDefect(**values)
    db_session.add(row)
    db_session.commit()
    return row.id


def _resolve(client, order_id: int, defect_id: int, done=True):
    return client.post(f"/api/orders/{order_id}/production/defects/{defect_id}/resolve", json={"done": done})


def _row(defect_id: int) -> ProductionDefect:
    db_session.expire_all()
    return db_session.get(ProductionDefect, defect_id)


def _events(order_id: int) -> list[OrderEvent]:
    return (db_session.query(OrderEvent).filter(OrderEvent.order_id == order_id, OrderEvent.event_type.in_(EVENTS))
            .order_by(OrderEvent.id).all())


def _audits(order_id: int) -> list[str]:
    rows = (db_session.query(SecurityLog).filter(SecurityLog.action.in_(EVENTS), SecurityLog.target_id == str(order_id))
            .order_by(SecurityLog.id).all())
    return [r.action for r in rows]


def _code(resp) -> str | None:
    body = resp.get_json() or {}
    return (body.get("data") or {}).get("code")


# --------------------------------------------------------------------------- #
# API — 처리 · 처리 취소 왕복(답 131 · 140)
# --------------------------------------------------------------------------- #
def test_lead_resolves_then_unresolves_without_touching_order_version(client):
    lead = factory_user("박반장", factory=1, lead=True)
    order = make_order(1)
    did = _defect(order.id)
    version = db_session.get(Order, order.id).mutation_version
    login(client, lead)
    resp = _resolve(client, order.id, did)
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["success"] is True and body["error"] is None
    got = body["data"]["defect"]
    row = _row(did)
    assert (row.resolved_by_user_id, row.resolved_by_name) == (lead.id, "박반장") and row.resolved_at is not None
    assert got["id"] == did and got["resolved"] is True and got["by"] == "박반장"
    assert re.fullmatch(r"\d{1,2}/\d{1,2} \d{2}:\d{2}", got["at_label"]), got
    now_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    assert abs((row.resolved_at - now_utc).total_seconds()) < 60  # UTC naive
    assert db_session.get(Order, order.id).mutation_version == version  # 주문 버전 그대로(새 표만)
    [event] = _events(order.id)
    assert event.event_type == "PRODUCTION_DEFECT_RESOLVED" and event.payload["defect_id"] == did
    assert event.created_by_user_id == lead.id
    assert _audits(order.id) == ["PRODUCTION_DEFECT_RESOLVED"]
    # [처리 취소] — 줄이 다시 처리 전으로, 사건 · 감사 한 줄씩 더
    back = _resolve(client, order.id, did, done=False)
    assert back.status_code == 200, back.get_json()
    assert back.get_json()["data"]["defect"] == {"id": did, "resolved": False, "by": None, "at": None, "at_label": None}
    row = _row(did)
    assert (row.resolved_by_user_id, row.resolved_by_name, row.resolved_at) == (None, None, None)
    assert [e.event_type for e in _events(order.id)] == list(EVENTS)
    assert _audits(order.id) == list(EVENTS)
    assert db_session.get(Order, order.id).mutation_version == version


def test_twice_is_one_event_and_keeps_first_resolver(client):
    """이미 처리된 줄에 또 처리 = 200 + 지금 값(사건 · 감사 0, 처리한 사람 그대로) · 처리 전 줄에 취소 = 200 + 지금 값(§4-2)."""
    first, second = factory_user("박반장", factory=1, lead=True), make_user("정관리", role="ADMIN")
    order = make_order(1)
    did = _defect(order.id)
    login(client, first)
    assert _resolve(client, order.id, did).status_code == 200
    login(client, second)
    again = _resolve(client, order.id, did)
    assert again.status_code == 200 and again.get_json()["data"]["defect"]["by"] == "박반장"
    assert _row(did).resolved_by_user_id == first.id
    assert len(_events(order.id)) == 1 and len(_audits(order.id)) == 1
    other = _defect(order.id)
    none = _resolve(client, order.id, other, done=False)
    assert none.status_code == 200 and none.get_json()["data"]["defect"]["resolved"] is False
    assert len(_events(order.id)) == 1 and len(_audits(order.id)) == 1


def test_any_lead_can_undo_any_time(client):
    """[처리 취소]는 시간 제한이 없고(하루 뒤도) 처리한 사람이 아닌 반장도 누른다(답 140)."""
    lead1, lead2 = factory_user("박반장", factory=1, lead=True), factory_user("김반장", factory=2, lead=True)
    order = make_order(1)
    did = _defect(order.id)
    row = _row(did)
    row.resolved_by_user_id, row.resolved_by_name = lead1.id, "박반장"
    row.resolved_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(days=1, hours=2)
    db_session.commit()
    login(client, lead2)
    resp = _resolve(client, order.id, did, done=False)
    assert resp.status_code == 200, resp.get_json()
    assert _row(did).resolved_at is None and _audits(order.id) == ["PRODUCTION_DEFECT_UNRESOLVED"]


def test_lead_of_other_factory_and_admin_can_resolve(client):
    """반장은 자기 공장 불량만이 아니라 모든 불량을(답 142 "반장 누구나") — 관리자도."""
    order = make_order(1)
    one = _defect(order.id, factory=1)
    two = _defect(order.id, factory=1)
    login(client, factory_user("김반장", factory=2, lead=True))
    assert _resolve(client, order.id, one).status_code == 200
    login(client, make_user("정관리", role="ADMIN"))
    assert _resolve(client, order.id, two).status_code == 200
    assert _row(one).resolved_by_name == "김반장" and _row(two).resolved_by_name == "정관리"


@pytest.mark.parametrize("who, status, code", [
    (dict(part="edge"), 403, "RESOLVE_FORBIDDEN"),  # 파트 계정
    (dict(), 403, "RESOLVE_FORBIDDEN"),  # 파트도 반장도 아닌 생산팀
    (dict(team="SALES"), 403, "FORBIDDEN"),  # 영업
    (dict(team="CS"), 403, "FORBIDDEN"),
    (dict(team="PRODUCTION", role="VIEWER", lead=True), 403, "FORBIDDEN"),  # 조회 전용
])
def test_others_are_refused_and_nothing_changes(client, who, status, code):
    order = make_order(1)
    did = _defect(order.id)
    login(client, make_user("거절당할사람", **who))
    resp = _resolve(client, order.id, did)
    assert (resp.status_code, _code(resp)) == (status, code), resp.get_json()
    body = resp.get_json()
    assert body["success"] is False and body["error"]
    if code == "RESOLVE_FORBIDDEN":
        assert body["error"] == "불량 처리는 반장과 관리자만 할 수 있어요."
    assert _row(did).resolved_at is None and _events(order.id) == [] and _audits(order.id) == []


def test_refused_message_for_undo_too(client):
    order = make_order(1)
    did = _defect(order.id, resolved_by_name="박반장", resolved_at=datetime.datetime(2026, 12, 1, 7, 20))
    login(client, make_user("박엣지", part="edge"))
    resp = _resolve(client, order.id, did, done=False)
    assert (resp.status_code, _code(resp)) == (403, "RESOLVE_FORBIDDEN")
    assert _row(did).resolved_at is not None


def test_logged_out_and_inactive(client):
    order = make_order(1)
    did = _defect(order.id)
    assert _resolve(client, order.id, did).status_code == 401
    lead = make_user("박반장", lead=True)
    from models import User
    db_session.get(User, lead.id).is_active = False
    db_session.commit()
    login(client, lead)
    assert _resolve(client, order.id, did).status_code in (401, 403)
    assert _row(did).resolved_at is None


def test_policy_gate_front_door(app, client):
    """앞문(문지기 정책 PRODUCTION_EDIT · 매니페스트 두 곳)이 켜진 때 — 영업은 처리기 앞에서 403, 반장은 지난다."""
    order = make_order(1)
    did = _defect(order.id)
    sentinel = object()
    prev = app.config.get("AUTH_POLICY_ENABLED", sentinel)
    app.config["AUTH_POLICY_ENABLED"] = True
    try:
        login(client, make_user("서하나", team="SALES"))
        assert _resolve(client, order.id, did).status_code == 403
        login(client, make_user("박반장", lead=True))
        assert _resolve(client, order.id, did).status_code == 200
    finally:
        if prev is sentinel:
            app.config.pop("AUTH_POLICY_ENABLED", None)
        else:
            app.config["AUTH_POLICY_ENABLED"] = prev


def test_switch_off_is_404_and_nothing_changes(client, monkeypatch):
    monkeypatch.setenv(SWITCH, "off")
    order = make_order(1)
    did = _defect(order.id)
    login(client, make_user("박반장", lead=True))
    resp = _resolve(client, order.id, did)
    assert (resp.status_code, _code(resp)) == (404, "DISABLED")
    assert _row(did).resolved_at is None and _events(order.id) == []


def test_missing_line_wrong_order_and_bad_body(client):
    order, other = make_order(1), make_order(1)
    did = _defect(order.id)
    login(client, make_user("박반장", lead=True))
    for oid, defect_id in ((order.id, did + 999), (other.id, did)):  # 없는 줄 · 다른 주문 주소
        resp = _resolve(client, oid, defect_id)
        assert (resp.status_code, _code(resp)) == (404, "DEFECT_NOT_FOUND")
        assert resp.get_json()["error"] == "불량 기록을 찾을 수 없어요. [다시 받기]를 눌러 주세요."
    for body in ({}, {"done": "yes"}, {"done": 1}, None):
        resp = client.post(f"/api/orders/{order.id}/production/defects/{did}/resolve", json=body)
        assert (resp.status_code, _code(resp)) == (400, "BAD_REQUEST"), body
    assert _row(did).resolved_at is None and _events(order.id) == []


def test_deleted_orders_follow_the_board(client):
    """지운 주문의 줄 — '불량' 탭이 보이는 줄('취소' 표 = 생산 단계에서 지움)은 처리되고, 탭에 안 보이는 휴지통 줄은 404(가장 좁게)."""
    cancelled = _order("윤봄", 1)
    trash = _order("휴지통집", 1, stage="DRAWING")
    gone, hidden = _defect(cancelled.id), _defect(trash.id)
    for oid in (cancelled.id, trash.id):
        o = db_session.get(Order, oid)
        o.status, o.deleted_at = "DELETED", "2026-12-01 01:00:00"
    db_session.commit()
    login(client, make_user("박반장", lead=True))
    assert _resolve(client, cancelled.id, gone).status_code == 200
    resp = _resolve(client, trash.id, hidden)
    assert (resp.status_code, _code(resp)) == (404, "DEFECT_NOT_FOUND")
    assert _row(hidden).resolved_at is None and _events(trash.id) == []


def test_route_is_in_both_manifests_and_audited():
    endpoint = "erp_orders_production_defects.api_production_defect_resolve"
    rule = "/api/orders/<int:order_id>/production/defects/<int:defect_id>/resolve"
    policy = json.loads((ROOT / "docs/harness/foms_order_mutation_policy_manifest.json").read_text(encoding="utf-8"))
    guard = json.loads((ROOT / "docs/harness/foms_write_guard_manifest.json").read_text(encoding="utf-8"))
    assert policy["routes"][endpoint] == {"mode": "guard", "policy_id": "PRODUCTION_EDIT", "rule": rule}
    assert guard["routes"][endpoint] == {"mode": "guard", "rule": rule}
    from foms.services.audit_message_display import describe_order_action

    assert "생산 불량 처리" in describe_order_action(order_id=1, action="PRODUCTION_DEFECT_RESOLVED")
    assert "생산 불량 처리 취소" in describe_order_action(order_id=1, action="PRODUCTION_DEFECT_UNRESOLVED")


def test_can_resolve_is_lead_or_admin_writer(app):
    from models import User

    people = {
        "lead": make_user("박반장", lead=True), "admin": make_user("정관리", role="ADMIN"),
        "edge": make_user("박엣지", part="edge"), "plain": make_user("생산팀"), "sales": make_user("서하나", team="SALES"),
        "lead_sales": make_user("영업반장", team="SALES", lead=True),  # 반장 칸이 켜져도 생산팀이 아니면 안 됨(음성 대조군)
    }
    with app.test_request_context("/"):
        got = {k: defect_board.can_resolve(db_session.get(User, p.id)) for k, p in people.items()}
    assert got == {"lead": True, "admin": True, "edge": False, "plain": False, "sales": False, "lead_sales": False}
    assert defect_board.can_resolve(None) is False


def test_resolve_service_writes_event_only_on_change(app):
    lead = make_user("박반장", lead=True)
    order = make_order(1)
    row = _row(_defect(order.id))
    from models import User

    user = db_session.get(User, lead.id)
    at = datetime.datetime(2026, 12, 1, 7, 20)
    assert defect_write.resolve(db_session, row, user, True, at=at) is True
    assert defect_write.resolve(db_session, row, user, True, at=at + datetime.timedelta(hours=1)) is False
    assert row.resolved_at == at  # 두 번째가 덮지 않는다
    assert defect_write.resolve(db_session, row, user, False, at=at) is True and row.resolved_by_name is None
    assert defect_write.resolve(db_session, row, user, False, at=at) is False
    db_session.commit()
    events = _events(order.id)
    assert [e.event_type for e in events] == list(EVENTS)
    assert events[0].payload == {"defect_id": row.id, "reason": "파손", "domain": "PRODUCTION_DOMAIN",
                                 "action": "PRODUCTION_DEFECT_RESOLVED"}
