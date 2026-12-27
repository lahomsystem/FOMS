"""관리자가 알림 보내기 화면에서 적은 것을 다듬고 검사한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Announcement:
    """보낼 알림. ``target_type`` 은 모두(``ALL``) · 팀(``TEAM``) · 고른 사람(``USER``) 가운데 하나다."""

    title: str
    message: str
    is_urgent: bool
    target_type: str
    target_team: str | None
    target_user_ids: Any
    order_id: Any

    @property
    def kind(self) -> str:
        """저장할 알림 종류."""
        return "URGENT_ANNOUNCEMENT" if self.is_urgent else "ANNOUNCEMENT"


def read_announcement(data: dict[str, Any]) -> Announcement:
    """화면이 보낸 값의 앞뒤 빈칸을 떼고, 빠진 값은 기본값으로 채운다."""
    return Announcement(
        title=(data.get("title") or "").strip(),
        message=(data.get("message") or "").strip(),
        is_urgent=bool(data.get("is_urgent")),
        target_type=(data.get("target_type") or "ALL").strip().upper(),
        target_team=(data.get("target_team") or "").strip().upper() or None,
        target_user_ids=data.get("target_user_ids") or [],
        order_id=data.get("order_id"),
    )


def announcement_problem(wish: Announcement) -> str | None:
    """보낼 수 없는 까닭. 보내도 되면 None 이다."""
    if not wish.title:
        return "제목을 입력해주세요."
    if wish.target_type not in ("ALL", "TEAM", "USER"):
        return "대상 유형이 올바르지 않습니다."
    if wish.target_type == "TEAM" and not wish.target_team:
        return "팀을 선택해주세요."
    if wish.target_type == "USER" and not wish.target_user_ids:
        return "사용자를 선택해주세요."
    return None
