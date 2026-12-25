"""첨부의 종류 · 올릴 수 있는 파일 꼴 · 품목 번호 읽기."""

from __future__ import annotations

from typing import Any

from foms.areas.attachments.schemas.upload_policy import ERP_MEDIA_ALLOWED_EXTENSIONS

DRAWING_ATTACHMENT_EXTRA_EXTENSIONS = {"pdf", "zip", "dwg", "dxf"}

#: 주문 첨부의 분류. "production" 은 생산 도면에 펜으로 적은 것을 합친 그림이다. 손으로는 생산팀과 관리자만 올린다.
#: 폴더 이름에서 분류를 읽을 때도 이 목록을 쓴다.
ATTACHMENT_CATEGORIES = ("measurement", "drawing", "construction", "as", "production")


def normalize_attachment_category(raw_category):
    """첨부 카테고리 정규화."""
    category = (raw_category or "measurement").strip().lower()
    if category not in ATTACHMENT_CATEGORIES:
        return None
    return category


def parse_attachment_item_index(raw_item_index):
    """제품별 첨부를 위한 item_index 파싱."""
    if raw_item_index is None:
        return True, None, None
    value = str(raw_item_index).strip().lower()
    if value in ("", "null", "none"):
        return True, None, None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return False, None, "item_index는 0 이상의 정수 또는 null 이어야 합니다."
    if parsed < 0:
        return False, None, "item_index는 0 이상의 정수 또는 null 이어야 합니다."
    return True, parsed, None


def parse_as_kind(raw: Any, category: Any) -> str | None:
    """AS 첨부의 종류. 'drawing' 이고 분류가 'as' 일 때만 'drawing', 그 밖은 None(사진).

    Args:
        raw: 요청이 보낸 원값. category: 정규화된 첨부 분류.
    """
    if category != "as":
        return None
    return "drawing" if str(raw or "").strip().lower() == "drawing" else None


def allowed_erp_attachment_file(filename, category="measurement"):
    """ERP Beta 첨부 확장자 검증 (카테고리별 정책)."""
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    allowed_exts = set(ERP_MEDIA_ALLOWED_EXTENSIONS)
    if normalize_attachment_category(category) == "drawing":
        allowed_exts.update(DRAWING_ATTACHMENT_EXTRA_EXTENSIONS)
    return ext in allowed_exts
