"""컨펌 전 도면 한 장 빼기 알림 (설계서 2026-12-08-drawing-remove-one-before-confirm, 사장님 승인 '정한 것' 2).

빼고 나면 도면방 · 도면 담당자 · 주문 담당자가 사유와 함께 알림을 받는다.

- 앱 안 알림(``Notification``): 도면 담당자(없으면 도면팀 전체)와 주문 담당 영업(``drawing_notice_target`` — 전달 · 전달 취소와
  같은 받는 사람 규칙). 줄은 빼기와 **같은 트랜잭션**에서 만들고(:func:`apply_drawing_file_removed_alert`), 푸시 · 배지 ·
  실시간은 **커밋 뒤**(:func:`finalize_drawing_file_removed_alert`). 잠금 화면 푸시에는 사유를 싣지 않는다(일반 글 — 사유는
  알림 목록에서 본다).
- 채널톡 도면방 · 담당자 개인방(:func:`send_drawing_room_message`): 운영에서만, 커밋 뒤 한 번, 실패해도 빼기 결과와 무관.
  스테이징은 방 번호 기본값이 진짜 직원 방이라 보내지 않는다(메모리 ``project_staging_channel_room_is_real``).
"""
from __future__ import annotations

import logging
from typing import Any, List

from foms.services import channel_client
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.channel_manager_room import resolve_manager_room
from foms.services.channel_policy import build_message_blocks, get_routing_group_id
from foms.services.cs_agent.memo import is_production
from foms.services.notifications.drawing_notice_target import drawing_notice_target
from foms.services.notifications.facts import make_facts
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification, resolve_recipients_for_notification
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.manager_names import order_manager_label
from models import Notification

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE = "DRAWING_FILE_REMOVED"
_TITLE = "도면 한 장 빠짐"
_BOT_NAME = "FOMS"
#: 알림 사실 칸 종류 — ``facts.FACT_KINDS`` 에 이 이름이 올라오기 전에는 칸을 못 적고(None) 알림만 만든다.
_FACT_KIND = "drawing_file_removed"


def build_message(customer: str, filename: str, reason: str, actor_name: str) -> str:
    """알림 본문 — "고객명 — 파일 이름 도면을 뺐습니다. 사유: ○○ (누가)"."""
    who = f" ({actor_name})" if actor_name else ""
    head = f"{customer} — " if customer else ""
    return f"{head}{filename} 도면을 뺐습니다. 사유: {reason}{who}"


def _customer_name(order: Any) -> str:
    name = str(getattr(order, "customer_name", None) or "").strip()
    if name:
        return name
    sd = getattr(order, "structured_data", None)
    parties = sd.get("parties") if isinstance(sd, dict) else None
    customer = parties.get("customer") if isinstance(parties, dict) else None
    return str((customer or {}).get("name") or "").strip() if isinstance(customer, dict) else ""


def _title(customer: str) -> str:
    """종 목록 제목 ``도면 한 장 빠짐 — 고객이름``(고객 이름이 없으면 앞머리만)."""
    return f"{_TITLE} — {customer}" if customer else _TITLE


def _facts(sheet_no: int | None) -> dict | None:
    """알림 사실 칸(빠진 도면 번호). 못 적어도 알림은 만든다 — 종류가 아직 없거나 번호를 모르면 None."""
    if not isinstance(sheet_no, int) or isinstance(sheet_no, bool) or sheet_no <= 0:
        return None
    try:
        return make_facts(_FACT_KIND, sheets=[sheet_no])
    except ValueError:
        logger.info("[DRAWING_FILE_REMOVED] facts 를 적지 못함(종류 미등록 또는 번호 이상)")
        return None


def apply_drawing_file_removed_alert(
    db: Any, order: Any, *, filename: str, reason: str, actor_user_id: int | None, actor_name: str,
    sheet_no: int | None = None,
) -> List[Notification]:
    """알림 줄과 받는 사람 칸을 호출자 트랜잭션에 만든다(커밋은 호출자). 만든 줄 목록을 돌려준다.

    받는 사람: 도면 담당자(``assignments.drawing_assignee_user_ids`` — 지은 사람 본인은 뺀다. 담당이 없으면 도면팀 전체) ·
    주문 담당 영업(협력사 주문은 CS 팀). 실패해도 빼기를 막지 않게 호출자가 try 로 감싼다.
    """

    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    customer = _customer_name(order)
    message = build_message(customer, filename, reason, actor_name)
    common = dict(order_id=order.id, notification_type=NOTIFICATION_TYPE, title=_title(customer), message=message,
                  facts=_facts(sheet_no), created_by_user_id=actor_user_id, created_by_name=actor_name or None,
                  is_read=False)
    rows: List[Notification] = []

    assignee_ids = [uid for uid in get_assignee_ids(order, "DRAWING_DOMAIN") if uid != actor_user_id]
    if assignee_ids:
        for uid in dict.fromkeys(assignee_ids):
            rows.append(Notification(target_type="USER", target_user_id=uid, **common))
    else:
        rows.append(Notification(target_type="ORDER", target_team="DRAWING", **common))

    team, manager, role = drawing_notice_target(
        db, order_manager_label(sd), partner=is_partner_sd(sd), order_id=order.id)
    rows.append(Notification(target_type="ORDER", target_team=team, target_manager_name=manager,
                             target_role=role, **common))

    for row in rows:
        db.add(row)
    db.flush()
    for row in rows:
        fan_out_new_notification(db, row, actor_user_id=actor_user_id)
    return rows


def finalize_drawing_file_removed_alert(db: Any, notifications: List[Notification] | None, *,
                                       invalidate_badges: Any = None) -> None:
    """커밋 뒤: 푸시 · 배지 무효화 · 실시간. 줄마다 따로 감싸 한 줄이 실패해도 나머지는 보낸다.

    배지 캐시 지우기는 API 층 함수라 부르는 라우트가 ``invalidate_badges`` 로 넘긴다(서비스 → API 의존 금지).
    """
    if not notifications:
        return

    for notif in notifications:
        try:
            enqueue_push_for_notification(notif.id, db=db)
            user_ids = {uid for uid, _source in resolve_recipients_for_notification(db, notif)}
            if invalidate_badges is not None:
                invalidate_badges(user_ids)
            emit_erp_notification_to_users(user_ids, {
                "notification_id": notif.id, "order_id": notif.order_id,
                "notification_type": NOTIFICATION_TYPE, "title": notif.title, "message": notif.message,
            })
        except Exception:  # noqa: BLE001 - 알림 실패는 빼기 결과와 무관
            logger.warning("[DRAWING_FILE_REMOVED] finalize failed (notification %s)", getattr(notif, "id", None),
                           exc_info=True)


def send_drawing_room_message(db: Any, order: Any, text: str) -> int:
    """채널톡 도면방과 담당자 개인방에 글 한 줄을 보낸다. 운영에서만. 보낸 방 수를 돌려준다(못 보내면 0)."""
    try:

        if not is_production() or not channel_client.is_configured():
            return 0
        group_ids = []
        room = str(get_routing_group_id("manual", {"push_kind": "drawing_room"}) or "").strip()
        if room:
            group_ids.append(room)
        try:
            for gid in resolve_manager_room(db, order).group_ids or []:
                gid = str(gid or "").strip()
                if gid and gid not in group_ids:
                    group_ids.append(gid)
        except Exception:  # noqa: BLE001 - 개인방을 못 찾아도 도면방은 보낸다
            logger.warning("[DRAWING_FILE_REMOVED] manager room lookup failed", exc_info=True)
        sent = 0
        blocks = build_message_blocks("manual", {"order_id": order.id, "text": text})
        for gid in group_ids:
            result = channel_client.send_group_message(gid, text, blocks=blocks, bot_name=_BOT_NAME)
            if isinstance(result, dict) and result.get("success"):
                sent += 1
        return sent
    except Exception:  # noqa: BLE001 - 채널톡 실패는 빼기 결과와 무관
        logger.warning("[DRAWING_FILE_REMOVED] channel send failed", exc_info=True)
        return 0
