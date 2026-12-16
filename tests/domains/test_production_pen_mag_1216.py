"""돋보기 쓰기 칸(12-16 시안 docs/design/mockups/tablet-pen-magnifier.html 2안 '오른쪽에 크게 쓰기') — 계약 시험.

- [돋보기] 단추는 쓰는 줄 도구 다섯 바로 뒤, 칸(다음 칸 → · 줄 바꿈 ↵ · 2배 · 3배 · 4배)은 쓰기 문을 지난 사람에게만, 꺼진 채로 그린다.
- 화면을 열 때마다 꺼진 채 · 켤 때마다 3배 — pen-mag.js 는 이 기기에 아무것도 적지 않는다(localStorage 없음, 사장님 답).
- 기록 굵기 = 고른 굵기 ÷ 배율(0.05 칸 · 최소 0.2 — 서버 drawing_note_write 와 같은 약속), 형광펜 24 → 12 · 8 · 6.
- 태블릿 앱 다리: 칸이 켜지면 open 을 다시 보내고(rect = clip = 칸 상자 · base = 틀 크기 · 굵기 ÷배율), 앱 점에 틀 자리를 더하고,
  칸이 켜진 동안은 웹 펜을 버리지 않는다. 끄면 원래 open 으로 돌아간다.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JSD = ROOT / "static" / "js" / "production"
MAG = JSD / "foms-production-pen-mag.js"
NATIVE = JSD / "foms-production-pen-native.js"
TPL = ROOT / "templates" / "production" / "partials" / "home_parts_overlays.html"
VIEWER = JSD / "foms-production-parts-viewer.js"
CSS = ROOT / "static" / "css" / "contexts" / "production" / "pen-record.css"


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def test_markup_button_after_tools_and_pad_starts_off():
    t = _read(TPL)
    tools = t.index("data-pp-tools")
    tog = t.index('<button type="button" class="pp-pb pp-mag-tog" data-pp-mag-toggle aria-pressed="false">돋보기</button>')
    undo = t.index('data-pp-pen="undo"')
    assert tools < tog < undo  # 시안 139줄 — 도구 다섯 바로 뒤
    pad = t[t.index("<section class=\"pp-mag\""):t.index("</section>")]
    assert 'aria-label="돋보기 쓰기 칸" hidden' in pad  # 꺼진 채로 그린다
    for word in ("다음 칸 →", "줄 바꿈 ↵", ">2배<", ">3배<", ">4배<"):
        assert word in pad
    assert 'data-pp-mag-zoom="3" aria-pressed="true"' in pad and 'data-pp-mag-zoom="2" aria-pressed="false"' in pad
    assert t.index("<section class=\"pp-mag\"") > t.rindex("{% if pen_w %}")  # 쓰기 문을 지난 사람만(꺼짐이면 바이트 그대로)
    assert "foms-production-pen-mag.js') }}?v=20261216b" in t and "foms-production-pen-native.js') }}?v=20261216c" in t


def test_viewer_loads_mag_between_touch_and_pen():
    assert "'data-pp-pen-touch', 'data-pp-pen-mag', 'data-pp-pen-js'" in _read(VIEWER)


def test_mag_js_is_es5_small_and_keeps_nothing():
    src = _read(MAG)
    assert len(src.splitlines()) < 300
    for bad in ("localStorage", "sessionStorage", "=>", "innerHTML", "style=\""):
        assert bad not in src, bad
    assert not re.search(r"\b(const|let)\s", src)
    assert "var ZOOM = 3;" in src and "setZoom(c, ZOOM)" in src  # 켤 때마다 3배
    assert "pad.hidden = true" in src  # 판마다 꺼진 채로
    assert "c.fx += c.fw * 0.8" in src and "c.fx = c.lineX; c.fy += c.fh" in src  # 시안 326 · 327줄
    assert "e.pointerType === 'touch'" in src  # 손가락은 칸에서 긋지 않는다


def test_css_pad_right_512():
    css = _read(CSS)
    assert ".pp-view.is-pen-edit.is-mag .pp-vimg { margin-right: 512px; }" in css
    assert "width: 512px" in css and "stroke-dasharray: 7 5" in css
    assert "56px" not in css


def test_native_bridge_uses_mag_view():
    src = _read(NATIVE)
    assert "function mag()" in src
    assert "&& !mag()); }" in src  # 칸이 켜진 동안 웹 펜을 버리지 않는다
    assert "p[0] + v.fx" in src and "p[1] + v.fy" in src  # 앱 점 + 틀 자리
    assert "window.FomsPenMag.width(" in src and "window.FomsPenMag.feed(type, init)" in src


NODE = r"""
var fs = require('fs'); var out = {};
var posted = []; var listeners = {};
global.window = global;
window.devicePixelRatio = 1;
window.FomsTabletApp = { proto: 1 };
window.FomsTabletNative = { postMessage: function (m) { posted.push(JSON.parse(m)); } };
global.document = { addEventListener: function () {} };
var view = null;
window.FomsPenMag = { view: function () { return view; }, width: function (w) { return view ? Math.max(0.2, Math.round(w / view.zoom * 20) / 20) : w; }, feed: function (t, i) { out.fed = [t, i.clientX, i.clientY]; } };
eval(fs.readFileSync(process.argv[2], 'utf8'));
function rect() { return { left: 0, top: 52, width: 1000, height: 700, right: 1000, bottom: 752 }; }
var s = { objs: [], px: 1, tool: 'pen', color: '#e11d1d', width: 5, enabled: true, dead: false, base: { w: 1000, h: 700 }, svg: { getBoundingClientRect: rect, children: [], appendChild: function (g) { return g; } } };
var stage = { getBoundingClientRect: rect, parentNode: null, dispatchEvent: function () { out.stageFed = true; } };
var x = { s: s, stage: stage, push: function () {}, full: function () { return false; },
  startObj: function (p) { return { type: 'pen', points: [p[0], p[1]], stroke: s.color, strokeWidth: s.width }; },
  addPoint: function (a, p) { a.obj.points.push(p[0], p[1]); }, draw: function () { return {}; }, paint: function () {}, changed: function () {} };
var ink = { native: function () { return x; }, enable: function () {}, set: function () {}, destroy: function () {}, commitText: function () {} };
window.FomsPenInk = { create: function () { return ink; } };
window.FomsPenInk.create({});
window.FomsTabletApp.recv({ t: 'ready', proto: 1, app: '0.3.7' });
out.open1 = posted.filter(function (m) { return m.t === 'open'; }).pop();
view = { rect: { x: 520, y: 62, w: 488, h: 600 }, fx: 250, fy: 300, fw: 162.7, fh: 200, zoom: 3 };
ink.set('tool', 'pen'); // 다음 프레임(sync) 대신
window.FomsTabletApp.recv({ t: 'stroke', id: 1, pts: [[0, 0], [10, 5]] });
out.open2 = posted.filter(function (m) { return m.t === 'open'; }).pop();
out.obj = s.objs[0];
window.FomsTabletApp.recv({ t: 'feed', kind: 'down', x: 600, y: 100 });
view = null;
ink.set('tool', 'pen');
window.FomsTabletApp.recv({ t: 'stroke', id: 2, pts: [[0, 0]] });
out.open3 = posted.filter(function (m) { return m.t === 'open'; }).pop();
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_native_reopens_on_mag_and_adds_frame_offset(tmp_path):
    script = tmp_path / "mag_native.js"
    script.write_text(NODE, encoding="utf-8")
    res = subprocess.run(["node", str(script), str(NATIVE)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout.strip().splitlines()[-1])
    assert out["open1"]["base_w"] == 1000 and out["open1"]["width"] == 5  # 꺼짐 = 원래 open
    o2 = out["open2"]
    assert (o2["rect"], o2["clip"], o2["base_w"], o2["base_h"], o2["width"]) == ({"x": 520, "y": 62, "w": 488, "h": 600}, {"x": 520, "y": 62, "w": 488, "h": 600}, 162.7, 200, 1.65)
    assert out["obj"]["points"][:4] == [250, 300, 260, 305] and out["obj"]["strokeWidth"] == 1.65  # 칸 좌표 + 틀 자리 · 5 ÷ 3
    assert out["fed"] == ["pointerdown", 600, 100] and "stageFed" not in out  # 칸이 켜져 있으면 feed 는 칸으로
    assert out["open3"]["base_w"] == 1000 and out["open3"]["width"] == 5  # 끄면 원래 open 으로


MAG_NODE = r"""
var fs = require('fs');
global.window = global; global.document = {};
eval(fs.readFileSync(process.argv[2], 'utf8'));
console.log(JSON.stringify([window.FomsPenMag.view(), window.FomsPenMag.width(5)]));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_mag_off_gives_no_view_and_plain_width(tmp_path):
    script = tmp_path / "mag_off.js"
    script.write_text(MAG_NODE, encoding="utf-8")
    res = subprocess.run(["node", str(script), str(MAG)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout.strip()) == [None, 5]


def test_thin_rule_matches_server():
    def thin(w: float, z: int) -> float:  # pen-mag.js thin 과 같은 셈
        return max(0.2, round(w / z * 20) / 20)
    assert [thin(24, z) for z in (2, 3, 4)] == [12, 8, 6]  # 형광펜(서버 HIGHLIGHT_WIDTHS 24 · 12 · 8 · 6)
    assert thin(5, 3) == 1.65 and thin(1, 4) == 0.25 and thin(0.5, 4) == 0.2
    assert "Math.max(0.2, Math.round(w / c.zoom * 20) / 20)" in _read(MAG)
