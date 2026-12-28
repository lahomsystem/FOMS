"""생산 태블릿 화면 비평 '바로 맞출 것'(갈래 나) + 꾸밈 결함 셋(C04 · C05 · C08) 고침 — CSS · 글 계약(2026-11-26).

화면 꼴은 그대로, 색 값 · 규칙 · 글 한 줄만 맞춘 것을 못 박는다. 실화면 전 · 후(1176×626 글자 100 · 110 · 120 · 150%, 800×1280 밝게 ·
어둡게, PC 1440×900 80%)는 스크래치패드 crit/fix_b 의 before_ · after_ 그림과 m/*.json.
- C12 읽기 기준: 흐린 글 · 빨강 글 4.5 이상, 보조 단추 · 빈 공정 칸 테두리 3 이상(실제 계산), 탭 숫자 · 줄 흐림(opacity) 없음.
- C13 누름 칸: 세로 태블릿 글자 손잡이 44px, 작업 시트 종 폭이 안 줄어듦. C05 어두운 설정에서도 제목 글 색. C15 [도면 수정 요청] 낮춤.
- C16 같은 상태 한 색: 보류 = 도면 칸 보류, 기다림 = 연두(무채색 금지), 주말 빨강 없음. C04 · C34 · C33 글자 배율 · 이름 줄.
- C08 누른 뒤 알림 줄은 터치 화면 아래 붙박이(PC · '내 공정' 판 밖). C35 안 쓰는 규칙 · 정의 안 된 색 · vh · 틀 인라인 style.
- 글: 금지어 '카드' 0(C17) · 띄어쓰기 · 겹말(C21) · 남의 공장 칩 겹말(C29).
"""
from __future__ import annotations

import re
from itertools import combinations
from pathlib import Path

from tests.support.asset_urls import css_bundle
from tests.domains.test_production_selfclaim_css import _css, _rule
from tests.support.color_contrast import contrast_ratio, hex_rgb, pair_distances
from tests.support.production_css import color, px, resolve, tokens, value
from tests.support.production_factory_seed import factory_user, mixed_order
from tests.support.production_find import row_of
from tests.support.production_home_render import cohort, home_pages, seeded  # noqa: F401  틀을 그린 화면(준비물)
from tests.support.production_open_home import open_home
from tests.support.production_part_claim_seed import login
from tests.support.source_scan_helpers import css_blocks as _block

ROOT = Path(__file__).resolve().parents[2]
TABLET = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse)"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def _code(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


# ── C12 읽기 기준 ─────────────────────────────────────────────────────────────

def test_흐린_글_빨강_글은_모든_바탕에서_4_5_테두리는_3_이상() -> None:
    tok = tokens("home.css", "parts.css", "pc.css", "sheet.css")
    assert (tok["--fph-text3"], tok["--fph-danger"], tok["--fph-line2"], tok["--fph-warn-50"]) == ("#626a76", "#b91c1c", "#7f8794", "#fffbeb")
    # 작업 시트 · PC 도 같은 값(화면마다 회색 · 빨강이 다르지 않게) — PC 빨강 글은 이미 따로(--fpc-danger-ink = 같은 #b91c1c)
    assert (tok["--fpp-text3"], tok["--fpp-danger"], tok["--fpp-line2"]) == ("#626a76", "#b91c1c", "#7f8794")
    assert (tok["--fpc-text3"], tok["--fpc-line2"], tok["--fpc-danger-ink"]) == ("#626a76", "#7f8794", "#b91c1c")
    backs = ["--fph-surface", "--fph-bg", "--fph-raised", "--fph-brand-50", "--fph-danger-50", "--fph-warn-50"]
    for fg in ("--fph-text3", "--fph-danger"):
        for bg in backs:
            assert contrast_ratio(hex_rgb(tok[fg]), hex_rgb(tok[bg])) >= 4.5, (fg, bg)
    # 기다림 칸(연두) 위 빨강 '담당 없음' · 까닭 글
    for fg in ("--fph-danger", "--fph-why", "--fph-text2", "--fph-wait-700"):
        assert contrast_ratio(hex_rgb(tok[fg]), hex_rgb(tok["--fph-wait-50"])) >= 4.5, fg
    # 빨강 바탕 흰 글(바뀐 것 수 · 위 줄 종 배지)
    assert contrast_ratio((255, 255, 255), hex_rgb(tok["--fph-danger"])) >= 4.5
    # 그림 요소(보조 단추 · 빈 공정 칸 테두리)는 흰 · 회색 · 연남색 바탕에서 3 이상 — 옛 #c1c7d0 은 흰 바탕 1.70
    for bg in ("--fph-surface", "--fph-bg", "--fph-raised", "--fph-brand-50"):
        assert contrast_ratio(hex_rgb(tok["--fph-line2"]), hex_rgb(tok[bg])) >= 3, bg
    for name in ("home.css", "sheet.css", "pc.css"):
        tokens_block = _code(_css(name)).split("}", 1)[0]
        assert "#6b7380" not in tokens_block and "#c1c7d0" not in tokens_block and "#dc2626;" not in tokens_block.replace("--fpc-danger: #dc2626;", ""), name


def test_탭_숫자_줄_흐림은_없고_흰_글_대비는_4_5() -> None:
    home = _css("home.css")
    assert "opacity" not in _rule(home, ".foms-prod-home__tab small")
    tablet = _block(home, TABLET)
    navnum = _rule(tablet, ".foms-prod-home__navtab.is-on small")
    assert "opacity" not in navnum and "color: inherit" in navnum
    tok = tokens("home.css")
    assert contrast_ratio((255, 255, 255), hex_rgb(tok["--fph-brand"])) >= 4.5  # 고른 탭(남색 칠) 위 흰 숫자
    # 보류 · 도면 고치는 중 줄: 통째 흐림(.7 — 글 2.73 ~ 3.67) 대신 바탕색, 줄 안 글은 그 바탕에서 4.5 이상.
    # 바탕은 막힘 옅은 주황(G6 2026-11-29 — 옛 --fph-warn-50 호박은 이제 미정 색)
    dim = _rule(home, ".fph-qr.is-hold")
    assert "opacity" not in dim and "background: var(--fph-note-50)" in dim
    assert ".fph-qr.is-hold, .fph-qr.is-revise {" in home
    for fg in ("--fph-text3", "--fph-text2", "--fph-brand-dark", "--fph-text", "--fph-danger"):
        assert contrast_ratio(hex_rgb(tok[fg]), hex_rgb(tok["--fph-note-50"])) >= 4.5, fg
    # 정의 안 된 색 이름(--fph-warn-50 은 fallback 으로만 쓰였다)이 이제 토큰 — fallback 꼴은 남지 않는다
    assert "var(--fph-warn-50, " not in home


# ── C13 누름 칸 · C05 제목 · C15 [도면 수정 요청] ─────────────────────────────────

def test_세로_태블릿_글자_손잡이_44_시트_종_폭_고정() -> None:
    home = _css("home.css")
    portrait = _block(home, "@media (min-width: 600px) and (max-width: 991.98px) and (pointer: coarse)")
    assert "height: 44px" in _rule(portrait, ".foms-prod-home .foms-fs__btn")
    assert "width: 44px" in _rule(portrait, ".foms-prod-home .foms-fs__btn")
    assert "min-width: 60px" in _rule(portrait, ".foms-prod-home .foms-fs__now")
    assert "gap: 8px" in _rule(portrait, ".foms-prod-home .foms-fs")
    # '÷ 배율' 규칙은 가로 태블릿 덩이 밖으로 새지 않는다(test_tablet_touch_targets_zoom.py) — 세로 덩이는 고정 44px
    assert "--foms-ui-zoom" not in portrait
    assert "flex-shrink: 0" in _rule(_css("sheet.css"), ".foms-prod-page__btn.foms-prod-page__bell")


def test_어두운_설정에서도_제목_글_색() -> None:
    assert "color: var(--fph-text)" in _rule(_css("home.css"), ".foms-prod-home__title")
    assert "color: var(--fpp-text)" in _rule(_css("sheet.css"), ".foms-prod-page__title")


def test_도면_수정_요청은_보조_단추_꼴_할_일_단추와_틈() -> None:
    parts = _css("parts.css")
    # 2026-11-29 G5: 단추는 크게 보기 아래 줄(.pp-vreq) — 보조 단추 꼴은 그대로, 할 일 단추와는 [닫기]를 사이에 두고 떨어진다.
    # 카드엔 보이지 않는 표(.pp-req)만이라 카드 안 틈 규칙이 없다(카드 키 44px 줄음)
    req = _rule(parts, ".pp-vbot .pp-vreq")
    assert "var(--fph-brand" not in req and "color: var(--fph-text2)" in req and "font-weight: 700" in req
    assert ".pp-req" not in _block(parts, TABLET) and "display: none" in _rule(parts, ".pp-card .pp-req")


# ── C16 같은 상태 한 색 ───────────────────────────────────────────────────────

def test_보류는_화면마다_도면_칸_보류_색() -> None:
    home, parts, sheet = _css("home.css"), _css("parts.css"), _css("sheet.css")
    # 토큰은 첫 화면 파일 하나(도면 판 파일은 판이 있을 때만 실린다 — '내 공정' 은 판이 없다)
    for k, v in (("--fph-hold-50", "#fed7aa"), ("--fph-hold-300", "#fb923c"), ("--fph-hold-700", "#7c2d12")):  # 글 = G6 막힘 글(옛 #9a3412)
        assert f"{k}: {v};" in home and f"{k}:" not in _code(parts), k
    for k, v in (("--fpp-hold-50", "#fed7aa"), ("--fpp-hold-300", "#fb923c"), ("--fpp-hold-700", "#7c2d12")):
        assert f"{k}: {v};" in sheet, k
    for sel in (".fph-qr__hold", ".fph-qr__holdtag"):
        body = _rule(home, sel)
        assert "background: var(--fph-hold-50)" in body and "color: var(--fph-hold-700)" in body, sel
    for sel in (".fph-sp__hold", ".fph-sp__act.is-on"):
        body = _rule(home, sel)
        assert "var(--fph-hold-300)" in body and "var(--fph-hold-50)" in body and "var(--fph-hold-700)" in body, sel
    badge = _rule(sheet, ".foms-prod-page__badge--hold")
    assert "background: var(--fpp-hold-50)" in badge and "color: var(--fpp-hold-700)" in badge
    assert "var(--fpp-hold-50)" in _rule(sheet, ".foms-prod-page__btn.is-active")
    tok = tokens("home.css", "sheet.css")
    assert contrast_ratio(hex_rgb(tok["--fph-hold-700"]), hex_rgb(tok["--fph-hold-50"])) >= 4.5  # 옛 흰 글 주황 배지 3.19
    assert contrast_ratio(hex_rgb(tok["--fpp-hold-700"]), hex_rgb(tok["--fpp-hold-50"])) >= 4.5


#: '내 공정' [끝] 자리 막힘이 서는 곳 — 태블릿 줄 끝 · 줄의 작은 표 · 오른쪽 판, PC 줄 끝
END_BLOCKS = [("home.css", f".fph-{spot}.is-{kind}") for spot in ("qr__hold", "qr__holdtag", "sp__hold") for kind in ("cards", "elsewhere")]
END_BLOCKS += [("pc.css", ".fpc-hold.is-cards"), ("pc.css", ".fpc-hold.is-elsewhere")]


def _paint(name: str, sel: str, part: str) -> str:
    """막힘 꼴이 칠하는 색 — 제 규칙에 없으면 바탕이 되는 보류 규칙의 색이 그대로 남는다(테두리는 줄여 적은 border 도 본다)."""
    asked = ("border-color", "border") if part == "border-color" else (part,)
    for rule in (sel, sel.rsplit(".", 1)[0]):
        val = value(name, rule, *asked)
        if val:
            return resolve(val, tokens(name)).split()[-1].lower()
    raise AssertionError((name, sel, part))


def test_끝_자리_막힘_둘은_보류_색을_안_쓴다() -> None:
    """'내 공정' [끝] 자리 막힘(비평 갈래 가 C02 · C03) — 도면 칸을 쓴 주문(is-cards)은 도면 판 '엣지 · 조립 미완료' 노랑,
    장이 모두 남의 공장(is-elsewhere)은 도면 판 남의 공장 칸(흰 바탕 · 회색 테두리) · 줄은 공장 색 점선. 보류 색은 보류 · 도면 고치는 중에만.
    노랑 값(사장님 답 52)은 test_production_status_palette_g6.py 의 갈래 표에, 화면의 글 · 링크는 test_production_crit_a_fixes.py 에 있다."""
    tok = tokens("home.css", "pc.css")
    for step in ("50", "300", "700"):
        assert tok[f"--fph-pre-{step}"] == tok[f"--fpc-pre-{step}"], step  # 첫 화면과 PC 가 같은 노랑
    assert not {"--fph-pre-50", "--fph-pre-300", "--fph-pre-700"} & set(tokens("parts.css"))  # 도면 판이 없는 '내 공정'도 싣는 첫 화면 파일에만
    for name, sel in END_BLOCKS:
        pre = "--fpc" if name == "pc.css" else "--fph"
        back, ink, line = (_paint(name, sel, part) for part in ("background", "color", "border-color"))
        want = (tok[f"{pre}-pre-50"], tok[f"{pre}-pre-700"], tok[f"{pre}-pre-300"])
        assert (back, ink, line) == want if "is-cards" in sel else (back in ("#fff", "#ffffff") and (ink, line) == (tok[f"{pre}-text"], tok[f"{pre}-line2"])), sel
        assert contrast_ratio(hex_rgb(ink), hex_rgb("#ffffff" if back == "#fff" else back)) >= 4.5, sel
    for name, sel in (("home.css", ".fph-qr__hold"), ("home.css", ".fph-sp__hold"), ("pc.css", ".fpc-hold")):  # 누르면 도면 판으로 가는 링크
        assert value(name, f"{sel}.is-cards", "text-decoration") == "none", sel
        ring = value(name, f"{sel}.is-cards:focus-visible", "outline")
        assert "solid" in ring and px(ring) >= 3, sel  # 자판 초점 테두리
    assert px(value("home.css", ".fph-qr__hold.is-cards", "min-height")) >= 44  # 세로 · 폰 줄 끝 누름 칸
    # 남의 공장 줄 — 점선, 급히 바뀐 줄은 실선 빨강
    assert "dashed" in value("home.css", ".fph-qr.is-elsewhere", "border")
    assert value("home.css", ".fph-qr.is-elsewhere:has(.foms-fac--2)", "border-color") == "var(--foms-fac2-line)"
    assert value("home.css", ".fph-qr.is-elsewhere.is-chg", "border-style") == "solid"
    assert color("home.css", ".fph-qr.is-elsewhere.is-chg", "border-color") == tok["--fph-danger"]


def test_남의_공장_주문은_줄_표와_판에도_제_꼴로_나온다(client, cohort) -> None:  # noqa: F811
    """[끝] 자리 말고 같은 막힘을 보이는 두 곳 — 줄의 작은 표와 오른쪽 판. 보류 꼴이 아니라 남의 공장 꼴이다."""
    order = mixed_order(1, f2=(0,))
    login(client, factory_user("박반장", lead=True))
    page = open_home(client, None, tab="steps", order=order)
    assert 'class="fph-qr__holdtag is-elsewhere"' in row_of(page, order)
    assert 'class="fph-sp__hold is-elsewhere"' in page.split(f'data-foms-step-pane="{order.id}"', 1)[1].split("</section>", 1)[0]


def test_기다림은_막힘_주황_주말은_빨강_아님_받은함_바뀜은_빨강() -> None:
    """G6(2026-11-29): 도면 · 컨펌 기다림 = 막힘 주황(옛 연두 --fph-wait-* 는 이름만 남아 보류 값), 띠 막대 기다림 조각은 짙은 주황
    (옅은 주황은 미정 #f59e0b 와 ΔE 9.4 · 색약 3.2 라 --fph-hold-700). 받은함 바뀐 글은 시공일 · 도면 · 취소 모두 경고 빨강 하나."""
    home = _css("home.css")
    wait = _rule(home, ".fph-wi.has-why")
    for prop in ("background: var(--fph-wait-50)", "border-color: var(--fph-wait-300)", "color: var(--fph-wait-700)"):
        assert prop in wait, prop
    assert "color: var(--fph-wait-700)" in _rule(home, ".fph-wi.has-why > small")
    assert "fill: var(--fph-hold-700)" in _rule(home, ".fph-sd__bar rect.is-x")
    # 띠 막대 조각 넷(완료 · 만드는 중 · 제작 대기 · 기다림)은 짝마다 정상 10 · 색약 6 이상, 기다림도 무채색이 아니다
    tok = tokens("home.css")
    assert tok["--fph-wait-50"] == tok["--fph-hold-50"] and tok["--fph-wait-700"] == tok["--fph-hold-700"]
    seg = {"f": tok["--fph-ok"], "p": tok["--fph-brand"], "w": "#f59e0b", "x": tok["--fph-hold-700"]}
    assert "fill: #f59e0b" in _rule(home, ".fph-sd__bar rect.is-w")
    for a, b in combinations(seg, 2):
        normal, deu, pro = pair_distances(hex_rgb(seg[a]), hex_rgb(seg[b]))
        assert normal >= 10 and deu >= 6 and pro >= 6, (a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    # 주말: 빨강('늦음 · 바뀜' 빨강과 같았다) 대신 굵은 요일 글
    code = _code(home)
    assert ".fph-sd.is-wk .fph-sd__d b" not in code
    assert "font-weight: 800" in _rule(home, ".fph-sd.is-wk .fph-sd__d small")
    assert "#2563eb" not in code and "color: var(--fph-danger)" in _rule(home, ".fph-al__list li.is-drawing")
    assert "color: var(--fph-danger)" in _rule(home, ".fph-al__list li.is-cancelled")


# ── C04 · C34 · C33 글자 배율 · 이름 줄 ─────────────────────────────────────────

def test_글자를_키운_판은_도면_둘씩_넓은_판은_이름_줄_한_줄() -> None:
    parts = _css("parts.css")
    wide = _block(parts, "@media (min-width: 992px)")
    two = _block(wide, "@container fph-pane (max-width: calc(38rem - 0.02px))")
    assert ".pp-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }" in two
    one = _block(wide, "@container fph-pane (min-width: 30rem)")
    assert ".pp-card .pp-ln { flex-wrap: nowrap; }" in one
    # 작업 필요 칸(그림 왼쪽 큰 도면)은 늘 한 줄 — 더 센 선택자(0,2,0)가 컨테이너 규칙(0,1,0)을 이긴다
    assert ".pp-grid.is-need { grid-template-columns: minmax(0, 1fr); }" in parts
    # 1176×626 실측 판 칸 너비(rem): 100% 46 · 110% 39.9 → 셋, 120% 34.8 · 150% 24.6 → 둘. 이름 줄은 130%(30.5) 까지 한 줄
    for wrem, cols in ((46, 3), (39.9, 3), (34.8, 2), (30.5, 2), (24.6, 2)):
        assert (2 if wrem < 38 else 3) == cols, wrem
    # 넓은 판의 nowrap 은 지금 꺾임 규칙(11-21) 뒤라 같은 특이도에서 이긴다
    assert parts.index(".pp-card .pp-ln { flex-wrap: wrap; row-gap: 0; }") < parts.index(".pp-card .pp-ln { flex-wrap: nowrap; }")
    dlg = _rule(parts, ".foms-prod-home .pp-modal.pp-rq .foms-prod-change-modal__dialog")
    assert "calc(640px * var(--foms-fs, 1))" in dlg and "calc(100vw / var(--foms-ui-zoom, 1) - 32px)" in dlg


def test_날짜_장_긴_이름은_두_줄까지() -> None:
    home = _css("home.css")
    nm = _rule(home, ".fph-dr .fph-dr__nm > b")
    assert "-webkit-line-clamp: 2" in nm and "white-space: normal" in nm and "word-break: keep-all" in nm
    assert "flex-wrap: wrap" in _rule(home, ".fph-dr .fph-dr__nm")
    # 도면 카드 이름 줄(.pp-card .fph-dr__nm)은 이 규칙 밖 — 선택자가 날짜 장 줄(.fph-dr)로 묶여 있다
    assert not re.search(r"(?m)^\.fph-dr__nm > b \{[^}]*line-clamp", home)


# ── C08 알림 줄 ──────────────────────────────────────────────────────────────

def test_누른_뒤_알림_줄은_터치_화면_아래_붙박이() -> None:
    home = _css("home.css")
    touch = _block(home, "@media (pointer: coarse)")
    fixed = _rule(touch, ".foms-prod-home:not(.fph-has-sp) > .foms-prod-home__status:not(:empty)")
    for prop in ("position: fixed", "bottom: calc(16px + var(--foms-safe-area-bottom, 0px))", "z-index: 1068", "margin: 0 auto"):
        assert prop in fixed, prop
    assert "background: var(--fph-surface)" in _rule(touch, ".foms-prod-home:not(.fph-has-sp) > .foms-prod-home__status:not(:empty):not(.is-undo)")
    assert "padding-bottom: 72px" in _rule(touch, ".foms-prod-home:not(.fph-has-sp):has(> .foms-prod-home__status:not(:empty))")
    narrow = _block(home, "@media (max-width: 991.98px) and (pointer: coarse)")
    assert "var(--foms-shell-bottom-nav-h, 72px)" in _rule(narrow, ".foms-prod-home:not(.fph-has-sp) > .foms-prod-home__status:not(:empty)")
    # 터치 덩이 밖(PC 마우스)에는 붙박이 규칙이 없다 — 덩이를 빼면 position: fixed 가 남지 않는다
    outside = home.replace(touch, "")
    assert ".foms-prod-home__status:not(:empty) { position: fixed" not in outside
    # '내 공정' 판 [되돌리기] 띠(왼쪽 목록 바닥)는 그대로
    assert "body.erp-mobile-v2-layout .fph-has-sp > .foms-prod-home__status.is-undo { position: absolute;" in home


# ── C35 치우기 ───────────────────────────────────────────────────────────────

def test_안_쓰는_규칙_화면_높이_틀_인라인_style() -> None:
    home, parts, sheet = _code(_css("home.css")), _code(_css("parts.css")), _code(_css("sheet.css"))
    for sel in (".foms-prod-home__sp ", ".foms-prod-home__btn--ghost", ".fph-pane__g--next"):
        assert sel not in home, sel
    assert ".pp-tag.is-defect" not in parts
    # 화면 높이 vh 는 '100dvh ÷ 화면 크기 배율' 꼴만
    for name, code in (("home.css", home), ("sheet.css", sheet)):
        assert not re.search(r"(?<![d\w])\d+vh\b", code), name
    assert "min-height: calc(60dvh / var(--foms-ui-zoom, 1))" in home
    assert "max-height: calc(44dvh / var(--foms-ui-zoom, 1))" in sheet
    layout = _read("templates/production/layout.html")
    assert 'style="' not in layout and "data-foms-layout-frame" in layout and "foms-layout-frame" in layout
    assert 'class="{% if erp_mobile_v2_enabled and request.path.startswith(\'/erp\') %}erp-mobile-v2-layout{% endif %}"' in layout
    pro = _read("static/css/foundation/erp-pro.css")
    frame = _rule(pro, "body[data-foms-layout-frame]")
    for prop in ("width: 100% !important", "max-width: 100% !important", "margin: 0 !important", "padding: 0 !important"):
        assert prop in frame, prop
    assert "padding-left: 0 !important" in _rule(pro, "body[data-foms-layout-frame] .container-fluid.foms-layout-frame")
    head = _read("templates/partials/shared/layout_head.html")
    assert "{% include 'partials/shared/css_bundles/erp-pro.html' %}" in head  # 공용 머리 · 협력사 틀이 같은 묶음을 싣는다
    assert "{% include 'partials/shared/css_bundles/erp-pro.html' %}" in _read("templates/partner/layout.html")
    assert "css/foundation/erp-pro.css" in css_bundle("erp-pro")


# ── 글: C17 · C21 · C29 ─────────────────────────────────────────────────────

def _visible_template_text(src: str) -> str:
    src = re.sub(r"\{#.*?#\}", "", src, flags=re.S)
    src = re.sub(r"<!--.*?-->", "", src, flags=re.S)
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?m)(?<![:'\"])//.*$", "", src)


def test_화면_글에_카드가_없다(home_pages) -> None:
    """금지어 '카드'(사람이 보는 낱말은 '도면') — 생산 템플릿 · 생산 JS 문자열 · 파트 계정 거절 글."""
    hits = []
    for p in sorted((ROOT / "templates/production").rglob("*.html")):
        if "카드" in _visible_template_text(p.read_text(encoding="utf-8")):
            hits.append(str(p.relative_to(ROOT)))
    for p in sorted((ROOT / "static/js/production").glob("*.js")):
        code = re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S)
        code = re.sub(r"(?m)(?<![:'\"])//.*$", "", code)
        if re.search(r"'[^'\n]*카드[^'\n]*'|\"[^\"\n]*카드[^\"\n]*\"", code):
            hits.append(str(p.relative_to(ROOT)))
    assert not hits, hits
    from foms.services.production.part_access import PART_ACCOUNT_STEPS_MESSAGE

    assert PART_ACCOUNT_STEPS_MESSAGE == "공정은 도면에서 작업해요"
    assert re.search(r'data-foms-home-partslink href="[^"]+">도면으로 보기<svg', home_pages["ko"]["date"])  # 그린 화면(틀 원문 X)
    parts = _read("templates/production/partials/home_parts.html")
    assert "도면이 오면 여기 나와요</small>" in parts and '<p class="pp-rotate">도면은 태블릿을 가로로 두면 보여요.</p>' in parts
    assert "|| '공정은 도면에서 작업해요', 'bad');" in _read("static/js/production/foms-production-sheet-page.js")


def test_띄어쓰기_겹말(home_pages) -> None:
    date = home_pages["ko"]["date"]  # 그린 화면(틀 원문 X — 한글 · 영어 갈래를 접어도 화면 글은 같다)
    assert "<span data-foms-home-sync-at></span>에 받은 것이에요." in date
    assert "hidden>그날을 받는 중이에요…</p>" in date
    assert "'이 주문은 그사이 다른 공정으로 옮겨졌어요." in _read("static/js/production/foms-production-home-steppane.js")
    from foms.services.production.part_mark_gates import PART_USES_CARDS_MESSAGE
    from foms.services.production.part_progress import CARDS_LEFT_MESSAGE

    assert PART_USES_CARDS_MESSAGE.startswith("도면 {left}장이 미완료예요.")
    assert CARDS_LEFT_MESSAGE == "미완료가 있어요"
    assert "'미완료가 있어요 — ' + left.join(' · ')" in _read("static/js/production/foms-production-sheet-parts.js")
    assert '에 미완료가 있어요 — {left}"' in _read("foms/services/production/factory_home.py")
    for rel in ("foms/services/production/part_mark_gates.py", "foms/services/production/part_progress.py",
                "foms/services/production/factory_home.py", "static/js/production/foms-production-sheet-parts.js"):
        code = re.sub(r'""".*?"""', "", _read(rel), flags=re.S)
        assert not re.search(r"""["'][^"'\n]*아직 미완료[^"'\n]*["']""", code), rel


def test_남의_공장_칩은_공장_이름만() -> None:
    """칩 "2공장 작업" + 글 "박엣지 작업 중" = '작업' 두 번(여러 명 같이 작업 뒤) — 칩은 공장 이름 하나."""
    from foms.services.production.factory_scope import elsewhere_info

    info = elsewhere_info({"state": "need", "picked_by_name": "가짜엣지"}, "edge", 2)
    assert info["chip"] == "2공장" and info["text"] == "가짜엣지 작업 중"
    assert info["chip"].count("작업") + info["text"].count("작업") == 1
