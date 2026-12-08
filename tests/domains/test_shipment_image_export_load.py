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
    assert "SHIP_JS_V = '20261208a'" in (ROOT / "static/js/shipment/shipment-entry.js").read_text(encoding="utf-8")
