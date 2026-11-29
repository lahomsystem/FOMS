"""생산 도면 펜 기록 — 쓸 때 지연 줄이기(2026-11-29 사장님 "펜으로 쓸때 딜레이가 있다", 원장 'pen-latency').

그리기 몫만 본다(사건을 받을지 말지 정하는 문은 다른 일꾼 몫): 쓰는 동안은 캔버스(foms-production-pen-live.js)에만 그리고 SVG 는 펜을 뗄 때
새로 생긴 것만 붙인다 · 닿는 순간 되돌리기 사본을 JSON 으로 짓지 않는다. 값은 옛 길(바탕 2d6e67df0)과 한 글자도 같아야 한다 —
같은 지어낸 사건 줄(펜 · 한 선 한도로 이어지는 1,500점 · 형광펜 · 콕 찍은 점 · 화살표 · 짧은 화살표 버림 · 텍스트 · 지우개 · 되돌리기 ·
다시 하기 · PNG · 다시 열기 · 300개 한도)을 넣고 걸음마다 objs · 쓰는 층 SVG 마디 · 되돌리기 상태 · 저장 PNG 그리기 줄을 견준다.
Node 가짜 DOM: tests/support/production_pen_live_checks.js.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
CHECK = ROOT / "tests/support/production_pen_live_checks.js"
FILES = ["static/js/production/foms-production-pen-live.js", "static/js/production/foms-production-pen-ink.js"]
# 바탕 커밋(2d6e67df0 — 옛 그리기 길) pen-ink.js 하나로 같은 STEPS 를 돌려 얻은 값 지문(_digest). 값이 한 글자라도 바뀌면 깨진다.
OLD_DIGEST = "637fadf5fe452cd1d30af228397f7b46d5b6b04b274ad5ef90a00b4a6fefca67"


def _zig(n: int, x0: float = 60, y0: float = 80, step: float = 7) -> list[list[float]]:
    out = []
    for i in range(n):
        row, col = divmod(i, 180)
        x = x0 + (col * step if row % 2 == 0 else 180 * step - col * step)
        out.append([round(x, 1), round(y0 + row * 40 + (col % 5) * 1.3, 1)])
    return out


STEPS = [
    {"do": "stroke", "tool": "pen", "path": [[100, 100], [160, 100], [161, 100.5], [220, 100], [300, 100]]},  # 2 안쪽 점은 거른다
    {"do": "stroke", "tool": "pen", "color": "#1c62d6", "width": 9, "co": 4, "pred": [[3, 1], [6, 2]], "path": _zig(1500)},  # 1,000점에서 이어 새 선
    {"do": "stroke", "tool": "marker", "co": 3, "path": [[400, 300 + i * 0.37] for i in range(0, 600, 3)]},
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


def _run(files: list[str], steps: list[dict] | None = None) -> list[dict]:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    arg = json.dumps({"files": files, "steps": STEPS if steps is None else steps}, ensure_ascii=False)
    proc = subprocess.run([node, str(CHECK), arg], capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["out"]


def _digest(out: list[dict]) -> str:
    vals = [{k: step[k] for k in VALUE_KEYS} for step in out]
    return hashlib.sha256(json.dumps(vals, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def test_대조군_같은_사건_줄이면_값_SVG_PNG_되돌리기가_옛_길과_같다() -> None:
    out = _run(FILES)
    assert _digest(out) == OLD_DIGEST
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
    assert "s.hist.push(s.objs.slice())" in ink and "JSON.stringify(s.objs)); if (s.hist" not in ink
