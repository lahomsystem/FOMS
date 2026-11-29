"""보류를 풀며 진행하는 생산 길 넷이 보류 표시와 주문 상태를 한꺼번에 푼다(사장님 2026-11-29 답 76 "지금 고치기").

보류는 세 군데에 적힌다 — ``production.hold``(생산 배지) · ``workflow.hold``(정본 보류 축) · ``order.status``(축에서 다시 계산한
``ON_HOLD``). 정식 [보류] / [보류 해제] API 는 셋을 맞추는데, 보류를 풀며 진행하는 길 넷(제작 시작 — 제작 대기 · 고객컨펌 둘 다,
제작 완료, 수정 제작, 제작 시작 취소)은 ``production.hold`` 만 지웠다. 그래서 ``workflow.hold.active`` 가 참으로 남아
상태가 ``ON_HOLD`` 로 남거나 다음 전이에서 되살아났고, CS 완료 문이 "보류 중인 주문은 완료할 수 없습니다"로 막혔고, 다시 [보류]를
누르면 영어 409 가 떴다(조사 ``probe-hold-left`` — 로컬 시험 A ~ D).

이 파일이 못 박는 것(길마다, 반장이 [보류] API 로 건 주문에서 시작):
  ① ``production.hold`` 꺼짐 · ``workflow.hold`` 꺼짐(정식 [보류 해제]와 같은 모양) · 상태 = 그 단계 글 · ``read_hold`` NONE
  ② 그 뒤 엔진 전이를 더 해도(→ 시공 → CS) ``ON_HOLD`` 가 되살아나지 않음 · CS 완료 문 함수가 보류로 막지 않음
  ③ 다시 [보류] → 200
대조군: 정식 [보류 해제] 뒤 값과 한 칸씩 같음 / 보류 아닌 주문의 네 길은 값 · 사건이 지금과 같음 / 같은 키 다시 보내기 = replay
(버전 · 사건 그대로). 이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import uuid

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.complete_path_policy import complete_block_reason
from foms.services.orders.cs_complete_service import cs_gate_code
from foms.services.orders.order_transition_service import transition_order
from foms.services.orders.state_axes import read_hold, read_main_stage
from models import Order, OrderEvent, ProductionPartMark, ProductionRun, User
from tests.support.confirm_seed import drawing_for_stage
from tests.support.production_factory_seed import factory_user, put_mark
from tests.support.production_part_claim_seed import Seed, login, make_order
from tests.support.quest_seed import confirm_quest_completed

PARTS = ("cut", "edge", "assemble", "inspect")
PATHS = ("start_waiting", "start_confirm", "complete", "rework", "cancel")
#: 길마다 끝난 뒤 단계(= 상태 글)와 남기는 보류 풀림 사건의 via(제작 시작 취소는 자기 사건 PRODUCTION_CANCELLED 에만 적는다).
AFTER_STAGE = {"start_waiting": "PRODUCTION", "start_confirm": "PRODUCTION", "complete": "CONSTRUCTION",
               "rework": "PRODUCTION", "cancel": "PRODUCTION"}
TOGGLE_VIA = {"start_waiting": ["release_on_start"], "start_confirm": ["release_on_start"],
              "complete": ["release_on_complete"], "rework": ["release_on_rework"], "cancel": []}


def _confirm_order() -> Seed:
    """고객컨펌 단계 가짜 주문(컨펌 퀘스트 승인 · 확정 도면) — [제작 시작]이 엔진 전이 CONFIRM → PRODUCTION 을 탄다."""
    sd = {"workflow": {"stage": "CONFIRM"}, "parties": {"customer": {"name": "정하늘"}},
          "quests": [confirm_quest_completed()], **drawing_for_stage("CONFIRM")}
    order = Order(received_date=get_today_kst().isoformat(), customer_name="정하늘", phone="010-0000-0000",
                  address="가짜시", product="가짜장", status="CONFIRM", is_erp_order=True, erp_stage_code="CONFIRM",
                  structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return Seed(order.id, ())


def _done_all(seed: Seed, who) -> None:
    for j in range(len(seed.keys)):
        for part in PARTS:
            put_mark(seed, j, part, "DONE", who)


def _hold(client, lead, oid: int, active: bool = True):
    login(client, lead)
    return client.post(f"/api/orders/{oid}/production/hold", json={"active": active, "reason": "자재 기다림"})


def _seed_for(path: str, client, inspector, lead) -> Seed:
    """그 길을 탈 수 있는 주문(보류는 아직 안 검)."""
    if path == "start_waiting":
        return make_order(2, run=False)
    if path == "start_confirm":
        return _confirm_order()
    seed = make_order(2, run=True)
    if path in ("complete", "rework"):
        _done_all(seed, inspector)
    if path == "rework":  # 제작 완료(시공 대기)에서 수정 제작
        login(client, lead)
        assert client.post(f"/api/orders/{seed.id}/production/complete", json={}).status_code == 200
    return seed


def _run_path(path: str, client, lead, seed: Seed, *, release: bool = True, key: str | None = None):
    """그 길 하나를 반장으로 탄다(보류를 풀며 진행 — ``release_hold``. 제작 시작 취소는 늘 푼다)."""
    login(client, lead)
    body: dict = {"release_hold": True} if release else {}
    if key:
        body["idempotency_key"] = key
    if path in ("start_waiting", "start_confirm"):
        return client.post(f"/api/orders/{seed.id}/production/start", json=body)
    if path == "complete":
        return client.post(f"/api/orders/{seed.id}/production/complete", json=body)
    if path == "rework":
        return client.post(f"/api/orders/{seed.id}/production/rework", json={**body, "keys": [seed.keys[0]]})
    return client.post(f"/api/orders/{seed.id}/production/cancel", json={"reason": "다시", **({"idempotency_key": key} if key else {})})


def _snap(oid: int) -> dict:
    db_session.expire_all()
    order = db_session.get(Order, oid)
    sd = order.structured_data or {}
    events = db_session.query(OrderEvent).filter(OrderEvent.order_id == oid).order_by(OrderEvent.id).all()
    return {
        "status": order.status, "stage": order.erp_stage_code,
        "production_hold": (sd.get("production") or {}).get("hold"),
        "hold_history": (sd.get("production") or {}).get("hold_history"),
        "workflow_hold": (sd.get("workflow") or {}).get("hold"),
        "read_hold": read_hold(order), "version": order.mutation_version,
        "events": [e.event_type for e in events],
        "toggle_via": [(e.payload or {}).get("via") for e in events if e.event_type == "PRODUCTION_HOLD_TOGGLED"],
    }


def _released_shape(snap: dict) -> dict:
    """보류가 풀린 뒤 칸 모양(시각 값 · 단계 빼고) — 정식 [보류 해제]와 한 칸씩 견준다."""
    wf = snap["workflow_hold"] or {}
    last = (snap["hold_history"] or [{}])[-1]
    return {
        "status_is_stage": snap["status"] == snap["stage"], "read_hold": snap["read_hold"],
        "production_hold": snap["production_hold"],
        "workflow_hold_keys": sorted(wf), "workflow_hold_active": wf.get("active"),
        "workflow_hold_released_at_is_text": isinstance(wf.get("released_at"), str),
        "history_keys": sorted(last), "history_reason": last.get("reason"), "history_released_by": last.get("released_by"),
    }


def _engine(oid: int, actor_id: int, command_id: str, target: str) -> None:
    """엔진 전이 한 번(다음 단계로) — 매 전이마다 축에서 상태를 다시 계산하는 바로 그 길."""
    order = db_session.get(Order, oid)
    transition_order(db_session, command_id=command_id, order_id=oid, actor_user_id=actor_id,
                     expected_from=read_main_stage(order), target_value=target,
                     scope_hash=f"t-{command_id}-{oid}", request_hash=f"t-{command_id}", idempotency_key=None)
    db_session.commit()


def _to_cs_and_check(oid: int, admin) -> None:
    """그 뒤 전이를 더 해도 ON_HOLD 가 안 되살아나고, CS 완료 문(함수)이 보류로 막지 않는다."""
    db_session.expire_all()
    if db_session.get(Order, oid).erp_stage_code == "PRODUCTION":
        _engine(oid, admin.id, "PRODUCTION_COMPLETE", "CONSTRUCTION")
        assert _snap(oid)["status"] == "CONSTRUCTION"
    _engine(oid, admin.id, "CONSTRUCTION_COMPLETE", "CS")
    after = _snap(oid)
    assert (after["status"], after["read_hold"]) == ("CS", "NONE")
    db_session.expire_all()
    order = db_session.get(Order, oid)
    assert cs_gate_code(order, order.structured_data or {}) is None
    assert complete_block_reason(order, db_session.get(User, admin.id)) is None


@pytest.fixture()
def people():
    return {"han": factory_user("한검수", part="inspect"), "park": factory_user("박반장", lead=True),
            "admin": factory_user("정관리", role="ADMIN", team=None)}


def _formal_release_shape(client, people) -> dict:
    """대조군 — 같은 보류를 정식 [보류 해제] API 로 푼 뒤의 칸 모양."""
    seed = make_order(2, run=True)
    assert _hold(client, people["park"], seed.id).status_code == 200
    assert _hold(client, people["park"], seed.id, active=False).status_code == 200
    return _released_shape(_snap(seed.id))


@pytest.mark.parametrize("path", PATHS)
def test_보류를_풀며_진행하면_세_군데가_다_풀린다(client, people, path) -> None:
    seed = _seed_for(path, client, people["han"], people["park"])
    assert _hold(client, people["park"], seed.id).status_code == 200
    held = _snap(seed.id)
    assert (held["status"], held["read_hold"], held["workflow_hold"]["active"]) == ("ON_HOLD", "HELD", True)

    resp = _run_path(path, client, people["park"], seed)
    assert resp.status_code == 200, resp.get_json()
    after = _snap(seed.id)
    assert after["stage"] == AFTER_STAGE[path]
    assert after["status"] == AFTER_STAGE[path]  # 옛 코드: ON_HOLD (수정 제작만 PRODUCTION 이고 다음 전이에서 되살아남)
    assert after["read_hold"] == "NONE"
    assert after["production_hold"] == {"active": False, "reason": "", "at": None, "by_name": None}
    assert after["workflow_hold"]["active"] is False  # 옛 코드: True
    assert after["toggle_via"] == TOGGLE_VIA[path]  # 사건 · 감사 via 는 지금 그대로(취소는 새 사건 없음)
    assert after["events"].count("ORDER_HOLD_RELEASED") == 0  # 전이를 한 번 더 부르지 않는다(갈래 ②가 아님)
    assert _released_shape(after) == _formal_release_shape(client, people)  # 정식 [보류 해제]와 한 칸씩 같음

    _to_cs_and_check(seed.id, people["admin"])
    assert _hold(client, people["park"], seed.id).status_code == 200  # 옛 코드: 409 "HOLD expected-from 'NONE' but actual is 'HELD'."


def test_제작_시작_취소는_사건에_보류_풀림만_적는다(client, people) -> None:
    """취소 길은 보류 풀림 토글 사건을 새로 만들지 않는다 — 자기 사건 ``PRODUCTION_CANCELLED`` 의 ``hold_released`` 칸이 참."""
    seed = _seed_for("cancel", client, people["han"], people["park"])
    _hold(client, people["park"], seed.id)
    assert _run_path("cancel", client, people["park"], seed).status_code == 200
    db_session.expire_all()
    cancelled = db_session.query(OrderEvent).filter_by(order_id=seed.id, event_type="PRODUCTION_CANCELLED").one()
    assert cancelled.payload["hold_released"] is True


# 보류 아닌 주문의 네 길 — 옛 코드에서 잰 값 그대로(그 길이 새로 남긴 사건 줄 · 버전 오름 · 상태 · 보류 칸 없음).
PLAIN_EVENTS = {
    "start_waiting": ["PRODUCTION_STARTED"],
    "start_confirm": ["PRODUCTION_STARTED"],
    "complete": ["PRODUCTION_COMPLETED"],
    "rework": ["PRODUCTION_PART_MARKED"] * 4 + ["PRODUCTION_REWORK_STARTED"],  # 고른 도면 1장의 네 파트를 미정으로(rework_sheets)
    "cancel": ["PRODUCTION_CANCELLED"],
}
PLAIN_VERSION_BUMP = {"start_waiting": 1, "start_confirm": 1, "complete": 1, "rework": 0, "cancel": 1}


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("release", [True, False])
def test_대조군_보류_아닌_주문은_지금과_같다(client, people, path, release) -> None:
    seed = _seed_for(path, client, people["han"], people["park"])
    before = _snap(seed.id)
    resp = _run_path(path, client, people["park"], seed, release=release)
    assert resp.status_code == 200, resp.get_json()
    after = _snap(seed.id)
    assert (after["stage"], after["status"], after["read_hold"]) == (AFTER_STAGE[path],) * 2 + ("NONE",)
    assert after["workflow_hold"] is None and after["toggle_via"] == []
    assert after["events"][len(before["events"]):] == PLAIN_EVENTS[path]
    assert after["version"] - before["version"] == PLAIN_VERSION_BUMP[path]
    assert after["hold_history"] is None


@pytest.mark.parametrize("path", ["start_waiting", "start_confirm", "complete", "cancel"])
def test_같은_키_다시_보내기는_replay(client, people, path) -> None:
    """같은 idempotency 키로 두 번 — 둘째는 아무것도 다시 하지 않는다(버전 · 사건 · 상태 · 보류 칸 그대로, 보류 풀기도 한 번뿐)."""
    seed = _seed_for(path, client, people["han"], people["park"])
    _hold(client, people["park"], seed.id)
    key = str(uuid.uuid4())
    first = _run_path(path, client, people["park"], seed, key=key)
    assert first.status_code == 200, first.get_json()
    once = _snap(seed.id)
    second = _run_path(path, client, people["park"], seed, key=key)
    if path != "complete":  # [제작 완료] 다시 보내기는 지금도 엔진 앞 단계 검사에서 409(범위 밖 — 이 고침 전과 같음). 값은 아래처럼 그대로.
        assert second.status_code == 200, second.get_json()
    assert _snap(seed.id) == once
    assert once["status"] == AFTER_STAGE[path] and once["workflow_hold"]["active"] is False


def test_수정_제작_뒤_다시_완료해도_보류가_안_되살아난다(client, people) -> None:
    """조사 시험 C 그대로 — 수정 제작(보류 풀며) → 다시 다 끝내고 [제작 완료](보류 풀기 없이) → 상태 CONSTRUCTION(옛 코드: ON_HOLD)."""
    seed = _seed_for("rework", client, people["han"], people["park"])
    _hold(client, people["park"], seed.id)
    assert _run_path("rework", client, people["park"], seed).status_code == 200
    db_session.query(ProductionPartMark).filter_by(order_id=seed.id).delete()
    db_session.commit()
    _done_all(seed, people["han"])
    login(client, people["park"])
    assert client.post(f"/api/orders/{seed.id}/production/complete", json={}).status_code == 200
    after = _snap(seed.id)
    assert (after["stage"], after["status"], after["read_hold"]) == ("CONSTRUCTION", "CONSTRUCTION", "NONE")
    runs = db_session.query(ProductionRun).filter_by(order_id=seed.id, is_current=True).count()
    assert runs == 0
