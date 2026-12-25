"""실패한 까닭을 화면에 보일 글로 바꾼다."""

from __future__ import annotations

from sqlalchemy.exc import SQLAlchemyError


def _failure_reason(exc: Exception) -> str:
    """실패 사유를 화면에 보일 글로 바꾼다. DB 오류 원문에는 SQL 과 고객 정보가 실려서 가린다."""
    if isinstance(exc, SQLAlchemyError):
        return "저장하는 중에 문제가 생겼습니다. 잠시 뒤에 다시 해 보고, 계속되면 관리자에게 알려 주세요."
    return str(exc)
