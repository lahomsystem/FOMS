"""출고 [이미지 저장] 그림의 '상차' 칸 — 값은 칩 · 단추의 data 속성에서 읽고, 규격 다음 좁은 칸으로 그린다."""
from pathlib import Path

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


def test_load_summary_line_in_header_and_pins() -> None:
    assert "data-load-summary" in EXPORT and "두 곳 들르는 건" in EXPORT
    assert "SHIP_JS_V = '20261223b'" in (ROOT / "static/js/shipment/shipment-entry.js").read_text(encoding="utf-8")


def test_png_download_uses_blob_url_except_ios() -> None:
    """안드로이드 크롬은 긴 data: 주소를 내려받지 못한다(2026-12-23 태블릿 저장 실패) — 세 화면 모두 blob 으로 받는다."""
    for rel in ("shipment/image-export.js", "measurement/image-export.js", "measurement/regional-shipping-export.js"):
        js = (ROOT / "static/js" / rel).read_text(encoding="utf-8")
        body = js.split("async function downloadCanvasPng(", 1)[1].split("\n    }\n", 1)[0]
        assert js.count("toDataURL(") == 1 and "if (isIos) {" in body.split("canvas.toDataURL(", 1)[0], rel
        assert "canvas.toBlob(resolve, 'image/png')" in body and "URL.createObjectURL(blob)" in body, rel
        assert js.count("await downloadCanvasPng(canvas, ") == 1, rel


def test_making_notice_shows_while_tablet_menu_is_closed() -> None:
    """태블릿은 [더보기] 판이 닫혀 단추 글이 안 보인다 — 안내를 띄우고, 끝나거나 실패하면 반드시 멈춘다."""
    assert 'if (btn.offsetParent) return function () {};' in EXPORT and 'document.body.appendChild(note);' in EXPORT
    assert 'var stopNotice = showMakingNotice(exportBtn);' in EXPORT
    assert 'stopNotice();' in EXPORT.split('} finally {', 1)[1]
