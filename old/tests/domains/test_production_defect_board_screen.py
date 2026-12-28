"""생산 '불량' 탭 ①단계(보기만) — 탭 줄 · 탭 숫자 · 목록 · 14일 경계 · 날짜 묶음 · 되풀이 · 300줄 상한 · 첫 화면 밖 주문 ·
지운 주문 · 쿼리 수 · 스위치 꺼짐 바이트 그대로(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §2-1 · §2-3 · §4-4 ·
§4-5 · §8-1 ①, 사장님 답 130 · 134 · 138 · 141).

서버가 그린 진짜 화면(템플릿)을 본다. 줄은 새 표에 바로 넣는다(알리기 길은 ``test_production_defect_board_base.py``).
날짜는 한국 시각 오늘(``get_today_kst``) 기준으로 넣는다 — CI 는 UTC 라 ``date.today()`` 를 쓰면 밤에 깨진다.
되돌리면 실패: 스위치가 꺼졌는데 탭 · 숫자 · 쿼리가 생김 · 탭 줄이 바뀜 · 켰는데 '건 · 장'이 남음 · 여백 표지가 없음 · 숫자가 어제 것까지
셈 · 14일 밖 줄이 보임 · 날짜 차례가 뒤집힘 · 같은 주문 두 번째 표가 없음 · 첫 화면 밖 주문이 빠짐 · 휴지통 주문이 보임 · 300줄을 넘김.
이름은 모두 지어낸 값이다(박반장 · 박엣지 · 정관리 · 정하늘 · 강가을 · 윤봄 · 서겨울).
"""
from __future__ import annotations

import datetime
import re

import pytest
from sqlalchemy import event, insert

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst
from foms.services.production.defect_board import SWITCH_ENV
from foms.services.production.defect_board_read import kst_day_start_utc
from models import Order, ProductionDefect
from tests.domains.test_production_flow_read import _order, cohort  # noqa: F401
from tests.support import production_words_home as home_words
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_open_sheet import SHEET
from tests.support.production_part_claim_seed import login, make_user
from tests.support.production_page_get import get_page as _page
from tests.support.production_roles import label

DEFECTS = HOME + "?tab=defects"
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}


@pytest.fixture
def board_on(monkeypatch):
    monkeypatch.setenv(SWITCH_ENV, "on")


@pytest.fixture(autouse=True)
def _switch_off_by_default(monkeypatch):
    monkeypatch.delenv(SWITCH_ENV, raising=False)


def _defect(order_id: int, at: datetime.datetime, reason: str = "파손", **fields) -> int:
    values = dict(order_id=order_id, reason=reason, reported_at=at, reported_by_name="박엣지", reported_by_label=label("edge"),
                  customer_name="스냅샷이름", product_label="스냅샷 품목")
    values.update(fields)
    row = ProductionDefect(**values)
    db_session.add(row)
    db_session.commit()
    return row.id


def _today_at(hour: int, minute: int = 0) -> datetime.datetime:
    return kst_day_start_utc(get_today_kst()) + datetime.timedelta(hours=hour, minutes=minute)


def _nav(html: str) -> str:
    return re.search(r'<nav class="foms-prod-home__nav[^"]*" aria-label="화면">(.*?)</nav>', html, re.S).group(1)


def _tabs(html: str) -> list[str]:
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m)).strip()
            for m in re.findall(r'<a class="foms-prod-home__navtab[^"]*"[^>]*>(.*?)</a>', _nav(html), re.S)]


def _list(html: str) -> str:
    return html[html.index("data-foms-defect-list"):html.index("</div>\n", html.rindex("data-foms-defect"))]


def _count_sql(fn):
    seen = {"n": 0, "defects": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        seen["n"] += 1
        seen["defects"] += "production_defects" in statement

    event.listen(engine, "before_cursor_execute", _before)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return result, seen


# --------------------------------------------------------------------------- #
# 스위치 꺼짐 = 지금 화면 그대로
# --------------------------------------------------------------------------- #
def test_switch_off_keeps_tab_row_and_reads_nothing(client, cohort):
    lead = make_user("박반장", lead=True)
    order = _order("정하늘", 2)
    _defect(order.id, _today_at(0, 30))
    html = _page(client, lead, HOME)
    assert '<nav class="foms-prod-home__nav" aria-label="화면">' in html and "foms-prod-home__nav--tight" not in html
    assert _tabs(html) == ["날짜", "작업 중 0", f"{home_words.TAB_REMAINING} 1", "바뀐 것 0", "찾기"]
    assert 'data-unit="장"' in _nav(html) and 'data-unit="건"' in _nav(html)  # 단위 그대로(UI 평가 D4)
    assert "defects.css" not in html
    # 주소로 열어도 날짜 탭(스위치 꺼짐 — resolve_home_tab)
    off = _page(client, lead, DEFECTS)
    assert 'data-foms-home-tab="date"' in off and "data-foms-defect-list" not in off
    _resp, seen = _count_sql(lambda: client.get(HOME))
    assert seen["defects"] == 0


# --------------------------------------------------------------------------- #
# 탭 줄 — '불량 N' · 단위 빼기 · 여백 표지(답 134 · 141)
# --------------------------------------------------------------------------- #
def test_tab_row_gets_defects_tab_without_units_on_tablet(client, cohort, board_on):
    lead = make_user("박반장", lead=True)
    order = _order("정하늘", 2)
    _defect(order.id, _today_at(0, 30))
    _defect(order.id, _today_at(0, 40), reason="기타")
    _defect(order.id, _today_at(0) - datetime.timedelta(minutes=1))  # 어제 23:59 — 오늘 수 밖(음성 대조군)
    html = _page(client, lead, HOME)
    nav = _nav(html)
    assert '<nav class="foms-prod-home__nav foms-prod-home__nav--tight" aria-label="화면">' in html
    assert _tabs(html) == ["날짜", "작업 중 0", f"{home_words.TAB_REMAINING} 1", "바뀐 것 0", "불량 2", "찾기"]
    assert "data-unit" not in nav  # '건 · 장' 빼기(답 141)
    assert re.search(rf'href="{HOME}\?tab=defects">불량 <small class="is-hot">2</small></a>', nav)


def test_defects_tab_zero_is_plain_and_pc_phone_rows_agree(client, cohort, board_on):
    admin = make_user("정관리", role="ADMIN")
    _order("정하늘", 1)
    for cookies in (PC, PHONE):
        html = _page(client, admin, HOME, cookies)
        assert "불량 <small>0</small>" in _nav(html)
        assert _tabs(html)[-2:] == ["불량 0", "찾기"]


# --------------------------------------------------------------------------- #
# 목록 — 14일 · 묶음 · 차례 · 되풀이 · 첫 화면 밖 · 지운 주문
# --------------------------------------------------------------------------- #
def _world():
    jung = _order("정하늘", 2)
    kang = _order("강가을", 1)
    done = _order("서겨울", 1, stage="COMPLETED")  # 첫 화면 밖(시공까지 끝남) — 그때 값으로
    gone = _order("윤봄", 1)  # 생산 단계에서 지움 = '취소'
    trash = _order("휴지통집", 1, stage="DRAWING")  # 생산 단계 밖에서 지움 = 안 보임
    today = get_today_kst()
    edge = kst_day_start_utc(today - datetime.timedelta(days=13))
    ids = {
        "edge_in": _defect(kang.id, edge, reason="자재 불량"),  # 13일 전 0시 — 보임
        "edge_out": _defect(kang.id, edge - datetime.timedelta(seconds=1), reason="가공 오류"),  # 1초 전 — 안 보임
        "jung_1": _defect(jung.id, _today_at(0) - datetime.timedelta(hours=8), reason="자재 불량"),  # 어제 16:00
        "jung_2": _defect(jung.id, _today_at(0, 50), reason="파손", reported_by_label="반장", reported_by_name="박반장"),
        "done": _defect(done.id, _today_at(0, 20), reason="기타", customer_name="서겨울", product_label="신발장 · W900"),
        "gone": _defect(gone.id, _today_at(0, 10), reason="가공 오류", customer_name="윤봄"),
        "trash": _defect(trash.id, _today_at(0, 5), reason="기타", customer_name="휴지통집"),
    }
    for oid in (gone.id, trash.id):
        order = db_session.get(Order, oid)
        order.status, order.deleted_at = "DELETED", today.isoformat()
    db_session.commit()
    return ids, {"jung": jung.id, "kang": kang.id, "done": done.id, "gone": gone.id, "trash": trash.id}


def test_list_groups_order_nth_outside_and_cancelled(client, cohort, board_on):
    ids, orders = _world()
    lead = make_user("박반장", lead=True)
    html = _page(client, lead, DEFECTS)
    assert 'data-foms-home-tab="defects"' in html and "defects.css?v=" in html
    body = _list(html)
    shown = [int(x) for x in re.findall(r'data-foms-defect="(\d+)"', body)]
    assert shown == [ids["jung_2"], ids["done"], ids["gone"], ids["jung_1"], ids["edge_in"]]  # 새 날 위 · 묶음 안 새것 위
    assert ids["edge_out"] not in shown and ids["trash"] not in shown and "휴지통집" not in body
    assert '<h2 class="fph-pane__h">최근 14일 <small>5건</small></h2>' in body
    today = get_today_kst()
    heads = re.findall(r'<h3 class="fph-pane__g[^"]*">(.*?) <small>(\d+)건</small></h3>', body)
    assert heads[0] == (f"오늘 {today.month}월 {today.day}일 ({'월화수목금토일'[today.weekday()]})", "3")
    assert heads[1][0].startswith("어제 ") and heads[1][1] == "1" and len(heads) == 3
    assert "불량 <small class=\"is-hot\">3</small>" in _nav(html)  # 오늘 수 = 목록의 오늘 묶음(휴지통 · 어제 뺌)
    row = body[body.index(f'data-foms-defect="{ids["jung_2"]}"'):body.index(f'data-foms-defect="{ids["done"]}"')]
    assert "이 주문 두 번째" in row and 'class="fdf-tag is-break">파손</span>' in row and "<i>반장</i> 박반장" in row
    assert f'href="{SHEET}/{orders["jung"]}"' in row and "정하늘" in row and "fph-due" in row  # 첫 화면 행 값
    done = body[body.index(f'data-foms-defect="{ids["done"]}"'):body.index(f'data-foms-defect="{ids["gone"]}"')]
    assert "서겨울" in done and "신발장 · W900" in done and f'href="{SHEET}/{orders["done"]}"' in done
    gone = body[body.index(f'data-foms-defect="{ids["gone"]}"'):body.index(f'data-foms-defect="{ids["jung_1"]}"')]
    assert "<b>취소</b>" in gone and "윤봄" in gone and f"{SHEET}/" not in gone  # 지운 주문은 링크 없음
    first = body[body.index(f'data-foms-defect="{ids["jung_1"]}"'):]
    assert "이 주문 두 번째" not in first.split("data-foms-defect=")[1]
    assert ' style="' not in body and "<script" not in body


def test_empty_list_and_pc_rows(client, cohort, board_on):
    admin = make_user("정관리", role="ADMIN")
    _order("정하늘", 1)
    html = _page(client, admin, DEFECTS, PC)
    assert "최근 14일 동안 알린 불량이 없어요." in html
    order = _order("강가을", 1)
    _defect(order.id, _today_at(0, 30), reason="자재 불량")
    pc = _list(_page(client, admin, DEFECTS, PC))
    assert 'class="fpc-r fpc-r--mini fdf-pr"' in pc and 'class="fdf-tag is-mat">자재 불량</span>' in pc
    assert f'<a class="fpc-nm" href="{SHEET}/{order.id}"><b>강가을</b>' in pc


def test_notification_order_param_marks_only_that_orders_rows_pc_and_phone(client, cohort, board_on):
    """알림이 연 주소 ``?tab=defects&order=<번호>`` — 그 주문 줄에만 is-focus(PC 줄 · 폰 줄 둘 다). 번호가 없거나 다른 주문이면 표시 없음."""
    admin = make_user("정관리", role="ADMIN")
    jung = _order("정하늘", 2)
    kang = _order("강가을", 1)
    jung_row = _defect(jung.id, _today_at(0, 40), reason="파손")
    kang_row = _defect(kang.id, _today_at(0, 50), reason="자재 불량")
    for cookies in (PC, PHONE):
        body = _list(_page(client, admin, f"{DEFECTS}&order={jung.id}", cookies))
        marked = re.findall(r'class="[^"]*\bis-focus\b[^"]*" data-foms-defect="(\d+)"', body)
        assert marked == [str(jung_row)], cookies
        assert body.count("is-focus") == 1
        assert f'data-foms-defect="{kang_row}"' in body  # 다른 주문 줄은 그대로 있고 표시만 없다
        for url in (DEFECTS, f"{DEFECTS}&order=abc", f"{DEFECTS}&order=999999"):  # 음성 대조군
            assert "is-focus" not in _list(_page(client, admin, url, cookies)), (url, cookies)


def test_list_caps_at_three_hundred(client, cohort, board_on):
    order = _order("정하늘", 1)
    base = _today_at(0)
    db_session.execute(insert(ProductionDefect), [
        {"order_id": order.id, "reason": "기타", "reported_at": base + datetime.timedelta(seconds=i)} for i in range(301)])
    db_session.commit()
    body = _list(_page(client, make_user("박반장", lead=True), DEFECTS))
    assert len(re.findall(r'data-foms-defect="\d+"', body)) == 300
    assert "최근 14일 300건 넘음 · 앞 300건만 보여요" in body


# --------------------------------------------------------------------------- #
# 쿼리 수(§4-4) — 다른 탭 +1 · '불량' 탭 ≤ '바뀐 것' 탭 · 꺼짐 +0
# --------------------------------------------------------------------------- #
def test_query_counts(client, cohort, monkeypatch):
    lead = make_user("박반장", lead=True)
    _world()
    login(client, lead)
    set_cookies(client, TABLET)
    for url in (HOME, HOME + "?tab=changes"):
        assert client.get(url).status_code == 200  # 한 번뿐인 쿼리(설정 등)를 재기에서 뺀다
    _r, off_date = _count_sql(lambda: client.get(HOME))
    _r, changes = _count_sql(lambda: client.get(HOME + "?tab=changes"))
    monkeypatch.setenv(SWITCH_ENV, "on")
    _r, on_date = _count_sql(lambda: client.get(HOME))
    _r, on_changes = _count_sql(lambda: client.get(HOME + "?tab=changes"))
    resp, defects = _count_sql(lambda: client.get(DEFECTS))
    assert resp.status_code == 200 and "data-foms-defect-list" in resp.get_data(as_text=True)
    assert off_date["defects"] == 0 and changes["defects"] == 0
    assert on_date["n"] == off_date["n"] + 1 and on_date["defects"] == 1
    assert on_changes["n"] == changes["n"] + 1
    assert defects["defects"] == 1 and defects["n"] <= changes["n"], (defects, changes)


def test_partner_filter_is_the_same_clause_as_home_rows(app, board_on):
    """협력사 거르기(머리 메뉴)는 첫 화면 행과 같은 조건(``partner_order_clause``) — 첫 화면 밖 협력사 주문 줄도 걸러져 남는다."""
    from foms.services.production.defect_board_read import board, today_count

    mine = _order("협력사주문", 1, stage="COMPLETED")
    ours = _order("우리주문", 1)
    order = db_session.get(Order, mine.id)
    order.partner_org_id = 4242
    db_session.commit()
    _defect(mine.id, _today_at(0, 10))
    _defect(ours.id, _today_at(0, 20))
    today = get_today_kst()
    with app.test_request_context("/"):
        kw = dict(viewer=None, scene=False, mine_only=False)
        assert [ln["order_id"] for g in board(db_session, [], today, partner_org="all", **kw)["groups"] for ln in g["lines"]] == [mine.id]
        assert board(db_session, [], today, partner_org="", **kw)["total"] == 2  # 대조군: 거르기 없음 = 둘 다
        assert today_count(db_session, today, viewer=None, mine_only=False, partner_org="4242") == 1
        assert today_count(db_session, today, viewer=None, mine_only=False, partner_org="-1") == 0
        assert today_count(db_session, today, viewer=None, mine_only=True, partner_org="") == 0  # 켜진 프리랜서 + 연결 줄 없음 = 0(답 179)
