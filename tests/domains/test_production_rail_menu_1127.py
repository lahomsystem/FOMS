"""생산팀 계정 태블릿 왼쪽 세로 메뉴 = 도면 · 생산 · 출고 · AS · 시공 다섯(사장님 2026-11-27) + 완료(2026-12-18).

다른 팀은 그대로. 2026-12-20 보이는 메뉴 설계서 §4-2 로 생산팀 폰 · PC 도 같은 여섯 칸(가), 권한 있는 사람은 정산 · 협력사 명세서가 보인다(마). 빠진 화면은 주소로 직접 열린다.
"""

from __future__ import annotations

import re

from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_home_step_panel_seed import get_html as _get
from tests.support.production_open_home import cohort  # noqa: F401 — 픽스처
from tests.support.production_orders import worker
from tests.support.production_part_claim_seed import login

FIVE = ["도면", "생산", "출고", "AS", "시공", "완료"]
FULL = ["대시보드", "실측", "도면", "생산", "출고", "AS", "시공", "완료", "이력", "계산기"]
# 정산 · 협력사 명세서 권한이 있는 사람은 왼쪽 줄에 두 칸이 더 보인다(2026-12-20 보이는 메뉴 설계서 §4-2 마)
FULL_WITH_MONEY = ["대시보드", "실측", "도면", "생산", "출고", "AS", "시공", "완료", "이력", "정산", "협력사 명세서", "계산기"]
# 생산팀인 관리자는 팀 기본값을 따른다(§4-2 바) — 여섯 칸 + 권한 있는 정산 · 명세서(마)
FIVE_WITH_MONEY = ["도면", "생산", "출고", "AS", "시공", "완료", "정산", "협력사 명세서", "계산기"]


def _rail_titles(html: str) -> list[str]:
    rail = html[html.index('<nav class="foms-tablet-rail"'):]
    menu = rail.split('<div class="foms-tablet-rail__menu">', 1)[1].split("</div>", 1)[0]
    return re.findall(r'<a\s+class="foms-tablet-rail__item[^"]*"[^>]*?title="([^"]+)"', menu, flags=re.S)


def _bottom_labels(html: str) -> list[str]:
    nav = html.split('<nav class="erp-mobile-bottom-nav"', 1)[1].split("</nav>", 1)[0]
    return re.findall(r"<span>([^<]+)</span>", nav)


def _drawer_labels(html: str) -> list[str]:
    drawer = html.split('id="erp-mobile-menu-drawer"', 1)[1]
    return re.findall(r'erp-mobile-menu-drawer__label">([^<]+)<', drawer)


def _tablet(client, who) -> None:
    login(client, who)
    set_cookies(client, TABLET)


def _phone(client, who) -> None:
    login(client, who)
    client.set_cookie("foms_scr", "844", domain="localhost")


def test_생산팀_태블릿_레일은_여섯만_차례대로(client, cohort):  # noqa: F811
    _tablet(client, worker(None, name="김재단"))
    assert _rail_titles(_get(client, "/erp/production/home")) == FIVE


def test_빠진_화면에_들어가_있어도_레일은_여섯_강조_없음(client, cohort):  # noqa: F811
    _tablet(client, worker(None, name="김재단"))
    html = _get(client, "/erp/dashboard")
    assert _rail_titles(html) == FIVE
    rail = html[html.index('<nav class="foms-tablet-rail"'):].split("</nav>", 1)[0]
    assert "is-active" not in rail.split('foms-tablet-rail__spacer', 1)[0]
    # 대조군: 있는 칸 화면이면 그 칸이 강조
    ship = _get(client, "/erp/shipment")
    assert re.search(r'foms-tablet-rail__item is-active"[^>]*?title="출고"', ship, flags=re.S)
    done = _get(client, "/erp/completion")  # 완료(12-18 더함)도 들어가면 그 칸이 강조
    assert re.search(r'foms-tablet-rail__item is-active"[^>]*?title="완료"', done, flags=re.S)


def test_빠진_화면도_주소로_열린다(client, cohort):  # noqa: F811
    _tablet(client, worker(None, name="김재단"))
    for path in ("/erp/dashboard", "/erp/measurement", "/erp/history"):
        resp = client.get(path, follow_redirects=True)
        assert resp.status_code == 200, (path, resp.status_code)


def test_다른_팀과_관리자_레일은_그대로(client, cohort):  # noqa: F811
    for who, expected in ((worker(None, name="영업", team="SALES"), FULL),
                          (worker(None, name="관리자", team="CS", role="ADMIN"), FULL_WITH_MONEY),
                          (worker(None, name="협력", role="ADMIN"), FIVE_WITH_MONEY)):
        _tablet(client, who)
        assert _rail_titles(_get(client, "/erp/shipment")) == expected, who


def test_폰_아래_메뉴와_더보기는_그대로(client, cohort):  # noqa: F811
    _phone(client, worker(None, name="김재단"))
    html = _get(client, "/erp/shipment")
    # 생산팀 폰은 태블릿과 같은 여섯 칸 — 대시보드 · 실측 · 이력이 빠진다(2026-12-20 보이는 메뉴 설계서 §4-2 가)
    assert _bottom_labels(html)[:4] == ["생산", "출고", "시공", "계산기"]
    assert _drawer_labels(html)[:6] == ["도면", "생산", "출고", "AS", "시공", "완료"]
    assert not {"대시보드", "실측", "이력"} & set(_drawer_labels(html))
