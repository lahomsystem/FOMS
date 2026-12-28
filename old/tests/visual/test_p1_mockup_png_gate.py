"""P1 mockup PNG gate — CSS class presence."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support import board_paths
from tests.support.drawing_detail_paths import piece_text

ROOT = Path(__file__).resolve().parents[2]

MOCKUP_CLASS_CONTRACTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "mobile-home-dashboard": (
        f"templates/{board_paths.PHONE_BODY_TEMPLATE}",
        ("foms-shell-fab", "foms-mobile-v2-dashboard", "foms-mobile-queue-list", board_paths.PHONE_FILTER_TEMPLATE),
    ),
    "mobile-order-detail": (
        "templates/orders/partials/order_detail_mobile_v2.html",
        ("foms-detail-hero", "foms-detail-section", "product-item", "foms-attach-grid"),
    ),
    "mobile-wizard-new-order": (
        "templates/orders/wizard/step2_products.html",
        ("foms-product-item", "data-foms-product-toggle", "foms-wizard__product-card"),
    ),
    "tablet-split-view": (
        "templates/partials/shared/foms_split_shell.html",
        ("foms-split-shell", "foms-split-detail", "data-foms-split-detail-kv"),
    ),
    "mobile-drawing-handoff": (
        "templates/drawing/partials/workbench_mobile_handoff.html",
        ("foms-drawing-handoff", "foms-drawing-sheet-list", "foms-drawing-handoff-detail", "foms-drawing-thread"),
    ),
}


@pytest.mark.parametrize(
    ("mockup_id", "rel_path", "classes"),
    [(mid, paths[0], paths[1]) for mid, paths in MOCKUP_CLASS_CONTRACTS.items()],
)
def test_p1_mockup_css_class_presence(mockup_id: str, rel_path: str, classes: tuple[str, ...]) -> None:
    """Key mockup CSS hooks exist in app templates before PNG baseline compare."""
    if rel_path.startswith("templates/drawing/partials/"):  # 도면 화면은 새 자리로 옮기면 여러 조각이 된다
        text = piece_text(Path(rel_path).stem)
    else:
        text = (ROOT / rel_path).read_text(encoding="utf-8")
    for cls in classes:
        assert cls in text, f"{mockup_id}: missing {cls} in {rel_path}"
