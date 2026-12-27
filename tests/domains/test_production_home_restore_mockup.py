"""생산 첫 화면 — 시안 안 3 대로 되돌리기(2026-11-21 사용자 결정, 견주기 시안 docs/design/mockups/tablet-production-home-restore-compare.html Ⓑ).

① 시공일 띠는 늘 한 줄에 하루씩(CSS 시험은 test_production_home_fixes 의 띠 시험) ② 위 탭 = 날짜 · 내 공정 · 바뀐 것 · 찾기 —
'도면 카드' 탭은 그날 제목 옆 [도면 카드로 보기](관리자 · 읽기 전용 + 태블릿)로, 옛 보드 [보드 →] 는 태블릿 첫 화면에서 뺐다
(보드 화면은 PC · 폰 메뉴의 생산 화면으로 남는다) ③ 생산 화면(첫 화면 · 전체 화면 시트)에서만 레일의 계산기 · 회사 지식 · 알림을
CSS 로 숨기고 알림 종은 위 줄로 — 레일 조각은 모든 화면에서 같은 글이다.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path

from foms.services.common.erp_navigation_contract import ERP_PRIMARY_NAV_PATHS
from foms.services.datetime_kst import get_today_kst
from foms.services.foms_split_view import _CALCULATOR_ITEM
from foms.services.production.part_constants import PART_CUT
from tests.support.production_open_home import HOME, PC, cohort, open_home  # noqa: F401
from tests.support.production_open_sheet import open_sheet
from tests.support.production_orders import plain_order, put_mark, worker
from tests.support.production_part_claim_seed import login
from tests.support.production_roles import FIRST_WORK
from tests.support.production_words_factory import TAB_CHANGES
from tests.support.production_words_home import TAB_DATE, TAB_FIND, TAB_REMAINING

ROOT = Path(__file__).resolve().parents[2]
BOARD = "/erp/production/dashboard"
HOME_CSS = ROOT / "static/css/contexts/production/home.css"
SHEET_CSS = ROOT / "static/css/contexts/production/sheet.css"
TABLET = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"
# 관리자 · 읽기 전용이 [도면으로 보기]를 누르면 앱은 공정 차례와 상관없이 늘 이 판을 연다
ADMIN_PART = PART_CUT


def _day(offset: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).isoformat()


def _nav(html: str) -> str:
    nav = html[html.index('class="foms-prod-home__nav"'):]
    return nav[: nav.index("</nav>")]


def _tabs(html: str) -> list[str]:
    return [re.sub(r"<small[^>]*>.*?</small>|<[^>]+>", "", m).strip() for m in re.findall(r'<a class="foms-prod-home__navtab[^"]*"[^>]*>(.*?)</a>', _nav(html), re.S)]


def _parts_links(html: str) -> list[str]:
    return re.findall(r'<a class="fph-pane__cards" data-foms-home-partslink href="([^"]+)">도면으로 보기<svg', html)


def _rail(html: str) -> str:
    rail = html[html.index('<nav class="foms-tablet-rail"'):]
    return rail[: rail.index("</nav>") + len("</nav>")]


def _tablet_rules(css: str) -> str:
    return "\n".join(part.split("\n}\n", 1)[0] for part in css.split(TABLET)[1:])


def _page(client, url: str) -> str:
    """생산 화면이 아닌 화면 하나를 연다 — 열려야 한다."""
    resp = client.get(url)
    assert resp.status_code == 200, resp.status_code
    return resp.get_data(as_text=True)


def _seed_day(me, park) -> None:
    """내일 장 = 주문 둘(도면 3장 · 2장)에 맡음 · 완료 표시 넷, 여기에 도면 기다림 주문 하나."""
    a = plain_order(3, day=1, started=False, name="한빛")
    b = plain_order(2, day=1, started=False, name="늘봄")
    plain_order(0, day=1, stage="DRAWING", name="오하람")
    put_mark(a, 0, FIRST_WORK, "NEED", me)
    put_mark(a, 1, FIRST_WORK, "NEED", park)
    put_mark(a, 2, FIRST_WORK, "DONE", me)
    put_mark(b, 0, FIRST_WORK, "BASIC", park)


# --------------------------------------------------------------------------- #
# ② 위 탭
# --------------------------------------------------------------------------- #
def test_태블릿_위_탭은_넷이고_도면_카드_보드가_없다_파트_계정은_셋(client, cohort):  # noqa: F811
    """태블릿 위 탭(2026-11-28 흐름 §3-1 · 답 30): 관리자 · 반장 · 읽기 전용 = 날짜 · 작업 중 · 남은 공정 · 바뀐 것 · 찾기(다섯),
    파트 계정 = 날짜 · 내 공정 · 바뀐 것 · 찾기(넷 — '남은 공정'은 원래 없다, D50). 도면 카드 보드 탭은 여전히 없다."""
    plain_order(2, day=1, started=False, name="한빛")
    admin = worker(None, name="관리자", team="CS", role="ADMIN")
    for tab in (None, "steps", "changes", "all"):
        html = open_home(client, admin, tab=tab)
        assert _tabs(html) == [TAB_DATE, "작업 중", TAB_REMAINING, TAB_CHANGES, TAB_FIND], tab
        assert "data-foms-home-partstab" not in html and "data-foms-home-board" not in html and f'href="{BOARD}"' not in _nav(html)
    mine = worker(FIRST_WORK, name="김재단")
    assert _tabs(open_home(client, mine, tab=None)) == [TAB_DATE, "내 공정", TAB_CHANGES, TAB_FIND]


def test_도면_카드_화면은_주소로_그대로_열리고_날짜_탭이_켜진다(client, cohort):  # noqa: F811
    me, park = worker(FIRST_WORK, name="김재단"), worker(FIRST_WORK, name="박재단")
    _seed_day(me, park)
    html = open_home(client, worker(None, name="관리자", team="CS", role="ADMIN"), part=FIRST_WORK, day=_day(1))
    assert 'data-foms-home-tab="parts"' in html and "data-pp-card " in html and 'data-pp-pane="' in html
    on = re.findall(r'<a class="foms-prod-home__navtab is-on"[^>]*>([^<]+)', _nav(html))
    assert on == [TAB_DATE] and _parts_links(html) == []  # 카드 화면에는 단추가 없다(판만)


# --------------------------------------------------------------------------- #
# ② [도면 카드로 보기]
# --------------------------------------------------------------------------- #
def test_도면_카드로_보기는_관리자_읽기_전용_태블릿에_고른_날_그대로(client, cohort):  # noqa: F811
    plain_order(2, day=1, started=False, name="한빛")
    plain_order(1, day=2, started=False, name="모레집")
    for who in (worker(None, name="관리자", team="CS", role="ADMIN"),
                worker(None, name="상담", team="CS"), worker(None, name="생산사람")):
        html = open_home(client, who, tab=None)
        assert _parts_links(html) == [f"{HOME}?tab=parts&amp;part={ADMIN_PART}&amp;day={_day(1)}"]
        # 단추는 그날 제목 줄 안(제목 · 작은 글 다음) — 띠에서 다른 날을 고르면 장을 바꿔 끼우며 단추의 날도 바뀐다
        h2 = re.search(r'<h2 class="fph-pane__h">.*?</h2>', html, re.S).group(0)
        assert h2.index("</small>") < h2.index("data-foms-home-partslink")
        later = open_home(client, None, tab=None, day=_day(2))
        assert _parts_links(later) == [f"{HOME}?tab=parts&amp;part={ADMIN_PART}&amp;day={_day(2)}"]
        frag = open_home(client, None, tab=None, day=_day(2), view="day")
        assert _parts_links(frag) == [f"{HOME}?tab=parts&amp;part={ADMIN_PART}&amp;day={_day(2)}"]
    # 대조군: 단추가 가는 주소가 실제로 그날 카드 화면이다
    cards = open_home(client, None, part=ADMIN_PART, day=_day(2))
    assert f'data-pp-pane="{_day(2)}"' in cards


def test_도면_카드로_보기는_파트_계정_PC_폰에는_없다(client, cohort):  # noqa: F811
    plain_order(2, day=1, started=False, name="한빛")
    # 파트 계정 태블릿 — 날짜 탭은 반장과 같은 줄 목록 + 내 파트 판 링크(2026-11-29)
    html = open_home(client, worker(FIRST_WORK, name="김재단"), tab=None)
    assert _parts_links(html) == [f"{HOME}?tab=parts&amp;part={FIRST_WORK}&amp;day={_day(1)}"] and "data-pp-card " not in html
    admin = worker(None, name="관리자", team="CS", role="ADMIN")
    assert _parts_links(open_home(client, admin, tab=None, device=PC)) == []  # 마우스 PC
    # 폰 — 화면 긴 변 844 < 992 라 가로로 돌려도 카드를 못 본다. 대조군과는 긴 변 값 하나만 다르게 둔다
    phone = {"foms_ptr": "coarse", "foms_scr": "844"}
    assert _parts_links(open_home(client, None, tab=None, device=phone)) == []
    tablet = {"foms_ptr": "coarse", "foms_scr": "1176"}  # 대조군: 같은 사람 · 태블릿
    assert len(_parts_links(open_home(client, None, tab=None, device=tablet))) == 1


def test_도면_카드로_보기_꼴은_장갑_크기와_글자_배율(client) -> None:
    css = HOME_CSS.read_text(encoding="utf-8")
    rule = css.split(".fph-pane__cards {", 1)[1].split("}", 1)[0]
    assert "margin-left: auto;" in rule and "min-height: 44px;" in rule  # 제목 줄 오른쪽 끝 · 44px(D5)
    assert "font-size: calc(15px * var(--foms-fs, 1));" in rule


# --------------------------------------------------------------------------- #
# ③ 알림 종 — 위 줄
# --------------------------------------------------------------------------- #
def _bell(html: str, ns: str) -> str:
    m = re.search(rf'<button type="button" class="{ns}__btn {ns}__bell" data-foms-notif-open [^>]*>.*?</button>', html, re.S)
    assert m, ns
    return m.group(0)


def test_알림_종은_제목_줄_다시_받기_묶음에_레일과_같은_훅(client, cohort):  # noqa: F811
    plain_order(1, day=1, started=False, name="한빛")
    html = open_home(client, worker(None, name="관리자", team="CS", role="ADMIN"), tab=None)
    tools = html[html.index('class="foms-prod-home__tools"'):]
    tools = tools[: tools.index("</header>")]
    bell = _bell(tools, "foms-prod-home")
    # 레일 종과 같은 훅 — 여는 시트 · 미읽음 배지(공유 수를 mobile-notification.js 가 모든 배지에 그린다)
    assert 'aria-controls="erp-mobile-notification-sheet"' in bell and 'aria-haspopup="dialog"' in bell
    assert '<span class="foms-prod-home__bell-badge" data-foms-notif-badge hidden aria-hidden="true">0</span>' in bell
    rail_bell = re.search(r"<button[^>]*foms-tablet-rail__notify[^>]*>", _rail(html)).group(0)
    assert "data-foms-notif-open" in rail_bell and 'aria-controls="erp-mobile-notification-sheet"' in rail_bell
    # 시안 Ⓑ 순서: 받음 표시 · 종 · 글자 손잡이 · [다시 받기]
    order = [tools.index(k) for k in ("data-foms-home-sync", "data-foms-notif-open", "data-foms-fs-ctl", "data-foms-home-reload")]
    assert order == sorted(order)
    js = (ROOT / "static/js/foms/mobile-notification.js").read_text(encoding="utf-8")
    assert "document.querySelectorAll('[data-foms-notif-badge]')" in js and "closest('[data-foms-notif-open]')" in js


def test_전체_화면_시트도_위_줄에_종(client, cohort):  # noqa: F811
    order = plain_order(1, day=1, started=False, name="한빛")
    html = open_sheet(client, worker(None, name="관리자", team="CS", role="ADMIN"), order)
    bar = html[html.index('class="foms-prod-page__bar"'):]
    bar = bar[: bar.index("</header>")]
    assert "data-foms-notif-badge" in _bell(bar, "foms-prod-page")
    assert "foms-prod-page-wrap" in html  # 몸통 표식 — sheet.css 가 이것으로 레일 셋을 숨긴다


def test_종은_가로_태블릿에서_레일이_보일_때만() -> None:
    for path, ns in ((HOME_CSS, "foms-prod-home"), (SHEET_CSS, "foms-prod-page")):
        css = path.read_text(encoding="utf-8")
        shrink = " flex-shrink: 0;" if ns == "foms-prod-page" else ""  # 작업 시트 종은 긴 손님 이름에 안 눌린다(생산 비평 C13 — 20.8px)
        assert f".{ns}__btn.{ns}__bell {{ display: none; position: relative; width: 56px; padding: 0;{shrink} }}" in css
        assert f".{ns}__bell-badge[hidden] {{ display: none; }}" in css
        show = f"body:has(.foms-tablet-rail) .{ns}__btn.{ns}__bell {{ display: inline-flex; }}"
        assert css.count(show) == 1 and show in _tablet_rules(css), path.name


# --------------------------------------------------------------------------- #
# ③ 레일 — 글은 모든 화면이 같고 생산 화면에서만 CSS 로 셋을 숨긴다
# --------------------------------------------------------------------------- #
def test_레일_글은_생산_첫_화면과_다른_화면이_바이트까지_같다(client, cohort):  # noqa: F811
    plain_order(1, day=1, started=False, name="한빛")
    home = _rail(open_home(client, worker(None, name="관리자", team="CS", role="ADMIN"), tab=None))
    # (같은 생산 강조로 견주던 옛 보드는 2026-11-27 지웠다)
    # 다른 탭 화면 — 강조 칸만 다르다(강조 표식을 지우면 같다)
    other = _rail(_page(client, "/erp/shipment"))

    def _plain(rail: str) -> str:
        return rail.replace(" is-active", "").replace('aria-current="page"', "")

    assert home != other and _plain(home) == _plain(other)
    # 숨길 셋은 글에 그대로 있다(지우면 레일 줄이기 규칙 · 칸 수가 화면마다 달라진다)
    assert f'href="{_CALCULATOR_ITEM["href"]}"' in home and "foms-tablet-rail__notify" in home
    tpl = (ROOT / "templates/partials/shared/foms_tablet_rail.html").read_text(encoding="utf-8")
    assert "production" not in tpl.split("<nav", 1)[1] and "prod-home" not in tpl  # 조각에 생산 갈래가 없다


def test_레일_셋은_생산_화면_몸통이_있을_때만_숨긴다() -> None:
    for path, marker in ((HOME_CSS, ".foms-prod-home-page"), (SHEET_CSS, ".foms-prod-page-wrap")):
        css = path.read_text(encoding="utf-8")
        hide = (f'  body:has({marker}) .foms-tablet-rail__menu > a[href="{_CALCULATOR_ITEM["href"]}"],\n'
                f"  body:has({marker}) .foms-tablet-rail > .foms-graft-rail,\n"
                f"  body:has({marker}) .foms-tablet-rail > .foms-tablet-rail__notify {{ display: none; }}")
        assert css.count(hide) == 1 and hide in _tablet_rules(css), path.name
        # 레일을 건드리는 규칙은 숨김 셋 + 종 보이기 하나뿐(다른 칸 · 레일 크기 규칙을 바꾸지 않는다) — 첫 화면만 화면 크기 손잡이 꼴
        # 셋(UI 평가 D3 2026-11-29 "레일 쪽 꼴을 다르게": 판 바탕 · '화면 크기' 이름 · 칸 사이 줄, 누름 칸 크기는 안 건드림)
        code = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        rail = [ln for ln in code.splitlines() if "foms-tablet-rail" in ln]
        zoom = [ln for ln in rail if ".foms-ui-zoom--rail" in ln]
        assert len(rail) - len(zoom) == 4, path.name
        assert len(zoom) == (3 if path == HOME_CSS else 0), path.name
        assert all(ln.strip().startswith(f"body:has({marker}) .foms-tablet-rail .foms-ui-zoom--rail") for ln in zoom)
        assert not any(re.search(r"(?<![-\w])(min-)?height:", ln) for ln in zoom)  # 누름 칸 키는 foms-tablet-rail.css 그대로
        # 폭은 판 하나만 — 공용 폭(44px ÷ 배율 + 4)보다 좁아지지 않게 max(64px, 공용 식)(11-29 '화면 크기' 한 줄, 130% 메뉴 굴림 없앰)
        widths = [w for ln in zoom for w in re.findall(r"(?<![-\w])(?:min-)?width: ([^;]+);", ln)]
        assert widths == ([] if path != HOME_CSS else ["max(64px, calc(max(44px, calc(44px / var(--foms-ui-zoom, 1))) + 4px))"]), path.name
    # 몸통 표식은 그 화면에만 있다
    body = (ROOT / "templates/production/partials/home_body.html").read_text(encoding="utf-8")
    assert "foms-prod-home-page" in body
    users = [p.relative_to(ROOT).as_posix() for p in (ROOT / "templates").rglob("*.html")
             if re.search(r"foms-prod-home-page|foms-prod-page-wrap", p.read_text(encoding="utf-8"))]
    assert sorted(users) == [
        "templates/production/partials/home_body.html", "templates/production/sheet.html",
        "templates/production_floor/partials/home_body.html", "templates/production_floor/sheet.html"]
    # 다른 CSS 는 레일 알림 · 계산기를 숨기지 않는다
    for p in (ROOT / "static/css").rglob("*.css"):
        if p in (HOME_CSS, SHEET_CSS):
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        assert 'a[href="/wdcalculator"]' not in text, p


# --------------------------------------------------------------------------- #
# 옛 보드 — 메뉴에서 빠졌고(2026-11-21) 라우트도 지웠다(2026-11-27 "legacy 보드 없애")
# --------------------------------------------------------------------------- #
def test_옛_보드는_PC_폰_메뉴에서_빠지고_주소는_남는다(client, cohort):  # noqa: F811
    """2026-11-21(설계서 production-pc-viewer §9 · §10 R1): PC · 폰 메뉴 · 9탭 계약의 생산 칸은 첫 화면.
    2026-11-27(설계서 production-legacy-board-removal §0-1-3): 옛 보드 라우트를 지웠다 — 주소는 404(넘겨주기 없음)."""
    assert BOARD not in ERP_PRIMARY_NAV_PATHS and HOME in ERP_PRIMARY_NAV_PATHS
    shell = (ROOT / "templates/partials/shared/erp_mobile_shell.html").read_text(encoding="utf-8")
    assert "production_nav_href()" in shell  # 폰 아래 메뉴 — 첫 화면(한 곳 판정)
    sub = (ROOT / "templates/partials/shared/erp_sub_nav.html").read_text(encoding="utf-8")
    assert "production_nav_href()" in sub  # PC 둘째 줄 메뉴
    login(client, worker(None, name="관리자", team="CS", role="ADMIN"))
    resp = client.get(BOARD)
    assert resp.status_code == 404 and "foms-prod-home-page" not in resp.get_data(as_text=True)
