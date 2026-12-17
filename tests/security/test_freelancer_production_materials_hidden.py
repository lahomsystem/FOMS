"""켜진 프리랜서의 생산 첫 화면에는 도면별 자재 칸 · 창 · 단추가 없다(2026-12-17 검토).

프리랜서는 자재 길(API)이 문지기 표에서 막혀 있어서, 칸을 눌러도 막다른 길이다. 되돌리면 실패: 프리랜서 화면에 자재 칸 · 창 · 도구 줄 단추가 그려짐.
대조군: 회사 직원(영업 · 꺼진 프리랜서)은 같은 길에서 칸 · 창이 그려진다.
"""
from __future__ import annotations

import pytest

from foms.services.production import materials
from tests.security.test_freelancer_production_home import world  # noqa: F401 — fixture
from tests.support.freelancer_production_home_seed import DEVICES, HOME, client_for

_MARKS = ("data-foms-mat=", "data-foms-mat-modal", "foms-production-materials.js", "foms-prod-home__mat")


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv(materials.SWITCH_ENV, "on")


@pytest.mark.parametrize("device", sorted(DEVICES))
def test_freelancer_home_has_no_material_cell_or_window(world, app, device):  # noqa: F811
    for tab in ("date", "all"):
        html = client_for(app, world.fl_a, device).get(f"{HOME}?tab={tab}").get_data(as_text=True)
        assert not any(mark in html for mark in _MARKS), (tab, device)


@pytest.mark.parametrize("device", sorted(DEVICES))
def test_staff_and_switched_off_freelancer_get_the_cell_and_window(world, app, device):  # noqa: F811
    for user in (world.staff, world.off):
        html = client_for(app, user, device).get(f"{HOME}?tab=date").get_data(as_text=True)
        assert "data-foms-mat=" in html and "data-foms-mat-modal" in html, (user.id, device)
        assert "foms-prod-home__mat" in html, (user.id, device)  # 폰도 글은 있고 CSS 가 가린다
