"""도면 칸에 올려도 되는 파일인지 본다."""

from __future__ import annotations

from typing import Any, Optional

__all__ = [
    "ACK_FIELD",
    "DRAWING_FINAL_EXISTS",
    "drawing_final_ack_block",
    "drawing_final_count",
]

#: 확인을 마쳤다는 요청 필드(form·JSON 공용).
ACK_FIELD = "ack_drawing_final"

#: 확인 없이 올렸을 때 돌려주는 오류 코드.
DRAWING_FINAL_EXISTS = "DRAWING_FINAL_EXISTS"
_TRUTHY = {"1", "true", "yes", "on"}

#: 확인 없이 올려도 되는 팀 — 도면팀은 자기 도면을 올린다.
_EXEMPT_TEAMS = frozenset({"DRAWING"})


def drawing_final_count(structured_data: Any) -> int:
    """도면팀 전달본(``drawing_current_files``) 장수. key 가 없는 항목은 세지 않는다."""
    sd = structured_data if isinstance(structured_data, dict) else {}
    files = sd.get("drawing_current_files")
    if not isinstance(files, list):
        return 0
    return sum(1 for f in files if isinstance(f, dict) and str(f.get("key") or "").strip())


def _is_truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in _TRUTHY


def drawing_final_ack_block(
    user: Any, order: Any, category: Optional[str], ack: Any,
) -> Optional[tuple[dict, int]]:
    """확인이 필요한데 없으면 ``(응답 dict, 409)``, 아니면 ``None``.

    Args:
        user: 올리는 사용자(``team`` 속성). 없으면 면제하지 않는다.
        order: 대상 주문(``structured_data`` 속성).
        category: 정규화된 첨부 분류.
        ack: 요청의 ``ack_drawing_final`` 값.
    """
    if str(category or "").strip().lower() != "drawing":
        return None
    team = str(getattr(user, "team", "") or "").strip().upper()
    if team in _EXEMPT_TEAMS:
        return None
    count = drawing_final_count(getattr(order, "structured_data", None))
    if count <= 0 or _is_truthy(ack):
        return None
    message = (
        f"도면팀 최종 도면이 이미 ERP 에 있습니다({count}장). "
        "고객 컨펌은 '도면 수령 확인'으로 끝나고, 발주 PUSH 에도 자동으로 들어갑니다. "
        "도면을 고쳐야 하면 '수정 요청'을 쓰세요."
    )
    return {
        "success": False,
        "data": {"count": count},
        "error": DRAWING_FINAL_EXISTS,
        "message": message,
    }, 409
