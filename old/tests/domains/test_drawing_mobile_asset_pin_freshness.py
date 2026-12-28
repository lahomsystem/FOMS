"""도면 모바일 CSS 와 주문 변경 배너 JS 를 화면이 `asset_url` 로 싣는지 본다.

2026-09-13 사고: foms-drawing-mobile.css 본문을 고치고 버전 숫자를 안 올려, 실제 기기가
24시간 동안 옛 CSS 를 썼다. 지금은 `asset_url` 이 파일 내용으로 버전을 만들므로,
싣는 곳이 `asset_url` 을 거치는지만 지키면 같은 일이 다시 나지 않는다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.asset_urls import asset_url_call
from tests.support.drawing_detail_paths import ORDER_CHANGE_SCRIPT, detail_body_text

ROOT = Path(__file__).resolve().parents[2]

#: foms-drawing-mobile.css 를 싣는 화면과 묶음 목록.
DRAWING_MOBILE_CSS_LOADERS = (
    "templates/orders/share_bundle_view.html",
    "templates/orders/share_view.html",
    "templates/partials/shared/css_bundles/foms-mobile-surfaces.html",
    "templates/partner/order_detail.html",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


@pytest.mark.parametrize("template", DRAWING_MOBILE_CSS_LOADERS)
def test_drawing_mobile_css_is_loaded_with_asset_url(template: str) -> None:
    """foms-drawing-mobile.css 를 싣는 곳은 모두 `asset_url` 을 거친다."""
    assert asset_url_call("css/components/foms-drawing-mobile.css") in _read(template)


def test_order_change_banner_js_is_loaded_with_asset_url() -> None:
    """도면 상세 본문은 order-change-banner.js 를 `asset_url` 로 싣는다."""
    detail_body = detail_body_text()
    assert asset_url_call(ORDER_CHANGE_SCRIPT) in detail_body
