"""견적 계산 기록."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

__all__ = [
    "RECORD_VERSION", "STATUS_ASK", "STATUS_CHECK", "STATUS_DRAWING", "STATUS_HUMAN", "STATUS_NOT_QUOTE", "STATUS_OK",
    "STATUSES", "allowed_from", "item_names_from", "lines_from", "record_value",
]
RECORD_VERSION = 1
STATUS_OK, STATUS_CHECK, STATUS_ASK, STATUS_HUMAN = "ok", "needs_check", "ask", "human"
STATUS_NOT_QUOTE = "not_quote"

#: 가로를 모르지만 손님이 도면 · 사진을 보냈다 — 묻지 않고 직원이 그림에서 크기를 확인한다(금액 없는 초안 + 직원 참고 줄).
STATUS_DRAWING = "size_in_drawing"
STATUSES: tuple[str, ...] = (STATUS_OK, STATUS_CHECK, STATUS_ASK, STATUS_DRAWING, STATUS_HUMAN, STATUS_NOT_QUOTE)
_MAX_LINES = 40


def _texts(value: Any) -> Optional[list[str]]:
    """글 목록(꼴이 틀리면 ``None``)."""
    if not isinstance(value, list) or len(value) > _MAX_LINES or not all(isinstance(v, str) for v in value):
        return None
    return list(value)


def record_value(status: str, *, lines: Sequence[str] = (), allowed: Sequence[str] = (),
                 code: Optional[str] = None, item_names: Sequence[str] = ()) -> dict[str, Any]:
    """차례 줄에 남길 값(JSON 꼴). 모르는 상태면 ``ValueError``. ``item_names`` = 계산기에 없어 사람에게 넘긴 가구 이름
    (12-16 — 있을 때만 칸을 둔다, 관리자 목록 :mod:`foms.areas.assistant.service.missing_products`)."""
    if status not in STATUSES:
        raise ValueError("모르는 견적 상태")
    value = {"v": RECORD_VERSION, "status": status, "lines": list(lines)[:_MAX_LINES],
             "allowed": list(allowed)[:_MAX_LINES], "code": code}
    if item_names:
        value["item_names"] = list(item_names)[:_MAX_LINES]
    return value


def item_names_from(value: Any) -> tuple[str, ...]:
    """기록의 계산기에 없는 가구 이름(꼴이 틀리면 빈 묶음)."""
    names = _texts(value.get("item_names")) if isinstance(value, Mapping) else None
    return tuple(names or ())


def _ok(value: Any) -> Optional[Mapping[str, Any]]:
    """상태가 '계산됨 · 확인됨'인 기록(아니면 ``None``)."""
    if not isinstance(value, Mapping) or value.get("v") != RECORD_VERSION or value.get("status") != STATUS_OK:
        return None
    return value


def allowed_from(value: Any) -> tuple[str, ...]:
    """다시 검사가 허용 목록에 더할 계산기 값 줄 — '계산됨 · 확인됨'일 때만, 꼴이 틀리면 빈 묶음."""
    record = _ok(value)
    texts = _texts(record.get("allowed")) if record is not None else None
    return tuple(texts or ())


def lines_from(value: Any) -> tuple[str, ...]:
    """두뇌 재료로 다시 쓸 계산 결과 줄('고칠 말' 다시 쓰기) — '계산됨 · 확인됨'일 때만."""
    record = _ok(value)
    texts = _texts(record.get("lines")) if record is not None else None
    return tuple(texts or ())
