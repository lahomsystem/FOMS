"""파트 맡기 고침 P1 — CSS 계약(설계서 docs/specs/2026-11-23-production-self-claim-and-factory2_SPEC.md §8-9 · §10 · §14).

새 칸 · 새 클래스에만 걸리는 규칙을 못 박는다(지금 화면은 새 클래스를 안 내보내 그대로 — 전 · 후 그림은 스크래치패드 p1).
- 토큰 값 · 상태 색 짝(ΔE2000 ≥ 10 정상 · ≥ 6 녹색맹 · 적색맹 흉내) · 글 대비 ≥ 4.5 · 무채색 상태 없음.
- 날짜 줄 칸 아래 이름: 15px × 배율 · 칸 76px × 배율 · 숨김 셋(폰 · 세로 / 두 줄 꼴 / 한 줄 꼴 문턱 이름 16자).
- PC 칸 둘째 줄 · 작업 시트 새 글 · 확인 창 새 톤.
- 옮기지 말 것(M6): content-visibility: visible · 목업 접두사 · --mk-z · !important · P2 · P3 규칙.
"""
from __future__ import annotations

import colorsys
import re
from itertools import combinations
from pathlib import Path

from tests.support.color_contrast import contrast_ratio, hex_rgb, pair_distances

ROOT = Path(__file__).resolve().parents[2]
CSS_DIR = ROOT / "static/css/contexts/production"
#: 공장 칩(2026-11-24 사장님 "1공장, 2공장 구분이 잘 안 돼")이 네 파일을 모두 다시 올렸다 — home.css 는 2026-11-25 '내 공정' [끝]
#: 확인 창 본문 한 줄(사장님 "도면이 있는 주문만 한 번 묻기")이 한 번 더, 같은 날 '도면 고치는 중' 줄 흐림("보류처럼")이 또 한 번,
#: 날짜 띠 출고일 — 작은 칸 상차 · 희망일 표가 이름 뒤로 줄을 넘기는 has-ship(사장님 2026-11-25)이 또 한 번 올렸다.
#: 2026-11-26 생산 비평 갈래 나(대비 · 색 통일 · 글자 배율 · 치우기)가 네 파일을 모두 한 번 더 올렸다(아래 셋 같이).
#: 같은 날 '내 공정' [끝] 자리 막힘 둘(도면 칸 · 남의 공장)의 꼴이 home.css · parts.css(토큰 옮김) · pc.css 를 또 올렸다.
#: 2026-11-27 지방 상차 표가 '남은 공정' 줄 시공 칸 · 곧 올 것 날 칸 안에 서는 꼴(사장님 "지방은 무조건 상차일 기준")이 home.css 만 올렸다.
#: 2026-11-28 UI 평가 B1(태블릿 · 폰 날짜 줄 늦음 · 빠듯 글 색)이 home.css 만 한 번 더 올렸다.
#: 2026-11-29 UI 평가 G7 · G8(네모 아래 사람 이름) · D4(날짜 칸 체크) · D3(레일 화면 크기 꼴)가 home.css 만 한 번 더 올렸다.
#: 2026-11-29 UI 평가 R6(네 칸 폭 같게 · 머리 공정 이름)이 home.css 만 한 번 더 올렸다.
PIN = "20261207as"  # 12-03 q: 영어 보기 고침 넷(답 264 · 265) · 12-03 sp: 별도 시공 ④ 생산 탭(종류 배지 · '별도 n' 청록) · 12-03 k: 영어 보기 도면 판(위 줄 한 줄 · 글 조각 바꾸기) · 12-03 e: 영어 보기([한 | EN] 단추 · 영어 탭 단위 빼기 · 글 바꾸기) · 12-02 s: 날짜 띠 아래 색 설명 끝 칸 '실측 전'(답 219) · 12-02 r: 작은 칸(제작 완료 · 기다림) 품목 취소 표(답 218) · 12-02 q: 품목 취소 표 '화장대 취소' — 남은 공정 · 찾기 줄 품목 글 앞(답 204) · 12-02 p: 띠 막대 '실측 전'만 있는 날 연한 조각 · PC 날짜 줄 '수정 제작' 표(답 201) · 12-01 nw: 날짜 띠 숫자 칸 62 → 64px(PC 75 — "태블릿 2px · PC 13px 넓히기") · 12-01 ts: 띠 숫자 아래 작은 글 줄임 '상차 1 시공 1 취소 1'("글을 줄여 한 줄로") · 12-01 cx: 날짜 장 맨 아래 '취소' 묶음 · 띠 '취소 N'(사장님 12-01 "가.") · 12-01 sg: 띠 숫자 아래 한 줄 '상차 1 · 시공 1' 꺾기(사장님 12-01) · 12-01 ld: 날짜 띠 숫자 아래 '상차 N'(사장님 12-01) · 12-01 u: 불량 탭 스위치의 탭 줄 --tight(답 141) · 12-01 a: 날짜 줄 '수정 제작' 표(답 108) · 11-29 u: 지방 시공일 장 '시공만' 알림 줄 · s: 같이 작업 꼬리 꺾기(답 80) · q: 날짜 줄 큰 글 "작업 중" 붙임(D6 ⑥)
#: P2(2026-11-23 §4-12 여러 파트 고르기 · 다른 파트 줄 '내 담당')가 parts.css 만 다시 올렸다 — 2026-11-25 D4 [도면 수정 요청] 단추 · 창이
#: 한 번 더, 여러 명 같이 작업 M2(2026-11-25 multi-holder — [같이 작업] 짝 1.4 : 1 · 이름 두 줄 · 사람 고르기)가 또 한 번 올렸다.
PARTS_PIN = "20261203c"  # 12-03 c: 영어 카드 시공일 줄 틈(답 262) · 12-02 f: 긴 색 이름 18px(답 250) · 12-02 e: 엣지 카드 색 이름표(답 220 ~ 227) · 12-01 b: 크게 보기 아래 줄 — [크게] 누른 동안 담당 글 세 줄(답 105) · 12-01 a: 아래 가운데 알림 글도 6초 뒤 숨김(답 97) · 11-29 s: 같이 작업 꼬리 꺾기(답 80) · q: [완료 취소] 옆 이름 다음 줄(D6 ⑥) · 11-29 e: 크게 보기 아래 줄 [크게] · [도면 수정 요청](G9 · G5) · 11-29 b: 완료 글 칸 글만(D5) · 11-29 g: 카드 b(D5) · 아래 줄 e(G9 · G5) · 창 d(D6 · D7 · D8)를 합친 parts.css
#: PC 도면 목록 창(2026-11-24 "PC 에서도 도면별로 체크" · 둘째 · 셋째 판)이 pc.css 만 다시 올렸다(home_styles.html · sheet.html 같은 핀).
#: 2026-11-27 옛 보드 없애기가 [보드 →] 규칙을 지우며 한 번 더 올렸다.
PC_PIN = "20261207as"  # 12-03 p: 영어 보기 PC 위 줄 틈 · 12-02 w: 엣지 창 색 이름표(test_production_pc_edge_color_1202) · 12-02 p
#: 작업 시트 sheet.css(sheet.html — 칸반 본문은 2026-11-27 지움) — 2026-11-24 아래 단추 줄 정렬이 한 번 더 올렸다.
#: 2026-11-27 m: 도면 밀어 넘기기(touch-action) · u: 도면 있는 주문 공정 보기 줄(사장님 "도면이 주, 작업 시트는 보기" — test_production_steps_view_only_1127).
SHEET_PIN = "20261207assheet"  # 12-02 q: 머리 표 '화장대 취소' · '만들 것' 줄 그은 취소 품목(답 204)


def _css(name: str) -> str:
    return (CSS_DIR / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def _tokens(*names: str) -> dict[str, str]:
    """파일들의 --토큰: 값 (var() 는 한 번 풀어 hex 로)."""
    raw: dict[str, str] = {}
    for name in names:
        raw.update(dict(re.findall(r"(--f(?:ph|pc|pp)-[a-z0-9-]+):\s*([^;]+);", _css(name))))
    out = {}
    for k, v in raw.items():
        m = re.fullmatch(r"var\((--[a-z0-9-]+)\)", v.strip())
        out[k] = raw.get(m.group(1), v).strip() if m else v.strip()
    return out


def _rule(css: str, selector: str) -> str:
    """선택자 목록(쉼표로 나눔)에 selector 가 그대로 들어 있는 규칙 몸통 — 모두 이어 붙인 것(주석은 지우고 본다)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found = [m.group(2) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)
             if selector in [x.strip() for x in m.group(1).split(",")]]
    assert found, selector
    return "\n".join(found)


def _block(css: str, head: str) -> str:
    """head 로 시작하는 덩이(@media · @container) 몸통 — 괄호 짝 맞춤. 같은 머리가 여럿이면 이어 붙인다."""
    out = []
    for m in re.finditer(re.escape(head) + r"\s*\{", css):
        depth, i = 1, m.end()
        while depth and i < len(css):
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        out.append(css[m.end():i - 1])
    assert out, head
    return "\n".join(out)


NEW_TOKENS = {
    # 상태 색 줄임(G6 2026-11-29 '상태 넷 + 경고 하나', 사장님 답 52 "옛 결정은 지키고 줄임") — 보류 · 도면 고치는 중 = 막힘 주황 하나,
    # 남은 장 = 노랑 그대로, 남의 담당 = 작업 중 남색, 어제부터 = 경고 빨강, 미정 = 호박 글, 맡기 취소 = 미정으로 돌아감(var() 한 번 풀어 hex).
    "--fph-hold-50": "#fed7aa", "--fph-hold-300": "#fb923c", "--fph-hold-700": "#7c2d12",
    "--fph-revise-50": "#fed7aa", "--fph-revise-300": "#fb923c", "--fph-revise-700": "#7c2d12",
    "--fph-pre-50": "#fef08a", "--fph-pre-300": "#eab308", "--fph-pre-700": "#805a36",  # 글만 11-29(막힘 글과 색약 거리)
    "--fph-taken-10": "#f3f4ff", "--fph-taken-100": "#e8ebff", "--fph-note-50": "#fff7ed", "--fph-note-700": "#7c2d12",
    "--fph-old-line": "#ef4444", "--fph-release-700": "#68550d",
    # home.css — 어제부터 · 칸 아래 이름
    "--fph-old-50": "#fef2f2", "--fph-old-300": "#fca5a5", "--fph-old-700": "#b91c1c",
    "--fph-holder": "#4a55b8", "--fph-holder-done": "#047857", "--fph-holder-none": "#68550d",
    # pc.css · sheet.css — 같은 값, 자기 접두사
    "--fpc-old-700": "#b91c1c",
    "--fpp-ok-dark": "#047857", "--fpp-warn-soft": "#fcd34d", "--fpp-taken-10": "#f3f4ff", "--fpp-taken-50": "#c5c9ff",
    "--fpp-taken-700": "#3a4490",
}


def test_새_토큰_값() -> None:
    tok = _tokens("home.css", "parts.css", "pc.css", "sheet.css")
    assert {k: tok.get(k) for k in NEW_TOKENS} == NEW_TOKENS
    # 있는 색과 같은 값은 토큰을 가리킨다(설계서 §10 '새 토큰')
    parts, home = _css("parts.css"), _css("home.css")
    assert "--fph-release-700: var(--fph-holder-none);" in parts
    for line in ("--fph-holder: var(--fph-brand-dark);", "--fph-holder-done: var(--fph-dw-ok);", "--fph-holder-none: #68550d;",
                 "--fph-step-w: calc(48px * var(--foms-fs, 1));"):  # 11-29 R6 열 맞춤 — 한 칸 폭(옛 76 = 칸 넓힘 끝)
        assert line in home, line
    # 3단계(2공장): 공장 색은 생산 CSS 에 두지 않는다 — 공장 칩 한 곳(components/foms-factory-chip.css)의 --foms-fac1-* · --foms-fac2-* 를
    # 쓰기만 한다(2026-11-24 식별성 — 옛 2공장 청록 토큰 넷은 '완료' 초록과 가까워 뺐다). 값 · 거리는 test_factory_chip_colors.py.
    for name in ("home.css", "parts.css", "pc.css", "sheet.css"):
        code = _css(name)
        assert not re.search(r"--f(?:ph|pc|pp)-fac[\w-]*\s*:", code) and not re.search(r"--foms-fac[\w-]*\s*:", code), name
    assert "var(--foms-fac2-line)" in home and "var(--foms-fac1-line)" in home and "var(--foms-fac2-line)" in parts


def test_상태_색_짝은_정상_10_색약_6_이상이고_무채색이_없다() -> None:
    """같은 단추 자리(카드 actbox)에 서는 상태 바탕 — G6(2026-11-29) 뒤 여섯: 작업 중(내 담당 = 남의 담당) · 완료 · 기본(하늘 그대로) ·
    막힘(보류 = 도면 고치는 중) · 남은 장(노랑 그대로 — 답 52) + 흰 단추([내가 엣지] = 미정). 같은 상태는 같은 값, 다른 상태 짝은 정상 10 · 색약 6 이상.
    어제부터 칩(아침 칩)은 설계서 §8-9 짝(남의 담당 · 내 담당)만 — 보류 · 완료와는 같은 자리에 안 선다."""
    tok = _tokens("home.css", "parts.css")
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
    tok = _tokens("home.css", "parts.css", "pc.css", "sheet.css")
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
    """UI 평가 G7 · G8(사장님 2026-11-29 "네모 아래에 사람 이름") — 칸 아래 이름이 12px 공정 이름 자리에 서고 어느 폭에서나 보인다.
    옛 숨김 셋(폰 · 세로 / 한 줄 꼴 문턱 아래 / 그 대신 줄 끝 이름 한 줄 .fph-dr__hl)은 없다."""
    home = _css("home.css")
    # 칸 폭 = 네 칸 같게(R6 열 맞춤 · 답 65 — 옛 '칸 넓힘' 34 ~ 76px), 넓은 화면 한 줄 꼴은 칸이 줄지 않는다
    assert ".fph-dr__steps.has-hd .fph-dr__st { flex-shrink: 0; width: var(--fph-step-w); }" in home
    assert ".fph-dr__steps.has-hd { flex-wrap: wrap; }" in home
    hd = _rule(home, ".fph-dr__hd")
    assert "font-size: calc(15px * var(--foms-fs, 1))" in hd and "white-space: nowrap" in hd and "max-width: 100%" in hd
    assert "overflow: hidden; text-overflow: ellipsis" in _rule(home, ".fph-dr__hd b")  # 이름만 말줄임(76px × 배율 넘는 이름)
    assert "flex-shrink: 0" in _rule(home, ".fph-dr__hd span")  # 꼬리(' 외 n' · ' 바뀜')는 안 줄임
    assert "color: var(--fph-holder-done)" in _rule(home, ".fph-dr__hd.is-done")
    assert "color: var(--fph-holder-none)" in _rule(home, ".fph-dr__hd.is-none")
    assert "color: var(--fph-old-700)" in _rule(home, ".fph-dr__hd.is-old")
    assert "font-size: calc(15px * var(--foms-fs, 1))" in _rule(home, ".fph-dr .fph-dr__sg small.is-miss")
    # 어디서도 숨기지 않는다 — 폰 · 세로 덩이 · 한 줄 꼴 문턱 덩이 · 따로 있던 이름 줄 모두 없음
    assert ".fph-dr__hd { display: none; }" not in home
    assert "calc(190px + 4 * 4.75rem + 26.75rem" not in home
    plain = re.sub(r"/\*.*?\*/", "", home, flags=re.S)  # 주석의 옛 이름은 빼고 본다
    assert "fph-dr__hl" not in plain and ".fph-hl" not in plain
    wide = _block(home, "@media (min-width: 992px)")
    two = _block(wide, "@container fph-pane (max-width: calc(196px + 4 * max(34px, 1.5rem) + 21.75rem - 0.02px))")  # 두 줄 꼴 문턱(도면 칸 108px)
    phone = _block(home, "@media (max-width: 991.98px)")
    assert "display: none" not in two  # 두 줄 꼴 덩이는 자리만 바꾼다(11-14 규칙)
    # 폰 덩이는 이름을 숨기지 않는다 — 글자를 키운 폰에서 공정 칸을 줄 폭 전체로 펴는 덩이(11-29 크게 본 화면, 자리만 바꿈)는 빼고 본다
    wide_steps = _block(phone, "@container fph-pane (max-width: calc(138px + 9.4rem))")
    assert "display" not in wide_steps and "font-size" not in wide_steps
    phone = phone.replace(wide_steps, "")
    assert "fph-dr__hd" not in phone  # 이름 숨김 없음(폰 has-hd 덩이는 네 칸을 똑같이 나누는 자리 규칙뿐 — R6)
    assert "display: none" not in "".join(m.group(0) for m in re.finditer(r"[^{}]*has-hd[^{}]*\{[^}]*\}", phone))
    # 자리표시 키(F2): 한 줄 꼴 84 · 두 줄 꼴 · 폰 140(× 배율)
    assert "contain-intrinsic-size: auto calc(84px * var(--foms-fs, 1));" in _rule(home, ".fph-dr")
    assert "contain-intrinsic-size: auto calc(140px * var(--foms-fs, 1))" in two and "contain-intrinsic-size: auto calc(140px * var(--foms-fs, 1))" in phone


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
    pc = _css("pc.css")
    m = _rule(pc, ".fpc-steps.has-hd .fpc-s__m")
    assert "display: flex" in m and "font-size: calc(14px * var(--foms-fs, 1))" in m and "white-space: nowrap" in m  # 13 → 14px(UI 평가 D5)
    assert "text-overflow: ellipsis" in _rule(pc, ".fpc-s__m > b") and "flex-shrink: 0" in _rule(pc, ".fpc-s__m > span")
    assert "color: var(--fpc-warn-ink)" in _rule(pc, ".fpc-s .fpc-s__m.is-none")  # F9 → G6: '미정' = 호박 글(지금 칸 연보라 위 7.93)
    # 지금 칸 글은 그대로 — 평소 숨김, 아주 넓을 때만(1,500px)
    assert ".fpc-s__m { display: none;" in pc and ".fpc-s__m { display: block; }" in pc
    assert ".fpc-s { height: 56px;" in pc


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
    """설계서 §10 M6 — 목업 그림틀 · 미루기 끄기 · 목업 접두사 · !important · 창 토큰 다시 적기, 그리고 P2 · P3 규칙."""
    files = {n: _css(n) for n in ("home.css", "parts.css", "pc.css", "sheet.css")}
    for name, css in files.items():
        code = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        # !important 는 늘리지 않는다(home.css 의 1곳은 전부터 있던 것)
        assert code.count("!important") == {"home.css": 1}.get(name, 0), name
        assert not re.search(r"\.v[23]-|--mk-z|\.fz\b|\.fz[12]\b", code), name
        # 3단계 ⑤(2공장 생산 화면)가 쓰는 이름은 제 파일에만 — 목업 이름(.pp-partpick)은 어디에도 없다
        p3_home = {"home.css": (".is-elsewhere", ".is-split", ".fph-fac-now"), "parts.css": (".is-elsewhere", ".pp-elsewhere-note",
                   ".pp-otherg", ".pp-parts--fac"), "pc.css": (".is-split", ".is-elsewhere"), "sheet.css": (".fpp-fac",)}  # pc.css .is-elsewhere = '내 공정' [끝] 자리 남의 공장 막힘(2026-11-26)
        for p3 in (".fph-fac", ".is-elsewhere", ".pp-elsewhere-note", ".pp-otherg", ".pp-partpick", ".pp-parts--fac", ".is-split"):
            allowed = any(p3 in owned for owned in p3_home[name]) or (p3 == ".fph-fac" and name != "sheet.css")
            assert allowed or p3 not in code, (name, p3)
        for owned in p3_home[name]:
            assert owned in code, (name, owned)
        for old in (".pp-st-wait", ".pp-fin2", ".pp-facs", ".pp-mgo--free", ".pp-al--free", "is-otherfac"):
            assert old not in code, (name, old)
    parts_code = re.sub(r"/\*.*?\*/", "", files["parts.css"], flags=re.S)
    assert "content-visibility: visible" not in parts_code  # 카드 미루기는 그대로(11-14)
    assert ".fph-dr:nth-of-type(-n+10) { content-visibility: visible; }" in files["home.css"]  # 있던 앞 10줄 규칙만
    assert files["home.css"].count("content-visibility: visible") == 1
    # 창 안에서 토큰을 다시 적지 않는다(실앱 창은 .foms-prod-home 안)
    assert not re.search(r"\.pp-modal[^{]*\{[^}]*--fph-[a-z0-9-]+\s*:", parts_code)


def test_네_파일_핀() -> None:
    styles = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
    for name, pin in (("home.css", PIN), ("parts.css", PARTS_PIN), ("pc.css", PC_PIN)):
        assert f"production/{name}') }}}}?v={pin}" in styles, name
    for rel in ("templates/production/sheet.html",):
        assert f"production/sheet.css') }}}}?v={SHEET_PIN}" in (ROOT / rel).read_text(encoding="utf-8"), rel
    assert f"production/pc.css') }}}}?v={PC_PIN}" in (ROOT / "templates/production/sheet.html").read_text(encoding="utf-8")
