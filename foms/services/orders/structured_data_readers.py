"""주문 structured_data 에서 값을 읽어 다듬는 가벼운 공용 함수.

주문 저장 API · 필드 수정 API · 주문 목록 웹이 같은 모양으로 읽던 두 함수를 한 벌로 둔다.
표준 라이브러리만 쓴다(무거운 모듈을 끌어오지 않는다).
"""
from __future__ import annotations

from typing import Any

__all__ = [
    "first_product_name_from_structured_data",
    "normalize_construction_workers",
]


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
        name = str(raw_name or '').strip()
        if name and name not in workers:
            workers.append(name)
    return workers
