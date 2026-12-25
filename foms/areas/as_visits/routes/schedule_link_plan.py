"""AS 방문을 이을 주문을 찾고 어떻게 이을지 정한다."""

from typing import Any, Dict, Optional

from flask import g, jsonify
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _load_active_order
from foms.areas.as_visits.service.log import append_system_log
from foms.areas.as_visits.service.schedule_link import (
    ack_link,
    clear_link,
    evaluate_drift,
    read_as_visit_date,
    read_link,
    relink,
)
from foms.services.orders.structured_put_guards import can_read_ref_order
from models import Order

# --------------------------------------------------------------------------- #
# AS 기준 일정 매칭 링크(schedule_link) — 매칭 / 재적용 / 무시 / 해제
# --------------------------------------------------------------------------- #
# 스펙: docs/specs/2026-07-30-as-schedule-link-drift-design.md §3·§4·§6.
# 판정·스키마는 순수 서비스(foms/services/orders/as_schedule_link.py)가 SSOT 고,
# 여기서는 검증·기준 주문 재조회·mutation 배선만 한다.
_SCHEDULE_LINK_ACTIONS = ("link", "relink", "ack", "unlink")

_SCHEDULE_LINK_ACTION_LABELS = {
    "link": "매칭", "relink": "재적용", "ack": "무시", "unlink": "해제",
}


def _ref_construction_date(ref: Order) -> str:
    """기준 주문의 **현재** 시공일(Ds). ``erp_construction_date`` 우선, 없으면 ``scheduled_date``.

    Args:
        ref: 기준 주문(활성 확인 완료).

    Returns:
        비어 있지 않은 날짜 문자열.

    Raises:
        ValueError: 두 값 모두 비어 있을 때 — 비교 기준선(D0)이 없으면 드리프트 판정
            자체가 성립하지 않으므로 링크를 만들지 않는다(호출부에서 400).
    """
    for value in (ref.erp_construction_date, ref.scheduled_date):
        text = str(value or "").strip()
        if text:
            return text
    raise ValueError("기준 주문에 시공일이 없어 일정을 매칭할 수 없습니다.")


def _resolve_schedule_link_ref(db: Session, raw_ref_id: object, *, as_order_id: int):
    """기준 주문 id 를 검증·로드하고 서버 기준의 현재 시공일까지 확정한다.

    클라이언트가 보낸 ``ref_date`` 는 채택하지 않는다 — 모달을 열어둔 사이 기준 주문의
    시공일이 바뀌었을 수 있어(stale) 링크의 D0 가 처음부터 틀어진다(스펙 §6).

    Args:
        db: 요청 세션.
        raw_ref_id: 기준 주문 id 원본(요청 body 또는 기존 링크에서 온 값).
        as_order_id: 요청 대상 AS 주문 id(자기 자신 매칭 차단용).

    Returns:
        ``((ref_order_id, ref_date), None)`` 또는 ``(None, (응답, 상태코드))``.
    """
    try:
        ref_id = int(raw_ref_id)
    except (TypeError, ValueError):
        return None, (jsonify({"success": False, "message": "기준 주문 id가 필요합니다."}), 400)
    if ref_id == as_order_id:
        return None, (
            jsonify({"success": False, "message": "자기 자신을 기준으로 매칭할 수 없습니다."}), 400)
    ref, err = _load_active_order(db, ref_id)
    # 읽을 수 없는 주문(프리랜서의 남의 주문 등)은 없는 주문과 같은 답 — 시공일 · 존재가 새지 않는다(D27 검토 2).
    if err or not can_read_ref_order(db, getattr(g, "current_user", None), ref_id):
        return None, (jsonify({"success": False, "message": "기준 주문을 찾을 수 없습니다."}), 404)
    try:
        return (ref_id, _ref_construction_date(ref)), None
    except ValueError as ve:
        return None, (jsonify({"success": False, "message": str(ve)}), 400)


def _plan_schedule_link(db: Session, order: Order, data: Dict[str, Any]):
    """요청을 검증해 실행 계획을 확정한다(쓰기 전 단계 — 잠금 없이 판단 가능한 것만).

    Args:
        db: 요청 세션. order: 대상 AS 주문. data: 요청 body.

    Returns:
        ``((action, ref_order_id, ref_date, 기존 링크), None)`` 또는 ``(None, (응답, 상태코드))``.
        ``unlink`` 는 기준 주문을 조회하지 않으므로 ref 두 값이 None 이다.
    """
    action = str(data.get("action") or "").strip()
    if action not in _SCHEDULE_LINK_ACTIONS:
        return None, (jsonify({"success": False, "message": "지원하지 않는 action 입니다."}), 400)
    existing = read_link(order.structured_data or {})
    if action in ("relink", "ack") and existing is None:
        return None, (jsonify({"success": False, "message": "연결된 기준 일정이 없습니다."}), 409)
    if action == "unlink":
        return (action, None, None, existing), None
    raw_ref = data.get("ref_order_id") if action == "link" else existing.get("ref_order_id")
    resolved, err = _resolve_schedule_link_ref(db, raw_ref, as_order_id=order.id)
    if err:
        return None, err
    return (action, resolved[0], resolved[1], existing), None


def _apply_schedule_link(
    sd: Dict[str, Any], *, action: str, ref_date: Optional[str], unlink_log: str = "기준 일정 매칭 해제",
) -> Dict[str, Any]:
    """잠긴 sd 에 링크 액션(``relink``/``ack``/링크만 해제)을 적용한다(``_run_sd_mutation`` 의 apply 본체).

    ``link``(매칭)는 여기를 타지 않는다 — 출고 [넣기]와 같은 서비스
    (:func:`apply_as_recommendation_and_commit`)로 간다. ``unlink`` 만 AS 타임라인에 system 항목을
    남긴다 — ``relink``/``ack`` 은 날짜 자체를 바꾸지 않고(방문일 쓰기는 update_order_field 소관)
    노이즈만 늘린다.

    Args:
        sd: 잠긴 주문 structured_data 사본.
        action: ``relink``|``ack``|``unlink``.
        ref_date: 서버가 재조회한 기준 주문 현재 시공일(unlink 는 None).
        unlink_log: 링크만 해제할 때 타임라인에 남길 문구.

    Returns:
        ``{'link': 갱신된 링크 or None, 'cleared': bool, 'as_visit_date': str|None}``.

    Raises:
        ValueError: relink/ack 인데 잠근 뒤 링크가 사라진 경우(경쟁) → 호출부에서 409.
    """
    cleared = False
    if action == "relink":
        if not relink(sd, ref_date):
            raise ValueError("연결된 기준 일정이 없습니다.")
    elif action == "ack":
        if not ack_link(sd, ref_date):
            raise ValueError("연결된 기준 일정이 없습니다.")
    else:
        cleared = clear_link(sd)
        if cleared:
            append_system_log(sd, text=unlink_log)
    return {"link": read_link(sd), "cleared": cleared, "as_visit_date": read_as_visit_date(sd)}


def _schedule_link_payload(
    *, action: str, link: Optional[dict], cleared: bool, ref_date: Optional[str],
    as_visit_date: Optional[str],
) -> Dict[str, Any]:
    """성공 응답 조립 — 링크 + 방금 확정한 기준일 기준의 드리프트 판정.

    Args:
        action: 수행한 액션. link: 갱신 후 링크(없으면 None). cleared: unlink 성사 여부.
        ref_date: 기준 주문의 현재 시공일(Ds). as_visit_date: AS 현재 방문일(Da).

    Returns:
        ``{'success', 'link', 'drift'}`` (+ unlink 는 ``'cleared'``).
    """
    payload: Dict[str, Any] = {
        "success": True,
        "link": link,
        "drift": evaluate_drift(link, ref_current_date=ref_date,
                                as_visit_date=as_visit_date, ref_missing=False),
    }
    if action == "unlink":
        payload["cleared"] = cleared
    return payload


_LINK_ERROR_TEXT = {
    "INVALID_SHIPMENT": "AS 건이나 삭제된 주문은 기준 일정으로 매칭할 수 없습니다.",
    "NO_SHIP_DATE": "기준 주문에 시공일이 없어 일정을 매칭할 수 없습니다.",
    "NO_AS_CYCLE": "접수된 AS 가 없어 일정을 매칭할 수 없습니다.",
    "AS_COMPLETED": "완료된 AS 는 일정을 매칭할 수 없습니다.",
}


# 연결 해제 때 방문일 · 담당을 되돌릴 수 없는 사정(수동 변경 등) — 이때는 연결만 풀고 날짜는 그대로 둔다.
def _safe_int(value: object) -> Optional[int]:
    """느슨한 int 변환(실패 시 None)."""
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _link_response_for_order(order: Order, *, action: str, restored: Optional[bool] = None,
                             message: Optional[str] = None) -> Dict[str, Any]:
    """커밋 뒤 AS 주문의 현재 링크 · 방문일로 성공 응답을 만든다(기준일은 링크에 적힌 값)."""
    sd = order.structured_data or {}
    link = read_link(sd)
    payload = _schedule_link_payload(
        action=action, link=link, cleared=(link is None),
        ref_date=(link or {}).get("ref_date"), as_visit_date=read_as_visit_date(sd))
    if restored is not None:
        payload["restored"] = restored
    if message:
        payload["message"] = message
    return payload
