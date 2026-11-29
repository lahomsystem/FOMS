"""글자 · 화면을 크게 본 생산 화면 다듬기(사장님 2026-11-29 "크게 본 화면 다듬기") — CSS 계약.

1. 크게 보기 아래 줄(담당 글 · [크게] · [도면 수정 요청] · [닫기] · 파트 단추): 태블릿 글자 150% 에서 22번 중 18번 두 줄로 꺾여 그림 칸이
   540 → 485 ~ 489px 로 줄었다. 단추 글 · 단추는 그대로 두고 틈 · 여백이 배율만큼 줄고 담당 글은 남는 칸만(두 줄까지) — 100% 이하는 그대로.
2. 폰(390) 글자 150% 날짜 줄: 네모 아래 이름 칸이 단계 칸 옆에 다 안 들어가 21줄 중 12줄이 꺾였다(줄 키 250 → 320). 그 폭에서만
   이름이 있는 줄의 공정 칸을 줄 폭 전체로 편다(이름은 그대로 한 줄 — 사장님 답 51).
3. 생산 첫 화면 레일 '화면 크기' 판: 130% 에서 이름 두 줄 탓에 레일 메뉴가 굴렀다(1280×720 넘침 0 → 20px). 판 폭 64px 로 이름 한 줄.
4. 남은 장 글 색: 막힘 글 #7c2d12 ↔ 남은 장 글 #713f12 가 ΔE 9.5 · 녹색맹 흉내 1.0 · 적색맹 흉내 3.8(같은 갈색). 바탕은 그대로 글만.
실화면 전 · 후 숫자는 스크래치패드 sim/w1129b_zoom.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.support.color_contrast import contrast_ratio, hex_rgb, pair_distances

ROOT = Path(__file__).resolve().parents[2]
CSS_DIR = ROOT / "static/css/contexts/production"


def _css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8").replace("\r\n", "\n"), flags=re.S)


def _rule(css: str, selector: str) -> str:
    bodies = [m.group(1) for m in re.finditer(r"(?:^|\n)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css)]
    assert bodies, selector
    return ";".join(bodies)


def _block(css: str, head: str) -> str:
    out = []
    for m in re.finditer(re.escape(head) + r"\s*\{", css):
        depth, i = 1, m.end()
        while depth and i < len(css):
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        out.append(css[m.end():i - 1])
    assert out, head
    return "\n".join(out)


def _decl(body: str, prop: str) -> str:
    m = re.search(r"(?:^|;|\s)" + re.escape(prop) + r":\s*([^;]+);", body)
    assert m, prop
    return m.group(1).strip()


def _px(expr: str, fs: float) -> float:
    """CSS 길이 식을 글자 배율 fs 에서 px 로 푼다 — max() · calc() · var(--pp-vk) · var(--foms-fs, 1) 만(저장소 고정 식)."""
    vk = max(0.0, fs - 1)
    py = expr.replace("var(--pp-vk, 0)", str(vk)).replace("var(--pp-vk)", str(vk)).replace("var(--foms-fs, 1)", str(fs))
    py = py.replace("calc", "").replace("px", "")
    assert re.fullmatch(r"[\d\s.+\-*/(),max]+", py), expr
    return eval(py, {"max": max})  # noqa: S307 — 저장소 CSS 의 고정 식


# --------------------------------------------------------------------------- #
# 1. 크게 보기 아래 줄
# --------------------------------------------------------------------------- #
def test_아래_줄_틈_여백은_글자를_키운_만큼_줄고_100퍼센트는_그대로() -> None:
    parts = _css("parts.css")
    bot = _rule(parts, ".pp-vbot")
    assert "--pp-vk: max(0, calc(var(--foms-fs, 1) - 1));" in bot  # 100% 이하는 0 — 옛 값 그대로
    assert "min-height: 92px" in bot and "flex-wrap: wrap" in bot  # 줄 키 · 모자랄 때 꺾임(마지막 수)은 그대로
    gap_row, gap_col = _decl(bot.split("--pp-vk", 1)[1], "gap").split(" ", 1)
    pad_y, pad_x = _decl(bot.split("--pp-vk", 1)[1], "padding").split(" ", 1)
    assert gap_row == "10px" and pad_y == "10px"  # 위아래는 그대로(92px 안)
    nav = _decl(_rule(parts, ".pp-vbot .pp-nav, .pp-vbot .pp-vbig"), "padding").split(" ", 1)[1]
    req = _decl(_rule(parts, ".pp-vbot .pp-vreq"), "padding").split(" ", 1)[1]
    act = _decl(_rule(parts, ".pp-vact"), "gap")
    by = _rule(parts, ".pp-vbot .pp-by")
    by_ml = re.search(r"margin: 0 0 0 ([^;]+);", by).group(1)
    by_cg = _decl(by, "column-gap")
    # 옛 값(100%) = 줄 틈 14 · 양옆 16 · ◀ ▶ [크게] 안쪽 18(공용 단추) · [도면 수정 요청] 14 · 파트 단추 사이 10 · 담당 글 앞 8 · 조각 사이 14
    for expr, old, at150 in ((gap_col, 14, 6), (pad_x, 16, 8), (nav, 18, 10), (req, 14, 8), (act, 10, 6),
                             (by_ml, 8, 2), (by_cg, 14, 8)):
        assert _px(expr, 1) == old and _px(expr, 0.7) == old, expr  # 100% · 70% 는 그대로
        assert _px(expr, 1.3) < old and _px(expr, 1.5) == at150, expr
    assert "padding: 0 18px;" in _rule(_css("home.css"), ".foms-prod-home__btn")  # 공용 단추 안쪽 여백(100% 값의 근거)
    assert "gap: 2px 14px" in _rule(_css("home.css"), ".fph-dr__by")  # 조각 사이 14(100% 값의 근거)


def test_담당_글은_남는_칸만_두_줄까지_단추_글은_그대로() -> None:
    parts = _css("parts.css")
    by = _rule(parts, ".pp-vbot .pp-by")
    assert "flex-basis: 0" in by  # 줄을 나누는 셈에서 124px × 배율을 먼저 잡지 않는다(옛 꺾임의 원인)
    assert _decl(by, "min-width") == "calc(72px * var(--foms-fs, 1))"  # 이보다 좁아야 할 때만 옛처럼 꺾인다
    assert "max-width: max-content" in by  # 제 폭까지만 — 남는 빈 칸은 .pp-vsp 가 그대로 민다
    assert _decl(by, "max-height") == "calc(45px * var(--foms-fs, 1) + 2px)" and "overflow: hidden" in by
    # 두 줄 키(글 15px × 1.5 줄 사이 × 2 + 줄 틈 2) + 위아래 여백 20 + 위 선 1 ≤ 92 — 글자 150% 에서도 줄 키 그대로
    assert 2 * 15 * 1.5 * 1.5 + 2 + 20 + 1 <= 92
    assert "margin: 0 0 0 " in by  # 위아래 1 · 2px 여백(.pp-by)도 0 — 두 줄이 92px 안
    # 단추 글 크기 · 최소 폭은 그대로(사장님이 고른 자리 · 글)
    assert "font-size: calc(15px * var(--foms-fs, 1))" in _rule(parts, ".pp-vbot .pp-vreq")
    assert "min-width: 130px; font-size: calc(19px * var(--foms-fs, 1))" in _rule(parts, ".pp-close")
    assert "min-width: 64px" in _rule(parts, ".pp-vbig") and "min-width: 64px; font-size: calc(20px * var(--foms-fs, 1))" in _rule(parts, ".pp-nav")
    acts = _rule(parts, ".pp-vact .foms-prod-home__btn, .pp-vact .fph-qr__done")
    assert "min-width: 170px" in acts and "font-size: calc(22px * var(--foms-fs, 1))" in acts
    assert "min-width: 250px" in _rule(parts, ".pp-vact .foms-prod-home__btn--pri")
    # 단추는 빠지지 않는다 — 템플릿 아래 줄 순서 그대로
    tpl = (ROOT / "templates/production/partials/home_parts_overlays.html").read_text(encoding="utf-8")
    bot = tpl.split('<div class="pp-vbot">', 1)[1].split("</div>", 1)[0]
    order = [bot.index(k) for k in ("data-pp-v-step=\"-1\"", "data-pp-v-page", "data-pp-v-step=\"1\"", "data-pp-v-by", "data-pp-v-big",
                                    "data-pp-v-req", "pp-vsp", "data-pp-v-close", "data-pp-v-act")]
    assert order == sorted(order)


def test_글자_150퍼센트_흔한_장은_한_줄에_든다() -> None:
    """실측 폭(태블릿 1280, 글자 150%)으로 셈: ◀ 64 · '1 / 2' 80 · ▶ 64 · [크게] 66 · [도면 수정 요청] 155 · [닫기] 130 ·
    [기본] 170 + [재단 시작] 250 — 담당 글 최소 폭(72 × 1.5)까지 더해도 1280 안. 옛 틈 · 여백이면 넘쳤다(옛 셈은 음성 대조군)."""
    parts = _css("parts.css")
    bot = _rule(parts, ".pp-vbot").split("--pp-vk", 1)[1]
    gap = _px(_decl(bot, "gap").split(" ", 1)[1], 1.5)
    pad = _px(_decl(bot, "padding").split(" ", 1)[1], 1.5)
    act_gap = _px(_decl(_rule(parts, ".pp-vact"), "gap"), 1.5)
    by = _rule(parts, ".pp-vbot .pp-by")
    by_min = 72 * 1.5 + _px(re.search(r"margin: 0 0 0 ([^;]+);", by).group(1), 1.5)
    fixed = 64 + 80 + 64 + 66 + 155 + 130 + 170 + 250
    items = 8  # ◀ · 쪽 · ▶ · 담당 · [크게] · [요청] · 빈 칸 · [닫기] · 파트 묶음 — 틈 8개(빈 칸 0폭 포함)
    assert fixed + by_min + items * gap + act_gap + 2 * pad <= 1280
    old = 68 + 80 + 68 + 82 + 167 + 130 + 170 + 250 + 124 * 1.5 + 8 + items * 14 + 10 + 2 * 16  # 옛 실측 폭 · 옛 담당 바탕 186
    assert old > 1280


# --------------------------------------------------------------------------- #
# 2. 폰 글자 150% 날짜 줄
# --------------------------------------------------------------------------- #
def test_폰_글자를_키우면_이름_있는_줄의_공정_칸을_줄_폭으로_편다() -> None:
    home = _css("home.css")
    phone = _block(home, "@media (max-width: 991.98px)")
    assert ".fph-panes { container: fph-pane / inline-size; }" in phone
    head = "@container fph-pane (max-width: calc(138px + 9.4rem))"
    body = _block(phone, head)
    # 11-29 R6 열 맞춤: 이름이 모두 '미정'인 줄도 같이 편다(옛 규칙은 그 줄만 단계 칸 옆이라 열이 어긋났다) · 머리 공정 이름도 둘째 줄 전체로
    assert ".fph-dr:has(> .fph-dr__steps.has-hd) .fph-dr__sg { grid-row: 1; }" in body
    assert ".fph-dr__steps.has-hd { grid-column: 1 / 3; padding-left: 10px; }" in body
    assert ".fph-pane__sl { grid-column: 1 / 3; grid-row: 2; padding-left: 10px; }" in body
    assert "display" not in body and "font-size" not in body and "max-width" not in body.split("{", 1)[1]  # 자리만 — 이름 글 · 칸 폭 그대로
    # 이름은 그대로 한 줄(줄바꿈 없음 · 15px × 배율) — 폰에서도 줄지 않는다
    hd = _rule(home, ".fph-dr__hd")
    assert "white-space: nowrap" in hd and "font-size: calc(15px * var(--foms-fs, 1))" in hd
    assert "grid-template-columns: 96px minmax(0, 1fr)" in _rule(phone, ".fph-dr")  # 단계 칸 96 — 문턱 138 = 96 + 24 + 칸 사이 18

    # 실측 판 폭(폰 390, CSS px): 100% 346 · 130% 339 · 140% 336 · 150% 334 — 1rem = 16px × 배율
    def hit(cw: float, fs: float) -> bool:
        return cw <= 138 + 9.4 * 16 * fs

    assert not hit(346, 1.0) and not hit(339, 1.3)  # 100 · 130% 는 그대로(실측 꺾임 0)
    assert hit(336, 1.4) and hit(334, 1.5)  # 140 · 150% 는 펼침(실측 꺾임 8 · 12줄)
    assert not hit(780, 1.5)  # 세로 태블릿(800 폭)은 글자 150% 도 그대로
    # 문턱 근거: 이름 셋 + '미정' 하나(이름 글 0.9375rem × 9.9) + 칸 사이 18 > 칸 폭(판 폭 − 120) 이면 꺾인다
    assert 9.9 * 15 / 16 <= 9.4 < 9.9 * 15 / 16 + 0.2  # 9.28rem 에 글꼴 폭 흔들림 여유


# --------------------------------------------------------------------------- #
# 3. 레일 '화면 크기' 판
# --------------------------------------------------------------------------- #
def test_레일_화면_크기_판은_이름_한_줄_꼴은_그대로() -> None:
    home = _css("home.css")
    block = _block(home, "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse)")
    sel = "body:has(.foms-prod-home-page) .foms-tablet-rail .foms-ui-zoom--rail"
    panel = _rule(block, sel)
    assert _decl(panel, "width") == "max(64px, calc(max(44px, calc(44px / var(--foms-ui-zoom, 1))) + 4px))"
    assert "border-color: transparent" in panel and "background: #f1f3f5" in panel  # 꼴(답 50 "레일 쪽 꼴을 다르게") 그대로
    name = _rule(block, sel + "::before")
    assert 'content: "화면 크기"' in name and "font-size: calc(13px * var(--foms-fs, 1))" in name and "padding: 2px 2px" in name
    # 13px 글 '화면 크기'(한글 4자 + 띄어쓰기 ≈ 4.3em) + 양옆 2px 가 판 안쪽 폭(64 − 테두리 2)에 든다 — 옛 48px 판은 두 줄
    assert 4.3 * 13 + 4 <= 64 - 2 and 4.3 * 13 + 4 > 48 - 2
    # 레일 72px 안
    rail = (ROOT / "static/css/foundation/foms-tablet-rail.css").read_text(encoding="utf-8")
    assert "좌측 고정 72px" in rail and 64 < 72


# --------------------------------------------------------------------------- #
# 4. 남은 장 글 색
# --------------------------------------------------------------------------- #
def test_막힘_글과_남은_장_글은_색약에서도_갈린다() -> None:
    home, pc = _css("home.css"), _css("pc.css")
    tok = dict(re.findall(r"(--f(?:ph|pc)-[a-z0-9-]+):\s*(#[0-9a-f]{6});", home + pc))
    hold, pre, danger, none = tok["--fph-hold-700"], tok["--fph-pre-700"], "#b91c1c", tok["--fph-holder-none"]
    assert hold == "#7c2d12" and tok["--fpc-hold"] == hold  # 막힘 글은 그대로(G6)
    assert tok["--fpc-pre-700"] == pre  # PC = 태블릿
    assert tok["--fph-pre-50"] == "#fef08a" and tok["--fph-pre-300"] == "#eab308"  # 바탕 · 테두리 노랑 그대로(답 52)
    for a, b in ((pre, hold), (pre, danger), (pre, none)):
        normal, deu, pro = pair_distances(hex_rgb(a), hex_rgb(b))
        assert normal >= 10 and deu >= 6 and pro >= 6, (a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    assert contrast_ratio(hex_rgb(pre), hex_rgb(tok["--fph-pre-50"])) >= 4.5
    # 경고 빨강과 막힘 글 거리는 그대로(G6 값 12.5 · 11.0 · 4.4 — 글 색을 건드리지 않음)
    normal, deu, pro = pair_distances(hex_rgb(hold), hex_rgb(danger))
    assert round(normal, 1) == 12.5 and round(deu, 1) == 11.0
    # 음성 대조군 — 옛 남은 장 글 #713f12 는 막힘 글과 9.5 · 1.0 · 3.8
    normal, deu, pro = pair_distances(hex_rgb("#713f12"), hex_rgb(hold))
    assert normal < 10 and deu < 6 and pro < 6
