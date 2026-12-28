"""Local asset existence for mobile v2 staging smoke (no live HTTP)."""

from __future__ import annotations

from pathlib import Path

from tests.support.asset_urls import css_bundle
from tests.support import board_paths

ROOT = Path(__file__).resolve().parents[2]

REQUIRED_ASSETS = (
    "templates/partials/shared/css_bundles/foms-mobile-surfaces.html",
    "static/css/foundation/foms-shell.css",
    "static/css/components/foms-form-field.css",
    f"static/{board_paths.QUEUE_SCROLL_SCRIPT}",
    "static/js/foms/wizard-attachments.js",
)


def test_staging_mobile_v2_assets_exist_locally() -> None:
    """P1 deploy assets must exist in repo for Railway static serving."""
    bundled = [f"static/{rel}" for rel in css_bundle("foms-mobile-surfaces")]
    for rel in (*REQUIRED_ASSETS, *bundled):
        path = ROOT / rel
        assert path.is_file(), f"missing asset: {rel}"


def test_foms_mobile_surfaces_bundle_lists_shell_css() -> None:
    """Mobile surfaces bundle must list mockup CSS entrypoints."""
    bundle = css_bundle("foms-mobile-surfaces")
    assert "css/foundation/foms-shell.css" in bundle
    assert "css/components/foms-queue-card-v2.css" in bundle
