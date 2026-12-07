"""도면 마법사 자동 채움 defaults (서버 계산 SSOT).

도면 작업실 "도면 마법사" 페이지가 저장 상태 없이 최초 로드될 때 주문
``structured_data`` 로부터 폼 셀 기본값을 계산한다. 설계서
``docs/specs/2026-07-06-drawing-wizard_SPEC.md`` §4 매핑표가 계약이다.

모든 값은 문자열이며(``checks`` 제외), None은 항상 빈 문자열로 정규화한다.
'상담'(ERP 폼 placeholder)은 빈칸으로 처리한다.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import object_session
from sqlalchemy.orm.exc import UnmappedInstanceError

from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.erp_template_filters import (
    format_phone_no_prefix,
    item_spec_w300_display,
)
from foms.services.auth.partner_scope import partner_drawing_manager_name
from foms.services.partners.logo import partner_logo_mode
from foms.services.shipment import orderer_logos

__all__ = ["build_wizard_defaults", "resolve_assignee_drew_en"]

_CONSULT_PLACEHOLDER = "상담"

# 헤더 체크박스 8키 (설계서 §5). 기본값은 전부 False.
_WIZARD_CHECK_KEYS = (
    "d_site",
    "d_double",
    "d_order",
    "p_prod",
    "p_glass",
    "p_light",
    "p_handle",
    "p_etc",
)


def _as_str(value: Any) -> str:
    """None은 빈 문자열로, 그 외는 ``str()`` 로 강제 변환한다."""
    return "" if value is None else str(value)


def _consult_strip(value: Any) -> str:
    """'상담' placeholder(공백 strip 후 정확 일치)는 빈칸으로, 그 외는 문자열로 반환."""
    text = _as_str(value)
    return "" if text.strip() == _CONSULT_PLACEHOLDER else text


def _extract_items(sd: dict[str, Any]) -> list[dict[str, Any]]:
    """structured_data에서 제품 항목 리스트를 정규화 추출한다(erp_product_items 규칙)."""
    raw = sd.get("items") or sd.get("products") or sd.get("product_items") or []
    if isinstance(raw, dict):
        raw = [raw]
    return [item for item in list(raw) if isinstance(item, dict)]


def _join_product_names(items: list[dict[str, Any]]) -> str:
    """비어 있지 않은 제품명을 ' / ' 로 조인한다."""
    names = []
    for item in items:
        name = _as_str(item.get("product_name")).strip()
        if name:
            names.append(name)
    return " / ".join(names)


def _site_spec(item: dict[str, Any]) -> str:
    """width×depth×height(셋 다 있을 때), 아니면 ``spec`` 원문(없으면 빈칸)."""
    width = item.get("width") or item.get("spec_width")
    depth = item.get("depth") or item.get("spec_depth")
    height = item.get("height") or item.get("spec_height")
    if width and depth and height:
        return f"{width}×{depth}×{height}"
    return _as_str(item.get("spec"))


def _spec_w300(item: dict[str, Any]) -> str:
    """단일 item의 시공 자수(W합/300) 표시값. 없으면 빈칸, 숫자는 ``str()`` 캐스팅."""
    if not item:
        return ""
    value = item_spec_w300_display(item)
    if value is None or value == "":
        return ""
    return str(value)


def _misc(item: dict[str, Any]) -> str:
    """misc 값('상담'→빈칸), 비어 있으면 ``option_detail`` 로 폴백한다."""
    misc = _consult_strip(item.get("misc"))
    return misc or _consult_strip(item.get("option_detail"))


def _korean_month_day(yyyymmdd: str) -> str:
    """'YYYY-MM-DD'를 'M월 D일'로 변환한다. 파싱 실패 시 원문 그대로."""
    parts = yyyymmdd.split("-")
    if len(parts) == 3:
        try:
            return f"{int(parts[1])}월 {int(parts[2])}일"
        except (TypeError, ValueError):
            return yyyymmdd
    return yyyymmdd


def _resolve_construction_dates(order: Any, sd: dict[str, Any]) -> list[str]:
    """워크벤치 ``_resolve_construction_date_display`` 규칙으로 정규화된 시공일 리스트."""
    raw = ((sd.get("schedule") or {}).get("construction") or {}).get("date")
    if raw:
        if isinstance(raw, str):
            parts = [part.strip() for part in raw.split(",") if part.strip()]
            dates = [value for value in (_normalize_date_to_yyyymmdd(p) for p in parts) if value]
            if dates:
                return dates
        else:
            single = _normalize_date_to_yyyymmdd(raw)
            if single:
                return [single]
    fallback = _normalize_date_to_yyyymmdd(getattr(order, "erp_construction_date", None))
    return [fallback] if fallback else []


def _format_construction_date(order: Any, sd: dict[str, Any]) -> str:
    """정규화된 시공일 리스트를 'M월 D일' 한글 표기로 변환해 ', ' 로 조인한다."""
    return ", ".join(_korean_month_day(d) for d in _resolve_construction_dates(order, sd))


def _resolve_logo(
    manager_name: str,
    orderer_name: str = "",
    entries: Any = None,
    manager_names: Any = (),
) -> str:
    """도면 양식 로고 키.

    ① 출고 설정 '발주사 로고' 목록에 든 이름이 발주사 칸(``parties.orderer.name``)에 있으면
    ``orderer:<id>``(지점 표기 '베니시모 오산점' 도 포함). ② 없으면 영업 담당자 이름들에 있을 때 같은 값.
    ③ 그 외는 담당자명에 '라홈'이 있으면 ``lahom``, 없으면 ``haud``.

    Args:
        manager_name: 담당자명(``parties.manager.name``).
        orderer_name: 발주사명(``parties.orderer.name``).
        entries: 발주사 로고 목록(None 이면 기본 목록 — 설정을 읽지 않는 호출용).
        manager_names: 영업 담당자 이름들(``parties.manager.name`` + ``names``). 비면 ``manager_name`` 만 본다.

    Returns:
        ``orderer:<id>`` | ``lahom`` | ``haud``.
    """
    pool = list(entries) if entries is not None else orderer_logos.load_entries(None)
    names = list(manager_names or ([manager_name] if manager_name else []))
    logo_id = orderer_logos.resolve_orderer_logo_id(pool, orderer_name, names)
    if logo_id:
        return orderer_logos.LOGO_KEY_PREFIX + logo_id
    if "라홈" in (manager_name or ""):
        return "lahom"
    return "haud"


def _order_logo_entries(order: Any) -> list[dict[str, Any]]:
    """그 주문의 세션으로 발주사 로고 목록을 읽는다(세션이 없으면 기본 목록)."""
    try:
        db = object_session(order)
    except UnmappedInstanceError:  # DB 에 안 매인 주문(시험 · 미리보기) — 기본 목록
        db = None
    return orderer_logos.load_entries(db)


def _first_drawing_assignee_name(sd: dict[str, Any]) -> str:
    """``sd.drawing_assignees`` 첫 유효 담당자의 한글명(없으면 빈 문자열).

    원소는 ``{"id", "name"}`` dict가 표준이나 문자열 형태도 방어적으로 허용한다.
    """
    assignees = sd.get("drawing_assignees") or []
    if not isinstance(assignees, list):
        return ""
    for assignee in assignees:
        if isinstance(assignee, dict):
            name = _as_str(assignee.get("name")).strip()
        else:
            name = _as_str(assignee).strip()
        if name:
            return name
    return ""


def _resolve_drew(sd: dict[str, Any], current_user: Any) -> str:
    """DREW 셀 기본값을 폴백 체인으로 결정한다.

    우선순위: (1) 도면 담당자 한글명→설정 영문명(``drawing_manager_en``) 매핑,
    (2) 매핑이 없으면 담당자 한글명, (3) 담당자 미지정이면 ``current_user.name``.

    담당자가 지정돼 있을 때만 설정 로더를 호출한다(레거시 경로 불필요 I/O 방지).
    ``load_erp_shipment_settings`` 로 로드한 설정을 재사용하며 신규 I/O를 만들지 않는다.

    Args:
        sd: dict로 정규화된 ``structured_data``.
        current_user: 현재 사용자(User) 또는 None.

    Returns:
        DREW 셀에 채울 문자열(항상 str, None은 빈 문자열).
    """
    assignee_name = _first_drawing_assignee_name(sd)
    if not assignee_name:
        return _as_str(getattr(current_user, "name", None))
    settings = load_erp_shipment_settings() or {}
    en_map = settings.get("drawing_manager_en") or {}
    if isinstance(en_map, dict):
        english = _as_str(en_map.get(assignee_name)).strip()
        if english:
            return english
    return assignee_name


def resolve_assignee_drew_en(sd: dict[str, Any]) -> str:
    """지정 도면 담당자의 설정 영문명을 반환한다(매핑 성공 시에만).

    ``build_wizard_defaults`` 의 ``_resolve_drew`` 폴백 체인과 달리, "지정된 도면
    담당자의 영문명이 존재하는가"만 판정한다. 담당자 한글명/현재 사용자명으로는
    폴백하지 않으며, 다음의 경우 모두 빈 문자열을 반환한다:
    담당자 미지정 / 설정에 해당 한글명의 영문 매핑이 없음.

    저장된 마법사 시트를 열 때 프론트가 DREW 셀을 담당자 기준 영문명으로 동기화할지
    판단하는 SSOT다(빈 문자열이면 기존 저장값을 유지).

    Args:
        sd: 이미 dict로 정규화된 ``structured_data``.

    Returns:
        영문 매핑이 성공한 담당자 영문명(항상 str). 없으면 빈 문자열.
    """
    sd = sd if isinstance(sd, dict) else {}
    assignee_name = _first_drawing_assignee_name(sd)
    if not assignee_name:
        return ""
    settings = load_erp_shipment_settings() or {}
    en_map = settings.get("drawing_manager_en") or {}
    if not isinstance(en_map, dict):
        return ""
    return _as_str(en_map.get(assignee_name)).strip()


def _resolve_manager_phone(
    order: Any, parties: dict[str, Any], manager: dict[str, Any], sales_manager: str
) -> str:
    """담당(매니저) 연락처를 폴백 체인으로 결정해 '010' 제거 포맷으로 반환한다.

    우선순위: (1) ``parties.manager.phone`` 원문, (2) 없으면 erporder 큐가 쓰는
    ``resolve_manager_phone_for_queue`` (영업담당 한글명→출고설정 실측담당자
    연락처 룩업), (3) 둘 다 없으면 '-'. 성공값은 ``format_phone_no_prefix`` 로
    '010' 접두를 제거해 표기한다.

    설정 로더 I/O를 줄이기 위해 ``manager.phone`` 이 있을 때는 룩업을 건너뛴다.
    순환 import를 피하려 큐 리졸버는 함수 내부에서 지연 import한다(마법사는 페이지당
    1회 호출이라 단건 설정 로드는 허용 범위).

    Args:
        order: Order ORM 인스턴스(룩업 폴백용 ``manager_name`` 참조).
        parties: ``structured_data.parties`` dict.
        manager: ``parties.manager`` dict.
        sales_manager: 이미 계산된 영업담당 한글명.

    Returns:
        '010' 접두를 제거한 연락처 문자열(예 '9263-9140'). 없으면 '-'.
    """
    raw = str(manager.get("phone") or "").strip()
    if not raw:
        from foms.services.erp_mobile_order_display import (
            resolve_manager_phone_for_queue,
        )

        raw = resolve_manager_phone_for_queue(
            parties, manager_name=sales_manager, order=order
        ).strip()
    return format_phone_no_prefix(raw) or "-"


def build_wizard_defaults(
    order: Any,
    sd: dict[str, Any],
    current_user: Any,
    item_index: int | None = None,
) -> dict[str, Any]:
    """주문 데이터로 도면 마법사 폼 기본값(자동 채움)을 계산한다.

    저장된 마법사 상태가 없을 때 최초 로드에서 폼 셀을 채우는 서버 계산
    SSOT다. 설계서 §4 매핑을 그대로 구현한다.

    Args:
        order: Order ORM 인스턴스(``erp_construction_date`` / ``manager_name`` 참조).
        sd: 이미 dict로 정규화된 ``structured_data``.
        current_user: 현재 사용자(User) 또는 None. ``drew`` 폴백 최종값
            (도면 담당자 미지정 시)에 사용. 담당자 지정 시엔 설정 영문명 매핑이 우선.
        item_index: 제품별 도면 시트용 선택 인덱스.
            ``None``(기본/집계 모드)이면 ``product_name`` 은 모든 제품명을 조인하고
            item 종속 필드(color/site_spec/spec_w300/handle/drawer/misc)는 ``items[0]``
            기준이다(기존 동작 무변경). 정수를 주면 해당 제품 한 건만을 기준으로 하며
            (``product_name`` 도 그 제품명만), 범위를 벗어난 인덱스는 0으로 폴백한다.

    Returns:
        폼 키→값(str) dict. ``checks`` 만 ``dict[str, bool]``.
    """
    sd = sd if isinstance(sd, dict) else {}
    parties = sd.get("parties") or {}
    customer = parties.get("customer") or {}
    manager = parties.get("manager") or {}
    site = sd.get("site") or {}
    items = _extract_items(sd)
    sel_index = 0
    if item_index is not None and 0 <= item_index < len(items):
        sel_index = item_index
    selected_item = items[sel_index] if items else {}
    # None=집계(전체 조인, 기존 동작), 정수=선택 제품 한 건만.
    if item_index is None:
        product_name = _join_product_names(items)
    else:
        product_name = _as_str(selected_item.get("product_name")).strip()

    sales_manager = _as_str(manager.get("name")) or _as_str(getattr(order, "manager_name", None))
    orderer = parties.get("orderer") or {}
    orderer_name = _as_str(orderer.get("name") if isinstance(orderer, dict) else "")
    # PARTNER-04: 협력사 주문은 담당이 협력사 직원 — 연락처는 parties.manager.phone 에 있고, 도면엔 이름만 찍는다.
    sales_manager_label = partner_drawing_manager_name(sd) or sales_manager
    phone_raw = customer.get("phone")

    return {
        "construction_date": _format_construction_date(order, sd),
        "customer_name": _as_str(customer.get("name")),
        "phone": format_phone_no_prefix(phone_raw) if phone_raw else "",
        "address": _as_str(site.get("address_full")) or _as_str(site.get("address_main")),
        "product_name": product_name,
        "color": _consult_strip(selected_item.get("color")),
        "site_spec": _site_spec(selected_item),
        "spec_w300": _spec_w300(selected_item),
        "handle": _consult_strip(selected_item.get("handle")),
        "drawer": _consult_strip(selected_item.get("internal")),
        "misc": _misc(selected_item),
        "sales_manager": sales_manager_label,
        "manager_phone": _resolve_manager_phone(order, parties, manager, sales_manager),
        # PARTNER-03: 협력사 주문은 라홈·하우드 대신 협력사 로고('partner') 또는 빈칸('none').
        "logo": partner_logo_mode(order) or _resolve_logo(
            sales_manager, orderer_name, _order_logo_entries(order), orderer_logos.manager_names_of(manager),
        ),
        "drew": _resolve_drew(sd, current_user),
        # 제품별 시트는 제품 번호(1-base)로 자동 넘버링, 집계(전체)·제품 1개 주문은 '-'.
        "page_no": (
            str(item_index + 1)
            if (len(items) > 1 and item_index is not None and 0 <= item_index < len(items))
            else "-"
        ),
        "checks": {key: False for key in _WIZARD_CHECK_KEYS},
    }
