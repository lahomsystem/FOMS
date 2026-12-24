"""[제작 완료]에 실은 '보류 풀기'(``release_hold``)는 반장 · 관리자만 — 서버도 막기(사장님 2026-11-29 "서버에서 막기").

검수 파트 계정은 [제작 완료] API 를 부를 수 있다(답 54 · 63 — :func:`can_complete_order`). 그런데 몸에 ``release_hold: true`` 를 같이
실으면 보류 중인 주문의 보류가 풀리고 완료됐다 — [보류 해제] API 는 반장 · 관리자만인데(답 54) 옆문이 열려 있었다. 이제 보류를 풀 수
없는 사람(:func:`can_revert_completed` 가 False — [보류 해제] 문과 같은 함수)이 보낸 ``release_hold`` 는 보류 중 주문에서 403
``LEAD_REQUIRED`` + [보류 해제] 문과 같은 글로 거절되고 아무것도 안 바뀐다(단계 · 보류 · 사건 · 감사 · 버전 · 작업 회차 그대로).

대조군: 반장 · 관리자의 ``release_hold`` 완료는 지금 그대로(응답 · 보류 해제 사건 via · 감사 줄), 보류 아닌 주문에 ``release_hold`` 를
실은 검수 직원 완료는 지금처럼 200(무해), ``release_hold`` 없이 보낸 검수 직원의 보류 주문 완료는 지금처럼 409 ``HOLD_ACTIVE``.
공장 완료(``…/production/factory-done``)는 ``release_hold`` 를 읽지 않는다 — 보류면 누구든 409 ``HOLD_ACTIVE``(구멍 없음을 못 박음).

되돌리면 실패: 판정 빼기(검수 직원 200 · 보류 풀림) · 다른 판정 쓰기(반장 거절) · 보류 아닌 주문도 거절(검수 직원 정상 완료 깨짐).
이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import inspect

import pytest

from db import db_session
from foms.services.production import complete_order as complete_order_mod
from foms.services.production.part_access import LEAD_ONLY_STEPS_CODE, RELEASE_LEAD_ONLY_MESSAGE
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from models import Order, OrderEvent, ProductionRun, SecurityLog
from tests.support.production_factory_seed import factory_user, mixed_order, put_mark
from tests.support.production_part_claim_seed import login

PARTS = PRODUCTION_PART_KEYS
DONE_REPLY = {"success": True, "message": "제작이 완료됐어요. (시공 대기로 바뀜)", "new_status": "CONSTRUCTION"}


def _ready_order(who) -> int:
    """공정 넷이 실제로 다 끝난(표시 줄) 한 공장 생산 주문 — 도면 2장."""
    seed = mixed_order(2, f2=())
    for j in range(2):
        for part in PARTS:
            put_mark(seed, j, part, "DONE", who)
    return seed.id


def _hold_by_lead(client, lead, oid: int) -> None:
    """반장이 [보류] API 로 보류를 건다(실제 길 — workflow.hold · production.hold 둘 다)."""
    login(client, lead)
    resp = client.post(f"/api/orders/{oid}/production/hold", json={"active": True, "reason": "자재 기다림"})
    assert resp.status_code == 200, resp.get_json()


def _snapshot(oid: int) -> dict:
    db_session.expire_all()
    order = db_session.get(Order, oid)
    sd = order.structured_data
    return {
        "stage": order.erp_stage_code,
        "workflow_stage": (sd.get("workflow") or {}).get("stage"),
        "hold": (sd.get("production") or {}).get("hold"),
        "workflow_hold": (sd.get("workflow") or {}).get("hold"),
        "version": order.mutation_version,
        "events": sorted(e.event_type for e in db_session.query(OrderEvent).filter(OrderEvent.order_id == oid)),
        "audit": sorted(s.action for s in db_session.query(SecurityLog).filter(SecurityLog.target_id == oid,
                                                                               SecurityLog.target_type == "order")),
        "runs": sorted((r.status, bool(r.is_current)) for r in db_session.query(ProductionRun).filter(ProductionRun.order_id == oid)),
    }


def _toggles(oid: int) -> list[OrderEvent]:
    db_session.expire_all()
    return (db_session.query(OrderEvent)
            .filter(OrderEvent.order_id == oid, OrderEvent.event_type == "PRODUCTION_HOLD_TOGGLED")
            .order_by(OrderEvent.id).all())


def test_검수_직원이_실은_보류_풀기는_거절되고_아무것도_안_바뀐다(client) -> None:
    han, park = factory_user("한검수", part="inspect"), factory_user("박반장", lead=True)
    oid = _ready_order(han)
    _hold_by_lead(client, park, oid)
    before = _snapshot(oid)
    assert before["hold"]["active"] is True and before["stage"] == "PRODUCTION"

    login(client, han)
    resp = client.post(f"/api/orders/{oid}/production/complete", json={"release_hold": True})
    assert resp.status_code == 403, resp.get_json()
    assert resp.get_json() == {"success": False, "code": LEAD_ONLY_STEPS_CODE, "message": RELEASE_LEAD_ONLY_MESSAGE}
    assert RELEASE_LEAD_ONLY_MESSAGE == "[보류 해제]는 반장이나 관리자만 할 수 있어요."  # [보류 해제] 문과 같은 글
    assert _snapshot(oid) == before  # 단계 · 보류 · 사건 · 감사 · 버전 · 작업 회차 그대로


def test_검수_직원_보류_주문_완료는_지금처럼_보류_중_거절(client) -> None:
    han, park = factory_user("한검수", part="inspect"), factory_user("박반장", lead=True)
    oid = _ready_order(han)
    _hold_by_lead(client, park, oid)
    before = _snapshot(oid)
    login(client, han)
    resp = client.post(f"/api/orders/{oid}/production/complete", json={})
    assert resp.status_code == 409 and resp.get_json()["code"] == "HOLD_ACTIVE"
    assert _snapshot(oid) == before


@pytest.mark.parametrize("flag", [True, False])
def test_검수_직원_보류_아닌_주문_완료는_지금처럼_된다(client, flag) -> None:
    han = factory_user("한검수", part="inspect")
    oid = _ready_order(han)
    login(client, han)
    resp = client.post(f"/api/orders/{oid}/production/complete", json={"release_hold": True} if flag else {})
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json() == DONE_REPLY
    after = _snapshot(oid)
    assert after["stage"] == "CONSTRUCTION" and "PRODUCTION_COMPLETED" in after["audit"]
    assert _toggles(oid) == []  # 풀 보류가 없었다 — 보류 사건 없음(무해)


@pytest.mark.parametrize("who", ["lead", "admin"])
def test_반장_관리자의_보류_풀기_완료는_지금_그대로(client, who) -> None:
    han, park = factory_user("한검수", part="inspect"), factory_user("박반장", lead=True)
    actor = park if who == "lead" else factory_user("정관리", role="ADMIN", team=None)
    oid = _ready_order(han)
    _hold_by_lead(client, park, oid)
    login(client, actor)
    resp = client.post(f"/api/orders/{oid}/production/complete", json={"release_hold": True})
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json() == DONE_REPLY
    after = _snapshot(oid)
    assert after["stage"] == "CONSTRUCTION" and after["hold"]["active"] is False
    assert after["audit"].count("PRODUCTION_COMPLETED") == 1
    toggles = _toggles(oid)
    assert len(toggles) == 1 and toggles[0].payload["via"] == "release_on_complete"
    assert toggles[0].created_by_user_id == actor.id
    assert after["runs"] == [("COMPLETED", False)]


def test_공장_완료는_보류_풀기를_읽지_않는다_보류면_거절(client) -> None:
    """공장 완료 길에는 ``release_hold`` 옆문이 없다 — 검수 직원 · 반장 모두 보류면 409 HOLD_ACTIVE, 보류 그대로."""
    han, park = factory_user("한검수", part="inspect"), factory_user("박반장", lead=True)
    oid = _ready_order(han)
    _hold_by_lead(client, park, oid)
    before = _snapshot(oid)
    for actor in (han, park):
        login(client, actor)
        resp = client.post(f"/api/orders/{oid}/production/factory-done", json={"factory": 1, "done": True, "release_hold": True})
        assert resp.status_code == 409, resp.get_json()
        assert resp.get_json()["data"]["code"] == "HOLD_ACTIVE"
    assert _snapshot(oid) == before
    assert "release_hold" not in inspect.getsource(__import__("foms.services.production.factory_complete",
                                                              fromlist=["finish_factory"]).finish_factory)


def test_판정은_보류_해제_문과_같은_함수() -> None:
    """새 규칙을 만들지 않는다 — [보류 해제] 문(lead_or_admin_required 기본 allow)과 같은 :func:`can_revert_completed`."""
    from foms.api.production import revert_gate

    assert inspect.signature(revert_gate.lead_or_admin_required).parameters["allow"].default.__name__ == "can_revert_completed"
    src = inspect.getsource(complete_order_mod.complete_production)
    assert "may_release=can_revert_completed(user)" in src
