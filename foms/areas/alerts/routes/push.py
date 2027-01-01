"""휴대폰 알림을 받겠다고 알리고, 시험해 보고, 상태를 묻는 주소."""

from __future__ import annotations

from typing import Any

from flask import current_app, g, jsonify, request

from foms.areas.alerts.queries.push import unread_on_phone
from foms.areas.alerts.routes.answers import save_and_answer, with_error
from foms.areas.alerts.routes.push_guard import (
    current_user_id,
    is_admin,
    push_write_guard,
    require_web_push_enabled,
    vapid_key,
    web_push_enabled,
)
from foms.areas.alerts.service.push_subscriptions import (
    record_phone_event,
    revoke_subscription,
    save_subscription,
    send_test,
)
from foms.areas.notify.service.push_status import subscription_status_rows
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.core.jobs import get_rq_runtime_status
from foms.core.settings import env_text
from foms.services.error_logging import log_handled_exception
from models import NotificationPushSubscription


@require_web_push_enabled
@login_required
def vapid_public_key() -> Any:
    """VAPID 공개키 반환. 미설정 시 503(구독 진행 불가)."""
    key = vapid_key()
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
    user_id, data = current_user_id(), request.get_json(silent=True) or {}
    return save_and_answer(lambda db: save_subscription(db, user_id, data, current_app.logger),
                           with_error("알림 받기를 켜지 못했습니다. 잠시 뒤 다시 해 주세요."))


def _handle_unsubscribe() -> Any:
    user_id, data = current_user_id(), request.get_json(silent=True) or {}
    return save_and_answer(lambda db: revoke_subscription(db, user_id, data),
                           with_error("알림 받기를 끄지 못했습니다. 잠시 뒤 다시 해 주세요."))


@require_web_push_enabled
@login_required
@push_write_guard
def push_test() -> Any:
    """켜 둔 기기로 시험 알림을 바로 보낸다. 남의 기기로는 관리자만 보낼 수 있다."""
    user_id, data = current_user_id(), request.get_json(silent=True) or {}
    by_admin = is_admin(current_user())
    return save_and_answer(lambda db: send_test(db, user_id, data, by_admin=by_admin),
                           with_error("시험 알림을 보내지 못했습니다. 잠시 뒤 다시 해 주세요."))


@require_web_push_enabled
@login_required
@push_write_guard
def push_event() -> Any:
    """휴대폰에서 알림을 열거나 닫았다고 알려 오면 적는다."""
    user_id, data = current_user_id(), request.get_json(silent=True) or {}
    return save_and_answer(lambda db: record_phone_event(db, user_id, data),
                           with_error("기록하지 못했습니다. 잠시 뒤 다시 해 주세요."))


@login_required
def push_health() -> Any:
    """ADMIN 전용 push 배포 준비도(flag/vapid/rq state/worker_count). flag 무관 항상 200."""
    current = getattr(g, "current_user", None)
    if not is_admin(current):
        return jsonify({"success": False, "data": None, "error": "forbidden"}), 403

    rq_status = get_rq_runtime_status()
    vapid_private = bool(env_text("VAPID_PRIVATE_KEY"))
    return jsonify(
        {
            "success": True,
            "data": {
                "web_push_enabled": web_push_enabled(),
                "vapid_public_configured": bool(vapid_key()),
                "vapid_private_configured": vapid_private,
                "rq_state": rq_status.get("state"),
                "rq_worker_count": int(rq_status.get("worker_count", 0) or 0),
                # get_rq_runtime_status() 의 worker_count_known 을 그대로 노출한다 — False 면
                # 위 rq_worker_count=0 은 "0대"가 아니라 "못 셌다"는 뜻이다. 이 엔드포인트는
                # 값을 그대로 보여주는 진단 자리라 판정(push_ready)은 바꾸지 않는다.
                "rq_worker_count_known": bool(rq_status.get("worker_count_known", True)),
                "push_ready": bool(
                    web_push_enabled()
                    and vapid_key()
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
    if not is_admin(getattr(g, "current_user", None)):
        return jsonify({"success": False, "data": None, "error": "forbidden"}), 403
    try:
        rows = subscription_status_rows(get_db(), request.args.get("team"))
    except Exception:  # noqa: BLE001 — 어떤 오류든 기록하고 정한 글로 답한다
        current_app.logger.warning("push subscriptions-status failed", exc_info=True)
        return jsonify({"success": False, "data": None, "error": "알림 구독 현황을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500
    return jsonify({"success": True, "data": {"rows": rows}, "error": None})


@login_required
def mobile_state() -> Any:
    """모바일 CTA 노출 판단용 상태(flag/vapid/구독존재/미읽음수). flag 무관 항상 200."""
    try:
        db = get_db()
        user_id = current_user_id()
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
                    "web_push_enabled": web_push_enabled(),
                    "vapid_configured": bool(vapid_key()),
                    "subscription_active": sub_active,
                    "unread_count": unread_on_phone(db, user_id),
                },
            }
        )
    except Exception:  # noqa: BLE001 — 어떤 오류든 기록하고 정한 글로 답한다
        log_handled_exception()
        return jsonify({"success": False, "data": None, "error": "알림 상태를 불러오지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


NEW_VIEWS = {
    "notifications_push.vapid_public_key": vapid_public_key,
    "notifications_push.subscribe": subscribe,
    "notifications_push.push_test": push_test,
    "notifications_push.push_event": push_event,
    "notifications_push.push_health": push_health,
    "notifications_push.push_subscriptions_status": push_subscriptions_status,
    "notifications_push_state.mobile_state": mobile_state,
}
