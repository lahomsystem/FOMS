"""전체 교체(REPLACE_ALL)에서 파일마다 도면 고르기 칸의 안내 글 — 운영 주문 6480.

'모두 빠지고 올린 것만 남아요' 머리 글 · 이어받는 파일 이름 · '빠짐' 표시. 추가 · 교체는 지금 그대로(음성 대조군). 이름은 지어낸 값이다.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support.asset_urls import asset_url_call
from tests.support.drawing_detail_paths import FIX_PICKS_SCRIPT, FIX_STYLE, detail_body_text

ROOT = Path(__file__).resolve().parents[2]
PICKS = ROOT / "static/js/drawing/drawing-fix-picks.js"
CSS = (ROOT / "static/css/contexts/drawing/workbench-fix.css").read_text(encoding="utf-8")

RUNNER = r"""
const fs = require('fs');
function el(tag) {
  const n = { tag, className: '', children: [], disabled: false, listeners: {}, attrs: {} };
  n.appendChild = (c) => { n.children.push(c); return c; };
  n.setAttribute = (k, v) => { n.attrs[k] = v; };
  n.addEventListener = (e, f) => { n.listeners[e] = f; };
  n.click = () => n.listeners.click && n.listeners.click();
  let t = '';
  Object.defineProperty(n, 'textContent', {
    get() { return t || n.children.filter((c) => c.className !== 'dfx-thumb').map((c) => c.textContent).join(''); },
    set(v) { t = v; if (v === '') n.children = []; } });
  return n;
}
global.window = global;
global.document = { createElement: el, createTextNode: (x) => { const n = el('#t'); n.textContent = x; return n; } };
eval(fs.readFileSync(process.argv[1], 'utf8'));
const mode = { v: process.argv[2] };
const head = el('div'); head.className = 'dfx-pick-head'; head.textContent = '원래 글';
const rows = el('div');
const wrap = el('div'); wrap.hidden = true; wrap.querySelector = (s) => (s === '.dfx-pick-head' ? head : null);
const files = [{ name: '김종천1.jpg', size: 1, lastModified: 1 }, { name: '김종천2.jpg', size: 2, lastModified: 1 }];
const currents = [1, 2, 3, 4].map((i) => ({ key: 'k/' + i, sheet_id: null }));
const box = FomsFixPicks.create({ rows: () => rows, wrap: () => wrap, files: () => files, currents: () => currents, mode: () => mode.v, onChange: () => {} });
box.render();
const find = (r, label) => rows.children[r].children[1].children.find((b) => b.textContent.indexOf(label) === 0);
find(0, '도면 1').click();
find(1, '도면 2').click();
const out = { head: head.textContent, chips0: rows.children[0].children[1].children.map((b) => b.textContent + (b.className.indexOf('is-dropped') >= 0 ? '[dropped]' : '') + (b.disabled ? '(off)' : '')),
  why1: rows.children[1].children[2] ? rows.children[1].children[2].textContent : '' };
mode.v = 'APPEND'; box.render();
out.afterAppendHead = head.textContent;
console.log(JSON.stringify(out));
"""


def _run(mode: str) -> dict:
    if not shutil.which("node"):
        pytest.skip("node 없음")
    res = subprocess.run(["node", "-e", RUNNER, str(PICKS), mode], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(res.stdout)


def test_replace_all_says_everything_goes_and_marks_unclaimed_drawings():
    out = _run("REPLACE_ALL")
    assert out["head"].startswith("전체 교체라 보내면 지금 도면 4장은 모두 빠지고 이번에 올린 2장만 남아요. 올린 파일마다 어느 옛 도면을 이어받는지 골라 주세요.")
    assert "그래야 생산 진행 기록이 이어져요. 이어받을 도면이 없으면 '새 도면'을 골라요." in out["head"]
    assert out["chips0"] == ["도면 1", "도면 2(off)", "도면 3 빠짐[dropped]", "도면 4 빠짐[dropped]", "새 도면"]
    assert out["why1"] == "도면 1은 김종천1.jpg 파일이 이어받아요."
    assert out["afterAppendHead"] == "원래 글"                       # 방식을 바꾸면 다시 그리며 원래 글로


@pytest.mark.parametrize("mode", ["APPEND", "REPLACE", ""])
def test_other_modes_keep_todays_text(mode):
    out = _run(mode)
    assert out["head"] == "원래 글"
    assert out["chips0"] == ["도면 1", "도면 2(off)", "도면 3", "도면 4", "새 도면"]
    assert out["why1"] == "도면 1은 다른 파일이 이미 골랐어요."


def test_css_and_pins():
    assert ".dfx-chip.is-dropped" in CSS and ".dfx-chip-drop" in CSS and "style=" not in PICKS.read_text(encoding="utf-8")
    body = detail_body_text()
    assert asset_url_call(FIX_PICKS_SCRIPT) in body and asset_url_call(FIX_STYLE) in body
    assert "mode: function ()" in (ROOT / "static/js/drawing/workbench-transfer-fix.js").read_text(encoding="utf-8")
