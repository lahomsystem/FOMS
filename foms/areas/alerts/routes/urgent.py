"""급한 호출을 보낼 사람을 고르고 보내는 주소."""

import datetime as dt_mod
from typing import Any

from flask import g, jsonify, request, session
from sqlalchemy import func

from foms.areas.alerts.routes.guard import notification_write_guard
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action, describe_order_action
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.auth.freelancer_scope import FREELANCER_URGENT_TARGET_MSG, FREELANCER_URGENT_TARGET_TEAMS
from foms.services.datetime_kst import now_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.integrations.naver_commerce.constants import ACTOR_USERNAME, OWNER_USERNAME
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.facts import safe_facts
from foms.services.notifications.muted_teams import is_notification_muted
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import INTERNAL_USERS_ONLY
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.sidefx_outbox import enqueue_side_effect
from foms.web.auth import TEAMS, log_access
from models import (
    Notification,
    NotificationEvent,
    NotificationEventType,
    NotificationRecipientSource,
    NotificationUserState,
    Order,
    User,
)


def _user_can_access_order_urgent(user, order):
    """긴급 호출(멘션/대상조회) sender·target-list 게이트 = Order read scope.

    URGENT-CALL-01(§5.2, report line 157): "Order read scope/participant인 authenticated
    actor에게 허용하므로 관련 주문을 조회할 수 있는 VIEWER도 쓸 수 있다." FOMS read scope
    는 전역(§2.1 line 144)이므로 인증 active 사용자면 team·assignment 무관하게 통과한다.
    participant/target/rate 재검사는 각 route 가 담당한다. CHANNEL-AUTH-01 `user_can_read_order`
    를 단일 chokepoint 로 재사용한다(지연 import 로 순환 의존 회피).
    """

    return user_can_read_order(user, order)


def _urgent_target_payload(u: User) -> dict[str, Any]:
    """긴급 호출 대상 사용자 표시용 dict."""

    selection_team = "_ETC" if u.username in (ACTOR_USERNAME, OWNER_USERNAME) else u.team
    return {"id": u.id, "name": u.name, "team": u.team, "role": u.role,
            "selection_team": selection_team, "team_label": TEAMS.get(selection_team) or "기타"}


def _freelancer_urgent_target_ok(u: User) -> bool:
    """켜진 프리랜서가 부를 수 있는 사람 — 내 주문을 맡는 팀(``FREELANCER_URGENT_TARGET_TEAMS``) 직원, 시스템 계정 빼고."""
    return (str(u.team or "").strip().upper() in FREELANCER_URGENT_TARGET_TEAMS
            and u.username not in (ACTOR_USERNAME, OWNER_USERNAME))


def _urgent_targets_payload(db, user_id, *, freelancer: bool = False):
    """긴급 호출 후보 목록 — 활성 사용자 전원(자기 자신 제외), 팀 표시순→이름순.

    ``/urgent-targets`` 가 쓴다(옛 주문 문맥 ``/orders/<id>/urgent-targets`` 는 2026-10-06 삭제 —
    운영 기록 4일간 호출 0건). 각 항목에 team_label(팀 라벨, 팀 미등록/미상=기타)을 붙인다.

    ``freelancer`` (켜진 프리랜서, FCOMM-01): 창은 사람을 골라 보내므로 이름은 남기되, 내 주문을 맡는 팀 직원만
    주고 직급(role)은 뺀다 — 직원 명단 · 팀 · 직급 전체가 바깥 사람에게 나가지 않게.
    """
    # 팀 표시순·라벨은 auth 사용자관리와 동일한 TEAMS SSOT 를 따른다.
    # (지연 import 로 auth↔notifications 순환 의존 회피)

    # 활성 사용자 1회 조회(N+1 없음), 자기 자신만 제외하고 등록 인원 전체를 후보로 연다.
    # 운영 규모상 상한 500 으로 bound.
    active_users = db.query(User).filter(User.is_active == True, INTERNAL_USERS_ONLY).limit(500).all()  # perf-ok: bounded active-user candidate scan
    targets = [
        _urgent_target_payload(u)
        for u in active_users
        if u.id != user_id and not is_notification_muted(u)  # 시공팀은 알림을 받지 않아 부를 수 없다
        and (not freelancer or _freelancer_urgent_target_ok(u))
    ]
    if freelancer:
        for t in targets:
            t.pop("role", None)
    # 팀 미등록/미상(=기타)은 TEAMS 뒤로, 같은 팀은 이름순. JS 는 이 순서대로 그룹핑한다.
    team_index = {code: idx for idx, code in enumerate(TEAMS)}
    targets.sort(key=lambda t: (
        team_index.get(t["selection_team"], len(team_index)),
        str(t["name"] or ""),
    ))
    return targets


@login_required
def api_urgent_targets():
    """주문 없는 긴급 호출 후보 목록 — 맨 위 줄 ⚡ 창(SPEC 2026-10-01 §3.2).

    로그인한 활성 사용자면 누구나 받는다(⚡ 는 모든 직원에게 보인다 — 사용자 결정 2).
    """
    try:
        db = get_db()
        user = getattr(g, "current_user", None)
        if not user:
            return jsonify({"success": False, "message": "사용자 정보를 찾을 수 없습니다."}), 404
        targets = _urgent_targets_payload(db, session.get("user_id"), freelancer=is_list_freelancer(user))
        return jsonify({"success": True, "targets": targets})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


# 긴급 호출 rate: actor+order 당 시간당 상한(URGENT-CALL-01, report line 157).
# 주문 없는 호출은 제한하지 않는다(사용자 결정 2026-10-01, SPEC §5-1).
URGENT_MENTION_RATE_PER_HOUR = 5


def _urgent_input(data: dict[str, Any], sender_id: int) -> tuple[list[int], str]:
    """요청과 발신자 id를 검사해 중복 없는 수신자 id·사유를 반환, 오류는 ValueError."""
    if "target_user_ids" in data and "target_user_id" in data:
        raise ValueError("호출 대상은 한 가지 형식으로 보내주세요.")
    raw = data.get("target_user_ids") if "target_user_ids" in data else [data.get("target_user_id")]
    if not isinstance(raw, list) or not raw or len(raw) > 500:
        raise ValueError("호출 대상은 1명 이상 500명 이하로 선택해주세요.")
    ids = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            raise ValueError("올바르지 않은 사용자입니다.")
        if isinstance(value, str) and (not value.isascii() or not value.isdecimal() or len(value) > 19):
            raise ValueError("올바르지 않은 사용자입니다.")
        uid = int(value)
        if not 0 < uid <= 2**63 - 1:
            raise ValueError("올바르지 않은 사용자입니다.")
        if uid == sender_id:
            raise ValueError("자기 자신은 호출할 수 없습니다.")
        if uid not in ids:
            ids.append(uid)
    msg = data.get("message", "")
    if not isinstance(msg, str) or not msg.strip():
        raise ValueError("호출 사유를 입력해주세요.")
    msg = msg.strip()
    if len(msg) > 500:
        raise ValueError("메시지는 500자 이내여야 합니다.")
    return ids, msg


def _urgent_rate_exceeded(db: Any, sender_id: int, order_id: int | None, count: int) -> bool:
    """세션·발신자·주문·새 수신자 수로 기존 시간당 발송량 초과 여부를 반환."""
    if order_id is None:
        return False
    recent = db.query(func.count(Notification.id)).filter(
        Notification.created_by_user_id == sender_id,
        Notification.order_id == order_id,
        Notification.notification_type == "URGENT_MENTION",
        Notification.created_at >= now_utc_naive() - dt_mod.timedelta(hours=1),
    ).scalar() or 0
    return recent + count > URGENT_MENTION_RATE_PER_HOUR


def _create_urgent_receipts(db: Any, sender: User, targets: list[User], title: str,
                           message: str, order_id: int | None) -> list[tuple[Notification, NotificationEvent]]:
    """검증한 직접 수신자들의 알림·state·created event를 일괄 생성해 반환. commit 없음."""
    # 직접 수신자를 이미 일괄 검증했다. 일반 fan-out resolver를 사람마다 다시 조회하지 않는다.
    # 잠금 화면 글 "○○ 님이 불렀습니다"에 쓸 부른 사람 이름(설계서 2026-12-17 3-4).
    facts = safe_facts("urgent_call", actor_name=str(sender.name or "") or None)
    notifications = [Notification(
        order_id=order_id, notification_type="URGENT_MENTION", target_type="USER",
        target_user_id=u.id, is_urgent=True, title=title, message=message,
        created_by_user_id=sender.id, created_by_name=str(sender.name or ""), is_read=False,
        facts=dict(facts) if facts else None,
    ) for u in targets]
    db.add_all(notifications)
    db.flush()
    states = [NotificationUserState(
        notification_id=n.id, user_id=n.target_user_id,
        recipient_source=NotificationRecipientSource.TARGET_USER,
    ) for n in notifications]
    db.add_all(states)
    db.flush()
    events = [NotificationEvent(
        notification_id=s.notification_id, user_state_id=s.id, actor_user_id=sender.id,
        recipient_user_id=s.user_id, event_type=NotificationEventType.CREATED,
    ) for s in states]
    db.add_all(events)
    db.flush()
    return list(zip(notifications, events))


def _queue_urgent_delivery(db: Any, sender: User, target: User, notif: Notification,
                         event: NotificationEvent, order: Order | None) -> None:
    """세션·송수신자·알림/event·주문으로 기존 outbox와 감사 로그 기록. commit 없음."""
    enqueue_side_effect(
        db, source_domain="NOTIFICATION_EVENT", source_id=event.id, effect_type="NOTIFICATION",
        payload={"notification_id": notif.id, "recipient_user_id": target.id,
                 "order_id": notif.order_id, "kind": "URGENT_MENTION"},
        dedupe_key=f"urgent_mention:{notif.id}",
    )
    detail = {"target_user_id": target.id, "notification_id": notif.id}
    if order is not None:
        detail.update(order_audit_context(order))
        label = describe_order_action(order_id=order.id, action="URGENT_MENTION_SENT",
                                      **order_audit_context(order))
    else:
        label = describe_action("URGENT_MENTION_SENT", target_label=f"{target.name}님")
    log_access(label, sender.id, auto_commit=False, action="URGENT_MENTION_SENT",
               target_type="order" if order is not None else "user",
               target_id=order.id if order is not None else target.id, detail=detail, db=db)


def _send_urgent_call(db: Any, sender: User, data: dict[str, Any], order: Order | None = None) -> tuple[dict, int]:
    """세션·발신자·요청·선택 주문으로 전원 발송. 알림/receipt/event/outbox는 한 commit, 오류는 전체 롤백."""

    try:
        ids, msg = _urgent_input(data, sender.id)
    except ValueError as exc:
        return {"success": False, "message": str(exc)}, 400
    by_id = {u.id: u for u in db.query(User).filter(User.id.in_(ids)).limit(len(ids)).all()}
    if len(by_id) != len(ids):
        return {"success": False, "message": "대상 사용자를 찾을 수 없습니다."}, 404
    targets = [by_id[uid] for uid in ids]
    if any(not u.is_active for u in targets):
        return {"success": False, "message": "비활성 사용자에게는 호출할 수 없습니다."}, 422
    if any(u.partner_org_id is not None for u in targets):
        return {"success": False, "message": "내부 직원에게만 긴급 호출을 보낼 수 있습니다."}, 422
    if any(is_notification_muted(u) for u in targets):
        return {"success": False, "message": "시공팀은 알림을 받지 않아 긴급 호출을 보낼 수 없습니다."}, 422
    if is_list_freelancer(sender) and not all(_freelancer_urgent_target_ok(u) for u in targets):
        return {"success": False, "message": FREELANCER_URGENT_TARGET_MSG}, 422
    # 관리자가 긴급 호출 줄을 꺼 둔 사람은 빼고 보낸다 — 보낸 사람에게 이름을 알려 준다(설계서 2026-12-18 §8-1).
    off_ids = users_who_turned_off(db, ids, "URGENT_MENTION")
    turned_off_names = [str(u.name or "") for u in targets if u.id in off_ids]
    if off_ids:
        targets = [u for u in targets if u.id not in off_ids]
        ids = [u.id for u in targets]
    if not targets:
        return {"success": False, "message": f"{_turned_off_sentence(turned_off_names)} 받을 사람이 없어 보내지 않았습니다.",
                "data": {"sent_count": 0, "turned_off_names": turned_off_names, "all_turned_off": True},
                "error": "ALL_TURNED_OFF"}, 422
    order_id = order.id if order is not None else None
    if _urgent_rate_exceeded(db, sender.id, order_id, len(ids)):
        return {"success": False, "message": f"긴급 호출은 주문당 시간당 {URGENT_MENTION_RATE_PER_HOUR}회까지만 보낼 수 있습니다."}, 429
    title = f"[긴급 호출] {sender.name}님이 호출했습니다"
    if order is not None:
        customer = order.customer_name or f"#{order_id}"
        title = f"[긴급 멘션] {sender.name}님이 #{order_id} {customer} 주문에서 호출했습니다"
    receipts = _create_urgent_receipts(db, sender, targets, title, msg, order_id)
    payloads = []
    for target, (notif, event) in zip(targets, receipts):
        _queue_urgent_delivery(db, sender, target, notif, event, order)
        payloads.append((target.id, {"title": title, "message": msg, "urgent": True,
                        "notification_type": "URGENT_MENTION", "order_id": order_id,
                        "created_by_name": str(sender.name or ""), "notification_id": int(notif.id)}))
    name = f"{targets[0].name}님" if len(ids) == 1 else f"{len(ids)}명"
    db.commit()  # 전원의 notification+state+event+outbox+감사 로그를 원자 커밋.
    invalidate_badge_cache_for_user_ids(ids)
    for uid, payload in payloads:
        emit_erp_notification_to_users([uid], payload)
    return {"success": True, "message": f"{name}에게 긴급 호출을 보냈습니다.",
            "data": {"sent_count": len(ids), "turned_off_names": turned_off_names, "all_turned_off": False},
            "error": None}, 200


def _turned_off_sentence(names: list[str]) -> str:
    """끈 사람 이름 목록 → "김철수님, 이영희님은 긴급 호출을 꺼 두었습니다." (보내는 창 글과 같은 말)."""
    return ", ".join(f"{n}님" for n in names) + "은 긴급 호출을 꺼 두었습니다."


def _urgent_call_response(order_id):
    """``/urgent-call`` 껍데기 — 보낸 사람·주문 조회, sender 게이트, 예외 시 롤백.

    ``order_id`` 가 None 이면 주문 없는 호출이다. 옛 주문 라우트 ``/orders/<id>/urgent-mention`` 은
    2026-10-06 삭제(운영 기록 4일간 호출 0건).
    """
    db = None
    try:
        db = get_db()
        sender_id = session.get("user_id")
        sender = db.query(User).filter(User.id == sender_id).first()
        if not sender:
            return jsonify({"success": False, "message": "사용자 정보를 찾을 수 없습니다."}), 404

        order = None
        if order_id is not None:
            order = db.query(Order).filter(Order.id == order_id).first()
            if not order:
                return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404
            # sender 게이트: Order read scope(participant incl VIEWER). read scope 밖(비활성/
            # role 부재)은 403 — 정상 로그인 active 사용자는 전역 read 로 통과한다.
            if not _user_can_access_order_urgent(sender, order):
                return jsonify({"success": False, "message": "이 주문의 긴급 호출 권한이 없습니다."}), 403

        data = request.get_json(silent=True) or {}
        body, status = _send_urgent_call(db, sender, data, order=order)
        return jsonify(body), status
    except Exception as e:
        log_handled_exception()
        if db is not None:
            try:
                db.rollback()
            except Exception:
                log_handled_exception("notifications rollback")
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
@notification_write_guard
def api_urgent_call():
    """맨 위 줄 ⚡ 긴급 호출 — 주문은 골라도 되고 안 골라도 된다(SPEC 2026-10-01 §3.2).

    Body: ``{ target_user_ids: [int], message: str(trim 1..500), order_id?: int }``.
    기존 단일 target_user_id 요청도 지원한다(두 형식 동시 전달은 금지).
    order_id 가 있으면 주문 문맥 규칙(read scope 게이트·주문당 5회/시간), 없으면
    로그인 사용자 누구나·횟수 제한 없음.
    """
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "올바르지 않은 요청입니다."}), 400
    raw = data.get("order_id")
    order_id = None
    if raw not in (None, ""):
        try:
            order_id = int(raw)
        except (TypeError, ValueError):
            return jsonify({"success": False, "message": "올바르지 않은 주문입니다."}), 400
    return _urgent_call_response(order_id)
