"""생산 탭 상태 색 다섯 갈래(UI 평가 G6) · PC 날짜 탭 작은 글(UI 평가 D12) — CSS 계약(2026-11-29).

G6 "상태 색이 11갈래이고 한 색이 여러 뜻" → 상태 넷(미정 · 작업 중 · 완료 · 막힘) + 경고 하나(늦음 · 바뀜), 새 색 없이 있던 값만.
사장님 답 52(2026-11-29 "옛 결정은 지키고 줄임"): 기본 칸 = 하늘(11-13 결정) · 남은 장 = 노랑(비평 C02 · C03)은 그대로 — 그래서 갈래는 일곱.
- 상태 클래스가 칠하는 색(글 · 바탕 · 테두리 · 막대)은 모두 제 갈래의 값이다(브랜드 남색 고른 탭 · 머리 줄 · 회색 글 · 흰 칸은 상태 색이 아니다).
- 같은 상태는 같은 값(남의 담당 = 작업 중, 보류 = 도면 고치는 중 = 기다림, 빠듯 = 늦음, 어제부터 = 경고).
- 같은 자리에 서는 다른 상태 짝은 ΔE2000 정상 ≥ 10 · 녹색맹 · 적색맹 흉내 ≥ 6(카드 칸 바탕 · 띠 막대 · 칸 아래 이름 글).
- 글 대비 ≥ 4.5, 무채색 상태 바탕 없음.
D12 PC 날짜 탭 띠의 12px 글 → 13 · 14px(pc.css 만 — 태블릿 · 폰 규칙은 그대로). 실화면 전 · 후는 스크래치패드 sim/w1129_color.
"""
from __future__ import annotations

import colorsys
import re
from itertools import combinations
from pathlib import Path

from tests.support.asset_urls import asset_calls
from tests.support.color_contrast import contrast_ratio, hex_rgb, pair_distances
from tests.support.production_css import px, scales, value

ROOT = Path(__file__).resolve().parents[2]
CSS_DIR = ROOT / "static/css/contexts/production"

#: 갈래마다 쓸 수 있는 값(모두 G6 앞에 이미 있던 값 — 새 색 없음)
FAMILY = {
    "미정": {"#fffbeb", "#f59e0b", "#fcd34d", "#68550d"},
    "작업 중": {"#c5c9ff", "#5a67d8", "#3a4490", "#4a55b8", "#f3f4ff", "#e8ebff"},
    "완료": {"#a7f3d0", "#6ee7b7", "#047857", "#065f46", "#059669", "#ecfdf5"},
    "막힘": {"#fed7aa", "#fb923c", "#fff7ed", "#7c2d12"},
    "기본": {"#ccedff", "#7dd3fc", "#075985"},  # 옛 결정 그대로(사장님 답 52)
    "남은 장": {"#fef08a", "#eab308", "#805a36"},  # 옛 결정 그대로(사장님 답 52) — 글만 11-29 #713f12 → #805a36(막힘 글과 색약 거리)
    "경고": {"#b91c1c", "#fef2f2", "#fca5a5", "#ef4444", "#dc2626", "#fecaca", "#f87171"},
}
#: 상태 색이 아닌 값 — 흰 칸 · 글 회색 · 선
NEUTRAL = {"#ffffff", "#fff", "#14171c", "#4b525d", "#626a76", "#7f8794", "#dde1e6", "#f7f8fa", "#eef0f3", "#3b4250"}
#: G6 앞 11갈래 가운데 다섯 갈래 밖 값(밤색 · 하늘 · 노랑 · 황록 · 분홍 · 옅은 주황 · 갈색) — 음성 대조군
OLD_ONLY = ("#eecbda", "#dca3bb", "#7a3f5c", "#fdf2f8", "#e6bccd", "#eeebb2", "#d6d38a", "#57571f", "#be185d", "#f472b6", "#f9a8d4",
            "#ffedd5", "#fdba74", "#c2410c", "#92400e", "#9a3412")  # #9a3412 = 옛 보류 글 — 경고 빨강과 ΔE 8.1

#: (파일, 고르개, 갈래) — 상태 클래스가 칠하는 색
STATUS_RULES = (
    # 첫 화면(home.css) — 날짜 줄 단계 글 · 시공일 표 · 띠 막대 · 도면 마감 · 기다림 칸 · '내 공정' · 판 · 받은함
    ("home.css", ".fph-dr.is-w .fph-dr__sg", "미정"), ("home.css", ".fph-dr.is-f .fph-dr__sg", "완료"),
    ("home.css", ".fph-dr .fph-dr__sg small.is-miss", "미정"), ("home.css", ".fph-dr .fph-dr__sg small.is-tight", "경고"),
    ("home.css", ".fph-due.is-none", "미정"), ("home.css", ".fph-due.is-past", "경고"),
    ("home.css", ".fph-sd__bar rect.is-f", "완료"), ("home.css", ".fph-sd__bar rect.is-p", "작업 중"),
    ("home.css", ".fph-sd__bar rect.is-w", "미정"), ("home.css", ".fph-sd__bar rect.is-x", "막힘"),
    ("home.css", ".fph-strip:has(> .fph-lg) .fph-sd__bar rect.is-x", "경고"),  # 태블릿 '안 온 도면' 빨강(사장님 답 20 그대로)
    ("home.css", ".fph-sd__bar rect.is-m", "막힘"),  # '실측 전'만 있는 날 연한 조각(12-02 답 201 — 그 줄 바탕 막힘 옅은 주황, 빨강 아님)
    ("home.css", ".fph-sd__dw.is-late, .fph-dwst.is-late", "경고"), ("home.css", ".fph-sd__dw.is-soon, .fph-dwst.is-soon", "경고"),
    ("home.css", ".fph-sd__dw.is-ok, .fph-dwst.is-ok", "완료"), ("home.css", ".fph-pane__g small .is-soon", "경고"),
    ("home.css", ".fph-wi.has-why", "막힘"), ("home.css", ".fph-wi.has-why > small", "막힘"), ("home.css", ".fph-wi__why b", "막힘"),
    ("home.css", ".fph-wi.is-done", "완료"), ("home.css", ".foms-prod-home__st.is-done i", "완료"),
    ("home.css", ".foms-prod-home__st.is-now i", "작업 중"),
    ("home.css", ".fph-qr.is-hold, .fph-qr.is-revise", "막힘"), ("home.css", ".fph-qr__hold", "막힘"),
    ("home.css", ".fph-qr__hold.is-cards, .fph-qr__holdtag.is-cards", "남은 장"), ("home.css", ".fph-qr__holdtag", "막힘"),
    ("home.css", ".fph-sp__hold", "막힘"), ("home.css", ".fph-sp__hold.is-cards", "남은 장"), ("home.css", ".fph-sp__act.is-on", "막힘"),
    ("home.css", ".fph-qr__due.is-past, .fph-qr__due.is-past b", "경고"),
    ("home.css", ".fph-al--cancel", "경고"), ("home.css", ".fph-al__list li", "경고"),
    ("home.css", ".fph-al__list li.is-drawing", "경고"), ("home.css", ".fph-al__list li.is-cancelled", "경고"),
    # 도면 카드(parts.css) — 칸 · 다른 파트 줄 · 꼬리 · 아침 칩 · 까닭 말풍선
    ("parts.css", ".fph-wi.pp-st-need", "작업 중"), ("parts.css", ".fph-wi.pp-st-taken", "작업 중"),
    ("parts.css", ".fph-wi.pp-st-done", "완료"), ("parts.css", ".fph-wi.pp-st-basic", "기본"),
    ("parts.css", ".fph-wi.pp-st-hold", "막힘"), ("parts.css", ".fph-wi.pp-st-revise", "막힘"), ("parts.css", ".fph-wi.pp-st-pre", "남은 장"),
    ("parts.css", ".fph-wi.pp-wait", "막힘"), ("parts.css", ".fph-by.pp-w-need", "작업 중"), ("parts.css", ".fph-by.pp-w-done", "완료"),
    ("parts.css", ".fph-by.pp-w-basic", "기본"), ("parts.css", ".fph-by.pp-w-none", "미정"),
    ("parts.css", ".pp-tag .is-old", "경고"), ("parts.css", ".pp-tag .is-chg", "경고"), ("parts.css", ".pp-chg", "경고"),
    ("parts.css", ".pp-replaced", "경고"), ("parts.css", ".pp-mchip", "경고"), ("parts.css", ".pp-why", "막힘"),
    ("parts.css", ".foms-prod-home .pp-modal .pp-mchoices .pp-mgo--release", "미정"),  # 고르기 칸 [시작 취소] = 미정으로 돌아감(글 · 테두리)
    ("parts.css", ".foms-prod-home .pp-modal .pp-al--release", "미정"), ("parts.css", ".foms-prod-home .pp-modal .pp-al--basic", "기본"),
    # PC(pc.css) — 상태 글 · 공정 칸 · 늦음 · 빠듯 줄 · [끝] 자리 · 도면 목록 창
    ("pc.css", ".fpc-st.is-w b", "미정"), ("pc.css", ".fpc-st.is-h b", "막힘"), ("pc.css", ".fpc-st.is-f b", "완료"),
    ("pc.css", ".fpc-s.is-done", "완료"), ("pc.css", ".fpc-s.is-now", "작업 중"), ("pc.css", ".fpc-s.is-stop", "막힘"),
    ("pc.css", ".fpc-s .fpc-s__m.is-none", "미정"), ("pc.css", ".fpc-s__m.is-old", "경고"),
    ("pc.css", ".fpc-r.is-late, .fpc-q.is-late", "경고"), ("pc.css", ".fpc-r.is-tight, .fpc-q.is-tight", "경고"),
    ("pc.css", ".is-late > .fpc-st small", "경고"), ("pc.css", ".is-tight > .fpc-st small", "경고"),
    ("pc.css", ".is-tight > .fpc-due b, .is-tight > .fpc-due > span", "경고"), ("pc.css", ".fpc-due.is-none b", "미정"),
    ("pc.css", ".fpc-why b", "막힘"), ("pc.css", ".fpc-hold", "막힘"), ("pc.css", ".fpc-hold.is-cards", "남은 장"),
    ("pc.css", ".fph-al.fpc-al.is-tight", "경고"), ("pc.css", ".fpc-sheet__st.is-need", "작업 중"),
    ("pc.css", ".fpc-sheet__st.is-done, .fpc-sheet__st.is-hand", "완료"), ("pc.css", ".fpc-sheet__st.is-basic", "기본"),
    ("pc.css", ".fpc-sheet__note", "남은 장"), ("pc.css", ".fpc-sheet__blk", "남은 장"), ("pc.css", ".fpc-sheet__blk.is-hold", "막힘"),
    ("pc.css", ".fpc-sheet__blk.is-revise", "막힘"), ("pc.css", ".fpc-sheet__chg", "경고"), ("pc.css", ".fpc-sheet-due.is-none", "미정"),
    # 작업 시트(sheet.css)
    ("sheet.css", ".foms-prod-page__badge--hold", "막힘"), ("sheet.css", ".foms-prod-page__badge--drawing", "막힘"),
    ("sheet.css", ".foms-prod-page__badge--rework", "경고"), ("sheet.css", ".foms-prod-page__callout", "막힘"),
    ("sheet.css", ".foms-prod-page__callout--rework", "경고"), ("sheet.css", ".foms-prod-page__step.is-done i", "완료"),
    ("sheet.css", ".foms-prod-page__step.is-now i", "작업 중"), ("sheet.css", ".foms-prod-page__step small.fpp-note.is-miss", "미정"),
    ("sheet.css", ".foms-prod-page__step small.fpp-note.is-ok", "완료"), ("sheet.css", ".foms-prod-page__step small.fpp-note.is-run", "작업 중"),
    ("sheet.css", ".fpp-stepmsg, .fpp-why", "막힘"), ("sheet.css", ".fpp-log li.is-miss b", "미정"),
)
COLOR_PROPS = ("color", "background", "background-color", "border", "border-color", "border-left", "border-left-color", "fill", "box-shadow", "outline")


def _css(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS_DIR / name).read_text(encoding="utf-8").replace("\r\n", "\n"), flags=re.S)


def _tokens() -> dict[str, str]:
    """네 파일의 --토큰 값(var() 사슬을 끝까지 풀어 hex)."""
    raw: dict[str, str] = {}
    for name in ("home.css", "parts.css", "pc.css", "sheet.css"):
        raw.update({k: v.strip() for k, v in re.findall(r"(--f(?:ph|pc|pp)-[a-z0-9-]+):\s*([^;]+);", _css(name))})

    def res(v: str, depth: int = 0) -> str:
        m = re.fullmatch(r"var\((--[a-z0-9-]+)\)", v)
        return res(raw[m.group(1)], depth + 1) if m and depth < 8 else v.lower()

    return {k: res(v) for k, v in raw.items()}


def _bodies(css: str, selector: str) -> list[str]:
    found = [m.group(1) for m in re.finditer(r"(?:^|\n)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css)]
    assert found, selector
    return found


def _colors(body: str, tok: dict[str, str]) -> set[str]:
    out = set()
    for decl in body.split(";"):
        if ":" not in decl:
            continue
        prop, val = (x.strip() for x in decl.split(":", 1))
        if prop not in COLOR_PROPS:
            continue
        val = re.sub(r"var\((--[a-z0-9-]+)\)", lambda m: tok.get(m.group(1), m.group(0)), val)
        assert "var(" not in val or "--foms-" in val, (prop, val)  # 풀리지 않는 생산 토큰 없음
        out.update(h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}\b|#fff\b", val))
    return out


def test_상태_클래스는_다섯_갈래_값만_칠한다() -> None:
    tok = _tokens()
    seen: dict[str, set[str]] = {k: set() for k in FAMILY}
    for name, selector, family in STATUS_RULES:
        colors = set().union(*(_colors(b, tok) for b in _bodies(_css(name), selector))) - NEUTRAL
        assert colors, (name, selector)  # 상태 색이 하나는 있다
        assert colors <= FAMILY[family], (name, selector, family, sorted(colors - FAMILY[family]))
        seen[family] |= colors
    # 다섯 갈래가 모두 실제로 쓰인다 · 갈래끼리 값이 겹치지 않는다
    assert all(seen.values()), seen
    for a, b in combinations(FAMILY, 2):
        assert not FAMILY[a] & FAMILY[b], (a, b)
    # 음성 대조군 — 옛 11갈래의 바깥 값은 어느 갈래에도 없고, 네 파일 코드(주석 밖)에도 남지 않는다
    for old in OLD_ONLY:
        assert not any(old in v for v in FAMILY.values()), old
        for name in ("home.css", "parts.css", "pc.css", "sheet.css"):
            assert old not in _css(name).lower(), (name, old)


def test_같은_상태는_같은_값() -> None:
    tok = _tokens()
    same = (
        ("--fph-taken-50", "--fph-need-50"), ("--fph-taken-700", "--fph-need-700"), ("--fph-taken-300", "--fph-brand"),  # 남의 담당 = 작업 중
        ("--fpc-basic-50", "--fph-basic-50"), ("--fpc-basic-700", "--fph-basic-700"),  # 기본 하늘 — PC = 태블릿(답 52 그대로)
        ("--fpc-pre-50", "--fph-pre-50"), ("--fpc-pre-300", "--fph-pre-300"), ("--fpc-pre-700", "--fph-pre-700"),  # 남은 장 노랑 — PC = 태블릿
        ("--fph-revise-50", "--fph-hold-50"), ("--fph-wait-50", "--fph-hold-50"),  # 막힘 하나(보류 = 도면 고치는 중 = 기다림)
        ("--fph-revise-700", "--fph-hold-700"), ("--fph-wait-700", "--fph-hold-700"),
        ("--fpc-hold", "--fph-hold-700"), ("--fpc-hold-50", "--fph-hold-50"),
        ("--fph-dw-soon", "--fph-dw-late"), ("--fpp-dw-soon-on-dark", "--fpp-dw-late-on-dark"),  # 빠듯 = 늦음(경고)
        ("--fph-old-700", "--fph-danger"), ("--fpc-old-700", "--fph-danger"), ("--fph-old-50", "--fph-danger-50"),  # 어제부터 = 경고
        ("--fph-holder-none", "--fpc-warn-ink"), ("--fph-holder-none", "--fpp-amber-text"),  # 미정 글 — 카드 · PC · 작업 시트 한 색
        ("--fph-holder", "--fph-brand-dark"), ("--fph-holder-done", "--fph-dw-ok"),  # 칸 아래 이름: 하는 중 = 작업 중 · 완료 = 완료
        ("--fph-release-700", "--fph-holder-none"),  # 맡기 취소 = 미정으로 돌아감
    )
    for a, b in same:
        assert tok[a] == tok[b], (a, tok[a], b, tok[b])


def test_같은_자리_다른_상태_짝은_정상_10_색약_6_이상() -> None:
    tok = _tokens()
    sets = {
        # 카드 단추 칸(actbox): 작업 중 · 완료 · 기본 · 막힘 · 남은 장 바탕 + 흰 [시작] 단추(미정)
        "카드 칸": [tok["--fph-need-50"], tok["--fph-done-50"], tok["--fph-basic-50"], tok["--fph-hold-50"], tok["--fph-pre-50"], tok["--fph-surface"]],
        # PC 도면 목록 창 상태 칸 · 막힘 글 바탕
        "PC 창": [tok["--fpc-need-50"], tok["--fpc-done-50"], tok["--fpc-basic-50"], tok["--fpc-hold-50"], tok["--fpc-pre-50"]],
        # 띠 막대: PC(기다림 = 막힘 짙은 주황) · 태블릿 설명 띠(안 온 도면 = 경고)
        "PC 막대": [tok["--fph-ok"], tok["--fph-brand"], "#f59e0b", tok["--fph-hold-700"]],
        "태블릿 막대": [tok["--fph-ok"], tok["--fph-brand"], "#f59e0b", tok["--fph-dw-late"]],
        # 공정 칸 아래 이름 · 한 줄 이름: 하는 중 · 완료 · 미정 · 어제부터
        "칸 아래 이름": [tok["--fph-holder"], tok["--fph-holder-done"], tok["--fph-holder-none"], tok["--fph-old-700"]],
        # PC 늦음 · 빠듯 줄과 막힘 · 미정 칸 바탕
        "옅은 바탕": [tok["--fpc-danger-50"], tok["--fph-note-50"], tok["--fph-warn-50"], tok["--fph-brand-50"]],
    }
    for name, colors in sets.items():
        for a, b in combinations(colors, 2):
            normal, deu, pro = pair_distances(hex_rgb(a), hex_rgb(b))
            if name == "옅은 바탕":  # 아주 옅은 줄 바탕은 띠 · 글이 함께 서서 정상 거리만(색약 흉내는 보고서에 숫자로)
                assert normal >= 3, (name, a, b, round(normal, 1))
                continue
            assert normal >= 10 and deu >= 6 and pro >= 6, (name, a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    # 음성 대조군 — 옛 기다림 연두(#d6d38a)와 미정 막대(#f59e0b)는 이 규칙을 넘었지만, 막힘 옅은 주황(#fb923c)을 막대에 쓰면 걸린다
    normal, deu, pro = pair_distances(hex_rgb("#f59e0b"), hex_rgb(tok["--fph-hold-300"]))
    assert normal < 10 or deu < 6 or pro < 6


def test_상태_글_대비_4_5_이상_무채색_바탕_없음() -> None:
    tok = _tokens()
    pairs = (
        ("--fph-need-700", "--fph-need-50"), ("--fph-taken-700", "--fph-taken-100"), ("--fph-done-800", "--fph-done-50"),
        ("--fph-hold-700", "--fph-hold-50"), ("--fph-note-700", "--fph-note-50"), ("--fph-danger", "--fph-old-50"),
        ("--fph-danger", "--fph-hold-50"),  # 기다림 칸 '담당 없음' 빨강
        ("--fph-text2", "--fph-hold-50"), ("--fph-text3", "--fph-note-50"),  # 기다림 칸 까닭 줄 · '내 공정' 보류 줄 흐린 글
        ("--fph-holder-none", "--fph-warn-50"), ("--fph-holder-none", "--fph-surface"), ("--fph-holder-none", "--fph-brand-50"),
        ("--fph-holder", "--fph-surface"), ("--fph-old-700", "--fph-surface"),
        ("--fpc-hold", "--fpc-hold-50"), ("--fpc-warn-ink", "--fpc-warn-50"), ("--fpc-warn-ink", "--fpc-brand-50"),
        ("--fpc-danger-ink", "--fpc-danger-50"), ("--fpp-hold-700", "--fpp-hold-50"), ("--fpp-amber-text", "--fpp-warn-50"),
        ("--fph-basic-700", "--fph-basic-50"), ("--fph-pre-700", "--fph-pre-50"), ("--fpc-pre-700", "--fpc-pre-50"),  # 옛 결정 둘(답 52)
        ("--fpp-taken-700", "--fpp-taken-10"),
    )
    for fg, bg in pairs:
        assert contrast_ratio(hex_rgb(tok[fg]), hex_rgb(tok[bg])) >= 4.5, (fg, bg)
    for bg in ("--fph-release-700", "--fpc-ok-dark", "--fph-done-800"):  # 흰 글 칸 · 단추(맡기 취소 · PC 공정 칸 완료 · 기본 단추)
        assert contrast_ratio((255, 255, 255), hex_rgb(tok[bg])) >= 4.5, bg
    assert contrast_ratio(hex_rgb(tok["--fph-old-line"]), hex_rgb(tok["--fph-old-50"])) >= 3  # 아침 칩 테두리
    for k in ("--fph-need-50", "--fph-done-50", "--fph-hold-50", "--fph-note-50", "--fph-old-50", "--fph-warn-50", "--fpc-hold-50"):
        r, g, b = hex_rgb(tok[k])
        assert colorsys.rgb_to_hls(r / 255, g / 255, b / 255)[2] >= 0.3, k  # 무채색 상태 바탕 금지(D52)


def test_d12_pc_날짜_탭_띠_12px_글은_13_14px() -> None:
    """PC 날짜 띠의 작은 글은 13px 아래로 줄이지 않고 태블릿보다 크다. 태블릿 규칙(home.css)은 그대로 두고 PC 응답에서만 싣는 pc.css 가 키운다."""
    for sel in (".fph-strip__h small", ".fph-sd__n small", ".fph-sf small", ".fph-sd__d small"):
        pc, tablet = value("pc.css", f".foms-prod-home.is-pc {sel}", "font-size"), value("home.css", sel, "font-size")
        assert scales(pc) and scales(tablet), sel
        assert px(pc) >= 13 and px(pc) > px(tablet), (sel, pc, tablet)
    # 날 줄 — 날짜 · 막대 · 숫자 세 칸. 옆 칸은 글자 크기를 따라가고 막대가 남는 폭을 받는다.
    # '내 공정' 띠 → 날짜 탭 띠 → PC 띠 차례로 글이 길고 커지니 옆 칸도 앞의 띠보다 좁지 않다
    side = []
    for name, sel, wide in (
        ("home.css", ".fph-sd", ""),
        ("home.css", "[data-foms-home-date] .fph-sd", "@media (min-width: 992px)"),
        ("pc.css", ".foms-prod-home.is-pc .fph-sd", "@media (min-width: 992px)"),
    ):
        cols = re.fullmatch(r"(calc\(.+?\)\)) minmax\(0, 1fr\) (calc\(.+?\)\))", value(name, sel, "grid-template-columns", within=wide) or "")
        assert cols and all(map(scales, cols.groups())), (name, sel)
        side.append([px(col) for col in cols.groups()])
    assert all(wider >= narrow for before, after in zip(side, side[1:]) for narrow, wider in zip(before, after)), side
    assert px(value("home.css", ".fph-sd", "min-height")) >= 44  # 손으로 누르는 칸
    # PC 첫 화면과 작업 시트가 저마다 필요한 꾸밈 파일을 모두 부른다
    for page, names in (("partials/home_styles.html", ("home", "parts", "pc")), ("sheet.html", ("sheet", "pc"))):
        called = asset_calls((ROOT / "templates/production" / page).read_text(encoding="utf-8"))
        assert {f"css/contexts/production/{name}.css" for name in names} <= set(called), page
