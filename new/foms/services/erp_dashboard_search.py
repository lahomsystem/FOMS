"""ERP 주문·출고 대시보드 공통 전역 검색용 SQLAlchemy 조건."""

from __future__ import annotations

import unicodedata
from typing import Any, Iterable

from sqlalchemy import String, and_, cast, or_
from sqlalchemy.orm import Query

from foms.services.erp_search_text_column import erp_search_text_clause
from foms.services.phone_search import extract_phone_digit_query
from models import Order

# Legacy SLG measurement dashboards (지방·수도권·자가실측) 렌더 상한.
# 이 보드들은 캡으로 뽑은 뒤 **파이썬에서 상태·날짜로 섹션을 나눈다**. 캡이 모집단보다
# 작으면 특정 섹션이 통째로 빈다(2026-08-23 도면 작업실 사고와 같은 구조). 운영 실측
# 모집단은 수도권 alert 후보가 최대 949건이라 500 은 이미 부족했다 — 폭주 가드로만
# 남도록 상향하고, 캡 발동은 _fetch_legacy_dashboard_orders 가 로그로 남긴다.
LEGACY_DASHBOARD_ORDER_LIMIT = 2000


def _strip_ilike_pattern(pattern: str) -> str:
    """``%{q}%`` ILIKE 패턴에서 원문 검색어 추출."""
    text = pattern or ""
    if text.startswith("%") and text.endswith("%") and len(text) >= 2:
        return text[1:-1]
    return text


def _phone_search_clause(raw: str, search_term: str) -> Any:
    """
    전화번호 검색 — digit-heavy 입력은 ``erp_phone_digits`` 부분 일치(trgm 인덱스) 사용.

    Args:
        raw: 사용자 원문 검색어.
        search_term: ``%{raw}%`` ILIKE 패턴.

    Returns:
        SQLAlchemy 술어.
    """
    digits = extract_phone_digit_query(raw)
    if digits:
        return or_(
            and_(
                Order.erp_phone_digits.isnot(None),
                Order.erp_phone_digits.contains(digits),  # perf-ok: ix_orders_erp_phone_digits_trgm
            ),
            Order.phone.ilike(search_term),  # perf-ok: ix_orders_phone_trgm
        )
    return Order.phone.ilike(search_term)  # perf-ok: ix_orders_phone_trgm


def _order_id_match_clause(raw: str, search_term: str) -> Any:
    """주문 ID 정확 일치 또는 cast id ILIKE."""
    try:
        order_id = int(raw)
        if order_id > 0:
            return Order.id == order_id
    except ValueError:
        pass
    return Order.id.cast(String).ilike(search_term)  # perf-ok: ix_orders_id_text_trgm


def erp_measurement_main_search_predicate(search_term: str) -> Any:
    """
    Hot path ``/erp/measurement`` — 고객·담당·주소 + SD blob (전화 제외).

    Args:
        search_term: ``%{q}%`` ILIKE 패턴.

    Returns:
        SQLAlchemy ``or_(...)`` 술어.
    """
    return or_(
        Order.customer_name.ilike(search_term),  # perf-ok: ix_orders_customer_name_trgm
        Order.manager_name.ilike(search_term),  # perf-ok: ix_orders_manager_name_trgm
        Order.address.ilike(search_term),  # perf-ok: ix_orders_address_trgm
        and_(
            Order.is_erp_order == True,
            cast(Order.structured_data, String).ilike(search_term),  # perf-ok: ix_orders_structured_data_text_trgm
        ),
    )


def apply_legacy_dashboard_search_filter(
    query: Query,
    raw_q: str,
    *,
    extra_columns: Iterable[Any] = (),
    include_phone: bool = True,
    include_manager: bool = False,
    include_order_id: bool = True,
) -> Query:
    """
    Legacy measurement dashboards (regional/metro/self) 공통 검색 OR 필터.

    Args:
        query: SQLAlchemy query.
        raw_q: 사용자 검색어.
        extra_columns: route별 추가 ILIKE 컬럼 (product, notes, regional_memo 등).
        include_phone: True면 phone digit 인덱스 또는 ilike.
        include_manager: True면 manager_name (trgm).
        include_order_id: True면 id 정확/부분 일치.

    Returns:
        필터 적용된 query.
    """
    raw = (raw_q or "").strip()
    if not raw:
        return query
    search_term = f"%{raw}%"
    clauses: list[Any] = [
        Order.customer_name.ilike(search_term),  # perf-ok: ix_orders_customer_name_trgm
        Order.address.ilike(search_term),  # perf-ok: ix_orders_address_trgm
    ]
    if include_order_id:
        clauses.append(_order_id_match_clause(raw, search_term))
    if include_manager:
        clauses.append(Order.manager_name.ilike(search_term))  # perf-ok: ix_orders_manager_name_trgm
    if include_phone:
        clauses.append(_phone_search_clause(raw, search_term))
    for col in extra_columns:
        clauses.append(col.ilike(search_term))  # perf-ok: ix_orders_product_trgm
    return query.filter(or_(*clauses))


def erp_order_dashboard_search_predicate(
    search_term: str,
    *,
    include_structured_data_blob: bool = False,
    customer_contact_only: bool = False,
    raw_query: str | None = None,
):
    """
    ERP 화면에 노출되는 주요 컬럼 및 structured_data 가시 경로에 대한 ilike OR 조건.

    주문 작업 큐(`/erp/dashboard`)는 ``customer_contact_only=True``로 고객명·전화·주소만
    검색하고 실제 협력사 주문의 회사명도 찾는다(일반 담당자·발주자 이름 혼동 방지).
    ``include_structured_data_blob=False``로
    항목 메모 등 비노출 JSON 깊은 구간이 검색에 걸리지 않게 한다.

    출고 대시보드는 시공자 등 깊은 필드를 찾기 위해 ``include_structured_data_blob=True``로
    JSON 전체 문자열 ilike를 추가한다.

    Args:
        search_term: ``%{q}%`` 형태 ILIKE 패턴.
        include_structured_data_blob: True이면 ``cast(structured_data, String).ilike`` 추가.
        customer_contact_only: True이면 고객명·전화·주소(컬럼+SD parties.customer·site)만.
        raw_query: phone digit 인덱스 분기용 원문(미지정 시 search_term에서 추출).

    Returns:
        SQLAlchemy ``or_(...)`` 술어.
    """
    if not include_structured_data_blob:
        # 짧은 낱말(두 글자 이하)은 trigram 이 없어 가지 19개가 표를 다 훑는다 — DB 가 채운 칸 하나만 본다
        # (칸이 없거나 PostgreSQL 이 아니거나 환경변수로 껐으면 None → 아래 옛 조건).
        short_clause = erp_search_text_clause(search_term, customer_contact_only=customer_contact_only)
        if short_clause is not None:
            return short_clause
    raw = (raw_query or _strip_ilike_pattern(search_term)).strip()
    if customer_contact_only:
        # 가지마다 trgm 인덱스가 있어야 BitmapOr 가 된다 — 경로 옆 주석이 그 인덱스다
        # (tests/performance/test_search_trgm_index_contract.py 가 식을 대조한다).
        structured_visible_fields = [
            Order.structured_data["parties"]["customer"]["name"].as_string(),  # ix_orders_sd_customer_name_trgm
            Order.structured_data["parties"]["customer"]["phone"].as_string(),  # ix_orders_sd_customer_phone_trgm
            Order.structured_data["site"]["address_full"].as_string(),  # ix_orders_sd_site_address_full_trgm
            Order.structured_data["site"]["address_main"].as_string(),  # ix_orders_sd_site_address_main_trgm
        ]
        clauses = [
            Order.customer_name.ilike(search_term),  # perf-ok: ix_orders_customer_name_trgm
            _phone_search_clause(raw, search_term),
            Order.address.ilike(search_term),  # perf-ok: ix_orders_address_trgm
            and_(
                Order.partner_org_id.isnot(None),
                Order.structured_data["parties"]["orderer"]["name"].as_string().ilike(search_term),  # perf-ok: ix_orders_sd_orderer_name_trgm
            ),
            *[
                and_(Order.is_erp_order == True, field.ilike(search_term))  # perf-ok: 경로 옆 주석의 trgm 인덱스
                for field in structured_visible_fields
            ],
        ]
    else:
        # 가지마다 trgm 인덱스가 있어야 BitmapOr 가 된다 — 경로 옆 주석이 그 인덱스다.
        # 가지를 더하면 같은 식의 인덱스도 마이그레이션·models 에 더한다(계약 테스트가 대조한다).
        # manager 는 ``->>`` 식 전용 인덱스다(``-> 'name'`` 식의 ix_orders_sd_manager_name_trgm 은 못 쓴다).
        structured_visible_fields = [
            Order.structured_data["parties"]["customer"]["name"].as_string(),  # ix_orders_sd_customer_name_trgm
            Order.structured_data["parties"]["customer"]["phone"].as_string(),  # ix_orders_sd_customer_phone_trgm
            Order.structured_data["parties"]["manager"]["name"].as_string(),  # ix_orders_sd_manager_name_text_trgm
            Order.structured_data["parties"]["orderer"]["name"].as_string(),  # ix_orders_sd_orderer_name_trgm
            # 주문한 사람(ORDERER-AXIS-01). 발주사 자리에서 갈라져 나온 값이라, 여기에
            # 없으면 수집 주문을 주문자 이름·번호로 찾던 동작이 조용히 사라진다.
            Order.structured_data["parties"]["buyer"]["name"].as_string(),  # ix_orders_sd_buyer_name_trgm
            Order.structured_data["parties"]["buyer"]["phone"].as_string(),  # ix_orders_sd_buyer_phone_trgm
            Order.structured_data["site"]["address_full"].as_string(),  # ix_orders_sd_site_address_full_trgm
            Order.structured_data["site"]["address_main"].as_string(),  # ix_orders_sd_site_address_main_trgm
            Order.structured_data["items"][0]["product_name"].as_string(),  # ix_orders_sd_items0_product_name_trgm
            Order.structured_data["items"][0]["name"].as_string(),  # ix_orders_sd_items0_name_trgm
            Order.structured_data["schedule"]["measurement"]["date"].as_string(),  # ix_orders_sd_meas_date_trgm
            Order.structured_data["schedule"]["measurement"]["time"].as_string(),  # ix_orders_sd_meas_time_trgm
            Order.structured_data["schedule"]["construction"]["date"].as_string(),  # ix_orders_sd_construction_date_trgm
        ]

        clauses = [
            Order.id.cast(String).ilike(search_term),  # perf-ok: ix_orders_id_text_trgm
            Order.customer_name.ilike(search_term),  # perf-ok: ix_orders_customer_name_trgm
            _phone_search_clause(raw, search_term),
            Order.address.ilike(search_term),  # perf-ok: ix_orders_address_trgm
            Order.product.ilike(search_term),  # perf-ok: ix_orders_product_trgm
            Order.manager_name.ilike(search_term),  # perf-ok: ix_orders_manager_name_trgm
            *[
                and_(Order.is_erp_order == True, field.ilike(search_term))  # perf-ok: 경로 옆 주석의 trgm 인덱스
                for field in structured_visible_fields
            ],
        ]
    if include_structured_data_blob:
        clauses.append(
            and_(
                Order.is_erp_order == True,
                cast(Order.structured_data, String).ilike(search_term),  # perf-ok: ix_orders_structured_data_text_trgm
            )
        )
    return or_(*clauses)


def strip_order_hash(token: str) -> str:
    """``#5335`` → ``5335``. 카드에 주문번호가 ``#5335`` 로 찍혀 있어 그대로 치는 경우다.

    ``#`` 뒤가 숫자일 때만 벗긴다 — 그 밖의 ``#`` 은 검색어의 일부다. 벗기지 않으면
    후보는 뽑혀도 분류기가 ``"#5335" in "5335"`` 로 비교해 버렸다(2026-09-29 스테이징
    60건 표본: 미리보기·이력 화면 모두 0건).
    """
    text = (token or "").strip()
    if text.startswith("#") and text[1:].strip().isdigit():
        return text[1:].strip()
    return text


def search_query_tokens(raw_q: str | None) -> list[str]:
    """검색어 → 낱말 목록(낱말끼리는 AND·어순 무관으로 쓴다).

    - 숫자·하이픈·공백만으로 된 검색어는 전화번호를 띄어 친 것이라 **한 낱말로 붙인다**.
      나누면 "010 8201 6514" 의 "8201" 이 4자리 규칙(전화 끝자리)에 걸려 0건이 된다
      (2026-09-29 스테이징에서 확인한 회귀).
    - ``#5335`` 는 ``5335`` 로(:func:`strip_order_hash`).
    """
    text = unicodedata.normalize("NFC", str(raw_q or "")).strip()
    compact = "".join(text.split())
    if not compact:
        return []
    if any(ch.isdigit() for ch in compact) and all(ch.isdigit() or ch == "-" for ch in compact):
        return [compact]
    return [tok for tok in (strip_order_hash(part) for part in text.split()) if tok]


def visible_order_search_clause(raw_q: str):
    """화면에 보이는 필드만 보는 한 낱말 검색 술어 — 과거 이력·통합 검색이 같이 쓴다.

    structured_data 전체 문자열 ILIKE 는 시각(``...065142``)·금액(``1865140``)·uid·
    네이버 주문번호까지 뒤져, "6514" 검색이 전화번호와 무관한 주문 9건을 끌고 왔다
    (2026-09-29 운영). 그래서 ERP 대시보드와 같은 가시 경로 술어를 쓴다.

    숫자 4자리는 전화번호 뒷자리로 본다: 주문번호 정확 일치 + 전화번호 끝 4자리.
    ``010-6514-1234`` 처럼 가운데 자리는 ``-`` 가 뒤따르므로 걸리지 않는다.

    Args:
        raw_q: 낱말 하나(:func:`search_query_tokens` 결과).

    Returns:
        SQLAlchemy 술어.
    """
    q = raw_q.strip()
    if len(q) == 4 and q.isdigit():
        tail = rf"{q}($|[^0-9-])"
        sd_phones = (
            Order.structured_data["parties"]["customer"]["phone"].as_string(),  # ix_orders_sd_customer_phone_trgm
            Order.structured_data["parties"]["buyer"]["phone"].as_string(),  # ix_orders_sd_buyer_phone_trgm
        )
        return or_(
            Order.id == int(q),
            Order.phone.regexp_match(tail),  # perf-ok: ix_orders_phone_trgm
            and_(
                Order.is_erp_order == True,
                or_(*[field.regexp_match(tail) for field in sd_phones]),  # perf-ok: 경로 옆 주석의 trgm 인덱스(정규식도 탄다)
            ),
        )
    return erp_order_dashboard_search_predicate(f"%{q}%", raw_query=q)


# 출고 검색 포커스 날짜: OrderScheduleDate 후보 범위 (오늘 기준 ±일수)
SHIPMENT_SEARCH_FOCUS_SCHEDULE_HALF_RANGE_DAYS = 730
