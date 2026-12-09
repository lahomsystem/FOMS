"""생산 화면 색 묶음 다섯 벌이 같은 구실의 색을 같은 값으로 쓰는지(정리 계획 2026-12-09 묶음 3).

생산 화면 CSS 는 화면마다 색 변수를 따로 둔다 — 첫 화면 태블릿(home.css · parts.css 의 --fph-*), PC(pc.css 의 --fpc-*),
작업 시트(sheet.css 의 --fpp-*), 불량 알리기 창(defect-report.css 의 --fdr-*), 불량 탭(defects.css 의 --fdf-*), 펜 기록(pen-record.css 의
--pp-*). 한 파일이 다른 파일을 늘 싣지 않아 값을 옮겨 적었다. 그래서 한 곳 색만 고치면 화면끼리 색이 어긋난다.
CSS 는 건드리지 않고, 지금 같은 값을 이 시험이 지킨다.

규칙:
- 이름 끝(접두어 뒤)이 같은 변수는 어느 묶음이든 값이 같다. 예외는 PC 의 danger 하나 — PC 는 --fpc-danger 가 밝은 빨강(선 · 채움)이고
  글자 빨강은 --fpc-danger-ink 로 따로 둔다.
- 이름은 달라도 주석에 '같은 값'이라 적힌 짝(아래 SAME_AS)도 같다.

되돌리면 실패: 한 묶음의 색만 바꾸면(예 home.css --fph-warn 만 다른 값) 이 시험이 그 이름과 두 값을 보여 준다.
"""
from __future__ import annotations

import collections
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS_DIR = ROOT / "static" / "css" / "contexts" / "production"
PREFIXES = ("fph", "fpc", "fpp", "fdr", "fdf", "pp")
VAR = re.compile(r"--(%s)-([a-z0-9-]+):\s*(#[0-9a-fA-F]{3,8})\b" % "|".join(PREFIXES))

# 이름 끝은 같지만 일부러 다른 값(까닭은 맨 위 설명)
ALLOWED_DIFF = {("fpc", "danger")}

# 이름이 다른 같은 색(CSS 주석에 적힌 짝)
SAME_AS = [
    ("fdf-work-50", "fph-need-50"),
    ("fdf-work-700", "fph-need-700"),
    ("fpc-danger-ink", "fph-danger"),
    ("fpc-warn-ink", "fph-holder-none"),
    ("fpc-hold", "fph-hold-700"),
    ("fpc-hold-line", "fph-hold-300"),
    ("pp-pen", "fph-brand"),
    ("pp-pen-50", "fph-brand-50"),
    ("pp-pen-danger", "fph-danger"),
]


def _colours() -> dict[str, dict[str, str]]:
    """{'fph': {'brand': '#5a67d8', ...}, ...} — 같은 접두어가 두 파일에 있으면 합친다(겹치는 이름은 값이 같아야)."""
    out: dict[str, dict[str, str]] = collections.defaultdict(dict)
    for path in sorted(CSS_DIR.glob("*.css")):
        for prefix, suffix, value in VAR.findall(path.read_text(encoding="utf-8")):
            value = value.lower()
            seen = out[prefix].get(suffix)
            assert seen in (None, value), f"--{prefix}-{suffix} 이 {path.name} 에서 {value}, 다른 파일에서 {seen}"
            out[prefix][suffix] = value
    return out


def test_다섯_묶음이_모두_읽힌다():
    colours = _colours()
    for prefix in PREFIXES:
        assert colours.get(prefix), f"--{prefix}-* 색을 하나도 못 읽었다 — 파일 이름이나 접두어가 바뀌었으면 이 시험도 고칠 것"


def test_이름_끝이_같으면_값이_같다():
    colours = _colours()
    by_suffix: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for prefix, table in colours.items():
        for suffix, value in table.items():
            if (prefix, suffix) not in ALLOWED_DIFF:
                by_suffix[suffix].append((prefix, value))
    shared = {s: pairs for s, pairs in by_suffix.items() if len(pairs) > 1}
    assert len(shared) >= 25, f"함께 쓰는 이름이 {len(shared)}개뿐 — 이름을 바꿨으면 이 시험의 짝도 옮길 것"
    bad = {s: pairs for s, pairs in shared.items() if len({v for _, v in pairs}) > 1}
    assert not bad, f"같은 이름 다른 색: {bad}"


def test_일부러_다른_값은_정말_다르다():
    colours = _colours()
    for prefix, suffix in ALLOWED_DIFF:
        assert colours[prefix][suffix] != colours["fph"][suffix], f"--{prefix}-{suffix} 가 이제 같다 — ALLOWED_DIFF 에서 뺄 것"


def test_주석에_적힌_짝은_값이_같다():
    colours = _colours()

    def get(name: str) -> str:
        prefix, suffix = name.split("-", 1)
        return colours[prefix][suffix]

    bad = [(a, get(a), b, get(b)) for a, b in SAME_AS if get(a) != get(b)]
    assert not bad, f"짝 색이 어긋남: {bad}"
