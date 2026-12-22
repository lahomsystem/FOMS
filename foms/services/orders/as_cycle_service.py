"""AS(사후관리) cycle 상태전이 정본 서비스 (STATE-AS-01, SSOT §2.2.1 AS registry).

AS 는 지금까지 ``foms/api/cs/as_orders.py`` 와 ``field_update.py`` 곳곳에서 ``order.status``
/ ``workflow.stage`` 를 ``AS``/``AS_RECEIVED``/``AS_COMPLETED`` 로 **직접** 덮으며(=main stage
오염) flat ``as_info`` 리스트에 append 하는 식으로만 기록됐다. 이 모듈은 그 전이를 **단일
경로**로 모아 canonical ``structured_data['as_lifecycle']`` cycle 상태기계로 정본화한다:

* **immutable cycle core + append transition history**: cycle core(``cycle_id``/``opened_at``/
  ``opened_by``/``initial_content``/``initial_shipping_date``)는 불변이고, register/schedule/
  unschedule/start/complete/reopen/classification 은 ``{seq,command,from,to,payload,actor_id,at}``
  transition 을 **append** 한다(과거 transition mutate 금지).
* **current cycle projection**: 상태·방문·사유·완료는 마지막 유효 transition 에서 계산하는
  read projection 이다(:func:`~foms.services.orders.state_axes.read_as_status` 와 shape 정합).
* **AS main stage 복구 금지**: 전이는 orthogonal AS 축(``as_lifecycle``)만 쓰고 ``workflow.stage``
  는 건드리지 않는다. legacy ``order.status`` 는 :func:`legacy_status_projection` 으로 재계산한
  overlay projection 이다(AS_* > logistics > main).
* **classification main/lifecycle 불변**: classification(``as_pending``/``as_blueprint``/
  ``sales_delivery``) 토글은 cycle 상태·방문·main stage 를 바꾸지 않는다(implicit toggle 금지).

원자성(정책·이벤트·version·idempotency·row lock)은 REV-00
:func:`~foms.services.orders.revision.execute_order_mutation` 를 **조립**해 얻는다 —
``transition_order`` 엔진이 단일-값 axis writer(main/logistics/hold)만 소유하고 AS cycle
sub-state-machine(신규 cycle vs 같은 cycle reopen 은 하나의 target 값으로 표현 불가)은
소유하지 않으므로, STATE-CORE order_transition_service 엔진을 편집하지 않고 같은 REV-00
substrate 위에 AS 축을 세운다(STATE-CORE 조율 필요 여부는 packet report 참조). ``session.commit()``
은 **호출자 소유**(REV-00 규약). models·마이그레이션은 건드리지 않는다(import 만).
"""
from __future__ import annotations

import copy
import datetime
import uuid
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_log import append_system_log
from foms.services.orders.as_schedule_link import clear_link, read_link
from foms.services.orders.construction_finish_service import close_main_flow
from foms.services.orders.revision import MutationResult, execute_order_mutation
from foms.services.orders.schedule_row_kind import (
    BEFORE_PRODUCTION_STAGE_CODES,
    MAIN_FLOW_OPEN_STAGE_CODES,
    is_main_flow_open,
)
from foms.services.orders.sales_delivery_link import LINK_PATH as _SALES_DELIVERY_LINK_PATH
from foms.services.orders.sales_delivery_link import METHOD_KEY as _SALES_DELIVERY_METHOD_KEY
from foms.services.orders.sales_delivery_link import PARCEL_KEY as _SALES_DELIVERY_PARCEL_KEY
from foms.services.orders.stage_override import normalize_main_stage
from foms.services.orders.as_assignees import (
    OPENED_BY_NAME_KEY, VIA_REGISTER, append_assignee, seal_assignees,
)
from foms.services.shipment.item_workers import ITEM_WORKERS_KEY, clean_names, pop_item_workers
from foms.services.shipment.main_installers import WROTE_MAIN_KEY, remember_main
from foms.services.orders.state_axes import (
    AS_VALUES,
    legacy_status_projection,
    read_as_status,
    read_main_stage,
    read_state_axes,
)
from models import Order, OrderEvent, User

# AS cycle 상태(§2.2 AS axis read-model). NONE 은 cycle 미보유.
AS_NONE = "NONE"
AS_RECEIVED = "RECEIVED"
AS_IN_PROGRESS = "IN_PROGRESS"
AS_COMPLETED = "COMPLETED"

# classification 필드(§line 515 SET_AS_CLASSIFICATION). shipment read projection + filter tab.
CLASSIFICATION_FIELDS = ("as_pending", "as_blueprint", "sales_delivery")

# 본문 길이 계약(§2.2.1 AS registry).
_MAX_CONTENT = 5000
_MAX_REASON = 500
_MAX_DESCRIPTION = 5000
_MAX_NOTE = 5000

# REV-00 receipt idempotency scope 문자열(POLICY_REGISTRY 와 무관, STATE-PROD/LEGACY 관례).
POLICY_AS_REGISTER = "STATE_AS_REGISTER"
POLICY_AS_SCHEDULE = "STATE_AS_SCHEDULE"
POLICY_AS_UNSCHEDULE = "STATE_AS_UNSCHEDULE"
POLICY_AS_START = "STATE_AS_START"
POLICY_AS_COMPLETE = "STATE_AS_COMPLETE"
POLICY_AS_REOPEN = "STATE_AS_REOPEN"
POLICY_AS_CLEAR_COMPLETED_DATE = "STATE_AS_CLEAR_COMPLETED_DATE"
POLICY_AS_CLASSIFICATION = "STATE_AS_CLASSIFICATION"
POLICY_AS_CANCEL = "STATE_AS_CANCEL"

# 레거시로 workflow.stage 에 박힌 AS overlay. 본공정이 이미 오염된 주문만 overlay 와
# 동기화하고, CS/COMPLETED 같은 깨끗한 main 은 건드리지 않는다(STATE-AS-01).
_AS_STAGE_OVERLAY = frozenset({"AS_RECEIVED", "AS", "AS_COMPLETED"})

#: 새 건 접수가 덮기 전 값을 남기는 자리(cycle 아래). 접수 취소가 이 값으로 되돌린다.
PRE_REGISTER_KEY = "pre_register"
#: 전달 배정 칸(shipment 아래, 주문당 한 칸) — 접수 전 값을 통째로 남긴다.
SALES_DELIVERY_KEYS = (_SALES_DELIVERY_LINK_PATH[-1], _SALES_DELIVERY_METHOD_KEY, _SALES_DELIVERY_PARCEL_KEY)


class ASCycleError(ValueError):
    """AS cycle 전이 계약 위반(호출 endpoint 가 409 로 매핑). wrong cycle/stage 포함."""


# --------------------------------------------------------------------------- #
# 순수 cycle 헬퍼(DB 무관 — read projection / immutable core / append history)
# --------------------------------------------------------------------------- #
def _lifecycle(sd: Dict[str, Any]) -> Dict[str, Any]:
    """``as_lifecycle`` 블록을 dict 로 보장해 돌려준다(없으면 생성)."""
    lifecycle = sd.get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        lifecycle = {"current_cycle_id": None, "cycles": []}
        sd["as_lifecycle"] = lifecycle
    if not isinstance(lifecycle.get("cycles"), list):
        lifecycle["cycles"] = []
    return lifecycle


def current_cycle(sd: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """``current_cycle_id`` 가 가리키는 현재 cycle dict(없으면 None)."""
    lifecycle = sd.get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        return None
    current_id = lifecycle.get("current_cycle_id")
    cycles = lifecycle.get("cycles")
    if not current_id or not isinstance(cycles, list):
        return None
    return next(
        (c for c in cycles if isinstance(c, dict) and c.get("cycle_id") == current_id),
        None,
    )


def cycle_status(cycle: Optional[Dict[str, Any]]) -> str:
    """cycle 의 현재 상태 projection(마지막 transition ``to``, 없으면 RECEIVED, cycle 없으면 NONE)."""
    if not isinstance(cycle, dict):
        return AS_NONE
    transitions = cycle.get("transitions")
    if isinstance(transitions, list) and transitions:
        last = transitions[-1]
        if isinstance(last, dict):
            to = str(last.get("to") or "").strip()
            if to in AS_VALUES:
                return to
    return AS_RECEIVED


def _append_transition(
    cycle: Dict[str, Any], *, command: str, from_status: str, to_status: str,
    payload: Dict[str, Any], actor_user_id: int, now: datetime.datetime,
) -> None:
    """cycle 에 ``{seq,command,from,to,payload,actor_id,at}`` transition 을 append 한다(core 불변)."""
    transitions = cycle.get("transitions")
    if not isinstance(transitions, list):
        transitions = []
    transitions.append({
        "seq": len(transitions) + 1,
        "command": command,
        "from": from_status,
        "to": to_status,
        "payload": payload,
        "actor_id": actor_user_id,
        "at": now.isoformat(),
    })
    cycle["transitions"] = transitions


def _visit_projection(cycle: Dict[str, Any]) -> Dict[str, Optional[str]]:
    """마지막 SCHEDULE/UNSCHEDULE transition 에서 방문 날짜/시각 projection(없으면 None)."""
    result: Dict[str, Optional[str]] = {"visit_date": None, "visit_time": None}
    for tr in reversed(cycle.get("transitions") or []):
        if not isinstance(tr, dict):
            continue
        if tr.get("command") in ("AS_SCHEDULE", "AS_UNSCHEDULE"):
            payload = tr.get("payload") or {}
            result["visit_date"] = payload.get("visit_date")
            result["visit_time"] = payload.get("visit_time")
            break
    return result


def project_current_as_cycle(order: Order) -> Optional[Dict[str, Any]]:
    """현재 AS cycle 의 read projection(상태·방문·분류·완료). cycle 없으면 None.

    Args:
        order: ``structured_data`` 를 가진 Order.

    Returns:
        ``{cycle_id,status,visit_date,visit_time,classification,opened_at}`` 또는 None.
    """
    sd = getattr(order, "structured_data", None)
    if not isinstance(sd, dict):
        return None
    cycle = current_cycle(sd)
    if cycle is None:
        return None
    visit = _visit_projection(cycle)
    return {
        "cycle_id": cycle.get("cycle_id"),
        "status": cycle_status(cycle),
        "visit_date": visit["visit_date"],
        "visit_time": visit["visit_time"],
        "classification": dict(cycle.get("classification") or {}),
        "opened_at": cycle.get("opened_at"),
    }


# --------------------------------------------------------------------------- #
# 검증 헬퍼
# --------------------------------------------------------------------------- #
def _require_text(value: Any, *, field: str, min_len: int, max_len: int) -> str:
    """문자열 길이 계약을 검증하고 trim 된 값을 돌려준다(위반 시 :class:`ASCycleError`)."""
    text = str(value or "").strip()
    if len(text) < min_len:
        raise ASCycleError(f"{field}은(는) 최소 {min_len}자 이상이어야 합니다.")
    if len(text) > max_len:
        raise ASCycleError(f"{field}은(는) 최대 {max_len}자까지 가능합니다.")
    return text


def _require_iso_date(value: Any, *, field: str) -> str:
    """``YYYY-MM-DD`` ISO 날짜를 검증하고 원문을 돌려준다(위반 시 :class:`ASCycleError`)."""
    text = str(value or "").strip()
    try:
        datetime.datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise ASCycleError(f"{field} 형식이 올바르지 않습니다. (YYYY-MM-DD)") from exc
    return text


def _optional_visit_time(value: Any) -> Optional[str]:
    """``HH:MM`` 방문 시각(생략/빈 값이면 None). 위반 시 :class:`ASCycleError`."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        datetime.datetime.strptime(text, "%H:%M")
    except ValueError as exc:
        raise ASCycleError("방문 시각 형식이 올바르지 않습니다. (HH:MM)") from exc
    return text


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

    STATE-AS-01 이전에 접수된 주문은 cycle 이 없어 canonical 전이가 전부 409 로 막힌다
    (진행 중인 AS 의 방문일·완료 버튼 파손). 이 브리지는 그 주문을 canonical 축으로
    끌어올리되 **과거 이력은 재구성하지 않는다**(감사보고서 §296: as_info/history/방문일
    추정 금지). 옮기는 것은 canonical read-model 이 이미 노출하고 있는 **현재 축 값**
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
    lifecycle = _lifecycle(sd)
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
    _append_transition(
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
    from foms.services.erp_sync_columns import sync_erp_flat_columns

    projection = legacy_status_projection(read_state_axes(order))
    if projection:
        order.status = projection
    workflow = sd.get("workflow")
    if isinstance(workflow, dict):
        stage = str(workflow.get("stage") or "").strip()
        # 접수/진행으로 되돌릴 때만 오염된 AS_* stage 를 overlay 에 맞춘다.
        # 완료 전이는 stage 를 쓰지 않는다(STATE-AS-01, test_field_update_as_completed_date).
        if (
            projection in ("AS_RECEIVED", "AS")
            and stage in _AS_STAGE_OVERLAY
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
    if str(getattr(order, "status", None) or "").strip() not in _AS_STAGE_OVERLAY:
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


def _run_as_command(
    session: Session, *, order_id: int, actor_user_id: int, policy_id: str,
    event_type: str, apply: Callable[[Dict[str, Any], Order], Dict[str, Any]],
    scope_hash: str, request_hash: str, expected_version: Optional[int] = None,
    idempotency_key: Optional[str] = None, now: Optional[datetime.datetime] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS cycle 전이를 REV-00 원자 mutation 으로 감싼다(commit 은 호출자 소유).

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
    """
    now = now or now_utc_naive()

    def _mutate(sess: Session, orders: List[Order]) -> Dict[int, List[str]]:
        order = orders[0]
        sd = copy.deepcopy(order.structured_data or {})
        if legacy_bridge:
            _open_legacy_bridge_cycle(sd, order, actor_user_id=actor_user_id, now=now)
        if sd_hook is not None:
            sd_hook(sd)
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
def _seal_billing_snapshot(sd: Dict[str, Any], cycle: Optional[Dict[str, Any]]) -> None:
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


def _issue_new_cycle(
    sd: Dict[str, Any], *, content: str, shipping: Optional[str],
    received_date: Optional[str], recurrence: bool, actor_user_id: int,
    now: datetime.datetime, actor_name: str = "",
) -> Dict[str, Any]:
    """새 RECEIVED cycle 을 발급해 current 로 세운다(직전 cycle 비용 봉인 포함).

    ``received_date``/``recurrence`` 는 cycle core 에 함께 봉인한다 — 접수일은 지금까지
    ``order.as_received_date`` 컬럼 1칸에만 있어 다음 건이 열리면 지난 건 접수일 복원이
    불가능했다.

    Args:
        sd: 잠긴 row 의 structured_data 사본. content: 접수 원문(검증 완료).
        shipping: 상차일(``YYYY-MM-DD``|None). received_date: 접수일(KST, 없으면 오늘).
        recurrence: 재발 표식. actor_user_id: 접수자. now: 발급 시각. actor_name: 접수한 사람 이름
            (``opened_by_name`` 으로 봉인 — 나중에 사람 이름이 바뀌어도 그때 이름이 남는다).

    Returns:
        발급된 cycle dict.

    Raises:
        ASCycleError: 이미 열린 cycle(RECEIVED/IN_PROGRESS)이 있는 경우.
    """
    lifecycle = _lifecycle(sd)
    existing = current_cycle(sd)
    if existing is not None and cycle_status(existing) in (AS_RECEIVED, AS_IN_PROGRESS):
        raise ASCycleError("이미 진행 중인 AS 접수가 있습니다.")
    _seal_billing_snapshot(sd, existing)
    # 직전 차수가 맡았던 기사를 접수가 시공자 칸을 덮기 전에 굳힌다(이력 한 줄 §3.5).
    seal_assignees(sd, existing, at=now.isoformat(), by_id=actor_user_id, by=actor_name)
    cycle_id = str(uuid.uuid4())
    cycle = {
        "cycle_id": cycle_id, "opened_at": now.isoformat(), "opened_by": actor_user_id,
        OPENED_BY_NAME_KEY: actor_name or "",
        "initial_content": content, "initial_shipping_date": shipping,
        "received_date": received_date or _today_str(), "recurrence": bool(recurrence),
        "classification": {f: False for f in CLASSIFICATION_FIELDS}, "transitions": [],
    }
    _append_transition(
        cycle, command="AS_REGISTER", from_status=AS_NONE, to_status=AS_RECEIVED,
        payload={"as_content_len": len(content), "recurrence": bool(recurrence)},
        actor_user_id=actor_user_id, now=now,
    )
    lifecycle["cycles"].append(cycle)
    lifecycle["current_cycle_id"] = cycle_id
    return cycle


def _clear_visit_for_new_cycle(sd: Dict[str, Any], order: Order) -> bool:
    """새 AS 건이 직전 건의 방문일/시각·일정 링크를 물려받지 않게 슬롯을 비운다.

    ``schedule.as_visit`` 는 cycle 별이 아니라 **주문당 1슬롯**이라, 새 cycle 을 열어도
    직전 건의 방문일이 그대로 남아 AS 대시보드가 새 건을 "이미 방문 잡힌 건"으로 보여줬다
    (운영 #4434). 지운 방문일을 가리키던 ``schedule_link`` 도 함께 해제한다 — 남기면
    기준일 드리프트 판정이 존재하지 않는 방문일로 계산된다.

    지난 건의 방문 이력은 그 cycle 의 AS_SCHEDULE transition payload 에 남으므로
    (:func:`_visit_projection`) 슬롯을 비워도 복원 가능하다. ``availability``(가능시간)는
    한 방문이 아니라 고객의 상시 속성이라 보존한다 — :func:`_apply_visit_projection` 이
    date/time/type 만 덮으므로 그대로 남는다.

    Args:
        sd: 잠긴 row 의 structured_data 사본(제자리 변형).
        order: 대상 주문(projection writer 계약 인자).

    Returns:
        실제로 비운 값(비어 있지 않던 방문일/시각 또는 기존 링크)이 있었으면 True.
        지울 것이 없었으면 False — sd 는 무변경이다.
    """
    as_visit = (sd.get("schedule") or {}).get("as_visit")
    had_visit = isinstance(as_visit, dict) and bool(
        str(as_visit.get("date") or "").strip() or str(as_visit.get("time") or "").strip()
    )
    had_link = read_link(sd) is not None
    if not (had_visit or had_link):
        return False
    clear_link(sd)
    _apply_visit_projection(sd, order, None, None)
    return True


def _stamp_visit_cleared(cycle: Dict[str, Any]) -> None:
    """이번 접수의 AS_REGISTER transition payload 에 ``visit_cleared`` 표식을 남긴다.

    방금 :func:`_issue_new_cycle` 이 append 한 **이번 커맨드의** transition 만 손댄다
    (과거 transition mutate 금지 규약 준수). 실제로 지운 것이 있을 때만 호출된다.
    """
    for transition in reversed(cycle.get("transitions") or []):
        if isinstance(transition, dict) and transition.get("command") == "AS_REGISTER":
            payload = transition.get("payload")
            if isinstance(payload, dict):
                payload["visit_cleared"] = True
            break


#: 새 AS 건 접수가 시공자 칸을 그대로 두는 단계 = 시공이 아직 남은 주문. 만들기 전(도면 · 고객컨펌 — 사장님 2026-12-01
#: 답 121 "만들기 전 주문은 시공자 유지") + 본 흐름 열림(생산 · 시공). 접수 · 실측 단계는 결정 밖이라 지금처럼 비운다.
#: 시공 탭 · 시공 목록의 줄 종류(:data:`MAIN_FLOW_OPEN_STAGE_CODES`)는 이 묶음과 따로다.
WORKERS_KEPT_ON_REGISTER_STAGE_CODES: tuple[str, ...] = BEFORE_PRODUCTION_STAGE_CODES + MAIN_FLOW_OPEN_STAGE_CODES


def workers_kept_stage(order: Any) -> bool:
    """주문이 지금 시공이 아직 남은 단계(:data:`WORKERS_KEPT_ON_REGISTER_STAGE_CODES`)인가."""
    return is_main_flow_open(order, WORKERS_KEPT_ON_REGISTER_STAGE_CODES)


def clears_workers_on_register(order: Any, shipment: Any, *, keep: bool = False) -> bool:
    """새 AS 건 접수가 시공자 칸을 비우는가.

    시공이 아직 남은 주문(만들기 전 도면 · 고객컨펌, 생산 · 시공 진행 중 접수 —
    :data:`WORKERS_KEPT_ON_REGISTER_STAGE_CODES`)은 남은 시공일의 시공자를 지우면 안 되므로 건드리지 않는다.
    이미 빈 칸도 건드리지 않는다(되돌릴 것이 없다). 접수 API · AS 도면 시작 · 협력사 접수 · AI 동작 · 강제 단계 변경이
    모두 :func:`register_as_cycle` 로 여기에 오고, 접수 원장 투영(``as_orders._register_ledger_after``)도 이 함수를 쓴다.

    Args:
        order: ``erp_stage_code`` 를 가진 주문.
        shipment: ``structured_data['shipment']`` (dict 가 아니면 False).
        keep: 부르는 쪽이 이미 "시공이 남은 단계에서 받은 접수"로 판정했으면 True — 비우지 않는다. 시공팀 접수는
            접수 바로 앞에서 시공을 끝내 완료로 닫으므로(2026-12-14, ``construction_finish_service``) 여기서는 단계가
            이미 완료라, 닫기 전 단계로 판정한 값을 넘겨받는다. 시공 기사가 완료 탭 · 내 주문에서 자기 주문을
            계속 보려면 시공자 칸이 남아야 한다(이름 대조 — ``completion_feed`` · ``erp_mine_filter``).

    Returns:
        비워야 하면 True.
    """
    if keep or not isinstance(shipment, dict) or not shipment.get("construction_workers"):
        return False
    return not workers_kept_stage(order)


def register_workers_plan(order: Any, shipment: Any, *, keep: bool = False, names: Any = None) -> Optional[List[str]]:
    """새 AS 건 접수 뒤의 시공자 칸 — 바꿀 게 없으면 None. 접수 API · 원장 투영 · 서비스가 같은 함수를 쓴다.

    사무실 접수 창에서 AS 기사를 골랐으면(``names``) 칸을 비우는 대신 그 이름을 넣는다(2026-12-22). 안 골랐으면 지금처럼
    :func:`clears_workers_on_register` 규칙대로 비운다. 시공이 남은 단계의 접수 · 시공팀 현장 접수(``keep``)는
    이름을 골라도 칸을 건드리지 않는다(남은 시공일의 시공자 · 접수한 기사 본인을 지킨다). 고른 이름이 지금 칸과
    같아도 칸은 그대로(None)다 — 본 시공자 칸 · 차수 첫 기록은 :func:`register_first_assignees` 가 따로 정한다.
    """
    if keep or not isinstance(shipment, dict) or workers_kept_stage(order):
        return None
    chosen = clean_names(names)
    if chosen:
        return None if chosen == clean_names(shipment.get("construction_workers")) else chosen
    return [] if clears_workers_on_register(order, shipment, keep=keep) else None


def register_first_assignees(order: Any, shipment: Any, *, keep: bool = False, names: Any = None) -> List[str]:
    """새 AS 건 접수가 차수 첫 맡은 기사로 적을 이름(없으면 빈 목록) — 설계서 §3.2 표.

    사무실 접수 창에서 고른 이름 — 지금 시공자 칸과 같은 이름이어도 적는다(고동일 시공 뒤 첫 AS 를 고동일에게 맡긴 건
    "최초 고동일 › AS 고동일"). 시공팀 현장 접수(``keep`` — 닫고 접수)는 그 시공자 칸 이름. 시공이 아직 남은 단계면
    아무것도 안 적는다(본 시공 사람들 칸이다). 이 목록이 있으면 본 시공자 칸도 접수 전 이름으로 적는다.
    """
    if not isinstance(shipment, dict) or workers_kept_stage(order):
        return []
    if keep:
        return clean_names(shipment.get("construction_workers"))
    return clean_names(names)


# --------------------------------------------------------------------------- #
# canonical AS command
# --------------------------------------------------------------------------- #
def _apply_register_workers(
    order: Order, shipment: Dict[str, Any], cycle: Dict[str, Any], prior: Dict[str, Any], *,
    keep: bool, names: Any, now: datetime.datetime, actor_user_id: int,
) -> None:
    """AS 접수 때 시공자 칸 · 품목 칸 · 본 시공자 칸 · 차수 맡은 기사를 한 번에 적는다(register_as_cycle 의 한 조각)."""
    # AS 줄의 시공자 칸은 비워서 시작한다(사장님 2026-11-23 — AS 는 원래 시공자가 갈 수도, 다른 시공자 · AS 기사가
    # 갈 수도 있다. 설계서 2026-11-23-as-worker-blank-and-as-technicians §2.1). 비우기 전 값은 prior 에 남겨
    # 접수 취소(as_cycle_cancel)가 되돌린다.
    planned = register_workers_plan(order, shipment, keep=keep, names=names)
    first = register_first_assignees(order, shipment, keep=keep, names=names)
    before = copy.deepcopy(shipment.get("construction_workers"))
    items_now = shipment.get(ITEM_WORKERS_KEY)
    items_before = copy.deepcopy(items_now) if isinstance(items_now, dict) else None
    if planned is not None:
        prior["construction_workers"] = {"before": before, "after": copy.deepcopy(planned)}
        shipment["construction_workers"] = copy.deepcopy(planned)
        # 품목마다 나눈 주문이면 품목 칸도 같이 비우고 이전 값을 남긴다(제품별 시공자 §5.4 — 접수 취소가 둘 다 되돌린다).
        items_before = pop_item_workers(shipment)
        if items_before is not None:
            prior[ITEM_WORKERS_KEY] = {"before": items_before, "after": None}
    # 본 시공자 칸 — 처음 적을 때만, 접수 날(KST — 이 날 뒤 시공일은 다시 시공이라 지금 칸을 읽는다)과 함께 적는다(§2.1).
    # 칸을 바꿀 때뿐 아니라 칸은 그대로인데 AS 기사가 정해진 접수(같은 이름을 고름 · 시공팀 현장 접수)도 적는다(§3.2).
    if (planned is not None or first) and remember_main(shipment, before, items_before, cycle.get("received_date")):
        prior[WROTE_MAIN_KEY] = True
    if first:  # 이 차수의 첫 맡은 기사
        append_assignee(cycle, first, at=now.isoformat(), by_id=actor_user_id,
                        by=str(cycle.get(OPENED_BY_NAME_KEY) or ""), via=VIA_REGISTER)


def register_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, as_content: str,
    shipping_scheduled_date: Optional[str] = None, source_screen: Optional[str] = None,
    received_date: Optional[str] = None, as_worker_names: Any = None,
    recurrence: bool = False,
    scope_hash: str, request_hash: str, now: Optional[datetime.datetime] = None,
    idempotency_key: Optional[str] = None, expected_version: Optional[int] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    keep_workers: bool = False,
) -> MutationResult:
    """AS_REGISTER: 새 RECEIVED cycle 을 발급하고 current 로 교체한다(과거 cycle 보존).

    current cycle 이 열려 있으면(RECEIVED/IN_PROGRESS) 중복 접수로 거부(409). 완료된 이전
    cycle 은 이력으로 남고 새 cycle 이 append 된다. main stage 는 건드리지 않는다.
    ``received_date`` 는 endpoint 가 KST 로 계산해 넘긴다(get_today_kst monkeypatch 존중);
    ``as_worker_names`` 는 사무실 접수 창에서 고른 AS 기사 이름들(선택) — 고르면 시공자 칸을 비우는 대신 그 이름을
    넣고 차수 이력(``assignees``)에 적는다. 안 고르면 시공이 끝난 주문의 칸을 비운다(2026-11-23:
    :func:`clears_workers_on_register`). 규칙 전문은 :func:`register_workers_plan`.
    ``recurrence`` 는 "같은 하자의 재발"이라는 접수 표식으로 cycle core 에 봉인된다.
    ``keep_workers`` 는 :func:`clears_workers_on_register` 의 ``keep`` 으로 그대로 간다(시공팀 접수 — 닫기 전 단계 판정).

    새 cycle 발급은 ``sd_hook`` **보다 먼저** 돈다 — endpoint 부수 기록(접수 reception·
    system 로그)이 새 건의 ``cycle_id`` 로 스탬프돼야 건별 묶음이 어긋나지 않는다.

    새 건이므로 직전 건의 방문일/시각·일정 링크는 비운다
    (:func:`_clear_visit_for_new_cycle`, 지웠을 때만 AS_REGISTER payload 에
    ``visit_cleared`` 표식). 열린 건 재접수(지방 AS 재상차)는 이 함수를 타지 않으므로
    방문일이 유지된다.

    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다 — 관리자 강제 단계
    변경이 AS 목표에서도 stale tab 을 막을 수 있도록 노출한다(불일치면 REV-00 이 409).
    """
    now = now or now_utc_naive()
    content = _require_text(as_content, field="AS 내용", min_len=0, max_len=_MAX_CONTENT)
    shipping = _require_iso_date(shipping_scheduled_date, field="상차일") if shipping_scheduled_date else None

    def _pre(sd: Dict[str, Any]) -> None:
        """새 cycle 발급 → endpoint 부수 기록 순서(부수 기록이 새 건 id 로 스탬프된다)."""
        cycle = _issue_new_cycle(
            sd, content=content, shipping=shipping, received_date=received_date,
            recurrence=recurrence, actor_user_id=actor_user_id, now=now, actor_name=_user_name(session, actor_user_id),
        )
        # 부수 기록(sd_hook)이 비용 판정을 다시 심기 전에 주문당 한 칸 값들을 남긴다.
        cycle[PRE_REGISTER_KEY] = _pre_register_sd_values(sd)
        if sd_hook is not None:
            sd_hook(sd)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = current_cycle(sd)
        if cycle is None:  # _pre 가 항상 발급한다 — 방어적 계약 확인
            raise ASCycleError("AS cycle 발급에 실패했습니다.")
        shipment = sd.setdefault("shipment", {})
        # 덮기 전 값 — 잘못 접수했을 때 접수 취소가 이 값으로 되돌린다(as_cycle_cancel).
        prior = cycle.setdefault(PRE_REGISTER_KEY, {})
        prior.update(
            status=_text_or_none(order.status), as_axis_status=_text_or_none(order.as_axis_status),
            as_received_date=_text_or_none(order.as_received_date),
            as_completed_date=_text_or_none(order.as_completed_date),
        )
        shipment["as_content"] = content
        # AS 줄의 시공자 칸 — 규칙 전문은 :func:`_apply_register_workers`(접수 취소가 prior 로 되돌린다).
        _apply_register_workers(order, shipment, cycle, prior, keep=keep_workers, names=as_worker_names,
                                now=now, actor_user_id=actor_user_id)
        _apply_classification_projection(sd, cycle)
        order.as_received_date = cycle.get("received_date")
        # 새 RECEIVED cycle 은 이전 완료일의 잔존을 허용하지 않는다. 남기면 AS 대시보드
        # 완료일 삭제가 reopen(COMPLETED 전용)으로 가 409 RECEIVED 가 된다.
        # (지난 건의 완료일은 그 cycle 의 completed_date 스냅샷에 봉인돼 있다.)
        order.as_completed_date = None
        # 새 건은 직전 건의 방문일·일정 링크를 물려받지 않는다. sd_hook(_pre)은 sd 만 받아
        # order 가 없으므로, projection writer 계약(_apply_visit_projection)을 만족하는
        # 여기(_apply)에서 비운다 — 부수 기록(sd_hook)까지 끝난 뒤라 되덮일 여지도 없다.
        if _clear_visit_for_new_cycle(sd, order):
            _stamp_visit_cleared(cycle)
        if shipping:
            prior["shipping_scheduled_date"] = {
                "before": _text_or_none(order.shipping_scheduled_date), "after": shipping}
            order.shipping_scheduled_date = shipping
        return {"command": "AS_REGISTER", "cycle_id": cycle.get("cycle_id"), "to": AS_RECEIVED,
                "source_screen": source_screen, "recurrence": bool(recurrence)}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_REGISTER,
        expected_version=expected_version,
        event_type="AS_REGISTERED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=_pre,
    )


def schedule_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, visit_date: str,
    visit_time: Optional[str] = None, cycle_id: Optional[str] = None,
    scope_hash: str, request_hash: str, now: Optional[datetime.datetime] = None,
    idempotency_key: Optional[str] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_SCHEDULE: current RECEIVED/IN_PROGRESS cycle 에 방문일/시각을 기록한다(상태 불변)."""
    now = now or now_utc_naive()
    date_str = _require_iso_date(visit_date, field="방문일")
    time_str = _optional_visit_time(visit_time)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED, AS_IN_PROGRESS))
        status = cycle_status(cycle)
        _append_transition(cycle, command="AS_SCHEDULE", from_status=status, to_status=status,
                            payload={"visit_date": date_str, "visit_time": time_str},
                            actor_user_id=actor_user_id, now=now)
        _apply_visit_projection(sd, order, date_str, time_str)
        return {"command": "AS_SCHEDULE", "cycle_id": cycle.get("cycle_id"),
                "visit_date": date_str, "visit_time": time_str}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_SCHEDULE,
        event_type="AS_SCHEDULED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )


def unschedule_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_UNSCHEDULE: current cycle 방문 날짜/시각을 명시적 transition 으로 clear 한다(상태 불변)."""
    now = now or now_utc_naive()
    reason_str = _require_text(reason, field="사유", min_len=1, max_len=_MAX_REASON)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED, AS_IN_PROGRESS))
        status = cycle_status(cycle)
        _append_transition(cycle, command="AS_UNSCHEDULE", from_status=status, to_status=status,
                            payload={"visit_date": None, "visit_time": None, "reason": reason_str},
                            actor_user_id=actor_user_id, now=now)
        _apply_visit_projection(sd, order, None, None)
        return {"command": "AS_UNSCHEDULE", "cycle_id": cycle.get("cycle_id"), "reason": reason_str}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_UNSCHEDULE,
        event_type="AS_UNSCHEDULED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )


def start_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str, description: str,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    expected_version: Optional[int] = None,
) -> MutationResult:
    """AS_START: current RECEIVED cycle 을 IN_PROGRESS 로 전이한다(사유/설명 기록).

    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    now = now or now_utc_naive()
    reason_str = _require_text(reason, field="사유", min_len=1, max_len=_MAX_REASON)
    desc_str = _require_text(description, field="설명", min_len=1, max_len=_MAX_DESCRIPTION)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED,))
        _append_transition(cycle, command="AS_START", from_status=AS_RECEIVED,
                            to_status=AS_IN_PROGRESS,
                            payload={"reason": reason_str, "description": desc_str},
                            actor_user_id=actor_user_id, now=now)
        return {"command": "AS_START", "cycle_id": cycle.get("cycle_id"), "to": AS_IN_PROGRESS}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_START,
        expected_version=expected_version,
        event_type="AS_STARTED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
    )


def complete_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, note: str = "",
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    completed_date: Optional[str] = None, allow_from: Any = (AS_IN_PROGRESS,),
    expected_version: Optional[int] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_COMPLETE: current cycle 을 COMPLETED 로 종결한다(완료 메모·완료일).

    ``allow_from`` 은 종결을 허용하는 출발 상태다. 기본값은 ``/as/complete`` 라우트 계약인
    IN_PROGRESS 전용이고, AS 대시보드 완료 버튼(``field_update`` as_completed_date 브리지)은
    RECEIVED cycle 을 곧바로 종결하는 실제 동선이라 ``(RECEIVED, IN_PROGRESS)`` 를 넘긴다.
    ``completed_date`` 는 사용자가 고른 완료일(``YYYY-MM-DD``); 생략하면 오늘(KST)이다.
    완료일과 그 시점 비용(``as_billing``) 판정은 cycle 스냅샷으로 봉인한다.
    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    now = now or now_utc_naive()
    note_str = _require_text(note, field="완료 메모", min_len=0, max_len=_MAX_NOTE)
    done_date = _require_iso_date(completed_date, field="완료일") if completed_date else None

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=allow_from)
        done = done_date or _today_str()
        _append_transition(cycle, command="AS_COMPLETE", from_status=cycle_status(cycle),
                            to_status=AS_COMPLETED,
                            payload={"note": note_str, "completed_date": done},
                            actor_user_id=actor_user_id, now=now)
        # 완료일·비용 판정을 cycle 에 봉인한다 — 컬럼 1칸(as_completed_date)과 1슬롯
        # (shipment.as_billing)은 다음 건이 열리면 덮여 지난 건 복원이 불가능하다.
        cycle["completed_date"] = done
        _seal_billing_snapshot(sd, cycle)
        seal_assignees(sd, cycle, at=now.isoformat(), by_id=actor_user_id, by=_user_name(session, actor_user_id))
        order.as_completed_date = done
        return {"command": "AS_COMPLETE", "cycle_id": cycle.get("cycle_id"), "to": AS_COMPLETED}

    result = _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_COMPLETE,
        expected_version=expected_version,
        event_type="AS_COMPLETED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )
    if not result.replayed:
        close_cs_left_after_as(session, order_id=order_id, actor_user_id=actor_user_id)
    return result


#: AS 가 끝나 옛 CS 주문을 완료로 넘길 때 진행 기록 글.
AS_CLOSE_CS_NOTE = "AS 완료 -> 최종 완료(CS 단계 정리)"


def close_cs_left_after_as(session: Session, *, order_id: int, actor_user_id: int) -> bool:
    """AS 가 끝났는데 본 흐름이 CS 에 남은 주문을 완료로 넘긴다(2026-12-14 질문 창 답 "AS가 끝나면 넘김").

    CS 단계가 없어진 뒤에도 옛 규칙으로 CS 에 남은 주문 정리용이다. 시공 단계 주문은 건드리지 않는다(시공이 안
    끝났다). 보류 중이면 넘기지 않는다. 같은 거래(커밋은 호출자 몫)에서 CS 완료와 같은 차수 닫기 · 기록을 남긴다.

    Args:
        session: AS 완료와 같은 세션.
        order_id: 대상 주문.
        actor_user_id: AS 를 끝낸 사람.

    Returns:
        완료로 넘겼으면 True.
    """
    order = session.get(Order, order_id)
    if order is None or read_main_stage(order) != "CS":
        return False
    actor = session.get(User, actor_user_id) if actor_user_id is not None else None
    return close_main_flow(session, order, actor_user=actor, actor_user_id=actor_user_id, note=AS_CLOSE_CS_NOTE)


def reopen_as_cycle(
    session: Session, *, order_id: int, actor_user_id: int, reason: str,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    expected_version: Optional[int] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """AS_REOPEN: 오완료된 current COMPLETED cycle 을 **같은 cycle** 로 RECEIVED 로 되돌린다.

    ``expected_version`` 은 If-Match(mutation_version) 낙관 잠금이다(불일치면 409).
    """
    now = now or now_utc_naive()
    reason_str = _require_text(reason, field="사유", min_len=1, max_len=_MAX_REASON)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_COMPLETED,))
        _append_transition(cycle, command="AS_REOPEN", from_status=AS_COMPLETED,
                            to_status=AS_RECEIVED, payload={"reason": reason_str},
                            actor_user_id=actor_user_id, now=now)
        # 다시 진행 중인 건이므로 완료일 스냅샷도 걷는다(남기면 "완료된 지난 건"으로 읽힌다).
        # 비용 스냅샷도 같은 근거로 걷는다 — 그 건의 **최종** 판정이 다시 미정으로 돌아간
        # 것이므로, 남기면 _seal_billing_snapshot 이 조기반환해 재완료 뒤에도 첫 완료
        # 시점 값에 영구히 고정된다(재완료 사이의 판정 변경이 통째로 사라짐).
        cycle.pop("completed_date", None)
        cycle.pop("installer_done_log_id", None)  # 기사 완료 표시도 함께 푼다(as_installer_done)
        cycle.pop("billing_snapshot", None)
        cycle.pop("no_visit", None)  # 방문 없이 종료 표식도 푼다 — 남기면 다시 연 건이 시공비에서 계속 빠진다
        order.as_completed_date = None
        return {"command": "AS_REOPEN", "cycle_id": cycle.get("cycle_id"), "to": AS_RECEIVED}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_REOPEN,
        expected_version=expected_version,
        event_type="AS_REOPENED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
        sd_hook=sd_hook, legacy_bridge=legacy_bridge,
    )


def clear_as_completed_date(
    session: Session, *, order_id: int, actor_user_id: int,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
    sd_hook: Optional[Callable[[Dict[str, Any]], None]] = None,
    legacy_bridge: bool = False,
) -> MutationResult:
    """열린 RECEIVED/IN_PROGRESS cycle 에 남은 ``as_completed_date`` 만 제거한다(상태 불변).

    reopen 은 COMPLETED→RECEIVED 전이라, 이미 접수 상태인데 완료일만 남은 드리프트를
    고치지 못한다. AS 대시보드 완료일 삭제가 그 드리프트에서 409 가 되지 않게 한다.
    """
    now = now or now_utc_naive()

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=(AS_RECEIVED, AS_IN_PROGRESS))
        order.as_completed_date = None
        return {"command": "AS_CLEAR_COMPLETED_DATE", "cycle_id": cycle.get("cycle_id"),
                "to": cycle_status(cycle)}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id,
        policy_id=POLICY_AS_CLEAR_COMPLETED_DATE, event_type="AS_COMPLETED_DATE_CLEARED",
        apply=_apply, scope_hash=scope_hash, request_hash=request_hash,
        idempotency_key=idempotency_key, now=now, sd_hook=sd_hook,
        legacy_bridge=legacy_bridge,
    )


def set_as_classification(
    session: Session, *, order_id: int, actor_user_id: int, field: str, value: bool,
    cycle_id: Optional[str] = None, scope_hash: str, request_hash: str,
    now: Optional[datetime.datetime] = None, idempotency_key: Optional[str] = None,
) -> MutationResult:
    """SET_AS_CLASSIFICATION: current cycle 분류 플래그를 토글한다(main·lifecycle status·방문 불변).

    ``field`` 는 ``as_pending|as_blueprint|sales_delivery``, ``value`` 는 boolean. cycle
    classification + shipment read projection(filter tab)만 갱신하고 상태/방문/main 은 불변이다.
    """
    now = now or now_utc_naive()
    if field not in CLASSIFICATION_FIELDS:
        raise ASCycleError(f"허용되지 않은 분류 필드입니다: {field}")
    flag = bool(value)

    def _apply(sd: Dict[str, Any], order: Order) -> Dict[str, Any]:
        cycle = _require_open_cycle(sd, cycle_id, allow=AS_VALUES)
        status = cycle_status(cycle)
        classification = cycle.get("classification")
        if not isinstance(classification, dict):
            classification = {f: False for f in CLASSIFICATION_FIELDS}
        classification[field] = flag
        cycle["classification"] = classification
        _append_transition(cycle, command="SET_AS_CLASSIFICATION", from_status=status,
                            to_status=status, payload={"field": field, "value": flag},
                            actor_user_id=actor_user_id, now=now)
        _apply_classification_projection(sd, cycle)
        return {"command": "SET_AS_CLASSIFICATION", "cycle_id": cycle.get("cycle_id"),
                "field": field, "value": flag}

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_CLASSIFICATION,
        event_type="AS_CLASSIFICATION_CHANGED", apply=_apply, scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now,
    )


# --------------------------------------------------------------------------- #
# projection / lookup 보조
# --------------------------------------------------------------------------- #
def _require_open_cycle(
    sd: Dict[str, Any], cycle_id: Optional[str], *, allow: Any
) -> Dict[str, Any]:
    """current cycle 을 돌려주되, 지정 cycle_id 불일치나 허용 상태 밖이면 거부(409)."""
    cycle = current_cycle(sd)
    if cycle is None:
        raise ASCycleError("현재 진행 중인 AS cycle 이 없습니다.")
    if cycle_id is not None and str(cycle.get("cycle_id")) != str(cycle_id):
        raise ASCycleError("현재 AS cycle 과 일치하지 않습니다.")
    if cycle_status(cycle) not in allow:
        raise ASCycleError(
            f"현재 AS 상태({cycle_status(cycle)})에서 수행할 수 없는 작업입니다."
        )
    return cycle


def _apply_visit_projection(
    sd: Dict[str, Any], order: Order, visit_date: Optional[str], visit_time: Optional[str]
) -> None:
    """방문 날짜/시각을 legacy read projection(schedule.as_visit)으로 투영한다.

    ``as_visit_date`` 는 mapped 컬럼이 아니라 ``schedule.as_visit.date`` JSON 이 canonical
    이므로 그곳만 갱신한다(unschedule 은 None 으로 clear).
    """
    schedule = sd.setdefault("schedule", {})
    as_visit = schedule.get("as_visit")
    if not isinstance(as_visit, dict):
        as_visit = {}
    as_visit["date"] = visit_date
    as_visit["time"] = visit_time
    as_visit["type"] = "AS"
    schedule["as_visit"] = as_visit


def _apply_classification_projection(sd: Dict[str, Any], cycle: Dict[str, Any]) -> None:
    """cycle classification 을 shipment read projection(filter tab)으로 투영한다."""
    shipment = sd.setdefault("shipment", {})
    classification = cycle.get("classification") or {}
    for field in CLASSIFICATION_FIELDS:
        shipment[field] = bool(classification.get(field))


def _text_or_none(value: Any) -> Optional[str]:
    """JSON 에 남길 평면 칸 값 — 빈 값은 None, 그 밖은 글자."""
    text = str(value).strip() if value is not None else ""
    return text or None


def _user_name(session: Session, user_id: Optional[int]) -> str:
    """사람 이름(없으면 빈 글) — 차수에 접수한 사람 이름을 봉인할 때 쓴다."""
    if not user_id:
        return ""
    user = session.get(User, user_id)
    return str(getattr(user, "name", "") or "")


def _pre_register_sd_values(sd: Dict[str, Any]) -> Dict[str, Any]:
    """새 건 접수가 덮기 전의 주문당 한 칸 값(비용 판정 · 전달 배정) — 접수 취소가 이 값으로 되돌린다.

    부수 기록이 비용 판정을 다시 심고 다음 접수가 옛 전달 배정을 물려받으므로, 건을 발급한 직후에 남긴다.
    """
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    billing = shipment.get("as_billing")
    return {
        "as_billing": copy.deepcopy(billing) if isinstance(billing, dict) else None,
        "sales_delivery": {k: copy.deepcopy(shipment[k]) for k in SALES_DELIVERY_KEYS if k in shipment},
    }


def _today_str() -> str:
    """오늘(KST) ``YYYY-MM-DD`` 문자열. get_today_kst 는 date 반환(.date() 금지)."""
    from foms.services.erp_display import get_today_kst

    return get_today_kst().strftime("%Y-%m-%d")


__all__ = [
    "ASCycleError",
    "LEGACY_BRIDGE_ORIGIN",
    "AS_NONE",
    "AS_RECEIVED",
    "AS_IN_PROGRESS",
    "AS_COMPLETED",
    "CLASSIFICATION_FIELDS",
    "current_cycle",
    "cycle_status",
    "project_current_as_cycle",
    "register_as_cycle",
    "register_first_assignees",
    "register_workers_plan",
    "schedule_as_cycle",
    "unschedule_as_cycle",
    "start_as_cycle",
    "complete_as_cycle",
    "reopen_as_cycle",
    "clear_as_completed_date",
    "PRE_REGISTER_KEY",
    "SALES_DELIVERY_KEYS",
    "restore_status_after_as_cancel",
    "resync_completed_cycle_billing",
    "set_as_classification",
]
