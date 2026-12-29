"""AS 상태를 바꾸는 명령 하나를 주문 문서에 안전하게 적는다."""

from __future__ import annotations

import copy
import datetime
import uuid
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.as_visits.service.axis import read_as_status
from foms.areas.as_visits.service.cycle_rules import (
    CLASSIFICATION_FIELDS,
    AS_STAGE_OVERLAY,
    append_transition,
    lifecycle_of,
)
from foms.areas.as_visits.service.log import append_system_log
from foms.areas.as_visits.service.status import (
    AS_COMPLETED,
    AS_IN_PROGRESS,
    AS_NONE,
    AS_RECEIVED,
    current_cycle,
    cycle_status,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.as_cycle_service import ASCycleError
from foms.services.orders.revision import MutationResult, execute_order_mutation
from foms.services.orders.stage_override import normalize_main_stage
from foms.services.orders.state_axes import legacy_status_projection, read_state_axes
from models import Order, OrderEvent

# --------------------------------------------------------------------------- #
# 레거시 전환 브리지(forward-only)
# --------------------------------------------------------------------------- #
# cycle.origin 값. canonical register 로 열린 cycle 과 레거시 전환으로 개시된 cycle 을
# 사후에 구분할 수 있어야 감사·재집계가 가능하다(태그 없으면 둘이 영구히 섞인다).
LEGACY_BRIDGE_ORIGIN = "LEGACY_BRIDGE"


def _open_legacy_bridge_cycle(
    sd: Dict[str, Any], order: Order, *, actor_user_id: int, now: datetime.datetime
) -> bool:
    """``as_lifecycle`` 이 없는 레거시 AS 주문에 **지금부터**의 cycle 을 개시한다.

    건마다 기록을 남기기 전에 접수된 주문은 cycle 이 없어 canonical 전이가 전부 409 로 막힌다
    (진행 중인 AS 의 방문일·완료 버튼 파손). 이 브리지는 그 주문을 canonical 축으로
    끌어올리되 **과거 이력은 재구성하지 않는다**(as_info/history/방문일을
    추정하지 않는다). 옮기는 것은 canonical read-model 이 이미 노출하고 있는 **현재 축 값**
    하나뿐이다 — :func:`read_as_status` 가 legacy ``order.status`` 에서 파생하는 값 그대로
    cycle 을 열어, 읽기와 쓰기가 같은 상태를 보게 만든다.

    Args:
        sd: 잠긴 row 의 structured_data 사본(in-place 변경). order: 대상 주문.
        actor_user_id: 전환을 유발한 actor(provenance). now: 개시 시각.

    Returns:
        cycle 을 개시했으면 True. 이미 cycle 이 있거나 AS 상태가 아니면 False(무변경).
    """
    if current_cycle(sd) is not None:
        return False
    status = read_as_status(order)
    if status not in (AS_RECEIVED, AS_IN_PROGRESS, AS_COMPLETED):
        return False
    lifecycle = lifecycle_of(sd)
    if lifecycle["cycles"]:
        # 과거 cycle 은 있는데 current 가 없다 = canonical 로 정상 종결된 주문. 레거시 아님.
        return False
    cycle_id = str(uuid.uuid4())
    cycle = {
        "cycle_id": cycle_id, "opened_at": now.isoformat(), "opened_by": actor_user_id,
        "initial_content": str((sd.get("shipment") or {}).get("as_content") or ""),
        "initial_shipping_date": None, "origin": LEGACY_BRIDGE_ORIGIN,
        "classification": {f: False for f in CLASSIFICATION_FIELDS}, "transitions": [],
    }
    append_transition(
        cycle, command="AS_LEGACY_BRIDGE", from_status=AS_NONE, to_status=status,
        payload={
            "origin": LEGACY_BRIDGE_ORIGIN,
            "legacy_status": getattr(order, "status", None),
            "reason": "레거시 AS 주문의 canonical 전환 자동 개시(과거 이력 미복원)",
        },
        actor_user_id=actor_user_id, now=now,
    )
    lifecycle["cycles"].append(cycle)
    lifecycle["current_cycle_id"] = cycle_id
    append_system_log(sd, text="AS 접수됨(레거시 전환)")
    return True


# --------------------------------------------------------------------------- #
# execute_order_mutation 조립(정책·이벤트·version·idempotency·row lock)
# --------------------------------------------------------------------------- #
def _reproject_and_sync(order: Order, sd: Dict[str, Any]) -> None:
    """as_lifecycle overlay 반영 후 legacy ``order.status`` projection + flat 컬럼을 재계산한다.

    ``workflow.stage`` 가 이미 AS_* 로 오염된 주문만 overlay 와 맞춘다. 본공정(CS 등)은
    그대로 둔다 — ERP 드롭다운이 stage 를 보여 레거시 AS완료 주문이 접수 후에도
    AS완료로 남는 드리프트를 막기 위함이다.
    """

    projection = legacy_status_projection(read_state_axes(order))
    if projection:
        order.status = projection
    workflow = sd.get("workflow")
    if isinstance(workflow, dict):
        stage = str(workflow.get("stage") or "").strip()
        # 접수/진행으로 되돌릴 때만 오염된 AS_* stage 를 overlay 에 맞춘다.
        # 완료 전이는 stage 를 쓰지 않는다(test_field_update_as_completed_date).
        if (
            projection in ("AS_RECEIVED", "AS")
            and stage in AS_STAGE_OVERLAY
            and stage != projection
        ):
            workflow["stage"] = projection
            flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)


def restore_status_after_as_cancel(
    order: Order, sd: Dict[str, Any], prior: Optional[Dict[str, Any]],
) -> None:
    """남은 AS 건이 없을 때(접수 취소) 주문 상태 글 · AS 축 평면 칸을 접수 전으로 돌린다.

    건 기록이 비면 AS 축 읽기가 옛 ``order.status`` 글(AS_*)로 떨어져 재계산이 제 꼬리를 문다
    (:func:`read_as_status`). 그래서 상태 글을 먼저 써 두고 뒤따르는 :func:`_reproject_and_sync` 에 맡긴다.

    * 상태 글이 **AS 글일 때만** 쓴다. 접수 뒤에 사람이 건 보류 · 물류 글은 그대로 둔다(재계산이 지킨다).
    * 접수 전 값(``prior`` — :data:`PRE_REGISTER_KEY`)이 있으면 그 상태 글 · AS 축 값으로 돌린다. 건 기록 없이
      끝나 있던 옛 AS(``AS_COMPLETED``)나 옛 물류 글(``SCHEDULED``)은 단계 글로는 되살릴 수 없다.
    * 없으면 본 흐름 단계 글로 돌린다. ``as_axis_status`` 는 동기화가 값이 없으면 안 지우므로 손으로 맞춘다.

    Args:
        order: 잠긴 주문. sd: 건을 걷어 낸 뒤의 structured_data 사본. prior: 접수 전 값(없으면 None).

    Raises:
        ASCycleError: 접수 전 값도 없고 본 흐름 단계도 읽을 수 없는 주문(단계 글이 AS 로 굳은 옛 주문 등).
    """
    prior = prior if isinstance(prior, dict) else {}
    order.as_axis_status = prior.get("as_axis_status") or None
    if str(getattr(order, "status", None) or "").strip() not in AS_STAGE_OVERLAY:
        return
    prior_status = str(prior.get("status") or "").strip()
    if prior_status:
        order.status = prior_status
        return
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    stage = normalize_main_stage(workflow.get("stage"))
    if stage is None:
        raise ASCycleError(
            "본공정 단계를 읽을 수 없는 주문이라 AS 접수를 취소하지 못했습니다. "
            "주문의 본공정 단계를 먼저 정해 주세요."
        )
    order.status = stage


def _copy_to_change(order: Order, actor_user_id: int, now: datetime.datetime,
                    legacy_bridge: bool, sd_hook: Optional[Callable[[Dict[str, Any]], None]]) -> Dict[str, Any]:
    """고칠 문서 사본을 뜬다. 옛 AS 를 끌어올리고 부수 기록까지 남긴 사본이다."""
    sd = copy.deepcopy(order.structured_data or {})
    if legacy_bridge:
        _open_legacy_bridge_cycle(sd, order, actor_user_id=actor_user_id, now=now)
    if sd_hook is not None:
        sd_hook(sd)
    return sd


def run_as_command(
    session: Session, *, order_id: int, actor_user_id: int, policy_id: str,
    event_type: str, apply: Callable[[Dict[str, Any], Order], Dict[str, Any]],
    scope_hash: str, request_hash: str, expected_version: Optional[int] = None,
    idempotency_key: Optional[str] = None, now: Optional[datetime.datetime] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False, before: Optional[Callable[[Session, Order], None]] = None,
) -> MutationResult:
    """AS cycle 전이를 원자 mutation 으로 감싼다(commit 은 호출자 소유).

    ``apply(sd, order)`` 는 row lock 아래 ``structured_data`` 사본을 mutate 하고 event
    payload 를 돌려준다(계약 위반 시 :class:`ASCycleError`). 이후 legacy status projection
    재계산 + version bump + receipt + ``OrderEvent`` parity 를 원자 기록한다.

    ``sd_hook`` 은 endpoint 가 **같은 tx·같은 sd 사본**에 남기는 부수 기록(AS 타임라인
    ``as_log`` append, ``as_billing`` 시드)이다. ``apply`` **직전**에 돌아야 한다 — register
    의 ``apply`` 가 ``shipment['as_content']`` 를 덮으므로, 뒤에 두면 legacy 영구화가 방금
    쓴 접수 원문을 "이전 기록"으로 중복 시드한다. 전이가 거부되면 부수 기록도 함께 롤백된다.

    ``legacy_bridge`` 는 cycle 이 없는 레거시 AS 주문을 같은 tx 안에서 canonical 축으로
    끌어올린 뒤 전이를 진행한다(:func:`_open_legacy_bridge_cycle`). 기본 off — 켠 endpoint
    만 적용된다.

    ``before(session, order)`` 는 문서 사본을 뜨기 전에 부른다. 주문 문서를 직접 고쳐도 된다.
    """
    now = now or now_utc_naive()

    def _mutate(sess: Session, orders: List[Order]) -> Dict[int, List[str]]:
        order = orders[0]
        if before is not None:
            before(sess, order)
        sd = _copy_to_change(order, actor_user_id, now, legacy_bridge, sd_hook)
        payload = apply(sd, order)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        _reproject_and_sync(order, sd)
        sess.add(OrderEvent(
            order_id=order.id, event_type=event_type, payload=payload,
            created_by_user_id=actor_user_id, created_at=now,
        ))
        sess.flush()
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    return execute_order_mutation(
        session, actor_user_id=actor_user_id, policy_id=policy_id,
        order_ids=[order_id], scope_hash=scope_hash, request_hash=request_hash,
        mutation=_mutate,
        expected_versions=({order_id: expected_version} if expected_version is not None else None),
        idempotency_key=idempotency_key, now=now,
    )


# --------------------------------------------------------------------------- #
# cycle 스냅샷 봉인 / 신규 cycle 발급
# --------------------------------------------------------------------------- #
def seal_billing_snapshot(sd: Dict[str, Any], cycle: Optional[Dict[str, Any]]) -> None:
    """cycle 에 그 시점 ``shipment['as_billing']`` **깊은 복사본**을 봉인한다.

    ``as_billing`` 은 shipment 하위 **주문당 1슬롯**이라 다음 AS 건이 값을 갈아끼우면
    지난 건의 유·무상 판정이 사라진다. 새 건이 열리는 순간과 완료 시점에 봉인해 지난
    건의 값을 고정한다. 이미 봉인돼 있으면 덮지 않는다(과거 판정 불변).

    Args:
        sd: 잠긴 row 의 structured_data 사본.
        cycle: 봉인 대상 cycle(None 이면 no-op).
    """
    if not isinstance(cycle, dict) or cycle.get("billing_snapshot") is not None:
        return
    billing = (sd.get("shipment") or {}).get("as_billing")
    if isinstance(billing, dict):
        cycle["billing_snapshot"] = copy.deepcopy(billing)


def resync_completed_cycle_billing(sd: Dict[str, Any]) -> bool:
    """완료된 **현재 건**의 비용 스냅샷을 지금의 ``shipment['as_billing']`` 으로 다시 봉인한다.

    봉인은 완료 시점 판정을 고정하지만, 완료 **뒤** 유·무상이나 금액을 정정하면 그 건의
    최종 판정이 바뀐 것이라 스냅샷도 따라가야 한다. 안 따라가면 다음 건 접수가 주문당
    1슬롯인 flat ``as_billing`` 을 재시드하는 순간 정정값이 화면·스냅샷 **양쪽에서**
    사라진다(실매출 소실). 열린 건은 완료 시점에 봉인되므로 여기서 손대지 않는다.

    Args:
        sd: 잠긴 row 의 structured_data 사본(``flag_modified`` 는 호출자 몫).

    Returns:
        스냅샷을 갱신했으면 True, 대상이 아니면 False.
    """
    cycle = current_cycle(sd)
    if not isinstance(cycle, dict) or cycle_status(cycle) != AS_COMPLETED:
        return False
    billing = (sd.get("shipment") or {}).get("as_billing")
    if not isinstance(billing, dict):
        return False
    cycle["billing_snapshot"] = copy.deepcopy(billing)
    return True
