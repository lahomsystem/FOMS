"""생산 도면 펜 기록 — 쓸 때 지연 줄이기(2026-11-29 사장님 "펜으로 쓸때 딜레이가 있다", 원장 'pen-latency').

그리기 몫만 본다(사건을 받을지 말지 정하는 문은 다른 일꾼 몫): 쓰는 동안은 캔버스(foms-production-pen-live.js)에만 그리고 SVG 는 펜을 뗄 때
새로 생긴 것만 붙인다 · 닿는 순간 되돌리기 사본을 JSON 으로 짓지 않는다. 값은 옛 길(바탕 2d6e67df0)과 한 글자도 같아야 한다 —
같은 지어낸 사건 줄(펜 · 한 선 한도로 이어지는 1,500점 · 형광펜 · 콕 찍은 점 · 화살표 · 짧은 화살표 버림 · 텍스트 · 지우개 · 되돌리기 ·
다시 하기 · PNG · 다시 열기 · 300개 한도)을 넣고 걸음마다 objs · 쓰는 층 SVG 마디 · 되돌리기 상태 · 저장 PNG 그리기 줄을 견준다.
Node 가짜 DOM: tests/support/production_pen_live_checks.js.

12-10 필기감(사장님 "필기감과 필기가 너무 안 좋다"): 점을 곧은 선으로만 이어 각졌다 → 쓰는 동안 캔버스 · 뗀 뒤 SVG path · 저장 PNG 가 모두
같은 중점 곡선(quadraticCurveTo)으로 그린다. 점 거르기는 기록 좌표 2 → 화면 1px(확대 반영). 예측 꼬리는 점이 안 늘어난 사건에도 지우고,
예측 점은 하나만. dirty 는 기록 전체를 JSON 글로 견주지 않고 바뀜 번호로 판단한다. 저장되는 값(points)의 꼴은 그대로다.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
CHECK = ROOT / "tests/support/production_pen_live_checks.js"
FILES = ["static/js/production/foms-production-pen-live.js", "static/js/production/foms-production-pen-erase.js",
         "static/js/production/foms-production-pen-white.js", "static/js/production/foms-production-pen-ink.js"]  # 12-20 화이트(pen-white.js)는 ink 앞
# 저장되는 값 지문(DATA_KEYS) — 곡선 바꾸기 바로 앞 코드(3d120bcd7 의 pen-live.js · pen-ink.js)로 같은 STEPS 를 돌려 얻었다. 값이 한 글자라도 바뀌면 깨진다.
OLD_DATA_DIGEST = "ace07b0f51ab57261c4870d7493e3220a578bdaf3fcf386d53ce92ff461d98af"
# 그리기까지 넣은 지문(VALUE_KEYS — SVG path · PNG 그리기 줄) — 12-10 중점 곡선 코드로 얻었다. 그리는 법이 바뀌면 깨진다.
DRAW_DIGEST = "43e670f2d2df5be4199a46bab92e80c681fe41f592279b65f8a86d488303c545"


def _zig(n: int, x0: float = 60, y0: float = 80, step: float = 7) -> list[list[float]]:
    out = []
    for i in range(n):
        row, col = divmod(i, 180)
        x = x0 + (col * step if row % 2 == 0 else 180 * step - col * step)
        out.append([round(x, 1), round(y0 + row * 40 + (col % 5) * 1.3, 1)])
    return out


STEPS = [
    {"do": "stroke", "tool": "pen", "path": [[100, 100], [160, 100], [160.5, 100.3], [220, 100], [300, 100]]},  # 화면 1px 안쪽 점은 거른다(옛 길 2 안쪽도)
    {"do": "stroke", "tool": "pen", "color": "#1c62d6", "width": 9, "co": 4, "pred": [[3, 1], [6, 2]], "path": _zig(1500)},  # 1,000점에서 이어 새 선
    {"do": "stroke", "tool": "marker", "co": 3, "path": [[400, 300 + i * 0.37] for i in range(0, 600, 6)]},
    {"do": "stroke", "tool": "pen", "path": [[700, 700]]},  # 콕 찍은 점
    {"do": "stroke", "tool": "arrow", "color": "#000000", "width": 3, "path": [[600, 600], [650, 640], [700, 700]]},
    {"do": "stroke", "tool": "arrow", "path": [[900, 900], [905, 903]]},  # 너무 짧은 화살표는 버린다
    {"do": "text", "x": 800, "y": 200, "value": "선반 간격 320"},
    {"do": "stroke", "tool": "erase", "path": [[400, 330], [400, 340]]},
    {"do": "undo"}, {"do": "undo"}, {"do": "redo"},
    {"do": "png"},
    {"do": "reopen"},
    {"do": "stroke", "tool": "pen", "color": "#e11d1d", "width": 3, "co": 2, "path": [[50 + i * 2.5, 900 + (i % 7)] for i in range(300)]},
    {"do": "png"},
    {"do": "fill", "n": 300},  # 300개 한도 — 넘친 것은 onLimit
    {"do": "stroke", "tool": "pen", "path": [[1200, 1000], [1250, 1010]]},
    {"do": "undo"},
    {"do": "png"},
]
VALUE_KEYS = ("objs", "base", "svg", "undo", "redo", "dirty", "png", "limit")
DATA_KEYS = ("objs", "base", "undo", "redo", "dirty", "limit")


def _run(files: list[str], steps: list[dict] | None = None, scale: float = 1) -> list[dict]:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    # 12-17 기록 개수 한도 300 → 2만(사장님 "무한대로 저장"). 이 시험은 곡선 · 되돌리기가 옛 길과 같은지 보는 것이라 한도 걸음은 옛 300 으로 돌린다.
    replace = [["MAX_OBJS = 20000", "MAX_OBJS = 300"]]
    arg = json.dumps({"files": files, "steps": STEPS if steps is None else steps, "scale": scale, "replace": replace}, ensure_ascii=False)
    proc = subprocess.run([node, str(CHECK), arg], capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["out"]


def _digest(out: list[dict], keys: tuple[str, ...] = VALUE_KEYS) -> str:
    vals = [{k: step[k] for k in keys} for step in out]
    return hashlib.sha256(json.dumps(vals, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def test_대조군_같은_사건_줄이면_저장_값_되돌리기가_옛_길과_같다() -> None:
    out = _run(FILES)
    assert _digest(out, DATA_KEYS) == OLD_DATA_DIGEST  # 저장되는 값 · 되돌리기 · 바뀜은 옛 길 그대로
    assert _digest(out) == DRAW_DIGEST  # 그리기(SVG path · PNG)는 12-10 곡선 그대로
    by = [o["objs"] for o in out]
    assert by[0] == [{"type": "pen", "points": [100, 100, 160, 100, 220, 100, 300, 100], "stroke": "#e11d1d", "strokeWidth": 5}]
    long = by[1][1:]
    assert [len(o["points"]) for o in long] == [2000, 1002] and long[0]["points"][-2:] == long[1]["points"][:2]  # 한 선 한도 — 마지막 점에서 이어
    assert all(o["stroke"] == "#1c62d6" and o["strokeWidth"] == 9 for o in long)  # 예측 점은 값에 없다(1,500점 그대로)
    assert by[2][3]["opacity"] == 0.4 and by[2][3]["stroke"] == "#ffd400" and by[3][4]["points"] == [700, 700, 700.5, 700.5]
    assert by[4][5] == {"type": "arrow", "points": [600, 600, 700, 700], "stroke": "#000000", "strokeWidth": 3} and len(by[5]) == 6
    assert out[11]["png"] == out[12 - 1]["png"] and out[15]["limit"] >= 1 and len(by[15]) == 300 and len(by[16]) == 300
    assert out[13]["svg"] and out[12]["objs"] == out[11]["objs"]  # 다시 열기 = 받은 기록 그대로


def test_쓰는_동안은_SVG_를_안_고치고_캔버스에만_그린다_닿는_순간_JSON_사본_없음() -> None:
    """옛 길은 사건마다 polyline points 를 다시 짓고(move 쓰기 > 0), 닿는 순간 JSON 사본 · 모든 선 다시 그리기(down 쓰기 > 0)를 했다."""
    out = _run(FILES)
    for i in (0, 1, 2, 3, 4, 13):
        step = out[i]
        assert step["writes"]["down"] == 0 and step["writes"]["move"] == 0, (i, step["writes"])
        assert step["json"]["down"] == 0 and step["live"] > 0 and step["canvases"] == 1, (i, step["json"], step["live"])
    per_obj = out[0]["writes"]["up"]
    assert out[3]["writes"]["up"] == per_obj and out[13]["writes"]["up"] == per_obj  # 뗄 때 = 새 기록 하나만 붙인다(앞 기록 수와 상관없음)
    assert out[1]["writes"]["up"] == 2 * per_obj  # 한도로 이어진 선 둘
    assert out[5]["writes"]["up"] > out[4]["writes"]["up"]  # 짧은 화살표 버림 = 옛 길 다시 그리기(값이 바뀐 판)


def test_진단_띠_한_줄_지연_숫자() -> None:
    out = _run(FILES, [{"do": "stroke", "tool": "pen", "co": 3, "path": [[100 + i * 4, 200] for i in range(40)]}])
    line = out[0]["stat"]
    assert line.startswith("펜 지연 · 사건 ") and "/초 · 점 3.0/사건 · 처리 평균 " in line and "ms · 긴 프레임 0 · 닿는 순간 " in line
    assert line.endswith(" · 저지연 캔버스 안 씀(검은 화면이라 끔) · 예측 점 없음 · rawupdate 없음")


def test_원문_계약() -> None:
    live = (JS / "foms-production-pen-live.js").read_text(encoding="utf-8")
    ink = (JS / "foms-production-pen-ink.js").read_text(encoding="utf-8")
    assert len(live.splitlines()) < 300 and "innerHTML" not in live and "=>" not in live and not re.search(r"(?<![\w.])(const|let)\s", live)
    assert "desynchronized: true" not in live and "getContext('2d')" in live  # 저지연 캔버스 = 공장 태블릿에서 닿는 동안 검은 화면(11-29) — 다시 넣으면 실패
    assert "getPredictedEvents" in live and "window.FomsPenStat = { line: line }" in live
    assert ".points.push" not in live and "s.objs.push" not in live  # 값은 pen-ink 만 고친다 — 그리기 몫은 읽기만
    assert "getPredictedEvents" not in ink and "pairs(a.obj.points)" not in ink  # 사건마다 선 전체를 글로 다시 짓지 않는다
    assert "s.hist.push(snap())" in ink and "var a = s.objs.slice();" in ink and "JSON.stringify(s.objs)); if (s.hist" not in ink
    assert "'polyline'" not in ink and "JSON.stringify(s.objs) !==" not in ink  # 선은 path(중점 곡선) · dirty 는 바뀜 번호
    pen = (JS / "foms-production-pen.js").read_text(encoding="utf-8")
    assert "function put(el, k, val) { if (el && el[k] !== val) { el[k] = val; } }" in pen and ".textContent = " not in pen.split("function sync()", 1)[1].split("function load(", 1)[0]  # 단추 글 · 속성은 값이 달라질 때만
    css = (ROOT / "static/css/contexts/production/pen-record.css").read_text(encoding="utf-8")
    assert ".pp-vimg { -webkit-tap-highlight-color: transparent; }" in css  # 펜을 댈 때마다 그림 칸(button)이 번쩍이지 않게


def _circle(n: int = 60, cx: float = 700, cy: float = 500, r: float = 200) -> list[list[float]]:
    return [[round(cx + r * math.cos(2 * math.pi * i / n), 1), round(cy + r * math.sin(2 * math.pi * i / n), 1)] for i in range(n + 1)]


def test_곡선_원을_따라_쓰면_세_곳_모두_중점_곡선으로_잇는다() -> None:
    """옛 길은 쓰는 동안 캔버스 · SVG polyline · 저장 PNG 가 모두 lineTo 로만 이어 각졌다(12-10)."""
    out = _run(FILES, [{"do": "stroke", "tool": "pen", "path": _circle()}, {"do": "png"}])
    pts = out[0]["objs"][0]["points"]
    n = len(pts) // 2
    assert n == 61 and pts[:2] == [900, 500]  # 값은 그대로 — 사건마다 한 점
    calls = out[0]["calls"]
    assert calls.get("quadraticCurveTo", 0) == n - 2 and calls.get("lineTo", 0) <= 2, calls  # 쓰는 동안: 곡선 조각, 곧은 선은 콕 점 · 끝 하나뿐
    shapes = [s for s in out[0]["svg"] if s[1] != "g"]
    assert [s[1] for s in shapes] == ["path", "path"] and all(s[2]["d"].count(" Q ") == n - 2 for s in shapes)
    d = shapes[1][2]["d"]
    assert d.startswith("M 900 500 Q ") and d.endswith(" L " + " ".join(str(v).removesuffix(".0") for v in pts[-2:]))  # 첫 · 끝은 진짜 점
    assert out[1]["png"]["q"] == n - 2 and out[1]["png"]["l"] == 1  # 저장 PNG 도 같은 곡선(끝 한 조각만 곧게)


def test_점_거르기는_화면_1px_확대하면_기록_좌표로_더_촘촘히() -> None:
    """옛 길은 기록 좌표 2 안쪽을 버려, 크게 확대해서 쓰면 화면에서 몇 px 씩 건너뛰었다."""
    one = _run(FILES, [{"do": "stroke", "tool": "pen", "path": [[100, 100], [100.8, 100.1], [101.5, 100], [140, 100]]}])
    assert one[0]["objs"][0]["points"] == [100, 100, 101.5, 100, 140, 100]  # 0.9px 는 버리고 1.5px 는 둔다
    two = _run(FILES, [{"do": "stroke", "tool": "pen", "path": [[200, 200], [200.8, 200], [201.6, 200], [260, 200]]}], scale=2)
    assert two[0]["objs"][0]["points"] == [100, 100, 100.8, 100, 130, 100]  # 두 배 확대 — 화면 0.8px(기록 0.4)는 버리고 1.6px(기록 0.8)는 둔다


def test_예측_꼬리는_점이_안_늘어난_사건에도_지우고_예측_점은_하나만() -> None:
    """옛 길은 점이 늘 때만 꼬리를 지워, 꺾는 자리 · 멈춘 자리에 예측 꼬리가 남았다."""
    warm = {"do": "stroke", "tool": "pen", "pred": [[3, 0]], "path": [[100, 300], [150, 300], [200, 300]]}  # 예측 점이 오는 기기 — 다음 획부터 꼬리를 그린다
    hold = {"do": "stroke", "tool": "pen", "pred": [[5, 0], [30, 0]], "trace": True, "path": [[100, 500], [150, 500], [150, 500], [150, 500], [150, 500]]}
    out = _run(FILES, [warm, hold])
    trail = out[1]["trail"]
    assert sum(1 for o in trail if o[0] == "drawImage") == 3, trail  # 사건 넷 — 둘째부터 사건마다 지난 꼬리를 지운다(점은 첫 사건에만 늘었다)
    ends = [o[1] for o in trail if o[0] in ("lineTo", "moveTo")]
    assert 155 in ends and 180 not in ends  # 예측 점은 가까운 하나만
    assert out[1]["objs"][1]["points"] == [100, 500, 150, 500] and not any("155" in str(s[2]) for s in out[1]["svg"])  # 값 · SVG 에 예측 점 없음


def test_dirty_는_JSON_글_없이_바뀜_번호로() -> None:
    """옛 길은 펜을 뗄 때마다(sync) 기록 전체를 JSON.stringify 로 견줬다."""
    line = {"do": "stroke", "tool": "pen", "path": [[100, 100], [200, 120], [300, 100]]}
    out = _run(FILES, [line, {"do": "undo"}, {"do": "redo"}, line, {"do": "undo"}, {"do": "undo"}, {"do": "reopen"}, {"do": "text", "x": 50, "y": 50, "value": "가"}])
    assert [o["dirty"] for o in out] == [True, False, True, True, True, False, False, True]
    assert all(o["json"]["dirty"] == 0 for o in out), [o["json"] for o in out]
