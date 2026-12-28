"""협력사의 도면 수정 요청."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.services.audit_writer import normalize_security_detail
from foms.services.auth.partner_scope import partner_can_read_order
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive, parse_datetime_utc
from foms.core.notify import fan_out_new_notification
from foms.services.orders.drawing_gate_followups import invalidate_customer_confirmation
from foms.services.orders.drawing_revision_files import normalize_revision_files
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from models import Notification, SecurityLog

# 직원 경로와 같은 쓰기 정책 id(``erp_orders_revision.DRAWING_REVISION_REQUEST_POLICY_ID``).
DRAWING_REVISION_REQUEST_POLICY_ID = "DRAWING_REVISION_REQUEST"
REVISION_FOLDER = "drawing_gateway/revisions"
MAX_NOTE = 2000


class PartnerRevisionError(ValueError):
    """협력사 화면에 그대로 보여 줄 수 있는 거부 사유. ``status`` 는 HTTP 코드."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def _drawing_targets(sd: dict[str, Any]) -> dict[str, Any]:
    """수정 요청이 가리키는 도면 — 지금 넘긴 파일 모두."""
    keys = [f["key"] for f in (sd.get("drawing_current_files") or []) if (f or {}).get("key")]
    numbers = list(range(1, len(keys) + 1))
    return {
        "target_drawing_keys": keys or None,
        "target_drawing_numbers": numbers or None,
        "target_drawing_key": keys[0] if len(keys) == 1 else None,
        "target_drawing_number": numbers[0] if len(numbers) == 1 else None,
    }


def _mark_returned(sd: dict[str, Any], user: Any, order: Any, note: str, rows: list[dict[str, Any]]) -> None:
    """문서 사본을 수정 요청 상태로 바꾸고 이력 한 줄을 더한다."""
    sd["drawing_status"] = "RETURNED"
    history = list(sd.get("drawing_transfer_history") or [])
    history.append({
        "action": "REQUEST_REVISION",
        "by_user_id": user.id,
        "by_user_name": f"{user.name} (협력사)",
        "at": now_utc_naive().strftime("%Y-%m-%d %H:%M:%S"),
        "note": note,
        "files": rows,
        "files_count": len(rows),
        **_drawing_targets(sd),
        "partner_org_id": order.partner_org_id,
    })
    invalidate_customer_confirmation(sd, history[-1])
    sd["drawing_transfer_history"] = history


def _notify_drawing_team(db, user: Any, order_id: int, sd: dict[str, Any], note: str, file_count: int) -> Notification:
    customer = (((sd.get("parties") or {}).get("customer") or {}).get("name") or "").strip()
    message = (f"[협력사] 주문 #{order_id}" + (f" ({customer})" if customer else "")
               + f" 도면 수정 요청이 접수됐어요. 메모: {note}")
    if file_count:
        message += f" (첨부 {file_count}건)"
    notification = Notification(
        order_id=order_id,
        notification_type="DRAWING_REVISION",
        target_team="DRAWING",
        title="협력사 도면 수정 요청",
        message=message,
        created_by_user_id=user.id,
        created_by_name=f"{user.name} (협력사)",
    )
    db.add(notification)
    db.flush()
    fan_out_new_notification(db, notification, actor_user_id=user.id)
    return notification


def request_partner_revision(db, user: Any, order_id: int, note: Any, files: list[dict[str, Any]]) -> Notification:
    """수정 요청을 기록하고 도면팀 알림을 만든다(호출자가 commit 뒤 push·배지·실시간을 보낸다).

    Args:
        files: ``[{key, filename}]`` — 이미 ``orders/<id>/drawing_gateway/revisions/`` 에 올라간 사진.

    Raises:
        PartnerRevisionError: 주문 없음(404)·수정 요청할 수 없는 상태(409)·메모 없음(400).
    """
    text = str(note or "").strip()[:MAX_NOTE]
    if not text:
        raise PartnerRevisionError("고칠 내용을 적어 주세요.", 400)
    order = lock_order_row(db, order_id)
    if order is None or order.deleted_at is not None or not partner_can_read_order(user, order):
        raise PartnerRevisionError("주문을 찾을 수 없습니다.", 404)
    sd = copy.deepcopy(order.structured_data or {})
    if sd.get("drawing_status") not in ("TRANSFERRED", "CONFIRMED"):
        raise PartnerRevisionError("지금은 수정 요청을 받을 수 없습니다. 화면을 새로고침해 주세요.")
    rows, errors = normalize_revision_files(order.id, files)
    if errors:
        raise PartnerRevisionError("참고 사진을 다시 올려 주세요.", 400)

    _mark_returned(sd, user, order, text, rows)

    def _write(locked):
        locked.structured_data = sd
        flag_modified(locked, "structured_data")

    execute_single_order_write(
        db, order_id=order.id, actor_user_id=user.id,
        policy_id=DRAWING_REVISION_REQUEST_POLICY_ID,
        payload={"note": text, "files": [r.get("key") for r in rows], "source": "partner"},
        write=_write,
    )

    notification = _notify_drawing_team(db, user, order.id, sd, text, len(rows))
    db.add(SecurityLog(
        user_id=user.id,
        message=f"협력사 도면 수정 요청: #{order.id}",
        action="PARTNER_DRAWING_REVISION_REQUESTED",
        target_type="order",
        target_id=order.id,
        detail=normalize_security_detail({"partner_org_id": order.partner_org_id, "files": len(rows)}),
    ))
    return notification


def pending_revision_for_partner(order: Any) -> dict[str, Any] | None:
    """수정 요청 뒤 저희가 다시 보내기 전(RETURNED) — 협력사 도면 탭 안내 상자 값.

    이 상태에서는 협력사 버튼(확인 · 수정 요청)이 없어 화면이 멈춘 것처럼 보인다.
    메모는 이 회사가 낸 요청일 때만 싣는다(우리 쪽이 낸 수정 요청 내용은 보여 주지 않는다 — history.py 와 같은 규칙).
    """
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if sd.get("drawing_status") != "RETURNED":
        return None
    last = next((h for h in reversed(sd.get("drawing_transfer_history") or [])
                 if isinstance(h, dict) and h.get("action") == "REQUEST_REVISION"), {})
    by_partner = last.get("partner_org_id") is not None and last.get("partner_org_id") == order.partner_org_id
    when = parse_datetime_utc(last.get("at"))
    return {
        "by_partner": by_partner,
        "at": format_datetime_kst(when, "%m-%d %H:%M") if when else "",
        "note": str(last.get("note") or "").strip()[:300] if by_partner else "",
    }
