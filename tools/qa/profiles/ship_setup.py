"""출고 설정 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 설정의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, narrow

BASIC, WORKERS, LOGOS = (click(f"#tab-{name}") for name in ("basic", "workers", "orderer-logos"))
TABS = (FIRST, Shot("workers", "시공자 탭", (WORKERS,)), Shot("logos", "발주사 로고 탭", (LOGOS,)))

PROFILE = AreaProfile(
    page="/erp/shipment-settings",
    root="#shipmentSettingsTabs, #tab-settings-basic, #tab-settings-workers, #tab-settings-orderer-logos, #btn-save-settings, #save-status",
    fixture="shipment",
    tests="ship_setup.txt",
    away="/erp/shipment",
    api=(
        ApiRun("all", "ship_setup_api.txt"),
        ApiRun("all-pg", "ship_setup_api.txt", pg=True),
        ApiRun("all-phone", "ship_setup_api.txt", phone=True)),
    screens=(ScreenRun("tabs", "ship_setup_screens.txt"),),
    behave=(BehaveRun("all", "ship_setup"),),
    shots=TABS,
    phone_shots=TABS,
    presses=(WORKERS, LOGOS, narrow(-240), narrow(240), BASIC),
    phone_presses=(WORKERS, LOGOS, BASIC))
