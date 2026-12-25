"""관리자가 알림을 직접 보내는 주소."""

from flask import g, jsonify, request, session

from foms.api.notifications import resolve_notification_recipient_user_ids
from foms.areas.alerts.routes.guard import notification_write_guard
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action
from foms.services.error_logging import log_handled_exception
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.recipients import fan_out_new_notification
from foms.web.auth import log_access
from models import Notification


@login_required
@notification_write_guard
def api_notifications_send():
    """관리자/매니저 전용 - 공지/알림 발송.

    target_type:
      ALL  -> 전체 사용자에게 레코드 복제
      TEAM -> 특정 팀 대상 사용자에게 레코드 복제
      USER -> target_user_ids 목록에 레코드 복제
    """
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")
        user = getattr(g, "current_user", None)
        if not user or user.role not in ("ADMIN", "MANAGER"):
            return jsonify({"success": False, "message": "권한이 없습니다."}), 403

        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        message = (data.get("message") or "").strip()
        is_urgent = bool(data.get("is_urgent"))
        target_type = (data.get("target_type") or "ALL").strip().upper()
        target_team_val = (data.get("target_team") or "").strip().upper() or None
        target_user_ids_raw = data.get("target_user_ids") or []
        order_id_val = data.get("order_id")

        if not title:
            return jsonify({"success": False, "message": "제목을 입력해주세요."}), 400
        if target_type not in ("ALL", "TEAM", "USER"):
            return jsonify({"success": False, "message": "대상 유형이 올바르지 않습니다."}), 400
        if target_type == "TEAM" and not target_team_val:
            return jsonify({"success": False, "message": "팀을 선택해주세요."}), 400
        if target_type == "USER" and not target_user_ids_raw:
            return jsonify({"success": False, "message": "사용자를 선택해주세요."}), 400

        ntype = "URGENT_ANNOUNCEMENT" if is_urgent else "ANNOUNCEMENT"

        recipient_ids = resolve_notification_recipient_user_ids(
            db,
            target_type=target_type,
            target_team=target_team_val,
            target_user_ids=target_user_ids_raw,
            include_admin=True,
        )
        if not recipient_ids:
            return jsonify({"success": False, "message": "수신 대상자가 없습니다."}), 400
        # 이 알림 줄을 꺼 둔 사람에게는 알림 줄 자체를 만들지 않는다(choice_catalog — 설계서 2026-12-18 §6).
        turned_off = users_who_turned_off(db, recipient_ids, ntype)
        if turned_off:
            recipient_ids = [uid for uid in recipient_ids if uid not in turned_off]
            if not recipient_ids:
                return jsonify({"success": False, "message": "받을 사람이 모두 이 알림을 꺼 두었습니다."}), 400

        # 전체/팀/개인 발송 시 수신자별 레코드 생성. 각 레코드는 해당 수신자 전용이므로
        # target_type 을 'USER' 로 저장해, 브리핑 보드 등에서 target_user_id 로 1건만 조회되게 함.
        stored_target_type = "USER" if target_type in ("ALL", "TEAM", "USER") else target_type
        created_notif_ids = []
        notif_id_by_uid = {}
        for uid in recipient_ids:
            notif = Notification(
                order_id=int(order_id_val) if order_id_val else None,
                notification_type=ntype,
                target_type=stored_target_type,
                target_team=target_team_val,
                target_user_id=uid,
                is_urgent=is_urgent,
                title=title,
                message=message or None,
                created_by_user_id=user_id,
                created_by_name=str(user.name or ""),
                is_read=False,
            )
            db.add(notif)
            db.flush()
            # 같은 트랜잭션에서 수신자 state + 'created' 이벤트 생성(고아 알림 방지).
            fan_out_new_notification(db, notif, actor_user_id=user_id)
            created_notif_ids.append(notif.id)
            notif_id_by_uid[uid] = notif.id

        log_access(
            describe_action("NOTIFICATION_SENT", target_label="알림 발송", note=title),
            user_id,
            auto_commit=False,
            action="NOTIFICATION_SENT", target_type="notification", target_id=None,
            detail={"title": title, "target_type": target_type,
                    "target_team": target_team_val, "recipients": len(created_notif_ids)},
        )
        db.commit()

        # 커밋 후 Web Push enqueue(worker 가 커밋된 row 를 재조회하도록 commit 이후 실행).
        from foms.services.notifications.push_sender import enqueue_push_for_notification
        for nid in created_notif_ids:
            enqueue_push_for_notification(nid, db=db)

        invalidate_badge_cache_for_user_ids(recipient_ids)

        from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
        payload = {
            "title": title,
            "message": message,
            "urgent": is_urgent,
            "notification_type": ntype,
            "order_id": int(order_id_val) if order_id_val else None,
            "created_by_name": str(user.name or ""),
        }
        if is_urgent:
            # 수신자마다 자기 Notification row 가 있다 — 각자 자기 id 로 ack 하도록 따로 보낸다.
            realtime_sent = 0
            for uid in recipient_ids:
                personal = dict(payload, notification_id=int(notif_id_by_uid[uid]))
                realtime_sent += emit_erp_notification_to_users([uid], personal)
        else:
            realtime_sent = emit_erp_notification_to_users(list(recipient_ids), payload)

        msg = f"{len(recipient_ids)}명에게 알림을 발송했습니다."
        if realtime_sent < len(recipient_ids) and len(recipient_ids) > 0:
            msg += f" (실시간 전송: {realtime_sent}명 - 일부는 새로고침 시 확인)"

        return jsonify({
            "success": True,
            "message": msg,
            "sent_count": len(recipient_ids),
            "realtime_sent": realtime_sent,
        })
    except Exception as e:
        log_handled_exception()
        if db is not None:
            try:
                db.rollback()
            except Exception:
                log_handled_exception("notifications rollback")
        return jsonify({"success": False, "message": str(e)}), 500
