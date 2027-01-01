"""펜 기록을 저장하거나 지우는 요청 하나(``NoteJob``)와, 거절할 때 화면에 보일 글(``NoteRefusal``). ``drawing_note_write.py`` 가 쓴다."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

MESSAGES = {
    "PEN_FORBIDDEN": "펜 기록은 정해진 사람만 쓸 수 있어요.",
    "DRAWING_NOT_CURRENT": "도면이 바뀌었어요. [다시 받기]를 눌러 주세요.",
    "NOT_AN_IMAGE": "그림 도면에만 적을 수 있어요.",
    "NOTE_TOO_LARGE": "기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.",
    "BAD_REQUEST": "보낸 값이 올바르지 않아요.",
    "SAVE_FAILED": "저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.",
    "NOT_FOUND": "주문을 찾을 수 없어요.",
    # 내 줄끼리만 견주니 부딪히는 쪽은 늘 나(다른 태블릿) — 이름 대신 '다른 곳'(설계서 2026-12-19 §6-5)
    "NOTE_CHANGED": "다른 곳에서 먼저 저장했어요. 닫고 다시 열어 주세요.",
    # 바뀌기 전 도면의 파일이 지워졌거나 못 읽었다. 쓰던 것은 화면에 그대로 있다
    "OLD_DRAWING_UNREADABLE": "바뀌기 전 도면을 불러오지 못해 저장하지 못했어요. 다시 눌러도 안 되면 새 도면에 적어 주세요.",
}
_STATUS = {"PEN_FORBIDDEN": 403, "DRAWING_NOT_CURRENT": 409, "NOT_AN_IMAGE": 400, "NOTE_TOO_LARGE": 413,
           "BAD_REQUEST": 400, "SAVE_FAILED": 500, "NOT_FOUND": 404, "NOTE_CHANGED": 409,
           "OLD_DRAWING_UNREADABLE": 409}


class NoteRefusal(Exception):
    """요청을 거절하는 까닭(상태 · 코드 · 글) — API 가 ``{success: false, data: {code}, error: 글}`` 로 바꾼다."""

    def __init__(self, code: str, message: Optional[str] = None) -> None:
        self.code, self.status = code, _STATUS[code]
        self.message = message or MESSAGES[code]
        super().__init__(self.message)


@dataclass
class NoteJob:
    """한 요청 — 주문 · 장 · 본 버전 + (저장만) 기록 원본 · 좌표 기준 · 펜 기록 PNG. ``uploaded`` = 이 요청이 저장소에 올린 key.

    ``owner`` = 몸에 실려 온 기록 주인(없으면 None = 나). 나 말고 다른 사람이면 403 — 쓰는 줄은 언제나 로그인한 사람의 것이다.
    """

    order_id: int
    key: str
    seen_version: int
    owner: Optional[int] = None
    objects: Any = None
    base_w: Any = None
    base_h: Any = None
    ink: bytes = b""
    uploaded: list[str] = field(default_factory=list)
    replaced: bool = False  # 쓰는 사이 바뀐 도면이라 이전 기록으로 남긴다


__all__ = ["MESSAGES", "NoteJob", "NoteRefusal"]
