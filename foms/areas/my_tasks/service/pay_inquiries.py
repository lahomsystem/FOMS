"""회계팀이 답할 기사님의 시공비 문의."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.my_tasks.schemas import PayInquiry
from foms.areas.my_tasks.service.access import answers_pay
from foms.services.installer_pay.inquiries import waiting_inquiries
from foms.services.notifications.installer_notice_text import TYPE_PAY_INQUIRY, pay_inquiry_url

__all__ = ["pay_inquiries"]


def pay_inquiries(db: Session | scoped_session, user: Any) -> list[PayInquiry]:
    """답을 기다리는 시공비 문의. 먼저 온 것부터다. 답할 사람이 아니면 조회하지 않고 빈 목록을 준다."""
    if not answers_pay(user):
        return []
    return [_row(one) for one in waiting_inquiries(db)]


def _row(one: dict[str, Any]) -> PayInquiry:
    line = one["line_ref"]
    target = {"month": one["month"], "worker_key": one["worker_key"], "link_id": one["id"]}
    return PayInquiry(
        id=one["id"],
        worker=one["worker_name"],
        month=one["month"],
        day=line.get("day") or "",
        customer=one["customer_name"],
        item=line.get("item_name") or "",
        reason=one["reason_label"],
        message=one["message"],
        came_at=(one["created_at"] or "").replace(" ", "T"),
        url=pay_inquiry_url(TYPE_PAY_INQUIRY, target),
    )
