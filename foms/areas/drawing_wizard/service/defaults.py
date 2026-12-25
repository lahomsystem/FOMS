"""저장한 도면이 없을 때 주문 내용으로 양식 칸을 채우는 규칙."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import object_session
from sqlalchemy.orm.exc import UnmappedInstanceError

from foms.services.auth.partner_scope import partner_drawing_manager_name
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.erp_mobile_order_display import resolve_manager_phone_for_queue
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.erp_template_filters import format_phone_no_prefix, item_spec_w300_display
from foms.services.partners.logo import partner_logo_mode
from foms.services.shipment import orderer_logos

__all__ = ["build_wizard_defaults", "resolve_assignee_drew_en"]
_CONSULT_PLACEHOLDER = "상담"

# 양식 머리의 체크 칸 여덟. 처음에는 모두 비어 있다.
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
    """글자로 바꾼다. None 은 빈 글자다."""
    return "" if value is None else str(value)


def _consult_strip(value: Any) -> str:
    """글자로 바꾼다. 주문서에 아직 정하지 않았다는 뜻으로 적는 '상담' 은 빈칸으로 둔다."""
    text = _as_str(value)
    return "" if text.strip() == _CONSULT_PLACEHOLDER else text


def _extract_items(sd: dict[str, Any]) -> list[dict[str, Any]]:
    """주문의 제품 목록. 옛 주문은 다른 칸에 있거나 하나만 dict 로 들어 있다."""
    raw = sd.get("items") or sd.get("products") or sd.get("product_items") or []
    if isinstance(raw, dict):
        raw = [raw]
    return [item for item in list(raw) if isinstance(item, dict)]


def _join_product_names(items: list[dict[str, Any]]) -> str:
    """빈 것을 뺀 제품 이름들을 ' / ' 로 잇는다."""
    names = []
    for item in items:
        name = _as_str(item.get("product_name")).strip()
        if name:
            names.append(name)
    return " / ".join(names)


def _site_spec(item: dict[str, Any]) -> str:
    """가로×깊이×높이. 셋 가운데 하나라도 없으면 ``spec`` 에 적힌 글을 그대로 쓴다."""
    width = item.get("width") or item.get("spec_width")
    depth = item.get("depth") or item.get("spec_depth")
    height = item.get("height") or item.get("spec_height")
    if width and depth and height:
        return f"{width}×{depth}×{height}"
    return _as_str(item.get("spec"))


def _spec_w300(item: dict[str, Any]) -> str:
    """제품 하나의 시공 자수(가로 합 ÷ 300). 셈할 수 없으면 빈칸이다."""
    if not item:
        return ""
    value = item_spec_w300_display(item)
    if value is None or value == "":
        return ""
    return str(value)


def _misc(item: dict[str, Any]) -> str:
    """기타 칸. 비었으면 옵션 상세를 쓴다."""
    misc = _consult_strip(item.get("misc"))
    return misc or _consult_strip(item.get("option_detail"))


def _korean_month_day(yyyymmdd: str) -> str:
    """'YYYY-MM-DD' 를 'M월 D일' 로 바꾼다. 날짜로 읽히지 않으면 그대로 둔다."""
    parts = yyyymmdd.split("-")
    if len(parts) == 3:
        try:
            return f"{int(parts[1])}월 {int(parts[2])}일"
        except (TypeError, ValueError):
            return yyyymmdd
    return yyyymmdd


def _resolve_construction_dates(order: Any, sd: dict[str, Any]) -> list[str]:
    """시공일들. 도면 작업실 목록과 같은 규칙으로 읽고, 일정에 없으면 주문의 시공일을 쓴다."""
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
    """시공일들을 'M월 D일' 로 바꿔 ', ' 로 잇는다."""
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
    ③ 그 외는 담당자명에 든 상표 이름으로 고르고, 없으면 ``haud``.

    Args:
        manager_name: 담당자명(``parties.manager.name``).
        orderer_name: 발주사명(``parties.orderer.name``).
        entries: 발주사 로고 목록. None 이면 설정을 읽지 않고 기본 목록을 쓴다.
        manager_names: 영업 담당자 이름들(``parties.manager.name`` + ``names``). 비면 ``manager_name`` 만 본다.

    Returns:
        ``orderer:<id>`` 또는 자체 상표의 로고 열쇠.
    """
    pool = list(entries) if entries is not None else orderer_logos.load_entries(None)
    names = list(manager_names or ([manager_name] if manager_name else []))
    logo_id = orderer_logos.resolve_orderer_logo_id(pool, orderer_name, names)
    if logo_id:
        return orderer_logos.LOGO_KEY_PREFIX + logo_id
    if "라홈" in (manager_name or ""):  # noqa: FOMS1 — 담당 칸에 적힌 이름으로 로고를 고르는 옛 규칙 그대로다
        return "lahom"  # noqa: FOMS1 — 저장된 도면이 쓰는 로고 열쇠라 바꾸지 않는다
    return "haud"


def _order_logo_entries(order: Any) -> list[dict[str, Any]]:
    """그 주문의 세션으로 발주사 로고 목록을 읽는다(세션이 없으면 기본 목록)."""
    try:
        db = object_session(order)
    except UnmappedInstanceError:  # DB 에 없는 주문(시험 · 미리보기)이면 기본 목록을 쓴다
        db = None
    return orderer_logos.load_entries(db)


def _first_drawing_assignee_name(sd: dict[str, Any]) -> str:
    """도면 담당자 가운데 이름이 적힌 첫 사람. 옛 주문에는 이름만 글자로 적힌 것도 있다."""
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
    """그린 사람 칸. 도면 담당자의 영문 이름, 영문 이름이 없으면 한글 이름, 담당자가 없으면 지금 사용자 이름이다.

    담당자가 있을 때만 설정을 읽는다.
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
    """도면 담당자의 영문 이름. 담당자가 없거나 설정에 영문 이름이 없으면 빈 글자다.

    저장한 도면을 다시 열 때 그린 사람 칸을 이 이름으로 바꿀지 화면이 정한다. 빈 글자면 저장한 값을 그대로 둔다.
    한글 이름이나 지금 사용자 이름을 대신 주면 저장한 값이 덮이므로 주지 않는다.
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
    """영업 담당 연락처를 앞의 '010' 을 떼고 돌려준다. 찾지 못하면 '-' 다.

    주문에 적힌 번호를 먼저 쓴다. 없을 때만 주문 목록과 같은 규칙으로 출고 설정에서 이름으로 찾는다.

    Args:
        order: 담당 이름을 더 찾아볼 주문.
        parties: 주문의 ``parties`` 칸.
        manager: ``parties`` 의 ``manager`` 칸.
        sales_manager: 영업 담당의 한글 이름.
    """
    raw = str(manager.get("phone") or "").strip()
    if not raw:
        raw = resolve_manager_phone_for_queue(
            parties, manager_name=sales_manager, order=order
        ).strip()
    return format_phone_no_prefix(raw) or "-"


def _customer_cells(order: Any, sd: dict[str, Any]) -> dict[str, str]:
    """시공일과 손님 칸."""
    customer = (sd.get("parties") or {}).get("customer") or {}
    site = sd.get("site") or {}
    phone_raw = customer.get("phone")
    return {
        "construction_date": _format_construction_date(order, sd),
        "customer_name": _as_str(customer.get("name")),
        "phone": format_phone_no_prefix(phone_raw) if phone_raw else "",
        "address": _as_str(site.get("address_full")) or _as_str(site.get("address_main")),
    }


def _product_cells(items: list[dict[str, Any]], item_index: int | None) -> dict[str, str]:
    """제품 칸. 번호를 주지 않으면 이름은 모두 잇고 나머지는 첫 제품의 것을 쓴다. 없는 번호면 첫 제품으로 본다."""
    in_range = item_index is not None and 0 <= item_index < len(items)
    item = items[item_index if in_range else 0] if items else {}
    return {
        "product_name": _join_product_names(items) if item_index is None else _as_str(item.get("product_name")).strip(),
        "color": _consult_strip(item.get("color")),
        "site_spec": _site_spec(item),
        "spec_w300": _spec_w300(item),
        "handle": _consult_strip(item.get("handle")),
        "drawer": _consult_strip(item.get("internal")),
        "misc": _misc(item),
    }


def _manager_cells(order: Any, sd: dict[str, Any]) -> dict[str, str]:
    """영업 담당과 로고 칸."""
    parties = sd.get("parties") or {}
    manager = parties.get("manager") or {}
    sales_manager = _as_str(manager.get("name")) or _as_str(getattr(order, "manager_name", None))
    orderer = parties.get("orderer") or {}
    orderer_name = _as_str(orderer.get("name") if isinstance(orderer, dict) else "")
    return {
        # 협력사 주문의 담당은 협력사 직원이다. 도면에는 이름만 찍고 연락처는 담당 칸에서 읽는다.
        "sales_manager": partner_drawing_manager_name(sd) or sales_manager,
        "manager_phone": _resolve_manager_phone(order, parties, manager, sales_manager),
        # 협력사 주문은 자체 상표 대신 협력사 로고('partner')를 쓰거나 비워 둔다('none').
        "logo": partner_logo_mode(order) or _resolve_logo(
            sales_manager, orderer_name, _order_logo_entries(order), orderer_logos.manager_names_of(manager),
        ),
    }


def _page_no(items: list[dict[str, Any]], item_index: int | None) -> str:
    """제품이 여럿일 때 그 제품의 차례. 제품이 하나거나 모두 모은 도면이면 '-' 다."""
    if len(items) > 1 and item_index is not None and 0 <= item_index < len(items):
        return str(item_index + 1)
    return "-"


def build_wizard_defaults(
    order: Any,
    sd: dict[str, Any],
    current_user: Any,
    item_index: int | None = None,
) -> dict[str, Any]:
    """저장한 도면이 없을 때 주문 내용으로 양식 칸을 채운다.

    Args:
        order: 시공일과 담당 이름을 더 찾아볼 주문.
        sd: 주문의 ``structured_data``.
        current_user: 도면 담당자가 없을 때 그린 사람으로 적을 지금 사용자. 없으면 None.
        item_index: 제품마다 따로 그릴 때 그 제품의 번호(0부터). None 이면 모든 제품을 모은 도면이다.

    Returns:
        칸 이름마다 넣을 글자. ``checks`` 만 ``dict[str, bool]`` 이다.
    """
    sd = sd if isinstance(sd, dict) else {}
    items = _extract_items(sd)
    return {
        **_customer_cells(order, sd),
        **_product_cells(items, item_index),
        **_manager_cells(order, sd),
        "drew": _resolve_drew(sd, current_user),
        "page_no": _page_no(items, item_index),
        "checks": {key: False for key in _WIZARD_CHECK_KEYS},
    }
