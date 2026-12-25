"""정산 응답 한 줄을 우리 표의 한 줄로 바꾼다."""

from __future__ import annotations

import logging

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Optional, Sequence

from foms.areas.naver.schemas.settle_fields import _AMOUNT, _DATE

logger = logging.getLogger("foms.services.integrations.naver_commerce.settle_sync")


def parse_settle_date(value: Any) -> Optional[date]:
    """``"YYYY-MM-DD"`` 문자열을 :class:`datetime.date` 로(빈 값·형식 오류는 None).

    날짜에 시각을 붙이지 않는다 — 정산 날짜는 KST 달력 날짜이고, ``DateTime`` 으로 올리면
    naive=UTC 저장 규약과 섞여 하루씩 밀린다.

    Args:
        value: 네이버 원문 값(문자열 또는 ``date``).

    Returns:
        파싱된 날짜 또는 None.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        logger.warning("[NAVER][정산] 날짜 파싱 실패(무시): %r", value)
        return None


def parse_settle_amount(value: Any) -> Optional[Decimal]:
    """네이버 금액을 :class:`~decimal.Decimal` 로 **그대로** 옮긴다(부호 보존·재계산 금지).

    ``float`` 로 받지 않는 이유는 회계 대사다 — 이진 부동소수는 합계가 1원씩 어긋난다.

    Args:
        value: 네이버 원문 값(숫자 또는 숫자 문자열).

    Returns:
        Decimal 또는 None(빈 값·숫자가 아닌 값).
    """
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        logger.warning("[NAVER][정산] 금액 파싱 실패(무시): %r", value)
        return None


def build_row(element: dict, fields: Sequence[tuple[str, str, str]]) -> dict[str, Any]:
    """응답 element 하나를 컬럼 dict 으로 옮긴다(원본은 ``raw_snapshot`` 에 통째로).

    Args:
        element: 네이버 응답 ``elements`` 의 한 항목.
        fields: ``(원문 키, 컬럼명, 종류)`` 지도.

    Returns:
        모델 생성자에 그대로 넘길 수 있는 dict.
    """
    row: dict[str, Any] = {"raw_snapshot": dict(element)}
    for source_key, column, kind in fields:
        value = element.get(source_key)
        if kind == _DATE:
            row[column] = parse_settle_date(value)
        elif kind == _AMOUNT:
            row[column] = parse_settle_amount(value)
        else:
            text = str(value).strip() if value is not None else ""
            row[column] = text or None
    return row
