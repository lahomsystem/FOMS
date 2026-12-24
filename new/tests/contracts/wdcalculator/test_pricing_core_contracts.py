"""Chunk-level Node contracts for WDCalculator `pricing-core.js`.

Wave 5 (W5-B5): pricing math, totals, resolvers, orchestration, and coupon/shipping
wiring now read from the single canonical source `static/js/wdcalculator/pricing-core.js`.
"""

from __future__ import annotations

import shutil

import pytest

from tests.contracts.wdcalculator._node_runner import run_wdcalculator_node_check

_PRICING_CORE_SCRIPTS: tuple[str, ...] = (
    "tests/support/wdcalculator_current_estimate_contract_node_checks.js",
    "tests/support/wdcalculator_estimate_totals_node_checks.js",
    "tests/support/wdcalculator_calculation_resolvers_contract_node_checks.js",
    "tests/support/wdcalculator_calculate_total_estimates_contract_node_checks.js",
    "tests/support/wdcalculator_coupon_shipping_wiring_contract_node_checks.js",
)


@pytest.mark.parametrize("support_script", _PRICING_CORE_SCRIPTS)
@pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH")
def test_pricing_core_chunk_contract_node_checks(support_script: str) -> None:
    """Runs one pricing-core-band contract check script under Node."""
    run_wdcalculator_node_check(support_script)


@pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH")
def test_category_min_width_note_in_detail_line_only() -> None:
    """짧게 넣어 최소 가로 값으로 셈하면 설명 줄에 '(최소 N mm 값)'을 붙인다 — 견적 이름 후보(displayParts)에는 안 붙인다(12-11)."""
    import json
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    script = """
const vm = require('vm'); const fs = require('fs');
const g = {document: {getElementById: () => null, addEventListener() {}, querySelector: () => null, querySelectorAll: () => []}, console}; g.window = g; vm.createContext(g);
vm.runInContext(fs.readFileSync('static/js/wdcalculator/pricing-core.js', 'utf8'), g);
const fmt = (n) => Math.round(n).toLocaleString('ko-KR');
const prods = [{id: 1, name: '슬라이딩', category: '슬라이딩', pricing_type: '30cm', price_30cm: 100, price_1cm: 1},
               {id: 2, name: '장', category: '드레스룸', pricing_type: '30cm', price_30cm: 100, price_1cm: 1}];
const run = (pid, w) => g.wdcComputeCurrentEstimateMath([{mode: 'select', productId: pid, widthMm: w, widthInput: String(w), additionalFees: []}], prods, [], fmt);
const a = run(1, 1200), b = run(1, 2500), c = run(2, 900);
console.log(JSON.stringify([a.baseEstimateDetail, a.displayParts[0], b.baseEstimateDetail, c.baseEstimateDetail]));
"""
    out = subprocess.run([shutil.which("node"), "-e", script], cwd=str(root), capture_output=True, text=True,
                         encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr
    detail_short, name_short, detail_long, detail_plain = json.loads(out.stdout)
    assert detail_short.endswith("(최소 2,400mm 값)")
    assert "최소" not in name_short
    assert "최소" not in detail_long
    assert "최소" not in detail_plain
