"""잠금 대기 시간 초과 판정과 직원용 안내 (advisory lock 호출부 공용).

``lock_as_upload_anchor`` · ``_lock_draft_token_if_supported`` 는 잠금을 기다리다 DB 상한
(lock_timeout · statement_timeout)에 걸리면 DBAPIError 를 위로 올린다. 호출 라우트는 이 오류를
500 + 영어 원문 대신 503 + 한글 안내로 바꿔 돌려준다.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.exc import DBAPIError

from foms.services.db_url_resolver import pg_error_code

# 55P03 lock_not_available · 57014 query_canceled(statement_timeout 이 잠금 대기를 끊을 때)
LOCK_WAIT_SQLSTATES = frozenset({"55P03", "57014"})

LOCK_WAIT_MESSAGE = "다른 사람이 같은 주문을 저장하고 있어요. 잠시 뒤 다시 저장해 주세요."
SAVE_FAILED_MESSAGE = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."

_MAX_CHAIN = 6


def is_lock_wait_timeout(exc: BaseException | None) -> bool:
    """잠금 대기가 DB 상한에 끊긴 오류인가(예외 사슬 안쪽까지 본다).

    Args:
        exc: 잡은 예외.

    Returns:
        DBAPIError 이고 sqlstate 가 55P03 · 57014 이면 True.
    """
    seen = 0
    current = exc
    while current is not None and seen < _MAX_CHAIN:
        if isinstance(current, DBAPIError) and pg_error_code(current) in LOCK_WAIT_SQLSTATES:
            return True
        current = current.__cause__ or current.__context__
        seen += 1
    return False


def lock_wait_timeout_payload() -> dict[str, Any]:
    """503 응답 본문. error · message 둘 다 같은 한글 안내(화면이 어느 칸을 읽어도 한글)."""
    return {"success": False, "error": LOCK_WAIT_MESSAGE, "message": LOCK_WAIT_MESSAGE}
