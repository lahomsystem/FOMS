"""실패한 까닭을 화면에 보일 글로 바꾼다."""

from __future__ import annotations

from foms.areas.naver.service.client_base import CHECK_FIRST, NaverCommerceError
from foms.core.own_words import own_words

_FAILED = "저장하는 중에 문제가 생겼습니다. 잠시 뒤에 다시 해 보고, 계속되면 관리자에게 알려 주세요."
_STOPPED = "받은 자료를 저장하는 중에 문제가 생겼습니다. 잠시 뒤에 다시 해 보고, 계속되면 관리자에게 알려 주세요."


def failure_reason(exc: Exception) -> str:
    """실패 사유를 화면에 보일 글로 바꾼다. 컴퓨터가 만든 글에는 SQL 과 고객 정보가 실릴 수 있어서 가린다."""
    return own_words(exc, _FAILED)


def stopped_because(exc: Exception) -> str:
    """수집이나 정산 동기화가 멈춘 까닭을 화면에 보일 글로 바꾼다.

    네이버가 보낸 까닭과 우리가 쓴 글은 그대로 두고, 그 밖의 글은 가린다. DB 오류의 글에는 SQL 과 고객 정보가 실린다.
    """
    if isinstance(exc, NaverCommerceError):
        return str(exc).replace(CHECK_FIRST, "잠시 뒤 다시 해 주세요.")
    return own_words(exc, _STOPPED)
