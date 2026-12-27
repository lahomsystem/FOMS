"""도면 작업실 보드 검색 — 끝난(시공 완료 · AS 단계) 주문 찾기 API(GET /erp/api/drawing-workbench/as-search).

A. 문 — 로그인 안 됨 401 · 쉬는 계정 401 · 도면팀 · 영업 모두 화면과 같이 200.
B. 찾기 — 시공 완료 · CS · 한글 '완료' 단계 주문, 열린 AS 회차 표시(as_open), 낱말 and, 주문번호 찾기, 줄 꼴.
C. 거르기 — 삭제 · 초안 주문은 안 나온다(음성 대조군). 생산 · 시공 · 도면 단계 · 협력사 주문은 지난 기록으로 나온다(12-22). 2자 미만 · 빈 검색어는 빈 목록.
D. 최근 주문 먼저 · 20건 끊기 · 쿼리 1개.
E. 화면 — 템플릿 칸 · 새 JS 가드 · 인라인 style 없음 · asset_url 로 싣기.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from models import Order, OrderFreelancerLink, PartnerOrg, User
from tests.support.asset_urls import asset_url_call
from tests.support.drawing_fix_transfer_seed import login, make_user
from tests.support.drawing_workbench_paths import BOARD, BOARD_SCRIPT_WAITS, BOARD_SCRIPTS, BOARD_STYLE_SOURCE, patch_target

URL = "/erp/api/drawing-workbench/as-search"
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def people():
    return SimpleNamespace(draw=make_user("김도면", team="DRAWING"), sales=make_user("이영업", team="SALES"))


def _order(name: str, stage: str = "COMPLETED", *, as_status: str | None = None, partner: int | None = None,
           deleted: bool = False, age_days: int = 0, phone: str = "010-0000-0000") -> int:
    sd = {"workflow": {"stage": stage}, "parties": {"customer": {"name": name}}}
    if as_status:
        sd["as_drawing_status"] = as_status
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone=phone, address="가짜시",
                  product="가짜장", status="DELETED" if deleted else stage, is_erp_order=True, erp_stage_code=stage,
                  structured_data=sd, partner_org_id=partner,
                  created_at=now_utc_naive() - datetime.timedelta(days=age_days))
    db_session.add(order)
    db_session.commit()
    return order.id


def _get(client, user, q: str | None):
    if user is not None:
        login(client, user)
    resp = client.get(URL, query_string={"q": q} if q is not None else None)
    return resp.status_code, resp.get_json()


def _items(client, user, q):
    status, body = _get(client, user, q)
    assert status == 200 and body["success"] is True and body["error"] is None
    return body["data"]["items"]


# --------------------------------------------------------------------------- A. 문
def test_anonymous_is_401(client):
    status, body = _get(client, None, "정하늘")
    assert status == 401 and body["success"] is False and body["data"] is None and body["error"]


def test_inactive_user_is_401(client, people):
    db_session.query(User).filter(User.id == people.draw.id).update({"is_active": False})
    db_session.commit()
    assert _get(client, people.draw, "정하늘")[0] == 401


def test_drawing_and_sales_both_allowed_like_the_screen(client, people):
    oid = _order("문열람")
    assert [i["id"] for i in _items(client, people.draw, "문열람")] == [oid]
    assert [i["id"] for i in _items(client, people.sales, "문열람")] == [oid]


# --------------------------------------------------------------------------- B. 찾기
def test_finds_completed_order_with_row_shape(client, people):
    oid = _order("끝난고객")
    items = _items(client, people.draw, "끝난고객")
    assert items == [{"id": oid, "customer": "끝난고객", "stage_label": "시공 완료", "as_open": False,
                      "url": f"/erp/drawing-workbench/{oid}"}]


@pytest.mark.parametrize("stage,label", [("COMPLETED", "시공 완료"), ("완료", "시공 완료"), ("CS", "AS 단계")])
def test_all_ended_stage_codes_are_found(client, people, stage, label):
    oid = _order("단계찾기", stage)
    items = _items(client, people.draw, "단계찾기")
    assert [(i["id"], i["stage_label"]) for i in items] == [(oid, label)]


def test_as_open_flag_follows_open_round_status(client, people):
    wait = _order("회차있음", as_status="IN_PROGRESS")
    done = _order("회차있음", as_status="CONFIRMED")
    none = _order("회차있음")
    by_id = {i["id"]: i["as_open"] for i in _items(client, people.draw, "회차있음")}
    assert by_id == {wait: True, done: False, none: False}


def test_tokens_are_anded_and_order_number_works(client, people):
    for _ in range(10):  # 주문번호가 두 자리가 되게 — 번호 검색은 2자 이상부터다
        _order("채우기", "DRAWING")
    a = _order("박서연", phone="010-1111-2222")
    _order("박민준", phone="010-3333-4444")
    assert [i["id"] for i in _items(client, people.draw, "박서연")] == [a]
    assert [i["id"] for i in _items(client, people.draw, f"#{a}")] == [a]
    assert _items(client, people.draw, "박서연 박민준") == []


# --------------------------------------------------------------------------- C. 거르기
def test_deleted_and_draft_are_left_out(client, people):
    ok = _order("거르기대상")
    _order("거르기대상", deleted=True)
    draft = _order("거르기대상")
    db_session.query(Order).filter(Order.id == draft).update({"status": "DRAFT"})
    db_session.commit()
    assert [i["id"] for i in _items(client, people.draw, "거르기대상")] == [ok]


@pytest.mark.parametrize("stage,label", [("PRODUCTION", "생산"), ("CONSTRUCTION", "시공"), ("DRAWING", "도면"),
                                         ("CONFIRM", "고객컨펌")])
def test_past_records_in_any_stage_are_found(client, people, stage, label):
    """12-22 사장님 "이전 기록도 찾게" — 판 날짜 창 밖 생산 · 시공 주문도 찾는다."""
    oid = _order("지난기록", stage, age_days=200)
    assert [(i["id"], i["stage_label"]) for i in _items(client, people.draw, "지난기록")] == [(oid, label)]


def test_partner_order_is_found_as_a_record(client, people):
    org = PartnerOrg(name="합성 협력사 찾기")
    db_session.add(org)
    db_session.commit()
    oid = _order("협력기록", "PRODUCTION", partner=org.id)
    assert [i["id"] for i in _items(client, people.draw, "협력기록")] == [oid]


def test_freelancer_finds_only_linked_orders(client, people, monkeypatch):
    """모든 단계로 넓힌 검색이 프리랜서에게 남의 주문을 보이면 안 된다 — 연결 표의 내 주문만(대조군: 직원은 둘 다)."""
    mine = _order("프리기록", "PRODUCTION")
    other = _order("프리기록", "PRODUCTION")
    db_session.add(OrderFreelancerLink(order_id=mine, user_id=people.sales.id, relation="CREATOR"))
    db_session.commit()
    monkeypatch.setattr(*patch_target("as_search_freelancer"), lambda u: getattr(u, "id", None) == people.sales.id)
    assert [i["id"] for i in _items(client, people.sales, "프리기록")] == [mine]
    assert sorted(i["id"] for i in _items(client, people.draw, "프리기록")) == sorted([mine, other])


@pytest.mark.parametrize("q", [None, "", "  ", "가", " 가 ", "#"])
def test_short_or_empty_query_gives_empty_list(client, people, q):
    _order("가나다")
    assert _items(client, people.draw, q) == []


def test_two_chars_is_enough(client, people):
    oid = _order("가나다")
    assert [i["id"] for i in _items(client, people.draw, "가나")] == [oid]


# --------------------------------------------------------------------------- D. 정렬 · 개수 · 쿼리
def test_recent_first_and_max_twenty(client, people):
    ids = [_order("스물둘", age_days=age) for age in range(22)]  # age 0 이 가장 최근
    got = [i["id"] for i in _items(client, people.draw, "스물둘")]
    assert got == ids[:20]


def test_single_query_for_rows(client, people):
    for n in range(5):
        _order("한번에", as_status="WAITING" if n % 2 else None)
    login(client, people.draw)
    engine = db_session.get_bind()
    seen: list[str] = []

    def _count(conn, cursor, statement, parameters, context, executemany):
        if "FROM orders" in statement and "customer_name" in statement:
            seen.append(statement)

    event.listen(engine, "before_cursor_execute", _count)
    try:
        resp = client.get(URL, query_string={"q": "한번에"})
    finally:
        event.remove(engine, "before_cursor_execute", _count)
    assert resp.status_code == 200 and len(resp.get_json()["data"]["items"]) == 5
    assert len(seen) == 1


def test_response_is_not_cached(client, people):
    login(client, people.draw)
    assert "no-store" in client.get(URL, query_string={"q": "아무거나"}).headers["Cache-Control"]


# --------------------------------------------------------------------------- E. 화면
def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_template_has_panel_script_and_no_inline_style():
    board = _read(f"templates/{BOARD}")
    assert "data-b4-as" in board and "data-b4-q" in board
    *before, search = (rel.rsplit("/", 1)[1] for rel in BOARD_SCRIPTS)
    m = re.search(r"<script[^>]*" + re.escape(search) + r"[^>]*>", board)
    assert m and asset_url_call(BOARD_SCRIPTS[-1]) in m.group(0) and BOARD_SCRIPT_WAITS in m.group(0)
    assert all(board.index(name) < board.index(search) for name in before)
    for rel in ("static/js/drawing/workbench-board-as-search.js",):
        src = _read(rel)
        assert "style=" not in src and ".style.cssText" not in src


def test_new_js_is_short_guarded_and_checks_success():
    src = _read("static/js/drawing/workbench-board-as-search.js")
    assert len(src.splitlines()) <= 300
    assert "if (window.FomsB4AsSearch) return;" in src
    assert "/erp/api/drawing-workbench/as-search" in src
    assert "data.success" in src and "try {" in src and "catch" in src
    assert "innerHTML" not in src  # 고객 이름은 글로만 넣는다
    assert "300" in src  # 입력 멈춤 300ms


def test_css_uses_font_scale_variable():
    css = _read(BOARD_STYLE_SOURCE)
    block = "\n".join(line for line in css.splitlines() if "b4-as" in line or "b4-qwrap" in line)
    assert block
    for px in re.findall(r"font-size:\s*([^;]+);", block):
        assert "var(--foms-fs, 1)" in px, px
