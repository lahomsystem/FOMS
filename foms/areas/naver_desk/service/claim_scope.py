"""취소 · 반품을 보낼 상품주문 번호를 읽고 범위를 가린다."""

from __future__ import annotations

from typing import Any, Optional

from flask import jsonify, session

from foms.areas.naver.service.household import links_of_group
from foms.services.feature_flags import is_naver_partial_claim_enabled
from models import ExternalOrderLink


def _link_by_id(db, link_id: int) -> Optional[ExternalOrderLink]:
    """수집 링크 1건을 채널까지 확인해 읽는다.

    Args:
        db: 요청 스코프 DB 세션.
        link_id: 링크 id.

    Returns:
        네이버 수집 링크(없으면 None).
    """
    return (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == "NAVER")
        .first()
    )


def _normalize_product_order_ids(values: list[Any]) -> list[str]:
    """상품주문 id 목록을 **문자열 리스트**로 정규화한다 (NVCLAIM-PARTIAL-01 계약 §0).

    ``str(x).strip()`` → 빈 값 제거 → 순서 보존 중복 제거. 요청 본문·쿼리·DOM 어디서
    왔든 같은 함수로 굳혀야 서비스(:func:`fulfillment.resolve_claim_scope`)와 어휘가 같다.

    Args:
        values: 원본 값 목록(문자열·숫자 섞여 올 수 있다).

    Returns:
        정규화된 id 목록(빈 목록 가능).
    """
    seen: list[str] = []
    for value in values:
        text = str(value if value is not None else "").strip()
        if text and text not in seen:
            seen.append(text)
    return seen


def _parse_product_order_ids(payload: dict) -> tuple[Optional[list[str]], str]:
    """요청 본문의 ``product_order_ids`` 를 읽는다 (NVCLAIM-PARTIAL-01 계약 §3).

    의미 3종을 여기서 가른다: **키 부재 = None(집 전체, 오늘 동작)** · 리스트가 아니면
    오류 · 정규화 뒤 빈 목록이면 오류("빈 선택 = 전체" 해석은 어디에도 없다 — 계약 C2).

    Args:
        payload: ``request.get_json()`` 결과(dict).

    Returns:
        ``(ids 또는 None, 오류문)``. 오류문이 비어 있지 않으면 400 사유다.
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
    """취소·반품 라우트의 **대상 상품주문 목록** 판정 — 두 라우트가 이 함수 하나를 쓴다.

    판정 순서(계약 §3): 목록 파싱 오류 400 → 목록이 있는데 일부선택 게이트가 꺼져 있으면
    403 → 링크 없음 404 → 집(:func:`fulfillment.links_of_group`) 밖 id 400. 목록이 없으면
    (키 부재) 아무것도 확인하지 않고 ``(None, None)`` — 오늘 경로 그대로다.

    Args:
        db: 요청 스코프 DB 세션.
        link: :func:`_link_by_id` 결과(없으면 None).
        link_id: 경로의 링크 id.
        payload: 요청 본문 dict.

    Returns:
        ``(ids, None)`` 이면 계속 진행, ``(None, (응답, 상태코드))`` 면 그대로 돌려준다.
    """

    def _fail(message: str, status: int) -> tuple[Optional[list[str]], tuple[Any, int]]:
        return None, (jsonify({"success": False, "data": None, "error": message}), status)

    ids, error = _parse_product_order_ids(payload)
    if error:
        return _fail(error, 400)
    if ids is None:
        return None, None
    if not is_naver_partial_claim_enabled(session.get("user_id")):
        return _fail("이 화면에서는 일부 상품주문만 고를 수 없습니다.", 403)
    if link is None:
        return _fail(f"수집 기록을 찾을 수 없습니다 (link {link_id}).", 404)
    known = {str(row.external_id or "").strip() for row in links_of_group(db, link_id)}
    unknown = [pid for pid in ids if pid not in known]
    if unknown:
        return _fail("이 주문에 없는 상품주문입니다: " + ", ".join(unknown), 400)
    return ids, None
