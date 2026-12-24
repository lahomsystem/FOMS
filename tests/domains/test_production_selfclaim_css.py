"""파트 맡기 고침 P1 — CSS 계약(설계서 docs/specs/2026-11-23-production-self-claim-and-factory2_SPEC.md §8-9 · §10 · §14).

새 칸 · 새 클래스에만 걸리는 규칙을 못 박는다(지금 화면은 새 클래스를 안 내보내 그대로 — 전 · 후 그림은 스크래치패드 p1).
- 같아야 하는 색 짝 · 상태 색 짝(ΔE2000 ≥ 10 정상 · ≥ 6 녹색맹 · 적색맹 흉내) · 글 대비 ≥ 4.5 · 무채색 상태 없음.
- 날짜 줄 칸 아래 이름: 어느 폭에서나 보임 · 네 칸 폭이 같음 · 글자 크기 손잡이를 따라감.
- PC 칸 둘째 줄 · 작업 시트 새 글 · 확인 창 새 톤.
- 옮기지 말 것(M6): content-visibility: visible · !important · 창 안 토큰. 남의 공장 줄은 점선.
"""
from __future__ import annotations

import colorsys
import re
from itertools import combinations
from pathlib import Path

from tests.support.color_contrast import contrast_ratio, hex_rgb, pair_distances
from tests.support.production_css import color, mentions, px, rules, rules_for, scales, tokens, value

ROOT = Path(__file__).resolve().parents[2]
CSS_DIR = ROOT / "static/css/contexts/production"
FILES = ("home.css", "parts.css", "pc.css", "sheet.css")
PHONE_WIDTH = "max-width: 991.98px"


def _css(name: str) -> str:
    return (CSS_DIR / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def _rule(css: str, selector: str) -> str:
    """선택자 목록(쉼표로 나눔)에 selector 가 그대로 들어 있는 규칙 몸통 — 모두 이어 붙인 것(주석은 지우고 본다)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found = [m.group(2) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)
             if selector in [x.strip() for x in m.group(1).split(",")]]
    assert found, selector
    return "\n".join(found)


def test_새_토큰_값() -> None:
    """색 값은 토큰 자리에 한 번만 적는다 — 여기서는 같아야 하는 짝과 뜻만 본다. 상태 색의 갈래(보류 = 도면 고치는 중 = 주황 하나 …)와
    사장님 답 52 의 노랑은 ``test_production_status_palette_g6.py`` 의 ``FAMILY`` 표가, 구별 · 대비는 아래 두 시험이 지킨다."""
    tok = tokens(*FILES)
    for a, b in (("--fph-revise-300", "--fph-hold-300"), ("--fph-note-700", "--fph-hold-700"), ("--fph-taken-10", "--fph-brand-50"),
                 ("--fph-holder", "--fph-brand-dark"), ("--fph-holder-done", "--fph-dw-ok"), ("--fph-release-700", "--fph-holder-none"),
                 ("--fph-old-700", "--fpc-old-700"), ("--fpc-warn-ink", "--fph-holder-none"),  # 첫 화면 · PC 가 같은 색
                 ("--fpp-taken-10", "--fph-taken-10"), ("--fpp-taken-50", "--fph-taken-50"), ("--fpp-taken-700", "--fph-taken-700"),
                 ("--fpp-ok-dark", "--fph-dw-ok"), ("--fpp-warn-soft", "--fpc-warn-soft")):  # 작업 시트도 같은 색
        assert tok[a].lower() == tok[b].lower(), (a, b)
    # 칸 폭은 글자 크기 손잡이를 따라가고, 네 칸 아래 이름이 세 글자까지 말줄임 없이 들어간다
    step = value("home.css", ".foms-prod-home", "--fph-step-w")
    assert scales(step) and px(step) >= 3 * px(value("home.css", ".fph-dr__hd", "font-size"))


def test_상태_색_짝은_정상_10_색약_6_이상이고_무채색이_없다() -> None:
    """같은 단추 자리(카드 actbox)에 서는 상태 바탕 — G6(2026-11-29) 뒤 여섯: 작업 중(내 담당 = 남의 담당) · 완료 · 기본(하늘 그대로) ·
    막힘(보류 = 도면 고치는 중) · 남은 장(노랑 그대로 — 답 52) + 흰 단추([내가 엣지] = 미정). 같은 상태는 같은 값, 다른 상태 짝은 정상 10 · 색약 6 이상.
    어제부터 칩(아침 칩)은 설계서 §8-9 짝(남의 담당 · 내 담당)만 — 보류 · 완료와는 같은 자리에 안 선다."""
    tok = tokens("home.css", "parts.css")
    for a, b in (("--fph-need-50", "--fph-taken-50"), ("--fph-hold-50", "--fph-revise-50")):
        assert tok[a] == tok[b], (a, b)
    slot = {k: hex_rgb(tok[k]) for k in ("--fph-need-50", "--fph-done-50", "--fph-basic-50", "--fph-hold-50", "--fph-pre-50", "--fph-surface")}
    for a, b in combinations(slot, 2):
        normal, deu, pro = pair_distances(slot[a], slot[b])
        assert normal >= 10 and deu >= 6 and pro >= 6, (a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    for other in ("--fph-taken-50", "--fph-need-50"):
        normal, deu, pro = pair_distances(hex_rgb(tok["--fph-old-50"]), hex_rgb(tok[other]))
        assert normal >= 10 and deu >= 6 and pro >= 6, ("--fph-old-50", other)
    # 창 실행 단추: 맡기 취소(미정 호박) ↔ 맡기 · 대신 완료(관리자 고르기 한 줄). 담당 바꾸기(--fph-taken-700)는 작업 중 남색이라 맡기와 같은 갈래(G6)
    run = {k: hex_rgb(tok[k]) for k in ("--fph-release-700", "--fph-brand-dark", "--fph-done-700")}
    for a, b in combinations(run, 2):
        normal, deu, pro = pair_distances(run[a], run[b])
        assert normal >= 10 and deu >= 6 and pro >= 6, (a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    # 무채색 상태 금지(D52) — 새 바탕은 모두 채도 0.3 이상
    for k in ("--fph-hold-50", "--fph-revise-50", "--fph-pre-50", "--fph-old-50", "--fph-note-50", "--fph-taken-10", "--fph-taken-100"):
        r, g, b = hex_rgb(tok[k])
        assert colorsys.rgb_to_hls(r / 255, g / 255, b / 255)[2] >= 0.3, k


def test_새_글_대비는_4_5_이상() -> None:
    tok = tokens("home.css", "parts.css", "pc.css", "sheet.css")
    white = "#ffffff"
    pairs = [
        ("--fph-hold-700", "--fph-hold-50"), ("--fph-revise-700", "--fph-revise-50"), ("--fph-pre-700", "--fph-pre-50"),
        ("--fph-old-700", "--fph-old-50"), ("--fph-old-700", "--fph-hold-50"),  # 아침 칩 · 누른 칩
        ("--fph-note-700", "--fph-note-50"),  # 까닭 말풍선
        ("--fph-taken-700", "--fph-taken-50"), ("--fph-taken-700", "--fph-taken-100"),  # 남의 담당 칸 · 누른 칸
        ("--fph-taken-700", "--fph-taken-10"), ("--fph-dw-late", "--fph-danger-50"),  # 창 '지금' 줄 · 진 경합 상자
        ("--fph-done-800", "--fph-done-50"),  # 손 체크 칸 '작업 시트'
        ("--fpc-text2", "--fpc-brand-50"), ("--fpc-old-700", "--fpc-brand-50"),  # PC '지금' 칸 미정 · 밤 넘김
        ("--fpp-amber-text", "--fpp-warn-50"), ("--fpp-taken-700", "--fpp-taken-10"), ("--fpp-text", "--fpp-taken-10"),
    ]
    for fg, bg in pairs:
        assert contrast_ratio(hex_rgb(tok[fg]), hex_rgb(tok[bg])) >= 4.5, (fg, bg)
    on_white = ["--fph-holder", "--fph-holder-done", "--fph-holder-none", "--fph-old-700", "--fph-why", "--fph-need-700",
                "--fph-taken-700", "--fph-dw-late", "--fpc-old-700", "--fpp-ok-dark", "--fpp-text2", "--fpp-amber-text"]
    for fg in on_white:
        assert contrast_ratio(hex_rgb(tok[fg]), hex_rgb(white)) >= 4.5, fg
    for bg in ("--fph-release-700", "--fph-taken-700"):  # 흰 글 실행 단추
        assert contrast_ratio(hex_rgb(white), hex_rgb(tok[bg])) >= 4.5, bg
    # 아침 칩 테두리는 칩 바탕 · 판 바탕에서 3:1 이상(경계)
    for bg in ("--fph-old-50", "--fph-bg", "--fph-surface"):
        assert contrast_ratio(hex_rgb(tok["--fph-old-line"]), hex_rgb(tok[bg])) >= 3, bg


def test_날짜_줄_칸_아래_이름_늘_보임() -> None:
    """UI 평가 G7 · G8(사장님 2026-11-29 "네모 아래에 사람 이름") — 칸 아래 이름이 어느 폭에서나 보인다.
    색 넷(일하는 중 · 끝 · 미정 · 어제부터)은 흰 줄 위에서 읽히고 색약인 사람도 서로 가른다."""
    home, cell, name = "home.css", ".fph-dr__steps.has-hd .fph-dr__st", ".fph-dr__hd"
    # 칸 폭 = 네 칸 같게, 판 머리의 공정 이름과 열이 맞는다(R6 · 답 65). 칸은 줄지 않고 넘치면 다음 줄로 간다
    assert value(home, cell, "width") == value(home, ".fph-pane__sl span", "width") == "var(--fph-step-w)"
    assert value(home, cell, "flex-shrink") == "0" and value(home, ".fph-dr__steps.has-hd", "flex-wrap") == "wrap"
    size = value(home, name, "font-size")
    assert scales(size) and px(size) >= 13
    assert value(home, ".fph-dr .fph-dr__sg small.is-miss", "font-size") == size  # 공정 이름 자리의 '미정'과 같은 크기
    assert value(home, name, "white-space") == "nowrap" and value(home, name, "max-width") == "100%"
    assert (value(home, f"{name} b", "overflow"), value(home, f"{name} b", "text-overflow")) == ("hidden", "ellipsis")  # 이름만 말줄임
    assert value(home, f"{name} span", "flex-shrink") == "0"  # 꼬리(' 외 n' · ' 바뀜')는 안 줄임
    tok = tokens(home)
    ink = {kind: color(home, name + kind) for kind in ("", ".is-done", ".is-none", ".is-old")}
    assert ink == {"": tok["--fph-holder"], ".is-done": tok["--fph-holder-done"], ".is-none": tok["--fph-holder-none"],
                   ".is-old": tok["--fph-old-700"]}
    for a, b in combinations(ink, 2):
        normal, deu, pro = pair_distances(hex_rgb(ink[a]), hex_rgb(ink[b]))
        assert normal >= 10 and deu >= 6 and pro >= 6, (a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    assert all(contrast_ratio(hex_rgb(rgb), hex_rgb(tok["--fph-surface"])) >= 4.5 for rgb in ink.values()), ink


def test_칸_아래_이름은_어느_폭에서도_숨기지_않고_자리표시_키는_두_줄_꼴이_더_크다() -> None:
    home = "home.css"
    narrow = [rule for rule in rules(home) if rule.within and rule.within[-1].startswith("@container fph-pane (max-width")]
    assert {rule.within[0] for rule in narrow} == {"@media (min-width: 992px)", "@media (max-width: 991.98px)"}
    for rule in narrow + mentions(home, "fph-dr__hd") + mentions(home, "has-hd"):  # 두 줄로 접히는 좁은 판은 무엇이든 자리만 바꾼다
        assert rule.props.get("display") != "none" and rule.props.get("visibility") != "hidden", rule
    usual = px(value(home, ".fph-dr__hd", "font-size"))
    for rule in mentions(home, "fph-dr__hd"):  # 글자를 평소보다 줄이지도 않는다
        assert px(rule.props.get("font-size", f"{usual}px")) >= usual, rule
    # 자리표시 키(F2) — 아직 안 그린 줄의 어림 키. 두 줄로 접히는 좁은 판과 폰이 한 줄 꼴보다 크다
    guess = [(rule.within, rule.props["contain-intrinsic-size"]) for rule in rules_for(home, ".fph-dr")
             if "contain-intrinsic-size" in rule.props]
    assert all(size.startswith("auto ") and scales(size) for _, size in guess), guess
    one = px(value(home, ".fph-dr", "contain-intrinsic-size"))
    folded = {("폰" if PHONE_WIDTH in within[0] else "좁은 판"): px(size) for within, size in guess if within}
    assert set(folded) == {"폰", "좁은 판"} and min(folded.values()) >= 1.5 * one, (one, folded)


def test_카드_새_칸() -> None:
    parts = _css("parts.css")
    # 막힌 칸 셋 — 바탕 · 테두리 · 글 토큰, hover 되돌림(F5)
    for kind in ("hold", "revise", "pre"):
        rule = _rule(parts, f".fph-wi.pp-st-{kind}")
        for prop in (f"background: var(--fph-{kind}-50)", f"border-color: var(--fph-{kind}-300)", f"color: var(--fph-{kind}-700)"):
            assert prop in rule, (kind, prop)
        assert f"color: var(--fph-{kind}-700)" in _rule(parts, f".fph-wi.pp-st-{kind}:hover")
    # 내 담당 한 층 — 짝 끝 단추 56px, 그 밖 끝 단추 72px 그대로
    assert "min-height: 56px" in _rule(parts, ".foms-prod-home .pp-fin.fph-qr__done.is-pair")
    assert "min-height: 72px" in _rule(parts, ".foms-prod-home .pp-fin.fph-qr__done")
    # 이름 줄 링크 — 밑줄은 이름만, 누름 칸은 ::after
    assert "text-decoration: none" in _rule(parts, ".pp-sheetlink") and 'content: ""' in _rule(parts, ".pp-sheetlink::after")
    # 까닭 말풍선은 떠 있다(카드 키 그대로, F16)
    assert "position: absolute" in _rule(parts, ".pp-why") and "position: relative" in _rule(parts, ".pp-actbox")
    # 창: 몸 글 · 새 톤 · 진 경합 — .foms-prod-home .pp-modal 아래(0,3,0)
    for sel in (".foms-prod-home .pp-modal .pp-mbody", ".foms-prod-home .pp-modal .pp-al--taken", ".foms-prod-home .pp-modal .pp-al--release",
                ".foms-prod-home .pp-modal .pp-al--now", ".foms-prod-home .pp-modal.is-lost .pp-merr",
                ".foms-prod-home .pp-modal .pp-mgo--taken", ".foms-prod-home .pp-modal .pp-mgo--release", ".foms-prod-home .pp-modal .pp-mchoices"):
        _rule(parts, sel)
    assert "word-break: keep-all" in _rule(parts, ".pp-merr")
    # 실행 단추 색은 둘(2026-11-29 UI 평가 D6) — [시작 취소] 실행 단추도 시작 색(옛 release-700 밤 · 청록 계열은 고르기 칸 흰 단추 글 · 테두리에만)
    assert "background: var(--fph-brand-dark)" in _rule(parts, ".foms-prod-home .pp-modal .pp-mgo--release")
    assert "color: var(--fph-release-700)" in _rule(parts, ".foms-prod-home .pp-modal .pp-mchoices .pp-mgo--release")
    # 아침 칩 · 작은 창
    assert "background: var(--fph-old-50)" in _rule(parts, ".pp-mchip") and "position: absolute" in _rule(parts, ".pp-mpop")
    assert "text-decoration: none" in _rule(parts, ".pp-mpop a")  # Bootstrap 밑줄(F7)
    assert ".pp-card { content-visibility: auto; contain-intrinsic-size: auto 344px; }" in parts


def test_PC_칸_둘째_줄은_has_hd_일_때만_늘_보이고_꼬리는_안_줄인다() -> None:
    pc, line, tok = "pc.css", ".fpc-s__m", tokens("home.css", "pc.css")
    named = f".fpc-steps.has-hd {line}"
    size = value(pc, named, "font-size")
    assert value(pc, named, "display") == "flex" and value(pc, named, "white-space") == "nowrap"
    assert scales(size) and px(size) >= 13  # PC 글자는 13px 아래로 줄이지 않는다
    assert value(pc, f"{line} > b", "text-overflow") == "ellipsis" and value(pc, f"{line} > span", "flex-shrink") == "0"
    miss = color(pc, f".fpc-s {line}.is-none")  # '미정' — 첫 화면과 같은 색이고 '지금' 칸 연보라 위에서도 읽힌다
    assert miss == tok["--fph-holder-none"] and contrast_ratio(hex_rgb(miss), hex_rgb(tok["--fpc-brand-50"])) >= 4.5
    # 이름이 없는 칸은 평소 숨기고 아주 넓을 때만 보인다
    assert value(pc, line, "display") == "none" and value(pc, line, "display", within="@media (min-width: 992px) > @container fpc (min-width: 1500px)") == "block"
    # 칸 키 — 공정 이름과 이름 줄, 두 줄이 다 들어간다
    assert px(value(pc, ".fpc-s", "height")) >= 1.15 * (px(value(pc, ".fpc-s", "font-size")) + px(size))


def test_작업_시트_새_글() -> None:
    sheet = _css("sheet.css")
    note = _rule(sheet, ".foms-prod-page__step small.fpp-note")
    assert "font-size: calc(15px * var(--foms-fs, 1))" in note and "white-space: normal" in note
    assert "color: var(--fpp-amber-text)" in _rule(sheet, ".foms-prod-page__step small.fpp-note.is-miss")
    assert "color: var(--fpp-ok-dark)" in _rule(sheet, ".foms-prod-page__step small.fpp-note.is-ok")
    for sel in (".fpp-stepmsg", ".fpp-why", ".fpp-loglink", ".fpp-log li", ".fpp-log li.is-miss"):
        _rule(sheet, sel)
    # 옛 옆 시트(.foms-prod-sheet) 칸 옆 글 규칙은 2026-11-27 옆 시트와 함께 지웠다 — 칸 옆 글 꼴은 이 규칙 하나
    assert ".foms-prod-sheet .foms-prod-page__step small" not in sheet
    sizes = re.findall(r"font-size:\s*([^;}]+)", sheet.split("파트 맡기 고침", 1)[1])
    assert sizes and all(re.fullmatch(r"calc\(\d+px \* var\(--foms-fs, 1\)\)", s.strip()) for s in sizes), sizes


def test_옮기지_말_것() -> None:
    """설계서 §10 M6 — !important 늘리지 않기 · 카드 미루기 끄지 않기 · 창 안에서 토큰 다시 적지 않기.
    화면을 그려서는 볼 수 없는 규칙이라 꾸밈 파일을 바로 읽는다."""
    shouted = [(name, rule.selectors, key) for name in FILES for rule in rules(name) for key, val in rule.props.items() if "!important" in val]
    assert shouted == [("home.css", (".foms-prod-home.is-offline .foms-prod-home__offline[hidden]",), "display")]
    eager = [(name, rule.selectors) for name in FILES for rule in rules(name) if rule.props.get("content-visibility") == "visible"]
    assert eager == [("home.css", (rules_for("home.css", ".fph-dr:nth-of-type(-n+10)")[0].selectors[0],))]  # 앞 10줄만 바로 그린다
    assert not [rule for rule in mentions("parts.css", "pp-modal") if any(key.startswith("--fph-") for key in rule.props)]


def test_쓰는_토큰은_같은_화면에_싣는_파일이_정한다() -> None:
    """정하지 않은 토큰을 대신 값 없이 쓰면 그 줄이 통째로 버려져 색 · 크기가 소리 없이 사라진다."""
    chip = "../../components/foms-factory-chip.css"
    sheets = [*sorted(path.name for path in CSS_DIR.glob("*.css")), chip]
    every = [(name, key, val) for name in sheets for rule in rules(name) for key, val in rule.props.items()]
    home_page = "".join((ROOT / "templates/production/partials" / part).read_text(encoding="utf-8") for part in ("home_styles.html", "home_body.html"))
    first = {name for name in sheets if f"/{Path(name).name}'" in home_page}  # 첫 화면이 함께 싣는 파일. 나머지(작업 시트 · 자재 화면)는 저마다 제 토큰만 쓴다
    assert {"home.css", "parts.css", "pc.css", chip} <= first and "sheet.css" not in first
    measured = {token for script in (ROOT / "static/js/production").glob("*.js")  # 화면이 재서 넣어 주는 값
                for token in re.findall(r"setProperty\('(--[\w-]+)'", script.read_text(encoding="utf-8"))}
    known = {name: measured | {key for other, key, _ in every if key.startswith("--") and other in (first if name in first else {name})}
             for name in sheets}
    used = [(name, key, token) for name, key, val in every for token in re.findall(r"var\((--[\w-]+)\s*\)", val)]
    assert len(used) > 100 and not [use for use in used if use[2] not in known[use[0]]]


def test_남의_공장_줄은_점선이고_공장_색은_칩_파일_것을_쓴다() -> None:
    """3단계(2공장) — 공장 색은 공장 칩 한 곳에만 있고 생산 꾸밈은 쓰기만 한다(값 · 거리는 test_factory_chip_colors.py)."""
    assert not [(name, key) for name in FILES for rule in rules(name) for key in rule.props if re.match(r"--(f(ph|pc|pp)|foms)-fac", key)]
    for name, sel, prop in (("home.css", ".fph-dr.is-elsewhere", "border"), ("home.css", ".fph-qr.is-elsewhere", "border"),
                            ("home.css", ".fph-pane__g.is-elsewhere", "border-top"), ("parts.css", ".pp-otherg", "border-top")):
        assert "dashed" in value(name, sel, prop), sel
        for no in "12":
            assert value(name, f"{sel}:has(.foms-fac--{no})", f"{prop}-color") == f"var(--foms-fac{no}-line)", (sel, no)
    assert "dashed" in value("parts.css", ".pp-card.is-elsewhere", "border")
    for no in "12":
        assert value("parts.css", f'.pp-card.is-elsewhere[data-factory="{no}"]', "border-color") == f"var(--foms-fac{no}-line)"
    assert value("parts.css", ".fph-wi.pp-elsewhere-note", "background") == "transparent"  # 단추로 보이지 않는 글 한 줄
    for name, sel in (("home.css", ".fph-dr__dw.is-split .fph-fac"), ("pc.css", ".fpc-dw.is-split .fph-fac")):
        assert value(name, sel, "display") == "block", sel  # 섞인 주문은 공장마다 한 줄
    assert value("home.css", ".foms-prod-home__date .fph-fac-now", "font-weight") == "800"
    assert value("sheet.css", ".foms-prod-page__th .fpp-fac", "position") == "absolute"  # 작은 그림 위 구석
