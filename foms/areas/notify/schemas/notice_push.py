"""공지 알림의 글과 갈 곳."""

from __future__ import annotations

FOMS_NOTICE_TYPE = "FOMS_NOTICE"
NOTICE_PUSH_TITLE = "📢 공지사항"

#: 잠금화면 본문(공지 제목) 최대 글자 수 — 넘으면 잘라 "…" 를 붙인다.
NOTICE_PUSH_BODY_MAX = 120
STAFF_NOTICE_LINK = "/notices"
PARTNER_NOTICE_LINK = "/partner/notices"


def is_notice_notification_type(ntype: str) -> bool:
    return (ntype or "").strip().upper() == FOMS_NOTICE_TYPE


def notice_push_text(title: str | None) -> tuple[str, str]:
    """푸시 (제목, 본문) — 본문은 공지 제목(공백을 접고 120자에서 자른다). 비면 일반 문구."""
    text = " ".join(str(title or "").split())
    if len(text) > NOTICE_PUSH_BODY_MAX:
        text = text[: NOTICE_PUSH_BODY_MAX - 1] + "…"
    return NOTICE_PUSH_TITLE, text or "새 공지가 있어요"


def notice_deep_link(partner_recipient: bool) -> str:
    """누르면 열 주소 — 협력사 직원은 협력사 공지 목록, 본사 직원은 공지 목록."""
    return PARTNER_NOTICE_LINK if partner_recipient else STAFF_NOTICE_LINK
