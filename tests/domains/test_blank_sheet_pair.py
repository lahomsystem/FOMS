"""빈 시트 판정 쌍 — 파이썬(서버)과 자바스크립트(화면)가 같은 사례에서 같은 답을 낸다.

설계서 docs/specs/2026-12-16-blank-drawing-sheets_SPEC.md (A). 사례 정본 tests/fixtures/blank_sheet_cases.json.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from foms.services.orders.drawing_blank_sheet import PRESET_TEXTS, blank_sheet_ids, is_blank_sheet

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "tests/fixtures/blank_sheet_cases.json").read_text(encoding="utf-8"))
BLANK_JS = ROOT / "static/js/drawing/blank-sheet.js"
WIZARD_JS = (ROOT / "static/js/drawing/wizard.js").read_text(encoding="utf-8")
TPL = (ROOT / "templates/drawing/wizard.html").read_text(encoding="utf-8")

_NODE_DRIVER = """
const fs = require('fs');
global.window = global;
eval(fs.readFileSync(process.argv[1], 'utf8'));
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify({
  answers: cases.map((c) => window.FomsBlankSheet.isBlankSheet(c.sheet)),
  presets: window.FomsBlankSheet.PRESET_TEXTS,
}));
"""


def _node_answers():
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, "-e", _NODE_DRIVER, str(BLANK_JS)], input=json.dumps(CASES),
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_cases_file_covers_both_answers():
    assert len(CASES) >= 15
    assert {c["blank"] for c in CASES} == {True, False}


def test_python_answers_match_the_case_file():
    wrong = [c["name"] for c in CASES if is_blank_sheet(c["sheet"]) is not c["blank"]]
    assert wrong == []


def test_javascript_answers_match_the_case_file():
    got = _node_answers()["answers"]
    wrong = [c["name"] for c, a in zip(CASES, got) if a is not c["blank"]]
    assert wrong == []


def test_python_and_javascript_give_the_same_answers():
    js = _node_answers()["answers"]
    py = [is_blank_sheet(c["sheet"]) for c in CASES]
    assert py == js


def test_preset_texts_follow_the_wizard_presets():
    """wizard.js 의 PRESETS(자리표시 글자)와 두 판정이 같은 목록이다 — 글자를 늘리면 셋을 함께 고친다."""
    m = re.search(r"var PRESETS = \{([^}]*)\}", WIZARD_JS)
    assert m, "wizard.js PRESETS not found"
    wizard = re.findall(r"'([^']+)'", m.group(1))
    assert wizard and list(PRESET_TEXTS) == wizard
    assert _node_answers()["presets"] == wizard


def test_blank_sheet_ids_ignores_unknown_sheet_and_accepts_text_state():
    sd = {"drawing_wizard": {"sheets": [{"id": "a", "objects": []},
                                        {"id": "b", "objects": [{"type": "line"}]}]}}
    assert blank_sheet_ids(sd, ["a", "b", "zzz"]) == {"a"}      # 못 찾은 시트는 빈 시트로 보지 않는다
    assert blank_sheet_ids(json.dumps(sd), ["a"]) == {"a"}
    assert blank_sheet_ids({}, ["a"]) == set()
    assert blank_sheet_ids({"drawing_wizard": {"sheets": "x"}}, ["a"]) == set()


def test_template_loads_blank_sheet_before_wizard_and_save_send():
    i_blank = TPL.index("js/drawing/blank-sheet.js")
    assert i_blank < TPL.index("js/drawing/wizard.js") < TPL.index("js/drawing/save-send.js")
