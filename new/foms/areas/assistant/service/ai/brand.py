"""AI 가 상담에 답하는 브랜드의 코드와 이름."""

from __future__ import annotations

from foms.core.company import current_company

__all__ = ["BRAND_MARK", "ai_brands", "with_brand"]

#: 지시문에서 브랜드 이름이 들어갈 자리.
BRAND_MARK = "<브랜드>"


def ai_brands() -> dict[str, str]:
    """AI 가 답하는 브랜드의 코드와 이름을 준다. 그런 브랜드가 없는 회사면 비어 있다."""
    brand = current_company().ai_brand
    return {brand.code: brand.label} if brand else {}


def with_brand(text: str) -> str:
    """지시문의 브랜드 자리에 지금 회사의 브랜드 이름을 넣는다."""
    return text.replace(BRAND_MARK, next(iter(ai_brands().values()), ""))
