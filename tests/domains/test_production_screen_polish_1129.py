"""생산 화면 다듬기(사장님 답 62 "나머지 다듬기", UI 평가 R3 · D1 · D3 · D5) — CSS 계약.

- R3: 글자를 키운 가로 태블릿(html[data-foms-fs])은 제목 줄이 꺾일 수 있다 — 탭이 모자라면 오른쪽 묶음이 다음 줄로(탭은 안 잘림).
  100%(속성 없음)는 '늘 한 줄'(11-14) 그대로, 크게 보기 머리(.pp-vtop)는 빼고.
- D1: (되돌림 — 사장님 답 79 "그림 되살리기") '작업 중' 탭 카드도 그림 카드.
- D3: 크게 보기 아래 줄 '내 작업' 꼬리가 맨 앞(잘려도 공정 글이 잘린다).
- D5: PC 13px 글 → 14px(날 띠 · 공정 칸 둘째 줄 · 이름표 · 앞 공정 · 묶음 머리 작은 글), 날짜 칸 94px(넓은 창만).
- D4: 탭 숫자 단위는 data-unit 글(::after) — JS 가 숫자만 고쳐도 단위가 남는다.
되돌리면 실패: 규칙이 없어진다 · 13px 이 남는다.
전 · 후 실화면 숫자는 스크래치패드 sim/w1129b_polish(probe_polish.py · probe_pc13.py).
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = ROOT / "static/css/contexts/production"
TABLET = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"


def _plain(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS / name).read_text(encoding="utf-8"), flags=re.S)


def _block(css: str, head: str) -> str:
    """head 로 여는 @media 덩이들의 몸통(중괄호 짝 맞춤) — 모두 이어 붙인 것."""
    out, at = [], 0
    while (i := css.find(head, at)) >= 0:
        depth, j = 1, i + len(head)
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        out.append(css[i + len(head):j - 1])
        at = j
    return "\n".join(out)


def _rule(css: str, selector: str) -> str:
    found = [m.group(2) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css) if selector in [x.strip() for x in m.group(1).split(",")]]
    assert found, selector
    return "\n".join(found)


def test_R3_글자를_키우면_제목_줄이_꺾여_탭이_안_잘린다() -> None:
    home = _plain("home.css")
    tablet = _block(home, TABLET)
    assert "flex-wrap: wrap" in _rule(tablet, "html[data-foms-fs] .foms-prod-home__bar:not(.pp-vtop)")
    # 100% 는 그대로 한 줄(넓은 화면 규칙) · 탭 줄은 모자랄 때 옆으로 밀림 그대로 · 오른쪽 묶음은 오른쪽 붙음
    wide = _block(home, "@media (min-width: 992px) {")
    assert "flex-wrap: nowrap" in _rule(wide, ".foms-prod-home__bar") and "overflow-x: auto" in _rule(wide, ".foms-prod-home__nav")
    assert "margin-left: auto" in _rule(home, ".foms-prod-home__tools")
    assert home.count("html[data-foms-fs] .foms-prod-home__bar") == 1  # 가로 태블릿 덩이 한 곳만 — PC · 폰 · 세로는 그대로


def test_D4_탭_숫자_단위는_data_unit_글() -> None:
    assert "content: attr(data-unit)" in _rule(_plain("home.css"), ".foms-prod-home__navtab small[data-unit]::after")
    body = (ROOT / "templates/production/partials/home_body.html").read_text(encoding="utf-8")
    # 문 안만(PC · 폰 바이트 그대로). '불량' 탭 스위치가 켜지면 단위를 뺀다(설계서 2026-12-01 불량 모아 보기 §2-3, 사장님 답 141)
    assert body.count('{% if not defect_tab %} data-unit="장"{% endif %}') == 1
    assert body.count('{% if flow and not defect_tab %} data-unit="건"{% endif %}') == 2


def test_D1_작업_중_탭_카드는_그림_카드_그대로() -> None:
    """11-29 D1(글 카드)은 사장님 답 79 "그림 되살리기"로 되돌렸다 — '작업 중' 탭도 날짜 판과 같은 그림 카드(자세한 것은
    test_production_thumb_names_1129.py)."""
    steps = _plain("my-steps.css")
    assert ".pp-img" not in steps  # 그림 칸을 숨기는 규칙이 없다
    assert "contain-intrinsic-size" not in steps  # 자리표시 키는 parts.css 카드 키 일괄 그대로(344px)


def test_D3_크게_보기_아래_줄_내_작업이_맨_앞() -> None:
    tag = _rule(_plain("parts.css"), ".pp-vbot .pp-by .pp-tag")
    assert "order: -1" in tag and "flex: 0 1 auto" in tag and "margin-left: 0" in tag and "text-align: left" in tag


def test_D5_PC_13px_글은_14px() -> None:
    pc = _plain("pc.css")
    for sel in (".fpc-s__m", ".fpc-steps.has-hd .fpc-s__m", ".fpc-s__m > .fpc-s__at", ".fpc-by .fph-by i", ".fpc-prev i",
                ".foms-prod-home.is-pc .fph-sd__d small", ".foms-prod-home.is-pc .fph-sd__dw", ".foms-prod-home.is-pc .fph-sf",
                ".foms-prod-home.is-pc .fph-pane__g small", ".foms-prod-home.is-pc .fph-q__next small"):
        assert "font-size: calc(14px * var(--foms-fs, 1))" in _rule(pc, sel), sel
    assert "13px" not in pc  # PC 파일에 13px 글이 남지 않는다
    wide = _block(pc, "@media (min-width: 992px) {")
    assert "calc(94px * var(--foms-fs, 1))" in _rule(wide, ".foms-prod-home.is-pc .fph-sd")  # '목 · D-11 · 없음' 14px = 91px
