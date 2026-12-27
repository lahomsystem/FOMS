"""AS 를 새로 접수한다(새 건 열기 · 앞 방문 지우기 · 시공자 정리)."""

from __future__ import annotations

import copy
import datetime
import uuid
from typing import Any, Callable, Dict, List, NamedTuple, Optional

from sqlalchemy.orm import Session

from foms.areas.as_visits.service.assignees import OPENED_BY_NAME_KEY, VIA_REGISTER, append_assignee, seal_assignees
from foms.areas.as_visits.service.cycle_rules import (
    CLASSIFICATION_FIELDS,
    POLICY_AS_REGISTER,
    PRE_REGISTER_KEY,
    _MAX_CONTENT,
    _append_transition,
    _apply_classification_projection,
    _apply_visit_projection,
    _lifecycle,
    _pre_register_sd_values,
    _require_iso_date,
    _require_text,
    _text_or_none,
    _today_str,
    _user_name,
)
from foms.areas.as_visits.service.cycle_run import _run_as_command, _seal_billing_snapshot
from foms.areas.as_visits.service.schedule_link import clear_link, read_link
from foms.areas.as_visits.service.status import AS_IN_PROGRESS, AS_NONE, AS_RECEIVED, current_cycle, cycle_status
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_cycle_service import ASCycleError
from foms.services.orders.revision import MutationResult
from foms.services.orders.schedule_row_kind import (
    BEFORE_PRODUCTION_STAGE_CODES,
    MAIN_FLOW_OPEN_STAGE_CODES,
    is_main_flow_open,
)
from foms.services.shipment.item_workers import ITEM_WORKERS_KEY, clean_names, pop_item_workers
from foms.services.shipment.main_installers import WROTE_MAIN_KEY, remember_main
from models import Order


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
    # 직전 차수가 맡았던 기사를 접수가 시공자 칸을 덮기 전에 굳힌다.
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
    직전 건의 방문일이 그대로 남아 AS 대시보드가 새 건을 "이미 방문 잡힌 건"으로 보여줬다.
    지운 방문일을 가리키던 ``schedule_link`` 도 함께 해제한다 — 남기면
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


#: 새 AS 건 접수가 시공자 칸을 그대로 두는 단계 = 시공이 아직 남은 주문. 만들기 전(도면 · 고객컨펌) +
#: 본 흐름 열림(생산 · 시공). 접수 · 실측 단계는 여기에 들지 않아 비운다.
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
            접수 바로 앞에서 시공을 끝내 완료로 닫으므로(``construction_finish_service``) 여기서는 단계가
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

    사무실 접수 창에서 AS 기사를 골랐으면(``names``) 칸을 비우는 대신 그 이름을 넣는다. 안 골랐으면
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
    """새 AS 건 접수가 차수 첫 맡은 기사로 적을 이름(없으면 빈 목록).

    사무실 접수 창에서 고른 이름 — 지금 시공자 칸과 같은 이름이어도 적는다(홍길동 시공 뒤 첫 AS 를 홍길동에게 맡긴 건
    "최초 홍길동 › AS 홍길동"). 시공팀 현장 접수(``keep`` — 닫고 접수)는 그 시공자 칸 이름. 시공이 아직 남은 단계면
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
    # AS 줄의 시공자 칸은 비워서 시작한다 — AS 는 원래 시공자가 갈 수도, 다른 시공자나 AS 기사가 갈 수도 있다.
    # 비우기 전 값은 prior 에 남겨 접수 취소가 되돌린다.
    planned = register_workers_plan(order, shipment, keep=keep, names=names)
    first = register_first_assignees(order, shipment, keep=keep, names=names)
    before = copy.deepcopy(shipment.get("construction_workers"))
    items_now = shipment.get(ITEM_WORKERS_KEY)
    items_before = copy.deepcopy(items_now) if isinstance(items_now, dict) else None
    if planned is not None:
        prior["construction_workers"] = {"before": before, "after": copy.deepcopy(planned)}
        shipment["construction_workers"] = copy.deepcopy(planned)
        # 품목마다 나눈 주문이면 품목 칸도 같이 비우고 이전 값을 남긴다(접수 취소가 둘 다 되돌린다).
        items_before = pop_item_workers(shipment)
        if items_before is not None:
            prior[ITEM_WORKERS_KEY] = {"before": items_before, "after": None}
    # 본 시공자 칸 — 처음 적을 때만, 접수 날(KST — 이 날 뒤 시공일은 다시 시공이라 지금 칸을 읽는다)과 함께 적는다.
    # 칸을 바꿀 때뿐 아니라 칸은 그대로인데 AS 기사가 정해진 접수(같은 이름을 고름 · 시공팀 현장 접수)도 적는다.
    if (planned is not None or first) and remember_main(shipment, before, items_before, cycle.get("received_date")):
        prior[WROTE_MAIN_KEY] = True
    if first:  # 이 차수의 첫 맡은 기사
        append_assignee(cycle, first, at=now.isoformat(), by_id=actor_user_id,
                        by=str(cycle.get(OPENED_BY_NAME_KEY) or ""), via=VIA_REGISTER)


class _Asked(NamedTuple):
    """검사를 마친 접수 한 건."""

    content: str
    shipping: Optional[str]
    received_date: Optional[str]
    recurrence: bool
    worker_names: Any
    keep_workers: bool
    source_screen: Optional[str]
    actor_user_id: int
    now: datetime.datetime


def _remember_order_values(cycle: Dict[str, Any], order: Order) -> Dict[str, Any]:
    """접수가 덮을 주문 칸의 값을 건에 적어 두고 그 묶음을 돌려준다. 잘못 접수했을 때 접수 취소가 이 값으로 되돌린다."""
    prior = cycle.setdefault(PRE_REGISTER_KEY, {})
    prior.update(
        status=_text_or_none(order.status), as_axis_status=_text_or_none(order.as_axis_status),
        as_received_date=_text_or_none(order.as_received_date),
        as_completed_date=_text_or_none(order.as_completed_date),
    )
    return prior


def _put_new_case(sd: Dict[str, Any], order: Order, asked: _Asked) -> Dict[str, Any]:
    """방금 연 건을 주문 칸에 옮겨 적고 답을 만든다. 부수 기록까지 끝난 뒤에 부른다."""
    cycle = current_cycle(sd)
    if cycle is None:  # 접수가 늘 먼저 건을 연다 — 그러지 못했을 때를 막는다
        raise ASCycleError("AS cycle 발급에 실패했습니다.")
    shipment = sd.setdefault("shipment", {})
    prior = _remember_order_values(cycle, order)
    shipment["as_content"] = asked.content
    _apply_register_workers(order, shipment, cycle, prior, keep=asked.keep_workers, names=asked.worker_names,
                            now=asked.now, actor_user_id=asked.actor_user_id)
    _apply_classification_projection(sd, cycle)
    order.as_received_date = cycle.get("received_date")
    # 새 RECEIVED cycle 은 이전 완료일의 잔존을 허용하지 않는다. 남기면 AS 대시보드
    # 완료일 삭제가 reopen(COMPLETED 전용)으로 가 409 RECEIVED 가 된다.
    # (지난 건의 완료일은 그 cycle 의 completed_date 스냅샷에 봉인돼 있다.)
    order.as_completed_date = None
    # 새 건은 직전 건의 방문일·일정 링크를 물려받지 않는다. 부수 기록은 sd 만 받아 order 가 없으므로
    # 여기서 비운다 — 부수 기록까지 끝난 뒤라 되덮일 여지도 없다.
    if _clear_visit_for_new_cycle(sd, order):
        _stamp_visit_cleared(cycle)
    if asked.shipping:
        prior["shipping_scheduled_date"] = {
            "before": _text_or_none(order.shipping_scheduled_date), "after": asked.shipping}
        order.shipping_scheduled_date = asked.shipping
    return {"command": "AS_REGISTER", "cycle_id": cycle.get("cycle_id"), "to": AS_RECEIVED,
            "source_screen": asked.source_screen, "recurrence": bool(asked.recurrence)}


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

    열린 건이 있으면 중복 접수로 거부(409)한다. 본공정 단계는 건드리지 않고, 직전 건의 방문일과 일정 링크는
    비운다(:func:`_clear_visit_for_new_cycle`). 열린 건 재접수는 이 함수를 타지 않으므로 방문일이 남는다.

    Args:
        received_date: 접수일. 부르는 쪽이 한국 날짜로 정해 넘긴다.
        as_worker_names: 접수 창에서 고른 AS 기사 이름들. 규칙은 :func:`register_workers_plan`.
        recurrence: 같은 하자가 다시 났다는 표식.
        expected_version: 주문의 판 번호가 이것과 다르면 409 로 거절한다.
        sd_hook: 같은 저장에 남길 부수 기록. 새 건을 연 **뒤에** 불러야 기록에 새 건 번호가 찍힌다.
        keep_workers: :func:`clears_workers_on_register` 의 ``keep``.
    """
    now = now or now_utc_naive()
    content = _require_text(as_content, field="AS 내용", min_len=0, max_len=_MAX_CONTENT)
    shipping = _require_iso_date(shipping_scheduled_date, field="상차일") if shipping_scheduled_date else None
    asked = _Asked(content, shipping, received_date, recurrence, as_worker_names, keep_workers, source_screen,
                   actor_user_id, now)

    def _pre(sd: Dict[str, Any]) -> None:
        """건을 먼저 열고 부수 기록을 남긴다(부수 기록에 새 건 번호가 찍힌다)."""
        cycle = _issue_new_cycle(
            sd, content=content, shipping=shipping, received_date=received_date,
            recurrence=recurrence, actor_user_id=actor_user_id, now=now, actor_name=_user_name(session, actor_user_id),
        )
        # 부수 기록(sd_hook)이 비용 판정을 다시 심기 전에 주문당 한 칸 값들을 남긴다.
        cycle[PRE_REGISTER_KEY] = _pre_register_sd_values(sd)
        if sd_hook is not None:
            sd_hook(sd)

    return _run_as_command(
        session, order_id=order_id, actor_user_id=actor_user_id, policy_id=POLICY_AS_REGISTER,
        expected_version=expected_version, event_type="AS_REGISTERED",
        apply=lambda sd, order: _put_new_case(sd, order, asked), scope_hash=scope_hash,
        request_hash=request_hash, idempotency_key=idempotency_key, now=now, sd_hook=_pre,
    )
