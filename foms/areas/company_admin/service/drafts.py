"""안내는 보냈는데 주문 등록을 하지 않은 초안을 모아 보이고, 필요 없는 초안을 버린다.

등록은 여기서 하지 않는다. 초안은 만든 사람의 것이라 그 사람이 홈 화면의 '작성 중' 줄에서 이어서 등록한다.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.api.erp_order_draft import _enqueue_draft_attachment_cleanup
from foms.areas.company_admin.queries.drafts import (
    find_unregistered_draft,
    list_authors,
    list_sent_drafts,
)
from foms.areas.company_admin.service.outcome import Notice, Outcome
from foms.core.auth import log_access
from foms.core.clock import format_datetime_kst
from foms.services.audit_message_display import describe_action
from foms.services.notifications.draft_send_reminder import last_successful_send
from models import OrderDraft, User

__all__ = ["discard_draft", "drafts_page"]

#: 한 화면에 읽는 초안 수. 이만큼 차면 빠진 것이 있을 수 있다고 화면이 알린다.
_LIMIT = 200


def drafts_page(db: Session | scoped_session) -> dict[str, Any]:
    """목록 화면에 넣을 값. 마지막으로 보낸 때가 늦은 초안부터 보인다."""
    drafts = list_sent_drafts(db, _LIMIT)
    authors = list_authors(db, {draft.user_id for draft in drafts if draft.user_id is not None})
    sent = [(last, draft) for draft in drafts if (last := last_successful_send(draft.send_history))]
    sent.sort(key=lambda pair: pair[0][1], reverse=True)
    return {
        "rows": [_line(draft, *last, authors) for last, draft in sent],
        "truncated": len(drafts) >= _LIMIT,
    }


def _line(
    draft: OrderDraft, kind: str, sent_at: datetime, authors: Mapping[int, User]
) -> dict[str, Any]:
    """초안 한 건을 화면 한 줄로."""
    author = authors.get(draft.user_id) if draft.user_id is not None else None
    return {
        "id": draft.id,
        "customer_name": _typed(draft, "customer_name") or "(이름 없음)",
        "phone": _typed(draft, "phone"),
        "address": _typed(draft, "address"),
        "kind": kind,
        "sent_at": format_datetime_kst(sent_at, "%m-%d %H:%M"),
        "author": (author.name if author else None) or f"#{draft.user_id}",
        "updated_at": format_datetime_kst(draft.updated_at, "%m-%d %H:%M"),
    }


def _typed(draft: OrderDraft, field: str) -> str:
    """초안에 적은 값 하나. 적지 않았으면 빈 글이다."""
    payload = draft.payload if isinstance(draft.payload, dict) else {}
    data = payload.get("data")
    return str(data.get(field) or "").strip() if isinstance(data, dict) else ""


def discard_draft(
    db: Session | scoped_session, draft_id: int, admin_id: int | None
) -> Outcome:
    """초안을 지운다. 붙여 둔 임시 파일도 지우도록 예약하고, 누가 버렸는지 기록한다."""
    draft = find_unregistered_draft(db, draft_id)
    if draft is None:
        gone = "초안을 찾을 수 없습니다. 이미 등록됐거나 지워졌을 수 있습니다."
        return Outcome((Notice(gone, "warning"),))
    name = _typed(draft, "customer_name") or "이름 없음"
    if draft.user_id is not None:
        _enqueue_draft_attachment_cleanup(db, draft.user_id, draft.draft_key, draft)
    log_access(
        describe_action("ORDER_DRAFT_DISCARDED", target_label=f"주문 초안 #{draft.id} ({name})"),
        admin_id,
        auto_commit=False,
        action="ORDER_DRAFT_DISCARDED",
        target_type="order_draft",
        target_id=draft.id,
        detail={"draft_key": draft.draft_key, "owner_user_id": draft.user_id},
    )
    db.delete(draft)
    db.commit()
    return Outcome((Notice(f"{name} 고객 초안을 버렸습니다.", "success"),), is_saved=True)
