"""출고 [이미지 저장] 그림의 '상차' 칸 — 값은 칩 · 단추의 data 속성에서 읽고, 규격 다음 좁은 칸으로 그린다."""
from pathlib import Path

from tests.support.asset_urls import asset_calls, entry_chain

ROOT = Path(__file__).resolve().parents[2]
EXPORT = (ROOT / "static/js/shipment/image-export.js").read_text(encoding="utf-8")


def test_load_column_after_spec_and_narrow() -> None:
    assert "{ key: 'spec', label: '규격(W/300)', width: 110, align: 'center' },\n        { key: 'load', label: '상차', width: 70, align: 'center' }," in EXPORT
    assert "key: 'address', label: '현장주소', width: 0, align: 'left', flex: true" in EXPORT


def test_load_values_read_from_data_attributes_with_chip_colors() -> None:
    assert "'[data-load-chip]'" in EXPORT and "data-load-place" in EXPORT
    assert "[data-load-pick][aria-pressed=\"true\"]" in EXPORT and "data-load-val" in EXPORT
    assert "td[data-col-key=\"load\"]" in EXPORT and "isAs" in EXPORT
    css = (ROOT / "static/css/components/foms-load-pick.css").read_text(encoding="utf-8")
    for color in ("#fdf4ff", "#a21caf", "#f0abfc", "#ecfeff", "#0e7490", "#67e8f9"):
        assert color in EXPORT and color in css


def test_load_summary_line_in_header() -> None:
    assert "data-load-summary" in EXPORT and "두 곳 들르는 건" in EXPORT


def test_three_screens_save_through_shared_helper() -> None:
    """그림 저장 길은 save-image.js 한 곳 — 세 화면이 이것을 먼저 싣고 부른다(2026-12-23 태블릿 저장 실패)."""
    for rel in ("shipment/image-export.js", "measurement/image-export.js", "measurement/regional-shipping-export.js"):
        js = (ROOT / "static/js" / rel).read_text(encoding="utf-8")
        assert js.count("await window.FomsSaveImage.fromCanvas(canvas, ") == 1 and "toDataURL(" not in js, rel
    regional = (ROOT / "templates/measurement/regional_dashboard.html").read_text(encoding="utf-8")
    for screen, calls, after in (
        ("shipment-entry", entry_chain("shipment-entry"), "js/shipment/image-export.js"),
        ("measurement-entry", entry_chain("measurement-entry"), "js/measurement/image-save-sheet.js"),
        ("regional_dashboard.html", asset_calls(regional), "js/measurement/regional-shipping-export.js"),
    ):
        assert calls.index("js/runtime/save-image.js") < calls.index(after), screen


def test_making_notice_shows_while_tablet_menu_is_closed() -> None:
    """태블릿은 [더보기] 판이 닫혀 단추 글이 안 보인다 — 안내를 띄우고, 끝나거나 실패하면 반드시 멈춘다."""
    assert 'if (btn.offsetParent) return function () {};' in EXPORT and 'document.body.appendChild(note);' in EXPORT
    assert 'var stopNotice = showMakingNotice(exportBtn);' in EXPORT
    assert 'stopNotice();' in EXPORT.split('} finally {', 1)[1]
