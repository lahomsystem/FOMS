"""올리기 요청으로 받은 값을 읽고, 틀리면 거절한다."""

from __future__ import annotations

from typing import Any

from foms.areas.attachments.schemas.categories import (
    DRAWING_ATTACHMENT_EXTRA_EXTENSIONS,
    allowed_erp_attachment_file,
    normalize_attachment_category,
    parse_attachment_item_index,
)
from foms.areas.attachments.schemas.upload_policy import ERP_MEDIA_ALLOWED_EXTENSIONS

NOT_ALLOWED = "이 업로드를 수행할 권한이 없습니다."
WRONG_FILE = "허용되지 않은 파일 형식입니다."


class UploadRefused(Exception):
    """올리기를 거절한다. 화면에 줄 답과 답 번호를 담는다."""

    def __init__(self, answer: str | dict | None, status: int = 400) -> None:
        super().__init__(answer)
        self.body = answer if isinstance(answer, dict) else {"success": False, "message": answer}
        self.status = status


def sent_file(files: Any) -> Any:
    """요청에 담긴 파일."""
    if "file" not in files:
        raise UploadRefused("파일이 없습니다.")
    file = files["file"]
    if not file or file.filename == "":
        raise UploadRefused("파일명이 없습니다.")
    return file


def read_category(raw: Any) -> str:
    """첨부의 종류."""
    category = normalize_attachment_category(raw)
    if not category:
        raise UploadRefused("유효하지 않은 첨부 카테고리입니다.")
    return category


def read_item_index(raw: Any) -> int | None:
    """몇째 품목의 첨부인지. 품목을 고르지 않았으면 None."""
    ok, item_index, error = parse_attachment_item_index(raw)
    if not ok:
        raise UploadRefused(error)
    return item_index


def check_file_name(filename: str, category: str) -> None:
    """올릴 수 없는 파일이면 올릴 수 있는 꼴을 알려 주며 거절한다."""
    if allowed_erp_attachment_file(filename, category):
        return
    allowed = set(ERP_MEDIA_ALLOWED_EXTENSIONS)
    if category == "drawing":
        allowed |= DRAWING_ATTACHMENT_EXTRA_EXTENSIONS
    raise UploadRefused(f"{WRONG_FILE} 지원 형식: {', '.join(sorted(allowed))}")


def is_file_size(size: Any) -> bool:
    """화면이 보낸 파일 크기가 0보다 큰 수인지."""
    return isinstance(size, (int, float)) and not size <= 0


def drawing_folder_for(folder: Any, category: Any) -> Any:
    """도면을 일반 첨부 폴더에 올리겠다고 하면 도면 폴더로 바꾼다. 다른 폴더는 그대로 둔다.

    도면을 넘길 때는 도면 폴더의 파일만 도면으로 보므로, 일반 폴더에 두면 넘길 때 빠진다.
    """
    if not isinstance(folder, str) or not isinstance(category, str) or category.strip().lower() != "drawing":
        return folder
    parts = folder.strip().split("/")
    if len(parts) == 3 and parts[0] == "orders" and parts[1].isdigit() and parts[2] == "attachments":
        return f"orders/{parts[1]}/drawing"
    return folder
