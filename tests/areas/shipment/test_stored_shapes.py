"""새 코드가 남긴 값을 옛 코드가 읽을 수 있는지: 저장하는 이름 · 열쇠 · 값의 모양을 글자로 고정한다.

스위치를 끄면 옛 코드가 바로 이 값을 읽는다. 이 시험이 빨개지면 이름을 되돌려야지 시험을 고치면 안 된다.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import pytest

import models
from foms.services import shipment_as_recommendation_cache as recommendation_cache
from foms.services.common.dashboard_cache import build_dashboard_cache_key
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY

NAMES = {
    # 현황판 캐시의 가족
    "foms.services.common.dashboard_cache:DASHBOARD_FAMILY_SHIPMENT": "shipment",
    "foms.services.common.dashboard_cache:DASHBOARD_FAMILY_ORDERS": "orders",
    # AS 일정 추천의 Redis 이름과 주문 문서에 남기는 표시
    "foms.services.shipment_as_recommendation_cache:KEY_PREFIX": "foms:asrec:v2",
    "foms.services.shipment_as_recommendation_cache:ROUTE_KEY_PREFIX": "foms:asrec-route:v1",
    "foms.api.shipment.recommendations:SHREC_SOURCE": "shipment_dashboard_as_recommendation",
    "foms.api.shipment.recommendations:RULE_VERSION": "shipment_asrec_target_v3:duration30:limit2:route10:unscheduled-only:map-coords",
    # 설정 열쇠
    "foms.services.erp_shipment_settings:ERP_SHIPMENT_SETTINGS_KEY": "erp_shipment_settings",
    "foms.services.shipment_reference:SHIPMENT_REFERENCE_SETTING_KEY": "erp_shipment_settings",
    "foms.services.shipment_reference:SHIPMENT_REFERENCE_POLICY_ID": "SHIPMENT_REFERENCE",
    "foms.services.shipment.orderer_logos:LOGO_KEY_PREFIX": "orderer:",
    # 직원이 [확인]을 누른 기록의 이름
    "foms.services.shipment_change_alerts:SHIPMENT_ACK_EVENT": "SHIPMENT_CHANGE_ACK",
    # 주문 문서의 출고 칸
    "foms.services.shipment.item_workers:ITEM_WORKERS_KEY": "item_workers",
    "foms.services.shipment.item_load:ITEM_LOAD_KEY": "item_load",
    "foms.services.shipment.main_installers:MAIN_INSTALLERS_KEY": "main_installers",
    "foms.services.shipment.main_installers:MAIN_ITEM_WORKERS_KEY": "main_item_workers",
    "foms.services.shipment.main_installers:MAIN_UNTIL_KEY": "main_installers_until",
    "foms.services.shipment.main_installers:WROTE_MAIN_KEY": "wrote_main_installers",
}

COLUMNS = {
    "InstallerDayoffRequest": "id user_id worker_name dates memo status reject_reason decided_by_user_id decided_at created_at updated_at",
    "SystemSettingReceipt": "id read_receipt_id actor_user_id setting_key policy_id idempotency_key request_hash response_status "
    "response_body resulting_version expires_at created_at",
    "OrderMutationReceipt": "id read_receipt_id actor_user_id policy_id idempotency_key scope_hash request_hash response_status "
    "response_body resulting_versions read_expires_at expires_at created_at",
}


@pytest.mark.parametrize("place", NAMES)
def test_name_is_unchanged(place) -> None:
    module, name = place.split(":")
    assert getattr(import_module(module), name) == NAMES[place]


@pytest.mark.parametrize("area", ["dayoff", "ship_setup", "ship_recommend", "ship_assign", "ship_board"])
def test_new_code_writes_the_same_names(area) -> None:
    kept = {place.split(":")[1]: value for place, value in NAMES.items()}
    root = Path(models.__file__).parent
    for file in sorted((root / "foms" / "areas" / area).rglob("*.py")):
        module = import_module(".".join(file.relative_to(root).with_suffix("").parts))
        written = {name: getattr(module, name) for name in kept if hasattr(module, name)}
        assert written == {name: kept[name] for name in written}, file.name


@pytest.mark.parametrize("slice_name", ["panel_aggregates", "shipment_panel_derived_template_payloads"])
def test_board_cache_key(slice_name) -> None:
    assert build_dashboard_cache_key("shipment", slice_name, {"a": 1}).startswith(f"foms:dashcache:v1:shipment:{slice_name}:")


def test_recommendation_target_key() -> None:
    key = recommendation_cache.build_target_cache_key({"id": 1}, "pool", "rule")
    assert key.startswith("foms:asrec:v2:target:")


@pytest.mark.parametrize("model", COLUMNS)
def test_table_columns(model) -> None:
    assert [column.name for column in getattr(models, model).__table__.columns] == COLUMNS[model].split()


@pytest.mark.parametrize("policy", ["SHIPMENT_REFERENCE", "SHIPMENT_ASSIGN", "SHIPMENT_EDIT", "CONSTRUCTION_EDIT"])
def test_policy_name_is_registered(policy) -> None:
    assert policy in POLICY_REGISTRY
