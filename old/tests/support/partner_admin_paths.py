"""협력사 관리 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_PRICE_LIST = "foms.services.partners.price_list"
_PROFILE = "foms.services.partners.statement_profile"

_NEW_PRICE_LIST = "foms.areas.partner_admin.service.price_list"
_NEW_PRICE_LIST_QUERIES = "foms.areas.partner_admin.queries.price_list"
_NEW_PROFILE = "foms.areas.partner_admin.service.statement_profile"

_CODE = {
    # 단가표
    "PriceListConflict": (f"{_PRICE_LIST}:PriceListConflict", f"{_NEW_PRICE_LIST}:PriceListConflict"),
    "PriceListError": (f"{_PRICE_LIST}:PriceListError", f"{_NEW_PRICE_LIST}:PriceListError"),
    "active_price_list": (f"{_PRICE_LIST}:active_price_list", f"{_NEW_PRICE_LIST_QUERIES}:active_price_list"),
    "clean_sheet": (f"{_PRICE_LIST}:clean_sheet", f"{_NEW_PRICE_LIST}:clean_sheet"),
    "import_sheets": (f"{_PRICE_LIST}:import_sheets", f"{_NEW_PRICE_LIST}:import_sheets"),
    "item_name": (f"{_PRICE_LIST}:item_name", f"{_NEW_PRICE_LIST}:item_name"),
    "iter_items": (f"{_PRICE_LIST}:iter_items", f"{_NEW_PRICE_LIST}:iter_items"),
    "save_price_list": (f"{_PRICE_LIST}:save_price_list", f"{_NEW_PRICE_LIST}:save_price_list"),
    # 거래명세서 양식 정보
    "doc_prefix_for": (f"{_PROFILE}:doc_prefix_for", f"{_NEW_PROFILE}:doc_prefix_for"),
    "load_profile": (f"{_PROFILE}:load_profile", f"{_NEW_PROFILE}:load_profile"),
    # 협력사와 직원 계정
    "list_partner_orgs_with_users": ("foms.services.partners.orgs:list_partner_orgs_with_users",
                                     "foms.areas.partner_admin.queries.orgs:list_partner_orgs_with_users"),
}

_PATCHES = {
    # 로고를 올리고 내려 주는 화면이 읽는 저장소
    "get_storage": ("foms.web.admin.partners:get_storage", "foms.areas.partner_admin.routes.pages:get_storage"),
}

_TABLE = AreaPaths("partner_admin", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
