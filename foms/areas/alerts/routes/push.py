"""휴대폰 알림을 받겠다고 알리고, 시험해 보고, 상태를 묻는 주소."""

from __future__ import annotations

import os
from typing import Any, Optional, Tuple

from flask import current_app, g, jsonify, request

from foms.areas.alerts.queries.push import _latest_active_subscription, _unread_count
from foms.areas.alerts.routes.push_guard import (
    _current_user_id,
    _is_admin,
    _vapid_public_key,
    _web_push_enabled,
    push_write_guard,
    require_web_push_enabled,
)
from foms.areas.alerts.schemas.push_input import _apply_subscription_fields, _endpoint_hash, _validate_endpoint
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.jobs.queue import get_rq_runtime_status
from foms.services.notifications.push_sender import send_test_push, subscription_status_rows
from models import (
    NotificationDeliveryStatus,
    NotificationEvent,
    NotificationEventType,
    NotificationPushSubscription,
    NotificationUserState,
)


@require_web_push_enabled
@login_required
def vapid_public_key() -> Any:
    """VAPID 공개키 반환. 미설정 시 503(구독 진행 불가)."""
    key = _vapid_public_key()
    if not key:
        return jsonify(
            {"success": False, "data": None, "error": "vapid_not_configured"}
        ), 503
    return jsonify({"success": True, "data": {"public_key": key}})


@require_web_push_enabled
@login_required
@push_write_guard
def subscribe() -> Any:
    """Web Push 구독 upsert(POST) / soft-revoke(DELETE) 진입점."""
    if request.method == "DELETE":
        return _handle_unsubscribe()
    return _handle_subscribe()


def _handle_subscribe() -> Any:
    """endpoint upsert: 신규 생성 / 동일 owner 갱신 / 타 owner 403.

    타 owner 재등록 시 endpoint 원문 없이 sha256 hex 로만 audit 로그를 남긴다
    (notification_id NOT NULL 제약 때문에 DB 이벤트는 생략).
    """
    db = None
    try:
        db = get_db()
        user_id = _current_user_id()
        data = request.get_json(silent=True) or {}
        endpoint, err = _validate_endpoint(data.get("endpoint"))
        if err:
            return jsonify({"success": False, "data": None, "error": err}), 400
        keys = data.get("keys") or {}

        existing = (
            db.query(NotificationPushSubscription)
            .filter(NotificationPushSubscription.endpoint == endpoint)
            .first()
        )
        if existing is not None and existing.user_id != user_id:
            current_app.logger.warning(
                "push subscribe owner mismatch: endpoint_hash=%s requester=%s",
                _endpoint_hash(endpoint),
                user_id,
            )
            return jsonify(
                {"success": False, "data": None, "error": "endpoint_owned_by_another_user"}
            ), 403

        now = now_utc_naive()
        sub = existing or NotificationPushSubscription(user_id=user_id, endpoint=endpoint)
        _apply_subscription_fields(sub, keys, data, now)
        if existing is None:
            db.add(sub)
        db.commit()
        return jsonify(
            {"success": True, "data": {"subscription_id": sub.id, "active": True}}
        )
    except Exception as e:  # noqa: BLE001 - 롤백 후 표준 에러 응답
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500


def _handle_unsubscribe() -> Any:
    """본인 소유 endpoint soft-revoke(revoked_at=now). 타인/미존재 404."""
    db = None
    try:
        db = get_db()
        user_id = _current_user_id()
        data = request.get_json(silent=True) or {}
        endpoint, err = _validate_endpoint(data.get("endpoint"))
        if err:
            return jsonify({"success": False, "data": None, "error": err}), 400

        sub = (
            db.query(NotificationPushSubscription)
            .filter(NotificationPushSubscription.endpoint == endpoint)
            .first()
        )
        if sub is None or sub.user_id != user_id:
            return jsonify(
                {"success": False, "data": None, "error": "subscription_not_found"}
            ), 404
        if sub.revoked_at is None:
            sub.revoked_at = now_utc_naive()
        db.commit()
        return jsonify({"success": True, "data": {"revoked": True}})
    except Exception as e:  # noqa: BLE001 - 롤백 후 표준 에러 응답
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500


def _resolve_test_target(
    data: dict, user_id: Optional[int], current: Any
) -> Tuple[Optional[int], Any]:
    """테스트 대상 user_id 결정. self 또는 ADMIN 만 타 사용자 지정 가능.

    :return: ``(target_id, error_response)``. error_response 가 None 이 아니면 즉시 반환.
    """
    raw = data.get("user_id")
    if raw in (None, ""):
        return user_id, None
    try:
        target_id = int(raw)
    except (TypeError, ValueError):
        return None, (
            jsonify({"success": False, "data": None, "error": "invalid_user_id"}),
            400,
        )
    if target_id != user_id and not _is_admin(current):
        return None, (
            jsonify({"success": False, "data": None, "error": "forbidden_target_user"}),
            403,
        )
    return target_id, None


@require_web_push_enabled
@login_required
@push_write_guard
def push_test() -> Any:
    """활성 구독 대상 즉시 테스트 푸시(Phase 3C sender 배포).

    비관리자는 자신에게만 가능(body user_id 로 타인 지정 시 403). ADMIN 은 임의 대상 허용.
    발송 결과(sent/reason)를 반환한다. VAPID 미설정/라이브러리 미설치 시 reason 으로 노출.
    """
    db = None
    try:
        db = get_db()
        user_id = _current_user_id()
        current = getattr(g, "current_user", None)
        data = request.get_json(silent=True) or {}

        target_id, err_resp = _resolve_test_target(data, user_id, current)
        if err_resp is not None:
            return err_resp

        sub = _latest_active_subscription(db, target_id)
        if sub is None:
            return jsonify(
                {"success": False, "data": None, "error": "no_active_subscription"}
            ), 404

        result = send_test_push(sub.id)
        return jsonify(
            {
                "success": True,
                "data": {
                    "queued": False,
                    "sent": bool(result.get("sent")),
                    "reason": result.get("reason"),
                },
            }
        )
    except Exception as e:  # noqa: BLE001 - 롤백 후 표준 에러 응답
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500


@require_web_push_enabled
@login_required
@push_write_guard
def push_event() -> Any:
    """서비스워커 push 상호작용 보고(Phase 3B 사용): opened/closed 이벤트 기록.

    body: {notification_id, event: 'opened'|'closed'}. 본인 소유 user_state 가 있어야 하며
    (없으면 404), opened 시 last_opened_at/last_delivery_status='opened' 로 갱신한다.
    """

    db = None
    try:
        db = get_db()
        user_id = _current_user_id()
        data = request.get_json(silent=True) or {}
        try:
            notification_id = int(data.get("notification_id"))
        except (TypeError, ValueError):
            return jsonify(
                {"success": False, "data": None, "error": "invalid_notification_id"}
            ), 400
        event = (data.get("event") or "").strip().lower()
        if event not in ("opened", "closed"):
            return jsonify(
                {"success": False, "data": None, "error": "invalid_event"}
            ), 400

        state = (
            db.query(NotificationUserState)
            .filter(
                NotificationUserState.notification_id == notification_id,
                NotificationUserState.user_id == user_id,
            )
            .first()
        )
        if state is None:
            return jsonify(
                {"success": False, "data": None, "error": "notification_not_found"}
            ), 404

        now = now_utc_naive()
        if event == "opened":
            event_type = NotificationEventType.OPENED
            state.last_opened_at = now
            _terminal = (
                NotificationDeliveryStatus.ACK,
                NotificationDeliveryStatus.RESOLVED,
            )
            if state.last_delivery_status not in _terminal:
                state.last_delivery_status = NotificationDeliveryStatus.OPENED
        else:
            event_type = NotificationEventType.CLOSED

        db.add(
            NotificationEvent(
                notification_id=notification_id,
                user_state_id=state.id,
                recipient_user_id=user_id,
                event_type=event_type,
                channel="webpush",
            )
        )
        db.commit()
        return jsonify({"success": True, "data": {"recorded": event}})
    except Exception as e:  # noqa: BLE001 - 롤백 후 표준 에러 응답
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500


@login_required
def push_health() -> Any:
    """ADMIN 전용 push 배포 준비도(flag/vapid/rq state/worker_count). flag 무관 항상 200."""
    current = getattr(g, "current_user", None)
    if not _is_admin(current):
        return jsonify({"success": False, "data": None, "error": "forbidden"}), 403

    rq_status = get_rq_runtime_status()
    vapid_private = bool((os.environ.get("VAPID_PRIVATE_KEY", "") or "").strip())
    return jsonify(
        {
            "success": True,
            "data": {
                "web_push_enabled": _web_push_enabled(),
                "vapid_public_configured": bool(_vapid_public_key()),
                "vapid_private_configured": vapid_private,
                "rq_state": rq_status.get("state"),
                "rq_worker_count": int(rq_status.get("worker_count", 0) or 0),
                # get_rq_runtime_status() 의 worker_count_known 을 그대로 노출한다 — False 면
                # 위 rq_worker_count=0 은 "0대"가 아니라 "못 셌다"는 뜻이다. 이 엔드포인트는
                # 값을 그대로 보여주는 진단 자리라 판정(push_ready)은 바꾸지 않는다.
                "rq_worker_count_known": bool(rq_status.get("worker_count_known", True)),
                "push_ready": bool(
                    _web_push_enabled()
                    and _vapid_public_key()
                    and vapid_private
                    and rq_status.get("state") == "reachable"
                    and int(rq_status.get("worker_count", 0) or 0) > 0
                ),
            },
        }
    )


@login_required
def push_subscriptions_status() -> Any:
    """ADMIN 전용 영업(MEASURE 포함)별 구독 상태 표. flag 무관 200, 비ADMIN 403."""
    if not _is_admin(getattr(g, "current_user", None)):
        return jsonify({"success": False, "data": None, "error": "forbidden"}), 403
    try:
        rows = subscription_status_rows(get_db(), request.args.get("team"))
    except Exception as e:  # noqa: BLE001 - 표준 에러 응답
        current_app.logger.warning("push subscriptions-status failed", exc_info=True)
        return jsonify({"success": False, "data": None, "error": str(e)}), 500
    return jsonify({"success": True, "data": {"rows": rows}, "error": None})


@login_required
def mobile_state() -> Any:
    """모바일 CTA 노출 판단용 상태(flag/vapid/구독존재/미읽음수). flag 무관 항상 200."""
    try:
        db = get_db()
        user_id = _current_user_id()
        sub_active = False
        if user_id is not None:
            sub_active = (
                db.query(NotificationPushSubscription.id)
                .filter(
                    NotificationPushSubscription.user_id == user_id,
                    NotificationPushSubscription.revoked_at.is_(None),
                )
                .first()
                is not None
            )
        return jsonify(
            {
                "success": True,
                "data": {
                    "web_push_enabled": _web_push_enabled(),
                    "vapid_configured": bool(_vapid_public_key()),
                    "subscription_active": sub_active,
                    "unread_count": _unread_count(db, user_id),
                },
            }
        )
    except Exception as e:  # noqa: BLE001 - 표준 에러 응답
        return jsonify({"success": False, "data": None, "error": str(e)}), 500
