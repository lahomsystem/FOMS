"""올린 폴더나 받은 값으로 첨부의 종류를 정한다."""

from __future__ import annotations

from foms.areas.attachments.schemas.categories import normalize_attachment_category

__all__ = ["resolve_attachment_category"]


def resolve_attachment_category(folder: str, category_param):
    """받은 종류가 있으면 그것으로, 없으면 올린 폴더 이름으로 첨부의 종류를 정한다."""
    if category_param is not None:
        return normalize_attachment_category(category_param) or "measurement"
    parts = folder.split("/")
    if len(parts) >= 2 and parts[0] == "orders" and parts[1].isdigit():
        seg = parts[2] if len(parts) > 2 else "measurement"
        if seg == "drawing_gateway":
            return "drawing"
        if seg == "blueprint":
            return "measurement"
        return normalize_attachment_category(seg) or "measurement"
    return "measurement"
