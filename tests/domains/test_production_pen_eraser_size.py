"""생산 도면 펜 기록 — 지우개 크기 3단계(작게 6 · 보통 16 · 크게 32, 화면 px 반지름) · 닿은 선을 통째로, 범위만 넓게(사장님 2026-12-19).

* 판정은 pen-erase.js 한 곳(기하) — 도면 쪽(pen-ink.js)과 돋보기 쪽(pen-mag.js)이 같은 함수를 부른다.
* 선 = 중심에서 선분까지 거리 ≤ 반지름 + 굵기 반. 한 번 대고 끄는 동안 닿은 것 전부, 되돌리기는 한 번에 한 판.
* 지우개를 고르면 굵기 밀대 자리에 크기 단추 셋(작게 · 보통 · 크게), 다른 도구는 밀대. 고른 크기는 기기에 남긴다(못 읽으면 보통).
도우미(_page · _run)는 test_production_pen_record_screen 것을 쓴다.
"""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests.domains.test_production_pen_record_screen import JS, ROOT, _page, _run, cohort  # noqa: F401 — cohort 는 fixture

OPEN = [{"do": "open", "no": 2}, {"do": "write"}]
STORE = "foms.production.pen.eraser"
TPL = (ROOT / "templates/production/partials/home_parts_overlays.html").read_text(encoding="utf-8")


def _row(y):
    return [[100, y], [160, y], [220, y], [300, y]]  # 굵기 5 → 반 2.5


def _erased(page, size, offset, **want):
    """y=100 선 하나를 긋고, 지우개(크기 size)로 선에서 offset 만큼 떨어진 곳을 한 번 댔을 때 남은 선 개수."""
    steps = OPEN + [{"do": "pointer", "path": _row(100)}, {"do": "tool", "v": "erase"}]
    if size:
        steps.append({"do": "eraser", "v": size})
    steps.append({"do": "pointer", "path": [[200, 100 + offset]]})
    return len(_run(page, steps, **want)[-1]["objs"])


@pytest.mark.parametrize("size, near, far", [("small", 8, 12), ("normal", 18, 25), ("large", 34, 40)])
def test_가까운_선은_지워지고_먼_선은_남는다_크기마다(client, cohort, monkeypatch, tmp_path, size, near, far) -> None:
    page = _page(client, monkeypatch, tmp_path)
    assert _erased(page, size, near) == 0  # 반지름 + 굵기 반 안 = 통째로 지움
    assert _erased(page, size, far) == 1  # 밖 = 그대로


def test_크기를_안_골랐으면_보통_16(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    assert (_erased(page, None, 18), _erased(page, None, 25)) == (0, 1)


def test_한_번_끄는_동안_닿은_선_여럿이_지워지고_되돌리기_한_번으로_다_돌아온다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [{"do": "pointer", "path": _row(100)}, {"do": "pointer", "path": _row(130)}, {"do": "pointer", "path": _row(160)},
                             {"do": "pointer", "path": _row(700)}, {"do": "tool", "v": "erase"}, {"do": "eraser", "v": "large"},
                             {"do": "pointer", "path": [[200, 130], [250, 130]]},  # 크게 = 세 줄이 한꺼번에(거리 30 · 0 · 30), 700 은 멀다
                             {"do": "btn", "v": "undo"}, {"do": "btn", "v": "undo"}])
    erased, undo1, undo2 = out[-3:]
    assert [o["points"] for o in erased["objs"]] == ["100,700 160,700 220,700 300,700"]
    assert len(undo1["objs"]) == 4 and undo1["redo"] is False  # 한 번에 한 판 되살림
    assert len(undo2["objs"]) == 3  # 다음 되돌리기는 지우기 앞의 긋기


def test_끌며_지나간_선들도_한_번의_되돌리기(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [{"do": "pointer", "path": _row(100)}, {"do": "pointer", "path": _row(400)}, {"do": "pointer", "path": _row(700)},
                             {"do": "tool", "v": "erase"}, {"do": "pointer", "path": [[200, 100], [200, 400]]}, {"do": "btn", "v": "undo"}])
    assert [o["points"] for o in out[-2]["objs"]] == ["100,700 160,700 220,700 300,700"]
    assert len(out[-1]["objs"]) == 3


def test_지우개를_고르면_크기_단추가_뜨고_밀대는_숨는다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [{"do": "tool", "v": "erase"}, {"do": "eraser", "v": "large"}, {"do": "tool", "v": "marker"}, {"do": "tool", "v": "pen"}], storage={})
    start, erase, big, marker, pen = out[1:]
    assert (start["sizes_hidden"], start["slider_hidden"]) == (True, False)
    assert (erase["sizes_hidden"], erase["slider_hidden"], erase["widths_off"], erase["eraser"]) == (False, True, False, "normal")  # 보통이 기본
    assert (big["eraser"], big["store"]) == ("large", {STORE: "large"})  # 고른 크기를 기기에 남긴다
    assert (marker["sizes_hidden"], marker["slider_hidden"], marker["widths_off"]) == (True, False, False)  # 12-20 형광펜도 밀대로 굵기를 고른다
    assert (pen["sizes_hidden"], pen["slider_hidden"], pen["widths_off"]) == (True, False, False)
    assert erase["toast"] == "닿은 선이나 글은 통째로 지워져요. 크기는 옆에서 고를 수 있어요."


def test_기기에_남긴_크기로_열리고_망가진_값은_보통(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    for saved, near, far, pressed in (("small", 8, 12, "small"), ("크게?", 18, 25, "normal"), ("constructor", 18, 25, "normal")):
        steps = OPEN + [{"do": "pointer", "path": _row(100)}, {"do": "tool", "v": "erase"}]
        out = _run(page, steps + [{"do": "pointer", "path": [[200, 100 + far]]}], storage={STORE: saved})
        assert (out[-2]["eraser"], len(out[-1]["objs"])) == (pressed, 1), saved
        out = _run(page, steps + [{"do": "pointer", "path": [[200, 100 + near]]}], storage={STORE: saved})
        assert len(out[-1]["objs"]) == 0, saved
    assert _erased(page, None, 18) == 0  # localStorage 가 아예 없는 기기도 쓰기는 보통으로 된다


NODE_UNIT = r"""
var fs = require('fs');
global.window = global; global.localStorage = { getItem: function () { throw new Error('막힘'); }, setItem: function () { throw new Error('막힘'); } };
eval(fs.readFileSync(process.argv[2], 'utf8'));
var E = window.FomsPenErase, objs = [
  { type: 'pen', points: [0, 0, 100, 0], strokeWidth: 10 },
  { type: 'arrow', points: [0, 50, 100, 50], strokeWidth: 4 },
  { type: 'text', x: 200, y: 100, text: '선반 320', fontSize: 38 },
  { type: 'pen', points: [500, 500, 500.5, 500.5], strokeWidth: 5 }];
E.save('large');
console.log(JSON.stringify({ load: E.load(), sizes: E.SIZES,
  line: E.hits(objs, 50, 14, 10), lineFar: E.hits(objs, 50, 16, 10), arrow: E.hits(objs, 50, 56, 5), arrowFar: E.hits(objs, 50, 58, 5),
  text: E.hits(objs, 260, 80, 4), textFar: E.hits(objs, 260, 50, 4), dot: E.hits(objs, 503, 500, 2), all: E.hits(objs, 100, 25, 40),
  scaled: E.at(objs, 50, 16, 'small', 2), scaledFar: E.at(objs, 50, 16, 'small', 1), bad: E.at(objs, 50, 14, 'zzz', 1) }));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_판정_함수_하나가_선_화살표_글_점을_기하로_가린다(tmp_path) -> None:
    script = tmp_path / "erase_unit.js"
    script.write_text(NODE_UNIT, encoding="utf-8")
    res = subprocess.run(["node", str(script), str(JS / "foms-production-pen-erase.js")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    o = json.loads(res.stdout.strip().splitlines()[-1])
    assert o["sizes"] == {"small": 6, "normal": 16, "large": 32} and o["load"] == "normal"  # 저장소가 막혀도 던지지 않고 보통
    assert (o["line"], o["lineFar"]) == ([0], [])  # 14 ≤ 10 + 굵기 반 5 · 16 은 밖
    assert (o["arrow"], o["arrowFar"]) == ([1], [])  # 6 ≤ 5 + 굵기 반 2 · 8 은 밖
    assert o["text"] == [2] and o["textFar"] == []  # 글 어림 상자(왼쪽 아래 기준 x · y − 글자 크기 ~ y + 0.2 글자 크기)
    assert o["dot"] == [3] and o["all"] == [1, 0]  # 큰 번호 먼저
    assert o["scaled"] == [0] and o["scaledFar"] == [] and o["bad"] == [0]  # 화면 px → 기록 좌표(k) 변환 · 모르는 크기는 보통


def test_두_군데가_같은_판정_함수를_부르고_옛_하나만_지우기는_없다() -> None:
    ink = (JS / "foms-production-pen-ink.js").read_text(encoding="utf-8")
    mag = (JS / "foms-production-pen-mag.js").read_text(encoding="utf-8")
    pen = (JS / "foms-production-pen.js").read_text(encoding="utf-8")
    assert "FomsPenErase.at(" in ink and "FomsPenErase.at(" in mag  # 두 벌 아님
    assert "elementFromPoint" not in ink and "elementFromPoint" not in mag
    assert "segDist" not in ink and "segDist" not in mag and "segDist" in (JS / "foms-production-pen-erase.js").read_text(encoding="utf-8")
    assert "FomsPenErase.sync(" in pen
    for name in ("erase", "ink", "mag", ""):
        src = (JS / f"foms-production-pen{'-' + name if name else ''}.js").read_text(encoding="utf-8")
        assert len(src.splitlines()) < 300 and "=>" not in src and "const " not in src and "let " not in src, name  # 300줄 · ES5


def test_표시_세_단추는_기존_단추_꼴이고_인라인_스타일이_없다() -> None:
    row = TPL[TPL.index("data-pp-eraser-sizes"):]
    row = row[: row.index("</span></span>")]
    assert row.count("data-pp-eraser=") == 3 and 'data-pp-eraser="normal" aria-pressed="true"' in row
    for label in (">작게<", ">보통<", ">크게<"):
        assert label in row
    assert "hidden" in row.split(">")[0] and "style=" not in row and 'class="pp-seg"' in TPL[TPL.index("data-pp-eraser-sizes") - 80:TPL.index("data-pp-eraser-sizes")]
    css = (ROOT / "static/css/contexts/production/pen-record.css").read_text(encoding="utf-8")
    assert ".pp-wsl[hidden] { display: none; }" in css
    assert "data-pp-pen-erase=" in TPL and "pen-erase.js') }}?v=20261222a" in TPL
    assert "pen-native.js') }}?v=20261220w" in TPL  # 12-20 w: 화이트 붓 · 네모 다리 · 12-19 밤 이어 붙이기 끔


NODE_WIDTH = r"""
var fs = require('fs');
global.window = global; global.localStorage = { getItem: function () { return null; }, setItem: function () {} };
eval(fs.readFileSync(process.argv[2], 'utf8'));
function el(a) { return { a: a || {}, value: '1', getAttribute: function (k) { return k in this.a ? this.a[k] : null; }, setAttribute: function (k, v) { this.a[k] = String(v); } }; }
var range = el(), dot = el({ r: '2.5' }), v = { querySelector: function (s) { return s === '[data-pp-width-range]' ? range : s === '[data-pp-width-dot]' ? dot : null; } };
var W = { pen: 8, marker: 20, white: 40 }, tool = 'pen';
var ink = { get: function (k) { return k === 'width' ? W[tool] : tool; }, base: function () { return { w: 1000, h: 700 }; },
  native: function () { return { s: { svg: { getBoundingClientRect: function () { return { width: 500 }; } } } }; } };
var out = {};
['pen', 'marker', 'white'].forEach(function (t) { tool = t; window.FomsPenErase.width(v, ink); out[t] = [dot.a.r, range.value]; });
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_굵기_점이_도구마다_그_굵기를_따라간다(tmp_path) -> None:
    """생산 펜 · 도면팀 펜이 같이 부르는 width() — 점 반지름 = 굵기 × 화면 배율(0.5) ÷ 2, 밀대 값도 맞춘다(12 상한)."""
    script = tmp_path / "width_unit.js"
    script.write_text(NODE_WIDTH, encoding="utf-8")
    res = subprocess.run(["node", str(script), str(JS / "foms-production-pen-erase.js")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout.strip().splitlines()[-1]) == {"pen": ["2", "8"], "marker": ["5", "20"], "white": ["10", "40"]}


def test_도면팀_펜_화면도_같은_점_갱신을_부른다() -> None:
    final = (ROOT / "static/js/drawing/foms-drawing-final-pen.js").read_text(encoding="utf-8")
    assert "FomsPenErase.width(v, ink)" in final and "FomsPenErase.width(v, ink)" in (JS / "foms-production-pen.js").read_text(encoding="utf-8")
