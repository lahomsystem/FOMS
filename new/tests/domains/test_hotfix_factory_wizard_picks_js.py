"""마법사 바로 반영 창의 공장 고르기(hotfix-factory-pick.js) — 새로고침 없이 이어 보내도 방금 바꾼 공장이 되돌아가지 않는다."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/drawing/hotfix-factory-pick.js"

RUNNER = r"""
const fs = require('fs');
const attrs = { 'data-by-sheet': JSON.stringify({ s2: 2 }) };
let groups = [];
const group = (id, fac) => ({
  getAttribute: () => id,
  querySelector: () => ({ getAttribute: () => String(fac) }),
});
const rows = {
  getAttribute: (k) => attrs[k], setAttribute: (k, v) => { attrs[k] = v; }, querySelectorAll: () => groups,
};
global.window = {};
global.document = {
  readyState: 'complete', addEventListener() {}, getElementById: () => null,
  querySelector: (sel) => (sel === '#dws-savesend [data-hfp-rows]' ? rows : null),
};
eval(fs.readFileSync(process.argv[1], 'utf8'));
const H = window.FomsHotfixFactory, out = {};
const picks = (...g) => { groups = g; return H.wizardPicks(['s0', 's2']) || null; };
out.untouched = picks(group('s0', 1), group('s2', 2));
out.moved = picks(group('s0', 2), group('s2', 2));
H.wizardSent(out.moved);
out.resent = picks(group('s0', 2), group('s2', 2));
out.back = picks(group('s0', 1), group('s2', 2));
H.wizardSent(out.back);
H.wizardSent(undefined);
out.remembered = JSON.parse(attrs['data-by-sheet']);
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_wizard_sends_only_changed_factories_and_remembers_what_was_sent():
    done = subprocess.run(["node", "-e", RUNNER, str(JS)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    assert out["untouched"] is None                                  # 안 누르면 공장 값을 안 보낸다
    assert out["moved"] == [{"sheet_id": "s0", "factory": 2}]        # 바꾼 시트만
    assert out["resent"] is None                                     # 이어 보내도 되돌리지 않는다
    assert out["back"] == [{"sheet_id": "s0", "factory": 1}]         # 다시 1공장으로 옮기는 것은 된다
    assert out["remembered"] == {"s2": 2}


def test_save_send_reports_sent_factories_only_on_success():
    source = (ROOT / "static/js/drawing/save-send.js").read_text(encoding="utf-8")
    assert "if (data.success === true) { if (HFP) { HFP.wizardSent(body.sheet_factories); }" in source
