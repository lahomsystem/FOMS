"""파트 계정도 첫 화면은 주문 줄 목록(사장님 2026-11-29 "반장이 아니라도 나머지파트도 메인 생산 화면은 반장과 같이 주문 건 리스트가 보여야지").

옛 D50 '파트 계정 태블릿 날짜 탭 = 도면 카드 판'을 바꿨다. 이제(태블릿 = 새 흐름 문 안):

* 날짜 탭 = 반장과 같은 줄 목록(같은 조각 · 같은 열) — 카드 판 없음, 장 머리 [도면으로 보기] = ``?tab=parts&part=<내 파트>&day=<그 날>``.
* ``?tab=parts`` = 내 파트의 그 날 카드 판(쓰기 단추 · 아침 칩 · 판 머리 칸 그대로). 남의 파트 ``part=`` 는 판 규칙대로 내 첫 파트.
* 옛 판 주소(탭 없이 ``?part=&order=`` — 작업 시트 공정 줄 · 저장된 링크)도 그 판으로 그린다. ``?order=`` 하나는 반장과 같이 줄 목록.
* 작업 시트 공정 줄 → ``?tab=parts&part=&order=``.
* 폰(긴 변 992 미만) · PC 는 그대로 — 폰 날짜 탭은 판을 그대로 싣고 ``?tab=parts`` 는 날짜로 돌린다.
* 반장 · 관리자 화면 그대로(재단 판 링크).

이름은 모두 지어낸 값이다. 되돌리면(옛 코드) 실패: 날짜 탭 카드 판 · ``tab=parts`` 가 날짜로 돌아감 · 옛 주소가 날짜 탭 · 시트 줄 주소 ·
여러 파트 고르기 링크가 날짜 탭 · 쿼리 수.
"""
from __future__ import annotations

import datetime
import html as html_lib
import json
import re

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production.part_constants import production_part_columns
from models import Order, User
from tests.domains.test_production_home_query_count import HOME_URL, PC_COOKIES
from tests.domains.test_production_selfclaim_query_count import _login, _measure, _seed
from tests.support import production_words_home as home_words, production_words_work as work_words
from tests.support.production_open_sheet import SHEET

TABLET = {"foms_ptr": "coarse"}
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _cookies(client, cookies: dict) -> None:
    for key in ("foms_ptr", "foms_vw", "foms_scr"):
        client.delete_cookie(key, domain="localhost")
    for key, value in cookies.items():
        client.set_cookie(key, value, domain="localhost")


def _page(client, url: str) -> str:
    resp = client.get(url)
    assert resp.status_code == 200, (url, resp.status_code)
    return resp.get_data(as_text=True)


def _tab(page: str) -> str:
    return re.search(r'data-foms-home-tab="([a-z]+)"', page).group(1)


def _config(page: str) -> dict:
    raw = re.search(r'data-foms-parts-config="([^"]*)"', page).group(1)
    return json.loads(html_lib.unescape(raw))


def _partslinks(page: str) -> list[str]:
    return [html_lib.unescape(h) for h in re.findall(r'data-foms-home-partslink href="([^"]*)"', page)]


def _first_order() -> int:
    return db_session.query(Order).filter(Order.customer_name.like("첫화면5%")).order_by(Order.id).first().id


def _part_user(client, name: str, parts: list[str]) -> User:
    stored, first = production_part_columns("PRODUCTION", parts)
    user = User(username=f"pol_{name}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION", name=name,
                is_active=True, production_parts=stored, production_part=first)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    _cookies(client, TABLET)
    return user


# --------------------------------------------------------------------------- #
# 1. 태블릿 파트 계정 — 날짜 탭 = 줄 목록, [도면으로 보기] = 내 파트 판
# --------------------------------------------------------------------------- #
def test_파트_계정_태블릿_날짜_탭은_반장과_같은_줄_목록이고_카드_판이_없다(client, cohort):
    me = _login(client, "김재단", part="cut")
    _seed(5000, 4, me)
    page = _page(client, HOME_URL)
    assert _tab(page) == "date"
    assert "data-foms-home-dayrow=" in page and "fph-dr__steps" in page  # 반장과 같은 줄 · 공정 칸
    assert "data-pp-card " not in page and 'class="fph-parts"' not in page and "has-parts" not in page
    assert "data-foms-parts-config" not in page and "data-pp-mchip" not in page  # 판 · 아침 칩은 판 화면에
    assert "fph-pane__now" not in page and "pp-rotate" not in page
    links = _partslinks(page)
    assert len(links) == 1 and "tab=parts" in links[0] and "part=cut" in links[0] and "day=" in links[0]
    assert "도면으로 보기" in page
    assert '내 공정 <small data-flow-count="mine"' in page and home_words.TAB_REMAINING not in page  # 위 탭 줄 그대로(파트 계정 탭)


def test_날_조각도_줄_목록과_내_파트_판_링크(client, cohort):
    me = _login(client, "오재단", part="cut")
    _seed(5100, 4, me)
    day = (get_today_kst() + datetime.timedelta(days=2)).isoformat()
    resp = client.get(f"{HOME_URL}?day={day}&view=day")
    assert resp.status_code == 200 and resp.headers["X-FOMS-HOME-DAY"] == day
    page = resp.get_data(as_text=True)
    assert "data-pp-card " not in page and "data-foms-home-dayrow=" in page
    assert _partslinks(page) == [f"{HOME_URL}?tab=parts&part=cut&day={day}"]


def test_도면으로_보기는_내_파트_그_날_판_쓰기_단추와_아침_칩_그대로(client, cohort):
    me = _login(client, "김재단2", part="cut")
    _seed(5200, 4, me)
    _seed(5205, 1, None)  # 내일 장(5205 % 5 == 0)에 아무도 안 맡은 주문 — [재단 시작]이 서는 카드
    page = _page(client, _partslinks(_page(client, HOME_URL))[0])
    assert _tab(page) == "parts"
    cfg = _config(page)
    assert cfg["mode"] == "part" and cfg["part"] == "cut" and cfg["writable"] is True and cfg["flow"]["tab"] == "mine"
    assert "data-pp-card " in page and 'data-pp-act="take"' in page and work_words.start("cut") in page  # [재단 시작] 쓰기 단추
    assert "data-pp-mchip" in page and "어제부터 내 작업" in page  # 아침 칩 = 판 머리(전과 같은 자리)
    assert 'data-pp-count="left"' in page and "남은 도면" in page and 'data-pp-act="bulk"' in page  # 판 머리 칸 · 일괄
    assert "data-foms-home-dayrow=" not in page  # 판 화면은 판만(반장 '도면 카드' 화면과 같은 꼴)
    assert re.search(r'class="foms-prod-home__navtab is-on" href="[^"]*" aria-current="page">날짜<', page)  # 날짜 탭이 눌림
    # 띠의 다른 날 · 다시 받기 = 같은 판 화면
    assert re.search(r'data-foms-home-daybtn="[^"]+"', page)
    strip = re.findall(r'href="([^"]*)" data-foms-erp-no-shell="1" data-foms-home-daybtn', page)
    assert strip and all("tab=parts" in html_lib.unescape(h) for h in strip)


def test_판_날_조각도_파트_계정에게_열린다(client, cohort):
    me = _login(client, "김재단3", part="cut")
    _seed(5300, 4, me)
    day = (get_today_kst() + datetime.timedelta(days=2)).isoformat()
    resp = client.get(f"{HOME_URL}?tab=parts&day={day}&view=day")
    assert resp.status_code == 200 and resp.headers["X-FOMS-HOME-DAY"] == day
    page = resp.get_data(as_text=True)
    assert "data-pp-card " in page and "data-foms-home-dayrow=" not in page


def test_남의_파트_주소는_내_첫_파트_판(client, cohort):
    me = _login(client, "박재단", part="cut")
    _seed(5400, 4, me)
    _seed(5405, 1, None)  # 내일 장에 아무도 안 맡은 주문 — [재단 시작]이 서는 카드
    page = _page(client, f"{HOME_URL}?tab=parts&part=assemble")
    cfg = _config(page)
    assert _tab(page) == "parts" and cfg["part"] == "cut" and cfg["mode"] == "part"
    assert 'data-pp-act="take"' in page and work_words.start("cut") in page and work_words.start("assemble") not in page
    _login(client, "박엣지", part="edge")  # 엣지 계정은 판은 열리지만 보기만 — 시작 단추가 없다(2026-12-10)
    page = _page(client, f"{HOME_URL}?tab=parts&part=cut")
    assert _config(page)["part"] == "edge" and _config(page)["writable"] is False and 'data-pp-act="take"' not in page


def test_여러_파트_계정은_고른_파트로_판을_열고_고르기도_판_화면(client, cohort):
    _part_user(client, "최재엣", ["cut", "edge"])
    _seed(5500, 4, None)
    date_page = _page(client, f"{HOME_URL}?part=edge")
    assert _tab(date_page) == "date" and "part=edge" in _partslinks(date_page)[0]
    strip = re.findall(r'href="([^"]*)" data-foms-erp-no-shell="1" data-foms-home-daybtn', date_page)
    assert strip and all("part=edge" in html_lib.unescape(h) for h in strip)  # 띠에서 다른 날을 눌러도 고른 파트가 남는다
    page = _page(client, _partslinks(date_page)[0])
    assert _config(page)["part"] == "edge"
    picks = [html_lib.unescape(h) for h in re.findall(r'class="pp-pick[^"]*" href="([^"]*)"', page)]
    assert len(picks) == 2 and all("tab=parts" in h for h in picks)


# --------------------------------------------------------------------------- #
# 2. 옛 주소 · 작업 시트 공정 줄
# --------------------------------------------------------------------------- #
def test_옛_판_주소는_새_판으로_그_주문_카드에_테두리(client, cohort):
    me = _login(client, "김재단4", part="cut")
    _seed(5000, 4, me)
    oid = _first_order()
    page = _page(client, f"{HOME_URL}?part=cut&order={oid}")
    assert _tab(page) == "parts" and "data-pp-card " in page and "is-focus" in page
    listed = _page(client, f"{HOME_URL}?order={oid}")  # 주문 하나 링크(검색 · 알림)는 반장과 같이 줄 목록
    assert _tab(listed) == "date" and "data-pp-card " not in listed and f'data-foms-home-dayrow="{oid}"' in listed


def test_작업_시트_공정_줄은_새_판_주소(client, cohort):
    me = _login(client, "김재단5", part="cut")
    _seed(5000, 2, me)
    oid = _first_order()
    page = _page(client, f"{SHEET}/{oid}")
    assert f'href="{HOME_URL}?tab=parts&amp;part=cut&amp;order={oid}" data-foms-sheet-line="cut"' in page
    assert "part=edge&amp;order=" not in page  # 남의 파트 줄은 지금처럼 글만(내 파트 줄만 판으로)


# --------------------------------------------------------------------------- #
# 3. 대조군 — 폰 · PC · 반장
# --------------------------------------------------------------------------- #
def test_파트_계정_폰은_그대로_날짜_탭_판이고_판_화면_주소는_날짜로(client, cohort):
    me = _login(client, "김재단6", part="cut", cookies=PHONE)
    _seed(5000, 4, me)
    page = _page(client, HOME_URL)
    assert _tab(page) == "date" and "data-pp-card " in page and "has-parts" in page and "도면은 태블릿에서 보여요." in page
    assert _partslinks(page) == []
    assert _tab(_page(client, f"{HOME_URL}?tab=parts")) == "date"
    oid = _first_order()
    assert _tab(_page(client, f"{HOME_URL}?part=cut&order={oid}")) == "date"


def test_파트_계정_PC는_판도_링크도_없다(client, cohort):
    me = _login(client, "김재단7", part="cut", cookies=PC_COOKIES)
    _seed(5000, 4, me)
    page = _page(client, HOME_URL)
    assert "data-pp-card " not in page and _partslinks(page) == []
    assert _tab(_page(client, f"{HOME_URL}?tab=parts")) == "date"


def test_반장은_그대로_재단_판_링크(client, cohort):
    me = _login(client, "박반장")
    me.production_lead = True
    db_session.commit()
    _seed(5000, 4, me)
    page = _page(client, HOME_URL)
    links = _partslinks(page)
    assert _tab(page) == "date" and len(links) == 1 and "part=cut" in links[0] and "data-pp-card " not in page
    board = _page(client, links[0])
    assert _tab(board) == "parts" and _config(board)["mode"] == "sub"
    oid = _first_order()
    assert _tab(_page(client, f"{HOME_URL}?part=cut&order={oid}")) == "date"  # 옛 주소 돌리기는 파트 계정만


# --------------------------------------------------------------------------- #
# 4. 쿼리 수 — 날짜 탭 하나 줄고(판 맥락 · 아침 칩 없음) 판 화면은 옛 날짜 탭 판과 같다
# --------------------------------------------------------------------------- #
MEASURED = {"date": 11, "parts": 12, "day": 9}  # +1 = 재시공 · AS 묶음 후보 읽기(2026-12-21)
_OLD_NOTE = None  # 날 조각 +1 = 취소된 주문 읽기(2026-12-01 '취소' 묶음 — 전체 페이지는 그대로)


@pytest.mark.parametrize(("key", "url"), [("date", ""), ("parts", "?tab=parts"), ("day", "?view=day&day={day}")])
def test_쿼리_수(client, cohort, key, url):
    me = _login(client, f"재기{key}", part="cut")
    day = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    small, big, page = _measure(client, HOME_URL + url.format(day=day), me, (5600, 5700))
    assert ("data-pp-card " in page) == (key == "parts")
    assert big == MEASURED[key], (key, small, big)
