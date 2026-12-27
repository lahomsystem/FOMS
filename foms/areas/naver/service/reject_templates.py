"""반품 거부 때 쓰는 글 틀을 읽고 저장한다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.return_reject import RETURN_REJECT_FILLS, RETURN_REJECT_REASON_MAX
from foms.core.settings import SettingConflictError, locked_setting, saved_setting, write_setting

#: 글 틀을 저장하는 설정 이름.
REJECT_TEMPLATES_KEY = "naver_return_reject_templates"

#: 목록 상한. 더 많으면 모달에서 고르는 일이 쓰는 일보다 오래 걸린다.
MAX_TEMPLATES = 20

#: 라벨(버튼에 보이는 짧은 말) 상한.
MAX_LABEL_LEN = 20


class RejectTemplateError(Exception):
    """상용구 저장을 진행할 수 없는 상태 — 사유를 사람에게 그대로 보여준다."""


class RejectTemplateConflict(RejectTemplateError):
    """다른 관리자가 먼저 저장했다(낙관적 잠금 충돌)."""

    def __init__(self, message: str, *, current_version: int) -> None:
        super().__init__(message)
        self.current_version = int(current_version)


def sanitize_templates(value: Any) -> list[dict[str, str]]:
    """화면이 보낸 글 틀을 ``[{"label", "text"}]`` 로 고른다. 최대 :data:`MAX_TEMPLATES` 개.

    문장이 비었거나 너무 긴 것은 버린다. 문장 상한은 거부를 보낼 때와 같아야 저장한 글이 잘리지 않는다.
    같은 이름이 또 오면 뒤에 온 것이 이긴다.
    """
    if not isinstance(value, list):
        return []
    by_label: dict[str, dict[str, str]] = {}
    order: list[str] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        label, text = item.get("label"), item.get("text")
        if not isinstance(text, str) or (label is not None and not isinstance(label, str)):
            continue
        text = text.strip()
        label = (label or "").strip()
        if not text or len(text) > RETURN_REJECT_REASON_MAX or len(label) > MAX_LABEL_LEN:
            continue
        if not label:
            label = text[:MAX_LABEL_LEN].strip()
        if label not in by_label:
            order.append(label)
        by_label[label] = {"label": label, "text": text}
        if len(order) >= MAX_TEMPLATES:
            break
    return [by_label[label] for label in order]


def load_templates(session: Session) -> list[dict[str, str]]:
    """지금 쓰는 글 틀. 저장한 것이 없으면 기본 글 틀을 준다."""
    cleaned = sanitize_templates(saved_setting(session, REJECT_TEMPLATES_KEY).value)
    return cleaned or [dict(item) for item in RETURN_REJECT_FILLS]


def templates_version(session: Session) -> int:
    """저장된 글 틀의 판 번호. 저장한 것이 없으면 0."""
    return saved_setting(session, REJECT_TEMPLATES_KEY).version


def save_templates(session: Session, *, items: Any, actor_user_id: Optional[int] = None,
                   if_match_version: Optional[int] = None) -> dict[str, Any]:
    """글 틀 목록을 통째로 바꿔 저장한다. commit 은 부른 쪽이 한다.

    Args:
        if_match_version: 화면이 읽어 간 판 번호. 지금 값과 다르면 저장하지 않는다.

    Returns:
        ``{"templates": [...], "version": int}``.

    Raises:
        RejectTemplateError: 저장할 문장이 하나도 없을 때.
        RejectTemplateConflict: 다른 관리자가 먼저 저장했을 때.
    """
    cleaned = sanitize_templates(items)
    if not cleaned:
        raise RejectTemplateError(
            "저장할 문장이 없습니다 — 이름과 문장을 모두 채우세요"
            "(전부 지우려면 문장을 하나만 남기세요).")

    current = locked_setting(session, REJECT_TEMPLATES_KEY).version
    if if_match_version is not None and int(if_match_version) != current:
        raise _conflict(current)
    try:
        write_setting(session, REJECT_TEMPLATES_KEY, cleaned,
                      description="네이버 반품 거부 상용구(전역 공유, 관리자만 수정)")
    except SettingConflictError as exc:
        raise _conflict(exc.current_version) from exc
    return {"templates": cleaned, "version": current + 1}


def _conflict(current: int) -> RejectTemplateConflict:
    """먼저 저장된 판 번호를 실은 충돌 오류."""
    return RejectTemplateConflict(
        "다른 관리자가 먼저 저장했습니다 — 화면을 새로 고친 뒤 다시 저장하세요.",
        current_version=current)
