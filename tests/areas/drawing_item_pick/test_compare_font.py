"""도면 견주기 칸의 글자 크기 — 사무실은 브라우저를 80% 배율로 써서 PC 에서만 1.25배로 키운다."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[3] / "frontend/drawing_base/css"


def _read(name: str) -> str:
    return re.sub(r"\s+", " ", (CSS / f"{name}.css").read_text(encoding="utf-8"))


def test_the_size_factor_is_set_for_the_panel_and_the_full_view():
    css = _read("transfer-compare")
    assert ".dc-dialog, .dz { --dc-fs: var(--foms-fs, 1); }" in css
    pc = "@media (min-width: 1200px) and (pointer: fine) { .dc-dialog, .dz { --dc-fs: calc(1.25 * var(--foms-fs, 1)); } }"
    assert pc in css


def test_every_letter_in_the_panel_uses_the_factor():
    css = _read("transfer-compare") + _read("transfer-compare-zoom")
    sizes = re.findall(r"font-size:[^;]+;", css)
    assert len(sizes) > 5
    assert [size for size in sizes if "var(--dc-fs, 1)" not in size] == []
    assert "[data-dc-root] .dfx-chip { font-size:" in css
    assert "[data-dc-root] .dc-warn .btn { font-size:" in css
