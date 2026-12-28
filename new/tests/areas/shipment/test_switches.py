"""출고 스위치 다섯이 서로 상관없이 옛 코드 · 관리자만 · 모두로 바뀌는지."""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
from types import SimpleNamespace

import pytest
from flask import Flask, g, request

from foms.platform import area_switch

ENDPOINTS = {
    "dayoff": {
        "installer_dayoff.dayoff_cancel",
        "installer_dayoff.dayoff_create",
        "installer_dayoff.dayoff_view",
        "shipment_dayoff.dayoff_approve",
        "shipment_dayoff.dayoff_list",
        "shipment_dayoff.dayoff_reject",
    },
    "ship_setup": {
        "erp_shipment.api_erp_shipment_settings_get",
        "erp_shipment.api_erp_shipment_settings_save",
        "erp_shipment.api_orderer_logos_add",
        "erp_shipment.api_orderer_logos_delete",
        "erp_shipment.api_orderer_logos_image",
        "erp_shipment.api_orderer_logos_list",
        "erp_shipment.api_orderer_logos_update",
        "erp_shipment.erp_shipment_settings",
    },
    "ship_recommend": {
        "erp_shipment.api_shipment_as_recommendations",
        "erp_shipment.api_shipment_as_recommendations_apply",
        "erp_shipment.api_shipment_as_recommendations_cancel",
        "erp_shipment.api_shipment_as_recommendations_prewarm",
    },
    "ship_assign": {"erp_shipment.api_erp_shipment_update", "erp_shipment.api_shipment_change_ack"},
    "ship_board": {
        "erp_shipment.api_confirm_partner_request",
        "erp_shipment.api_revert_partner_request",
        "erp_shipment.api_set_construction_schedule",
        "erp_shipment_page.erp_shipment_dashboard",
        "erp_shipment_page.erp_shipment_tablet_sheet",
    },
}


def _answer(word: str) -> Callable[[], str]:
    return lambda: word


@pytest.fixture()
def answers(monkeypatch) -> Callable[[dict[str, str], str], dict[str, set[str]]]:
    """스위치 값과 역할을 주면 구역마다 그 주소들이 낸 답을 모아 준다."""
    chosen: dict[str, str] = {}
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    # 읽어 둔 스위치도 함께 되돌린다. 남겨 두면 바로 뒤의 시험이 3초 동안 새 코드로 돈다.
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    small = Flask(__name__)
    small.secret_key = "test"

    @small.before_request
    def sign_in() -> None:
        g.current_user = SimpleNamespace(role=request.args["role"])

    for area, endpoints in ENDPOINTS.items():
        for endpoint in endpoints:
            small.add_url_rule(f"/{endpoint}", endpoint, _answer("old"))
        area_switch.install(small, area, area, {endpoint: _answer("new") for endpoint in endpoints})
    client = small.test_client()

    def ask(modes: dict[str, str], role: str) -> dict[str, set[str]]:
        chosen.clear()
        chosen.update(modes)
        return {area: {client.get(f"/{name}?role={role}").text for name in names} for area, names in ENDPOINTS.items()}

    return ask


@pytest.mark.parametrize("area", ENDPOINTS)
def test_area_takes_over_exactly_its_own_addresses(app, area) -> None:
    views = import_module(f"foms.areas.{area}.routes").NEW_VIEWS
    assert set(views) == ENDPOINTS[area]
    assert ENDPOINTS[area] <= app.view_functions.keys()


@pytest.mark.parametrize("area", ENDPOINTS)
@pytest.mark.parametrize(
    "mode, role, answer",
    [("old", "ADMIN", "old"), ("admin", "ADMIN", "new"), ("admin", "STAFF", "old"), ("all", "STAFF", "new"), ("?", "ADMIN", "old")],
)
def test_one_switch_moves_only_its_own_area(answers, area, mode, role, answer) -> None:
    expected = {name: {"old"} for name in ENDPOINTS} | {area: {answer}}
    assert answers({area: mode}, role) == expected
