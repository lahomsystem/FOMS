"""엣지 카드 긴 색 이름은 글자를 조금 작게(사장님 2026-12-02 답 250, 글자 그대로 "긴 이름은 글자를 조금 작게").

질문 창 설명: "운영 엣지 판을 보니, 색 이름이 18자로 긴 장이 한 장 있어 그 이름표만 두 줄이 됐고, 그 때문에 그 판 카드 17장이 모두
27px씩 높아졌습니다(396 → 423px)." → "한 줄에 안 들어가는 이름만 22px 대신 18px 로 적어 한 줄에 넣습니다(그래도 안 들어가면 두 줄)."

판정 = 서버 어림 + 화면 견주기(JS 없음 — 깜빡임 0):
- 서버(``part_color.label_em``)는 이름표 글 폭을 22px 글자 기준 em 으로 어림한다(Pretendard 800 · 글자 사이 -0.01em 실측 표 —
  한글 · 영문 큰/작은 글자 · 숫자 · 빈칸 · 기호를 가른다, 잰 값보다 조금 넉넉하게 = 경계에서 18px 쪽). 네 색처럼 짧은 이름(5em 이하)은
  표시 없음 — 이름표 바이트 그대로. 긴 이름은 ``data-pp-cw="<올림 em>"``(24 에서 멈춤).
- 화면(parts.css)은 그 값과 이름표의 실제 폭을 컨테이너 조건으로 견준다(이름표 = 컨테이너, 그 글자 크기 22px × 배율 → 조건의 1em =
  22px 글자 한 자 — 화면 폭 · 글자 크기 · 판 칸 수 · "같은 색 N장" 유무를 그대로 따른다). 22px 로 한 줄에 들어가면 22px, 아니면 18px.
  새 글자 크기 줄은 이 파일 꼴 그대로 calc(Npx * var(--foms-fs, 1)). 18px 로도 안 들어가면 지금처럼 낱말에서 꺾는다(두 줄 — 자르지 않음).
  "같은 색 N장" 글은 화면 JS(parts-fresh)가 켜고 끄는데 CSS(:has)가 그대로 따라간다.
- 굵기 · 빨간 글 규칙 · 18px 줄 키(이름표 최소 키 22px × 1.25)는 그대로. 엣지 날짜 판 · '내 공정' · '작업 중' 탭 · 남의 공장 카드가 같은
  조각(pp_color). PC 도면 목록 창 이름표(pc.css)는 그대로.

되돌리면 실패: 긴 이름 표시가 없음 · 짧은 이름 바이트가 바뀜 · 어림이 잰 값보다 작음 · CSS 견주기 · 값 표가 빠짐.
잰 값(로컬 준비물 서버, 1280×800 태블릿 · 글자 100%, 고치기 전): 18자 한글 이름 하나 → 그 판 카드 396 → 423px(운영과 같음),
"같은 색 2장"이 붙은 18자 → 446px, 13자 + "같은 색 2장" → 418px. 이름은 모두 지어낸 값.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from foms.services.production.part_color import LABEL_EM_CAP, LABEL_EM_FROM, card_color, label_em, shrink_mark
from tests.domains.test_production_edge_color_1202 import DAY, _seed
from tests.domains.test_production_edge_label_more_1202 import _second
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_flow_screen import HOME, HOME_CREW, _page
from tests.support.production_part_claim_seed import HOME_MINE, login, make_user, mark

ROOT = Path(__file__).resolve().parents[2]
L18 = "도어 스톤그레이 몸통 샌드 그레이"
#: Playwright 실측(로컬 준비물 서버 · 1280 태블릿 엣지 카드 이름표 안 · Pretendard Variable 800 · 22px · 글자 사이 -0.22px), em.
MEASURED = {
    "클린 화이트": 4.487, "스톤 그레이 무광 PET": 8.472, L18: 12.818, "바탕 포그그레이, 홈바 티크 우드": 12.246,
    "도어 다크 월넛 무늬목, 몸통 포그 그레이 무광": 17.217, "LX 하우시스 PET 무광 스톤 그레이 도어 유광": 17.405,
    "포그 그레이 · 내추럴 오크 무늬목 유광": 14.495,
}


def _css() -> str:
    return re.sub(r"/\*.*?\*/", "", (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8"), flags=re.S)


# --------------------------------------------------------------------------- #
# 서버 어림
# --------------------------------------------------------------------------- #
def test_글_폭_어림은_한글_영문_숫자_빈칸을_가르고_잰_값보다_조금_넉넉하다() -> None:
    for text, real in MEASURED.items():
        est = label_em(text)
        assert real <= est <= real * 1.06, (text, real, est)  # 작게 어림하면 안 들어가는 이름이 22px 로 남는다(두 줄)
    assert label_em("가나다") == 3 * label_em("가") and label_em("가 나") > label_em("가나")  # 한글 한 자 폭 같음 · 빈칸 더함
    assert label_em("ill") < label_em("MWM") and label_em("1234") < label_em("가나다라")  # 좁은 · 넓은 영문 · 숫자 가름
    assert label_em("") == 0


def test_긴_이름만_표시_네_색과_짧은_이름은_없음() -> None:
    for text in ("화이트", "클린 화이트", "포그그레이", "포그 그레이", "샌드 그레이", "메이플", "아이보리", "오크 내추럴", ""):
        assert shrink_mark(text) == 0, text  # 바이트 그대로
    assert shrink_mark("스톤 그레이 무광 PET") == math.ceil(label_em("스톤 그레이 무광 PET")) == 9
    assert shrink_mark(L18) == 13 and shrink_mark("바탕 포그그레이, 홈바 티크 우드") == 13
    assert shrink_mark("가" * 60) == LABEL_EM_CAP == 24 and LABEL_EM_FROM == 5


def test_카드_자료에_표시_색이_둘이면_이은_글로() -> None:
    two = card_color({"items": [{"product_name": "장", "color": "포그 그레이"}, {"product_name": "대", "color": "내추럴 오크 무늬목 유광"}]},
                     {"key": "a.png", "item_uids": ["idx:0", "idx:1"]}, "", "edge")
    assert two["text"] == "포그 그레이 · 내추럴 오크 무늬목 유광" and two["cw"] == shrink_mark(two["text"]) == 15
    short = card_color({"items": [{"product_name": "장", "color": "화이트"}]}, {"key": "b.png", "item_uids": ["idx:0"]}, "", "edge")
    assert short["cw"] == 0
    assert card_color({"items": []}, {"key": "c.png"}, "", "edge")["cw"] == 0  # 색 모름 = 안내 글(표시 없음)
    assert card_color({"items": []}, {"key": "c.png"}, L18, "cut") is not None  # 재단도 이름표(2026-12-10)
    assert card_color({"items": []}, {"key": "c.png"}, L18, "assemble") is None  # 조립 · 검수는 이름표 없음
    assert card_color({"items": []}, {"key": "c.png"}, L18, "inspect") is None


# --------------------------------------------------------------------------- #
# 화면 HTML — 긴 이름만 표시, 짧은 이름 바이트 그대로, 네 곳 모두
# --------------------------------------------------------------------------- #
def _long_seed():
    return {"long": _seed("긴이름", [[0]], [L18]), "w1": _seed("하양하나", [[0]], ["화이트"]), "w2": _seed("하양둘", [[0]], ["화이트"]),
            "clean": _seed("맑음", [[0]], ["클린 화이트"]), "none": _seed("모름", [[0]], [""])}


def test_엣지_판_긴_이름만_표시_짧은_이름_바이트_그대로(client, cohort) -> None:
    edge = make_user("박엣지", part="edge")
    _long_seed()
    html = _page(client, edge, HOME + "?tab=parts" + DAY)
    hidden = "<small data-pp-colorn hidden></small>"  # 날짜 판 색 묶음 카드는 숨은 "같은 색 N장" 칸(화면 JS 가 켤 수 있다)
    assert f'<span class="pp-colorhd" data-pp-cw="13"><b><span class="is-rare">{L18}</span></b>{hidden}</span>' in html
    assert '<span class="pp-colorhd"><b><span>화이트</span></b><small data-pp-colorn>같은 색 2장</small></span>' in html  # 고치기 전과 같은 바이트
    assert f'<span class="pp-colorhd"><b><span>화이트</span></b>{hidden}</span>' in html
    assert f'<span class="pp-colorhd"><b><span>클린 화이트</span></b>{hidden}</span>' in html
    assert '<span class="pp-colorhd is-none"><b>색은 도면에서 확인해 주세요</b></span>' in html
    assert html.count("data-pp-cw=") == 1


def test_내_공정_작업_중_남의_공장_카드도_같은_표시(client, cohort) -> None:
    cut, lead = make_user("박재단", part="cut"), make_user("박반장", lead=True)  # 엣지는 보기만이라 눌러 담을 수 없다 — 재단 카드도 같은 이름표
    o = _long_seed()
    login(client, cut)
    assert mark(client, o["long"], 0, "cut", "take", "none").status_code == 200
    mine = _page(client, cut, HOME_MINE)
    assert f'<span class="pp-colorhd" data-pp-cw="13"><b><span class="is-rare">{L18}</span></b></span>' in mine
    crew = _page(client, lead, HOME_CREW + "&part=cut")
    assert f'<span class="pp-colorhd" data-pp-cw="13"><b><span class="is-rare">{L18}</span></b></span>' in crew
    away = _seed("남공장", [[0]], ["바탕 포그그레이, 홈바 티크 우드"])
    _second(away, [0])
    html = _page(client, lead, HOME + "?tab=parts&part=cut" + DAY)
    section = html[html.index('<section class="pp-elsewhere"'):]
    assert '<span class="pp-colorhd" data-pp-cw="13"><b><span class="is-rare">바탕 포그그레이, 홈바 티크 우드</span></b></span>' in section  # 묶음 글 없음


# --------------------------------------------------------------------------- #
# CSS — 실제 폭과 견주기(JS 없음), 값 표 · 굵기 · 빨강 · 핀
# --------------------------------------------------------------------------- #
def test_css_긴_이름표는_실제_폭과_견줘_22px_아니면_18px() -> None:
    css = _css()
    # 이름표 = 컨테이너(pp-cw), 글자 크기 22px × 배율 → 컨테이너 조건의 1em = 22px 글자 한 자(서버 어림 단위와 같다)
    assert ".pp-card .pp-colorhd[data-pp-cw] { container: pp-cw / inline-size; font-size: calc(22px * var(--foms-fs, 1)); }" in css
    small = "font-size: calc(18px * var(--foms-fs, 1));"
    for n in range(LABEL_EM_FROM + 1, LABEL_EM_CAP + 1):  # 서버가 쓰는 값마다 두 줄(빠지면 그 길이는 22px 로 남는다)
        assert f'@container pp-cw (width < {n}em) {{ .pp-card .pp-colorhd[data-pp-cw="{n}"] > b {{ {small} }} }}' in css, n
        # "같은 색 N장"(15px 굵게 · 두 자리 수 76.5px = 3.5em) + 틈 10px — 글이 켜진 동안만
        assert (f'@container pp-cw (width < calc({n + 3.5:g}em + 10px)) {{ .pp-card .pp-colorhd[data-pp-cw="{n}"]'
                f':has(> small:not([hidden])) > b {{ {small} }} }}') in css, n
    assert css.count("@container pp-cw") == 2 * (LABEL_EM_CAP - LABEL_EM_FROM)
    assert f'data-pp-cw="{LABEL_EM_FROM}"' not in css and f'data-pp-cw="{LABEL_EM_CAP + 1}"' not in css
    assert "font-weight" not in "".join(re.findall(r"@container pp-cw.*", css))  # 굵기 · 빨강은 그대로(.pp-colorhd > b · .is-rare)
    head = re.search(r"\.pp-card \.pp-colorhd > b \{([^}]*)\}", css).group(1)
    assert "font-size: calc(22px * var(--foms-fs, 1))" in head and "font-weight: 800" in head  # 짧은 이름 = 그대로
    assert "min-height: calc(22px * 1.25 * var(--foms-fs, 1))" in re.search(r"\.pp-card \.pp-colorhd \{([^}]*)\}", css).group(1)
    styles = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
    assert "parts.css') }}?v=20261203c" in styles
    tpl = (ROOT / "templates/production/partials/home_parts.html").read_text(encoding="utf-8")
    assert '{% if cl.cw %} data-pp-cw="{{ cl.cw }}"{% endif %}' in tpl
