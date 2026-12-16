"""영업 단추 이름 "고객컨펌 완료" 통일 — 옛 말(수령 확정 등)이 화면 글에 다시 생기지 않게 잠근다."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 화면에 나가는 글을 가진 파일(고객컨펌 완료 동작을 가리키는 곳).
FILES = [
    "templates/orders/partials/dashboard_grid.html",
    "templates/orders/partials/order_detail_mobile_v2.html",
    "static/js/foms/tablet-drawing-review.js",
    "static/js/orders/dashboard/erp-dashboard-detail-dom.js",
    "static/js/orders/dashboard/erp-dashboard-drawing.js",
    "foms/services/order_event_display.py",
    "foms/services/erp_actions/preview.py",
    "foms/api/drawing/erp_orders_draftsman.py",
    "foms/services/orders/stage_override.py",
]
OLD_WORDS = ("수령 확정", "수령 확인", "고객 OK", "수령을 확정", "도면이 확정되었습니다")


def test_old_confirm_wording_not_back():
    """바꾼 파일에 옛 이름이 남아 있으면 실패한다."""
    for rel in FILES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for word in OLD_WORDS:
            assert word not in text, f"{rel} 에 옛 말 '{word}' 이 다시 생겼습니다"


def test_new_wording_present():
    """새 이름이 실제 화면 글에 들어 있다."""
    read = lambda rel: (ROOT / rel).read_text(encoding="utf-8")  # noqa: E731
    assert "고객컨펌 완료" in read("static/js/foms/tablet-drawing-review.js")
    assert "고객컨펌 완료</' + 'button>" in read("static/js/orders/dashboard/erp-dashboard-detail-dom.js")
    assert "고객컨펌 완료 전" in read("templates/orders/partials/dashboard_grid.html")
    assert '"DRAWING_RECEIPT_CONFIRMED": "고객컨펌 완료"' in read("foms/services/order_event_display.py")


def test_script_pins_bumped():
    """글이 바뀐 JS 의 ?v= 핀이 새 값이다."""
    entry = (ROOT / "static/js/orders/erp-dashboard-entry.js").read_text(encoding="utf-8")
    assert "erp-dashboard-drawing.js?v=20261216d" in entry
    assert "erp-dashboard-detail-dom.js?v=20261216d" in entry
    tpl = (ROOT / "templates/drawing/partials/tablet_gallery_body.html").read_text(encoding="utf-8")
    assert "tablet-drawing-review.js') }}?v=20261216d" in tpl
