"""P3 completion gate — bottom nav, history search-first, lightbox."""

from __future__ import annotations

from pathlib import Path

from tests.support import history_paths

ROOT = Path(__file__).resolve().parents[2]


def test_p3_01_bottom_nav_shell_assets() -> None:
    nav = (ROOT / "templates/partials/shared/erp_mobile_bottom_nav.html").read_text(encoding="utf-8")
    assert "data-foms-nav-id" in nav
    js = (ROOT / "static/js/foms/bottom-nav-shell.js").read_text(encoding="utf-8")
    assert "foms:erp-shell-fragment-swapped" in js
    bundle = (ROOT / "templates/partials/shared/foms_p2_surface_bundle.html").read_text(encoding="utf-8")
    assert "bottom-nav-shell.js" in bundle


def test_p3_02_history_search_first_mobile() -> None:
    body = (ROOT / f"templates/{history_paths.BODY_TEMPLATE}").read_text(encoding="utf-8")
    filters = (ROOT / f"templates/{history_paths.PHONE_FILTERS_TEMPLATE}").read_text(encoding="utf-8")
    filter_bar_css = (ROOT / "static/css/components/foms-mobile-filter-bar.css").read_text(encoding="utf-8")
    assert 'id="erp-history-search-q"' in filters
    assert "history_mobile_filters.html" in body
    assert "position: sticky" in filter_bar_css
    assert history_paths.PHONE_SEARCH_SCRIPT in body
    js = (ROOT / f"static/{history_paths.PHONE_SEARCH_SCRIPT}").read_text(encoding="utf-8")
    assert "erp-history-search-q" in js
    assert "erp-history-mobile-empty" in js


def test_p3_05_history_lightbox_gallery() -> None:
    detail = (ROOT / f"templates/{history_paths.DETAIL_TEMPLATE}").read_text(encoding="utf-8")
    assert "data-foms-lightbox-gallery" in detail
    assert "data-foms-lightbox-src" in detail
