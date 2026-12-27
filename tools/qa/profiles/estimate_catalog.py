"""제품 설정(단가표) 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 화면을 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click

PROFILE = AreaProfile(
    page="/wdcalculator/product-settings",
    root=".container-fluid:has(#missingProductsCard), .wdps-head, .wdps-shell, .wdps-sheet",
    fixture="estimate",
    tests="estimate_catalog.txt",
    api=(
        ApiRun("read", "estimate_catalog_read.txt"),
        ApiRun("read-pg", "estimate_catalog_read.txt", pg=True),
        ApiRun("empty", "estimate_catalog_read.txt", env=("FOMS_FIXTURE_CATALOG=none",)),
        ApiRun("write", "estimate_catalog_write.txt"),
        ApiRun("write-pg", "estimate_catalog_write.txt", pg=True)),
    screens=(ScreenRun("all", "estimate_catalog_screens.txt"),),
    behave=(
        BehaveRun("pc", "estimate_catalog", ("admin-pc-*",)),
        BehaveRun("tablet", "estimate_catalog", ("sales-tablet-*",)),
        BehaveRun("phone", "estimate_catalog", ("phone_tabs",))),
    shots=(FIRST, Shot("edit", "제품 고치기", (click('.edit-product-btn[data-product-id="9"]'),))),
    phone_shots=(
        FIRST,
        Shot("option", "추가옵션 탭", (click('[data-ps-tab="option"]'),)),
        Shot("note", "비고 탭", (click('[data-ps-tab="note"]'),))),
    presses=(click('.edit-product-btn[data-product-id="9"]'), click("#resetFormBtn")),
    phone_presses=(click('[data-ps-tab="option"]'), click('[data-ps-tab="product"]')))
