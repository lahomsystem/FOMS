"""주문 structured_data 에서 값을 읽어 다듬는 가벼운 공용 함수.

주문 저장 API · 필드 수정 API · 주문 목록 웹이 같은 모양으로 읽던 두 함수를 한 벌로 둔다.
표준 라이브러리만 쓴다(무거운 모듈을 끌어오지 않는다).
"""
from __future__ import annotations

import re
from typing import Any

__all__ = [
    "first_product_name_from_structured_data",
    "normalize_construction_workers",
    "strip_worker_name_digits",
]

# 글자 바로 뒤에 붙은 숫자(띄어 쓴 것 포함) — '고동일145' · '장동준 23'
_TRAILING_DIGITS = re.compile(r"(?<=[가-힣A-Za-z])\s*\d+$")


def strip_worker_name_digits(name: str) -> str:
    """시공자 이름 끝에 붙은 숫자를 뗀다 — 숫자가 붙으면 계정 이름과 달라져 그 사람 '내 일정'에서 빠진다(사장님 2026-12-17).

    운영 시공자 이름(출고 설정 목록 · 모든 주문)에 숫자로 끝나는 이름은 하나도 없다(12-17 운영 조회, #5960 한 건만 잘못 적힘).
    """
    return _TRAILING_DIGITS.sub("", name).strip()


def first_product_name_from_structured_data(structured_data: dict) -> str:
    """items 중 이름이 있는 첫 제품의 이름을 돌려준다(없으면 빈 문자열)."""
    items = structured_data.get('items') or []
    if not isinstance(items, list):
        return ''
    for item in items:
        if not isinstance(item, dict):
            continue
        product_name = (item.get('product_name') or item.get('name') or '').strip()
        if product_name:
            return product_name
    return ''


def normalize_construction_workers(value: Any) -> list[str]:
    """쉼표 · 줄바꿈 · 리스트로 들어온 시공자 입력을 겹침 없는 이름 목록으로 바꾼다."""
    if isinstance(value, list):
        raw_values = value
    else:
        raw_values = str(value or '').replace('\n', ',').split(',')
    workers: list[str] = []
    for item in raw_values:
        if isinstance(item, dict):
            raw_name = item.get('name') or item.get('text') or item.get('value') or ''
        else:
            raw_name = item
        name = strip_worker_name_digits(str(raw_name or '').strip())
        if name and name not in workers:
            workers.append(name)
    return workers
