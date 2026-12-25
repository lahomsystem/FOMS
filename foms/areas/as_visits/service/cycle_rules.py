"""AS 한 건의 기록 틀과 값 검사, 정책 이름."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from foms.areas.as_visits.service.status import current_cycle, cycle_status
from foms.services.erp_display import get_today_kst
from foms.services.orders.as_cycle_service import ASCycleError
from foms.services.orders.sales_delivery_link import (
    LINK_PATH as _SALES_DELIVERY_LINK_PATH,
    METHOD_KEY as _SALES_DELIVERY_METHOD_KEY,
    PARCEL_KEY as _SALES_DELIVERY_PARCEL_KEY,
)
from models import Order, User

# classification 필드. shipment read projection + filter tab.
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
POLICY_AS_CANCEL = "STATE_AS_CANCEL"

# 레거시로 workflow.stage 에 박힌 AS overlay. 본공정이 이미 오염된 주문만 overlay 와
# 동기화하고, CS/COMPLETED 같은 깨끗한 main 은 건드리지 않는다(STATE-AS-01).
_AS_STAGE_OVERLAY = frozenset({"AS_RECEIVED", "AS", "AS_COMPLETED"})

#: 새 건 접수가 덮기 전 값을 남기는 자리(cycle 아래). 접수 취소가 이 값으로 되돌린다.
PRE_REGISTER_KEY = "pre_register"

#: 전달 배정 칸(shipment 아래, 주문당 한 칸) — 접수 전 값을 통째로 남긴다.
SALES_DELIVERY_KEYS = (_SALES_DELIVERY_LINK_PATH[-1], _SALES_DELIVERY_METHOD_KEY, _SALES_DELIVERY_PARCEL_KEY)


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

    return get_today_kst().strftime("%Y-%m-%d")
