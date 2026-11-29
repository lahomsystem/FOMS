"""같은 키(idempotency key)로 다시 보내기 = 첫 응답과 같은 200 replay(사장님 2026-11-29 답 78 "남은 작은 것 고치기" 셋째).

예전: [제작 완료]를 같은 키로 다시 보내면 저장된 응답 대신 영어 409 ``INVALID_TRANSITION``("PRODUCTION_COMPLETE: not allowed from
'CONSTRUCTION' …")이 떴다(값은 안 바뀜). 서비스는 영수증이 있으면 업무 게이트를 건너뛰지만 ``expected_from`` 에 **지금** 단계(첫 요청이
이미 옮긴 단계)를 넘겼고, 전이 엔진은 영수증을 보기 전에 "그 명령이 이 단계에서 나갈 수 있나"를 먼저 본다. 완료 취소도 같은 뿌리.
이제 영수증이 있으면 그 명령의 출발 단계를 넘겨 엔진이 영수증 replay 에 닿는다(``order_write_helpers.replay_from``) — 키를 다른 몸으로
다시 쓰면 지금처럼 엔진이 409(``IDEMPOTENCY_KEY_CONFLICT``)로 막는다. 전이 엔진 파일은 그대로.

길마다 표(첫 응답 → 둘째 응답 · 버전 · 사건 · 단계 · 회차 줄 변화):
* 제작 완료 · 완료 취소 — 고침(둘째 = 첫 응답과 같은 200, 변화 0). 옛 코드: 409 영어 글.
* 제작 시작(제작 대기 길) · 제작 시작 취소 — 원래 replay(대조군, 그대로).
* 제작 시작(고객컨펌 길) — 값은 그대로지만 둘째 응답이 제작 대기 길 글(``run_started`` 가 붙음). 뿌리가 다르다(엔진 앞 검사가 아니라 지금
  단계로 길을 고름) — 안 고침, 지금 값을 못 박는다.
* 수정 제작 — 키를 아예 안 쓰는 길(영수증 없음). 둘째 = 409 ``INVALID_STAGE``(한글 글) · 값 그대로. 뿌리가 다르다 — 안 고침, 지금 값.

이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import uuid

import pytest

from db import db_session
from models import Order, OrderEvent, ProductionPartMark, ProductionRun
from tests.domains.test_production_release_hold_paths_clear_axis_1129 import _confirm_order, _done_all
from tests.support.production_factory_seed import factory_user
from tests.support.production_part_claim_seed import login, make_order

FIXED = ("complete", "uncomplete")
KEPT = ("start_waiting", "cancel")


@pytest.fixture()
def people():
    return {"han": factory_user("한검수", part="inspect"), "park": factory_user("박반장", lead=True)}


def _seed(path: str, client, people):
    if path == "start_waiting":
        return make_order(2, run=False)
    if path == "start_confirm":
        return _confirm_order()
    seed = make_order(2, run=True)
    if path in ("complete", "rework", "uncomplete"):
        _done_all(seed, people["han"])
    if path in ("rework", "uncomplete"):
        login(client, people["park"])
        assert client.post(f"/api/orders/{seed.id}/production/complete", json={}).status_code == 200
    return seed


def _send(path: str, client, seed, key: str):
    body: dict = {"idempotency_key": key}
    url = {"start_waiting": "start", "start_confirm": "start", "complete": "complete", "rework": "rework",
           "cancel": "cancel", "uncomplete": "uncomplete"}[path]
    if path == "rework":
        body["keys"] = [seed.keys[0]]
    if path == "cancel":
        body["reason"] = "다시"
    return client.post(f"/api/orders/{seed.id}/production/{url}", json=body)


def _snap(oid: int) -> dict:
    db_session.expire_all()
    order = db_session.get(Order, oid)
    return {"stage": order.erp_stage_code, "status": order.status, "version": order.mutation_version,
            "events": [e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id)],
            "runs": [(r.status, r.is_current) for r in db_session.query(ProductionRun).filter_by(order_id=oid).order_by(ProductionRun.id)],
            "marks": sorted((m.drawing_key, m.part, m.state) for m in db_session.query(ProductionPartMark).filter_by(order_id=oid)),
            "sd": order.structured_data}


def _twice(path: str, client, people):
    seed = _seed(path, client, people)
    login(client, people["park"])
    key = str(uuid.uuid4())
    first = _send(path, client, seed, key)
    assert first.status_code == 200, first.get_json()
    once = _snap(seed.id)
    second = _send(path, client, seed, key)
    return seed, first, once, second, _snap(seed.id)


@pytest.mark.parametrize("path", FIXED + KEPT)
def test_같은_키_다시_보내기는_첫_응답과_같은_200_이고_아무것도_안_바뀐다(client, people, path) -> None:
    _seed_, first, once, second, again = _twice(path, client, people)
    assert second.status_code == 200, second.get_json()  # 옛 코드(제작 완료 · 완료 취소): 409 INVALID_TRANSITION "…not allowed from…"
    assert second.get_json() == first.get_json()
    assert again == once  # 단계 · 상태 · 버전 · 사건 · 회차 · 표시 줄 · 주문 JSON 모두 그대로


def test_고객컨펌_길_다시_보내기는_값은_그대로_응답만_제작_대기_길_글_안_고침(client, people) -> None:
    _seed_, first, once, second, again = _twice("start_confirm", client, people)
    assert second.status_code == 200 and again == once
    assert first.get_json() == {"success": True, "message": "제작이 시작됐어요.", "new_status": "PRODUCTION"}
    assert second.get_json() == {**first.get_json(), "run_started": True}  # 지금 값(뿌리가 다름 — 지금 단계로 길을 고른다)


def test_수정_제작_다시_보내기는_키를_안_써_409_한글_값은_그대로_안_고침(client, people) -> None:
    _seed_, _first, once, second, again = _twice("rework", client, people)
    assert second.status_code == 409 and again == once
    assert second.get_json() == {"success": False, "code": "INVALID_STAGE", "message": "제작 완료일 때만 수정 제작을 시작할 수 있어요."}


@pytest.mark.parametrize("path", FIXED)
def test_같은_키를_다른_몸으로_다시_쓰면_지금처럼_막는다(client, people, path) -> None:
    """대조군 — replay 는 같은 몸일 때만. 키를 다른 몸으로 쓰면 엔진이 막고(409) 아무것도 안 바뀐다."""
    seed = _seed(path, client, people)
    login(client, people["park"])
    key = str(uuid.uuid4())
    assert _send(path, client, seed, key).status_code == 200
    once = _snap(seed.id)
    other = client.post(f"/api/orders/{seed.id}/production/{path}", json={"idempotency_key": key, "release_hold": True})
    assert other.status_code == 409 and other.get_json()["success"] is False, other.get_json()
    assert other.get_json()["code"] == "IDEMPOTENCY_KEY_CONFLICT"  # 옛 코드: INVALID_TRANSITION(앞 단계 검사가 먼저 막음)
    assert _snap(seed.id) == once


@pytest.mark.parametrize("path", FIXED)
def test_키_없이_다시_보내면_지금처럼_단계_글(client, people, path) -> None:
    """대조군 — 키가 없으면 replay 가 아니다. 둘째는 지금처럼 단계 게이트의 한글 409."""
    seed = _seed(path, client, people)
    login(client, people["park"])
    assert client.post(f"/api/orders/{seed.id}/production/{path}", json={}).status_code == 200
    again = client.post(f"/api/orders/{seed.id}/production/{path}", json={})
    assert again.status_code == 409 and again.get_json()["code"] == "INVALID_STAGE"
