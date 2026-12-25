"""폰 시공 옛 목록(?view=list)의 쪽 넘김 · 칩 링크가 view=list 와 정렬을 품는지 지킨다.

빠지면 2쪽 · 칩을 눌렀을 때 새 첫 화면으로 튕긴다(2026-12-09). PC · 태블릿(view 없음)의 링크는 예전 그대로다.
"""

from __future__ import annotations

from tests.support.construction_home_paths import patch_target
import re

from tests.domains.test_construction_dashboard_mobile import (
    _CONS_PHONE,
    _cons_render,
    _cons_setup,
)

_PAGER_HREF = re.compile(r'<a class="foms-mobile-pager__[^"]*"[^>]*href="([^"]+)"')
_CHIP_HREF = re.compile(r'<a class="chip foms-chip[^"]*" href="([^"]+)"')


def _small_pages(monkeypatch) -> None:
    # 주문 두 건으로도 2쪽이 생기게 쪽 크기를 1로 줄인다.
    monkeypatch.setattr(*patch_target("CONSTRUCTION_DASHBOARD_PAGE_SIZE"), 1)


def _get(client, query: str) -> str:
    resp = client.get("/erp/construction/dashboard" + query)
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def test_phone_list_pager_and_chips_keep_view_list_and_sort(client, monkeypatch) -> None:
    _cons_setup(client, monkeypatch, _CONS_PHONE)
    _small_pages(monkeypatch)
    body = _get(client, "?view=list&sort=construction_date&dir=desc")
    pager = _PAGER_HREF.findall(body)
    assert pager, "쪽 넘김 링크가 없다"
    for href in pager:
        assert "view=list" in href and "sort=construction_date" in href and "dir=desc" in href, href
    assert any("page=2" in h for h in pager)
    chips = _CHIP_HREF.findall(body)
    assert chips, "단계 칩 링크가 없다"
    for href in chips:
        assert "view=list" in href and "sort=construction_date" in href, href


def test_phone_list_default_pager_without_view_has_no_view_param(client, monkeypatch) -> None:
    """view 없음(PC · 태블릿)은 링크가 예전과 같다 — view · sort 를 끼워 넣지 않는다."""
    _cons_setup(client, monkeypatch, {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"})
    _small_pages(monkeypatch)
    body = _cons_render(client, fragment=False)
    assert "view=list" not in "".join(_PAGER_HREF.findall(body) + _CHIP_HREF.findall(body))


def test_phone_list_view_param_alone_keeps_view_list(client, monkeypatch) -> None:
    _cons_setup(client, monkeypatch, _CONS_PHONE)
    _small_pages(monkeypatch)
    body = _cons_render(client, fragment=False, list_view=True)
    pager = _PAGER_HREF.findall(body)
    assert pager and all("view=list" in h for h in pager)
    assert not any("sort=" in h for h in pager)
