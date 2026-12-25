"""취소 · 반품을 보낼 상품주문 번호를 읽고 범위를 가린다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.household import links_of_group
from foms.core.answers import refused
from foms.core.auth import current_user
from foms.services.feature_flags import is_naver_partial_claim_enabled
from models import ExternalOrderLink


def _link_by_id(db, link_id: int) -> Optional[ExternalOrderLink]:
    """네이버에서 온 줄 하나를 번호로 읽는다. 없으면 None."""
    return (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == "NAVER")
        .first()
    )


def _normalize_product_order_ids(values: list[Any]) -> list[str]:
    """상품주문 번호를 글자로 바꾸고 빈 값과 겹치는 값을 뺀다. 받은 차례는 그대로다."""
    seen: list[str] = []
    for value in values:
        text = str(value if value is not None else "").strip()
        if text and text not in seen:
            seen.append(text)
    return seen


def _parse_product_order_ids(payload: dict) -> tuple[Optional[list[str]], str]:
    """요청에서 고른 상품주문 번호를 읽어 ``(번호들, 오류 글)`` 로 준다.

    ``product_order_ids`` 가 아예 없으면 집 전체라는 뜻이고 번호 자리에 None 을 준다. 빈 목록은 집 전체로 보지 않고
    오류로 답한다. 아무것도 안 골랐는데 모두 취소되는 일을 막는다.
    """
    if "product_order_ids" not in payload:
        return None, ""
    raw = payload.get("product_order_ids")
    if not isinstance(raw, list):
        return None, "대상 상품주문 목록이 올바르지 않습니다."
    ids = _normalize_product_order_ids(raw)
    if not ids:
        return None, "대상 상품주문을 고르세요."
    return ids, ""


def _claim_scope_or_error(db, link: Optional[ExternalOrderLink], link_id: int,
                          payload: dict) -> tuple[Optional[list[str]], Optional[tuple[Any, int]]]:
    """취소 · 반품할 상품주문 번호를 가려 ``(번호들, None)`` 이나 ``(None, 거절하는 답)`` 으로 준다.

    둘 다 None 이면 고른 것이 없으니 집 전체를 처리하라는 뜻이다. 일부만 고르는 기능이 꺼져 있거나, 그 집에 없는
    번호가 하나라도 섞여 있으면 거절한다.
    """
    ids, error = _parse_product_order_ids(payload)
    if error:
        return None, refused(error, 400)
    if ids is None:
        return None, None
    user = current_user()
    if not is_naver_partial_claim_enabled(user.id if user else None):
        return None, refused("이 화면에서는 일부 상품주문만 고를 수 없습니다.", 403)
    if link is None:
        return None, refused(f"수집 기록을 찾을 수 없습니다 (link {link_id}).", 404)
    known = {str(row.external_id or "").strip() for row in links_of_group(db, link_id)}
    unknown = [pid for pid in ids if pid not in known]
    if unknown:
        return None, refused("이 주문에 없는 상품주문입니다: " + ", ".join(unknown), 400)
    return ids, None
