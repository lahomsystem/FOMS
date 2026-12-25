"""올릴 수 있는 폴더와 저장 열쇠가 바른지 가린다."""

from __future__ import annotations

import posixpath
import re
from typing import Any, Optional

from foms.areas.attachments.schemas.shape import resolve_attachment_category
from foms.services.orders.order_mutation_policy import user_can

__all__ = [
    "ALLOWED_UPLOAD_SUBFOLDERS",
    "category_upload_allowed",
    "parse_upload_folder",
    "validate_upload_key",
]

#: ``orders/{주문 번호}/`` 바로 뒤에 올 수 있는 폴더. 화면이 실제로 쓰는 것만 있고 나머지는 거절한다.
#: 올리기 표가 저장 열쇠를 지을 때와, 지워도 되는 파일이 그 주문의 것인지 볼 때도 이 목록을 쓴다.
#: 여기서 빠진 종류는 ``attachments`` 폴더로 들어가 나중에 '실측'으로 읽힌다.
ALLOWED_UPLOAD_SUBFOLDERS = frozenset({
    "attachments",
    "measurement",
    "drawing",
    "drawing_gateway",
    "blueprint",
    "construction",
    "as",
    "production",
})

#: 폴더와 파일 이름 한 칸에 쓸 수 있는 글자.
_SAFE_SEGMENT = re.compile(r"^[A-Za-z0-9._-]+$")

#: 첨부 종류마다 올릴 수 있는 권한. 적힌 것 가운데 하나라도 통과하면 된다.
#: 도면은 도면팀 · CS · 영업, 시공과 AS 는 CS · 영업 · 시공팀, 생산은 생산팀과 관리자가 올린다.
#: 여기에 없는 종류는 보기 전용이 아닌 직원이면 누구나 올릴 수 있다.
_CATEGORY_POLICIES: dict[str, tuple[str, ...]] = {
    "drawing": ("DRAWING_TEAM", "ERP_EDIT"),
    "construction": ("CONSTRUCTION_EDIT",),
    "as": ("CONSTRUCTION_EDIT",),
    "measurement": ("STAFF_MUTATION",),
    "production": ("PRODUCTION_EDIT",),
}
_DEFAULT_CATEGORY_POLICIES: tuple[str, ...] = ("STAFF_MUTATION",)


def category_upload_allowed(user: Any, category: Optional[str]) -> bool:
    """이 사람이 이 종류의 첨부를 올려도 되는지 가린다.

    Args:
        user: 지금 사용자. 로그인하지 않았으면 None 이고, 보기 전용 계정과 함께 늘 거절한다.
        category: 정리된 첨부 종류.

    Returns:
        올려도 되면 True.
    """
    policies = _CATEGORY_POLICIES.get((category or "").strip().lower(), _DEFAULT_CATEGORY_POLICIES)
    return any(user_can(policy_id, user) for policy_id in policies)


def _category_for_folder(folder: str) -> str:
    """폴더 이름으로 첨부의 종류를 정한다."""
    return resolve_attachment_category(folder, None)


def parse_upload_folder(
    folder: Any,
) -> tuple[bool, Optional[int], Optional[str], Optional[str], Optional[str]]:
    """화면이 보낸 폴더가 ``orders/{주문 번호}/{올릴 수 있는 폴더}`` 꼴인지 확인한다. 그 아래 폴더가 더 있어도 된다.

    Args:
        folder: 화면이 보낸 폴더.

    Returns:
        ``(통과, 주문 번호, 폴더, 종류, 오류 글)``. 통과하지 못하면 오류 글만 있고 가운데 셋은 None 이다.
    """
    if not isinstance(folder, str) or not folder.strip():
        return False, None, None, None, "folder가 필요합니다."
    raw = folder.strip()
    if raw.startswith("/") or "\\" in raw or "\x00" in raw:
        return False, None, None, None, "유효하지 않은 folder 경로입니다."

    # '..' 이나 겹친 빗금이 있으면 정리한 길이 원래 글자와 달라지므로 거절한다.
    norm = posixpath.normpath(raw)
    if norm != raw or norm.startswith("..") or norm.startswith("/"):
        return False, None, None, None, "유효하지 않은 folder 경로입니다."

    parts = norm.split("/")
    if len(parts) < 3 or parts[0] != "orders" or not parts[1].isdigit():
        return False, None, None, None, "유효하지 않은 folder 경로입니다."
    if parts[2] not in ALLOWED_UPLOAD_SUBFOLDERS:
        return False, None, None, None, "허용되지 않은 업로드 폴더입니다."
    if not all(_SAFE_SEGMENT.match(seg) for seg in parts[2:]):
        return False, None, None, None, "유효하지 않은 folder 경로입니다."

    order_id = int(parts[1])
    return True, order_id, norm, _category_for_folder(norm), None


def validate_upload_key(key: Any, order_id: int) -> tuple[bool, Optional[str], Optional[str]]:
    """다 올렸다고 알려 온 저장 열쇠가 그 주문의 것인지 확인한다. 주문 번호는 글자까지 똑같아야 한다.

    Args:
        key: 화면이 보낸 저장 열쇠.
        order_id: 주소에 적힌 주문 번호.

    Returns:
        ``(통과, 종류, 오류 글)``. 통과하지 못하면 종류는 None 이다.
    """
    if not isinstance(key, str) or not key.strip():
        return False, None, "key가 필요합니다."
    raw = key.strip()
    if raw.startswith("/") or "\\" in raw or "\x00" in raw:
        return False, None, "유효하지 않은 key 경로입니다."

    norm = posixpath.normpath(raw)
    if norm != raw or norm.startswith("..") or norm.startswith("/"):
        return False, None, "유효하지 않은 key 경로입니다."

    parts = norm.split("/")
    # 'orders' · 주문 번호 · 폴더 · 파일 이름까지 적어도 네 칸이어야 한다.
    if len(parts) < 4 or parts[0] != "orders":
        return False, None, "유효하지 않은 key 경로입니다."
    if parts[1] != str(order_id):
        return False, None, "대상 order와 일치하지 않는 key입니다."
    if parts[2] not in ALLOWED_UPLOAD_SUBFOLDERS:
        return False, None, "허용되지 않은 업로드 폴더입니다."
    if not all(_SAFE_SEGMENT.match(seg) for seg in parts[2:]):
        return False, None, "유효하지 않은 key 경로입니다."

    folder = posixpath.dirname(norm)
    return True, _category_for_folder(folder), None
