"""U5b 시안 비교의 보고서 쪽 — 그림(나란히 · 잘라 낸 영역) · 보고서 글 · 한글 표.

명령과 화면 다루기는 mockup_compare.py 에 있다. 파일 500줄 상한 때문에 나눴다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.qa import mockup_diff as md  # noqa: E402
from tools.qa import mockup_extract as mx  # noqa: E402

SAME, DIFF, TOOL, EMPTY = 0, 1, 2, 3
CODE_NAMES = {SAME: "같음", DIFF: "다름", TOOL: "도구 오류", EMPTY: "빈 화면"}

# ---------------- 그림 ----------------
def _red_boxes(img: Any, items: list[dict], scale: float, origin: tuple[float, float] = (0, 0)) -> None:
    from PIL import ImageDraw

    d = ImageDraw.Draw(img)
    for it in items:
        x, y = (it["x"] - origin[0]) * scale, (it["y"] - origin[1]) * scale
        d.rectangle([x - 2, y - 2, x + it["w"] * scale + 2, y + it["h"] * scale + 2], outline=(220, 0, 0), width=3)


def _bad_items(rows: list[dict], side: str) -> list[dict]:
    return [r[side] for r in rows if r["verdict"] != md.SAME and r.get(side)]


def draw_images(out: Path, tmp: Path, mock: dict, real: dict | None, rows: list[dict], scale: float) -> None:
    """side_by_side.png(왼쪽 시안 · 오른쪽 실제)와 crops/(견줄 영역을 원래 크기로) 를 그린다."""
    from PIL import Image

    crops = out / "crops"
    crops.mkdir(parents=True, exist_ok=True)
    pics = []
    for side, got, key in (("mock", mock, "m"), ("real", real, "r")):
        shot = tmp / f"{side}.png"
        if not shot.exists():
            continue
        img = Image.open(shot).convert("RGB")
        bad = _bad_items(rows, key) if got else []
        box = (got or {}).get("box")
        if box:
            c = img.crop((int(box["x"] * scale), int(box["y"] * scale),
                          int((box["x"] + box["w"]) * scale), int((box["y"] + box["h"]) * scale)))
            _red_boxes(c, bad, scale, (box["x"], box["y"]))
            c.save(crops / f"{side}-scope.png")
        _red_boxes(img, bad, scale)
        pics.append(img)
    canvas = Image.new("RGB", (sum(p.width for p in pics) + 16 * (len(pics) - 1), max(p.height for p in pics)), "white")
    x = 0
    for p in pics:
        canvas.paste(p, (x, 0))
        x += p.width + 16
    canvas.save(out / "side_by_side.png")


# ---------------- 한글 표 ----------------
def words_table(texts: list[str]) -> list[str]:
    """[H3] 실제 화면 글을 낱말 검사기에 넣어 '쓰지 않을 낱말' 표를 만든다. 검사기가 없으면 그렇게 적는다."""
    try:
        from tools.qa import ui_words_check as uw

        words = uw.load_words()
    except (ImportError, OSError, ValueError) as exc:
        return ["## 쓰지 않을 낱말", "", f"검사기 없음({type(exc).__name__})"]
    lines = ["## 쓰지 않을 낱말", "", "| 화면 글 | 걸린 것 | 바꿀 말 |", "|---|---|---|"]
    seen = set()
    for t in texts:
        for kind, found, use in uw.check_segment(t, words):
            if (t, found) not in seen:
                seen.add((t, found))
                lines.append(f"| {t} | [{kind}] {found} | {use} |")
    if len(lines) == 4:
        lines = lines[:2] + ["잡힌 것 없음"]
    return lines


# ---------------- 보고서 ----------------
def report_md(a: argparse.Namespace, code: int, rows: list[dict], notes: list[str], real: dict | None) -> str:
    out = [f"# 시안 비교 — {CODE_NAMES[code]} (끝 코드 {code})", "",
           f"- 시안: {a.mockup} · 상태 `{a.mock_state}`", f"- 실제: {a.url or a.data} · 상태 `{a.state}`",
           f"- 화면 크기: {a.viewport} · 견줄 영역: {a.scope or '화면 전체'}"]
    out += [f"- {n}" for n in notes]
    out += ["", "| 항목 | 시안 줄 | 실제 | 같음/다름 |", "|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['item']} | {r['mock']} | {r['real']} | {r['verdict']} |")
    out += ["", *words_table([i["text"] for i in (real or {}).get("items", [])])]
    return "\n".join(out) + "\n"


def write_report(a: argparse.Namespace, out: Path, code: int, rows: list[dict], notes: list[str],
                 real: dict | None) -> Path:
    """report.md · report.json 을 쓰고 report.json 경로를 돌려준다."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(report_md(a, code, rows, notes, real), encoding="utf-8")
    body = {"schema": "mockup-compare/1", "code": code, "verdict": CODE_NAMES[code], "notes": notes,
            "mockup": a.mockup, "mockup_sha": mx.file_sha256(Path(a.mockup)), "mock_state": a.mock_state,
            "url": a.url, "data": a.data, "state": a.state, "viewport": a.viewport, "scope": a.scope,
            "login": getattr(a, "login", None),
            "rows": [{k: r[k] for k in ("item", "mock", "real", "verdict", "diffs")} for r in rows]}
    path = out / "report.json"
    path.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
