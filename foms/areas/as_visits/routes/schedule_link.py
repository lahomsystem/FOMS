"""AS 방문을 다른 주문의 시공 일정에 잇고 떼는 주소."""

import logging
from typing import Any, Dict, Optional

from flask import jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _as_error_response, _load_active_order, _run_sd_mutation
from foms.areas.as_visits.routes.schedule_link_plan import (
    _LINK_ERROR_TEXT,
    _SCHEDULE_LINK_ACTION_LABELS,
    _apply_schedule_link,
    _link_response_for_order,
    _plan_schedule_link,
    _safe_int,
    _schedule_link_payload,
)
from foms.areas.as_visits.schemas.policies import POLICY_AS_SCHEDULE_LINK
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.areas.as_visits.service.schedule_link import SOURCE_SHIPMENT, read_as_visit_date
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required
from foms.services.shipment.as_recommendation import ASRecommendationError
from foms.services.shipment.as_recommendation_commit import (
    apply_as_recommendation_and_commit,
    cancel_or_detach_as_recommendation_and_commit,
    detach_as_recommendation_and_commit,
    has_as_recommendation_snapshot,
)
from models import Order

logger = logging.getLogger("foms.api.cs.as_orders")


def _schedule_link_via_shipment_apply(db: Session, order: Order, ref_id: int, ref_date: str,
                                      data: Dict[str, Any], user_id: Any,
                                      previous: Optional[Dict[str, Any]] = None):
    """AS 탭 [매칭] — 출고 [넣기]와 같은 서비스로 방문일 · 담당 · 연결 기록을 한 번에 쓴다.

    기존 AS 방문일이 기준 시공일과 다르면 409 + ``code='AS_VISIT_CONFLICT'`` 로 돌려준다 —
    화면이 확인을 받은 뒤 ``force=true`` 로 다시 보낸다.
    """
    try:
        apply_as_recommendation_and_commit(
            db, shipment_order_id=ref_id, as_order_id=order.id, actor_user_id=user_id,
            force=bool(data.get("force")), source_screen="as_dashboard_schedule_link",
            system_log_text=f"기준 일정 매칭: 주문 #{ref_id} ({ref_date})",
            audit_label="AS 탭 기준 일정 매칭", cache_reason="api_as_schedule_link",
        )
    except ASRecommendationError as err:
        body: Dict[str, Any] = {
            "success": False, "code": err.error_code,
            "message": _LINK_ERROR_TEXT.get(err.error_code, str(err)),
        }
        if err.error_code == "AS_VISIT_CONFLICT":
            body["existing_visit_date"] = read_as_visit_date(order.structured_data)
            body["ref_date"] = ref_date
            body["message"] = "이미 다른 방문일이 있습니다. 기준 일정으로 바꿀지 확인이 필요합니다."
        return jsonify(body), err.status_code
    except Exception as exc:  # noqa: BLE001
        logger.warning("[AS-LINK] 기준 일정 매칭 실패 as=%s ship=%s", order.id, ref_id, exc_info=True)
        return _as_error_response(db, exc)
    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id, note=_SCHEDULE_LINK_ACTION_LABELS["link"],
              extra={"link_action": "link", "ref_order_id": ref_id, "ref_date": ref_date})
    db.commit()
    _detach_previous_shipment_link(db, order, previous, ref_id, user_id)
    return jsonify(_link_response_for_order(order, action="link"))


def _detach_previous_shipment_link(db: Session, order: Order, previous: Optional[Dict[str, Any]],
                                   new_ref_id: int, user_id: Any) -> None:
    """다른 시공 주문으로 매칭을 옮겼으면 옛 출고 주문에 남은 넣기 기록만 지운다(방문일 · 담당은 새 매칭 그대로).

    새 매칭이 이미 커밋된 뒤라 실패해도 응답은 성공이다 — 옛 기록은 출고 화면 [취소] 단추로도 지울 수 있다.
    """
    old_ref = _safe_int((previous or {}).get("ref_order_id"))
    if not old_ref or old_ref == int(new_ref_id) or (previous or {}).get("source") != SOURCE_SHIPMENT:
        return
    old_ship = db.get(Order, old_ref)
    if old_ship is None or not has_as_recommendation_snapshot(old_ship, order.id):
        return
    try:
        detach_as_recommendation_and_commit(
            db, shipment_order_id=old_ref, as_order_id=order.id, actor_user_id=user_id,
            audit_label="AS 탭 기준 일정 옮김 — 옛 출고 기록 지움",
        )
    except Exception:  # noqa: BLE001
        db.rollback()
        logger.exception("[AS-LINK] 옛 출고 넣기 기록 지우기 실패 as=%s ship=%s", order.id, old_ref)


def _schedule_unlink_link_only(db: Session, order: Order, data: Dict[str, Any], user_id: Any):
    """링크만 지운다(방문일 · 담당은 그대로). 출고 snapshot 이 없는 옛 가까운 일정 연결이 쓴다."""
    captured: Dict[str, Any] = {}
    try:
        _run_sd_mutation(
            db, order_id=order.id, actor_user_id=user_id,
            policy_id=POLICY_AS_SCHEDULE_LINK, command_id="AS_SCHEDULE_LINK", body=data,
            apply=lambda sd, _order: captured.update(_apply_schedule_link(
                sd, action="unlink", ref_date=None)),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("[AS-LINK] 연결만 해제 실패 as=%s", order.id, exc_info=True)
        return _as_error_response(db, exc)
    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id, note=_SCHEDULE_LINK_ACTION_LABELS["unlink"],
              extra={"link_action": "unlink", "ref_order_id": None, "ref_date": None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_schedule_link", record_only=True)
    payload = _schedule_link_payload(
        action="unlink", link=captured["link"], cleared=captured["cleared"],
        ref_date=None, as_visit_date=captured["as_visit_date"])
    payload["restored"] = False
    return jsonify(payload)


def _schedule_unlink(db: Session, order: Order, existing: Dict[str, Any], data: Dict[str, Any],
                     user_id: Any):
    """[연결 해제] — 출고 [넣기]로 만든 연결이면 출고 [취소]와 같은 서비스로 방문일 · 담당을 되돌린다.

    * 출고 snapshot 이 있으면 :func:`cancel_or_detach_as_recommendation_and_commit` (방문일 · 담당 복원 + 연결 해제).
    * 그 뒤 손으로 방문일 · 담당을 바꿨으면(409) 방문일은 두고 연결만 풀며 안내 문구를 돌려준다.
    * 옛 가까운 일정 연결(snapshot 없음)은 지금처럼 연결만 푼다.
    """
    ref_id = _safe_int(existing.get("ref_order_id"))
    ship = db.get(Order, ref_id) if ref_id else None
    if (ship is None or existing.get("source") != SOURCE_SHIPMENT
            or not has_as_recommendation_snapshot(ship, order.id)):
        return _schedule_unlink_link_only(db, order, data, user_id)
    try:
        result = cancel_or_detach_as_recommendation_and_commit(
            db, shipment_order_id=ref_id, as_order_id=order.id, actor_user_id=user_id,
            system_log_text="기준 일정 매칭 해제 (방문일 · 담당을 매칭 전으로 되돌림)",
            audit_label="AS 탭 기준 일정 매칭 해제", cache_reason="api_as_schedule_link",
            detach_system_log_text="기준 일정 매칭 해제 (방문일 · 담당은 그대로 둠)",
        )
    except ASRecommendationError as err:
        return jsonify({"success": False, "code": err.error_code, "message": str(err)}), err.status_code
    except Exception as exc:  # noqa: BLE001
        logger.warning("[AS-LINK] 매칭 해제 실패 as=%s ship=%s", order.id, ref_id, exc_info=True)
        return _as_error_response(db, exc)
    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id, note=_SCHEDULE_LINK_ACTION_LABELS["unlink"],
              extra={"link_action": "unlink", "ref_order_id": ref_id, "ref_date": None})
    db.commit()
    if not result["restored"]:
        return jsonify(_link_response_for_order(
            order, action="unlink", restored=False, message=result["message"]))
    payload = _link_response_for_order(order, action="unlink", restored=True)
    payload["cleared"] = True
    return jsonify(payload)


@login_required
@erp_edit_required
def api_as_schedule_link(order_id: int):
    """AS 기준 일정 링크 쓰기. body ``{action, ref_order_id?, force?}``.

    기준일(D0)은 서버가 기준 주문에서 다시 읽는다 — 클라이언트 ``ref_date`` 는 참고도
    하지 않는다(스펙 §6, stale 방지).

    * ``link``: 출고 탭 [넣기]와 같은 길(:func:`apply_as_recommendation_and_commit`) — 기준 시공일을
      방문일로, 기준 주문의 시공자를 담당으로 쓰고 출고 쪽에 추천 기록을 남긴다. 기존 방문일이 다르면
      409 ``AS_VISIT_CONFLICT``, ``force=true`` 로 덮는다.
    * ``unlink``: 출고 [넣기]로 만든 연결이면 [취소]와 같은 길로 방문일 · 담당을 되돌린다. 수동 변경이
      있으면 연결만 풀고 ``message`` 로 알린다. 옛 가까운 일정 연결은 연결만 푼다.

    Args:
        order_id: 대상 AS 주문 PK.

    Returns:
        200 ``{'success', 'link', 'drift'}`` (unlink 는 ``'cleared'``, ``'restored'``, 선택 ``'message'``) /
        400 검증 실패 / 404 기준 주문 없음·삭제됨 / 409 링크 없음·무결성·방문일 충돌.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    plan, plan_err = _plan_schedule_link(db, order, data)
    if plan_err:
        return plan_err
    action, ref_id, ref_date, existing = plan
    user_id = session.get("user_id")
    if action == "link":
        return _schedule_link_via_shipment_apply(db, order, ref_id, ref_date, data, user_id,
                                                previous=dict(existing) if existing else None)
    if action == "unlink":
        if existing is None:
            # 멱등: 이미 해제된 링크의 재요청에 REV bump·receipt·system 로그를 남기지 않는다
            # (as/log delete 선례 — 무변경에 mutation 을 돌리지 않는다).
            return jsonify(_schedule_link_payload(
                action=action, link=None, cleared=False, ref_date=None,
                as_visit_date=read_as_visit_date(order.structured_data)))
        return _schedule_unlink(db, order, existing, data, user_id)
    captured: Dict[str, Any] = {}
    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id,
            policy_id=POLICY_AS_SCHEDULE_LINK, command_id="AS_SCHEDULE_LINK", body=data,
            apply=lambda sd, _order: captured.update(_apply_schedule_link(
                sd, action=action, ref_date=ref_date)),
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id,
              note=_SCHEDULE_LINK_ACTION_LABELS[action],
              extra={"link_action": action, "ref_order_id": ref_id, "ref_date": ref_date})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_schedule_link", record_only=True)
    return jsonify(_schedule_link_payload(
        action=action, link=captured["link"], cleared=captured["cleared"],
        ref_date=ref_date, as_visit_date=captured["as_visit_date"]))
