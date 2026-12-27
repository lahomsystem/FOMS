"""생산 첫 화면(``/erp/production/home``) 쿼리 수 계약 — 설계서 §15.6 '쿼리 수' · §15.7(P15-3 첫 단계).

옛 보드 계약(``test_production_dashboard_query_count.py``)과 같은 꼴: SQLAlchemy ``before_cursor_execute`` 로 라우트
한 번의 실제 SQL 수를 세고, 주문 4건 대 12건 차이로 **주문이 늘어도 쿼리가 늘지 않음**(≤``ALLOWED_DELTA``)과 절대
상한(실측 + 30%)을 함께 단언한다. 파트 화면(P15-5)은 이 위에 표시 줄 읽기 +1 만 허용한다.

warmup: 첫 요청의 한 번뿐인 쿼리(설정 · 기능 스위치 등)를 재기에서 뺀다 — 안 빼면 small 이 부풀어 N+1 을 가린다.
시드 함정: 첫 화면 쿼리는 납작 칸 ``erp_stage_code`` 와 ``erp_construction_date`` 로 고르므로 둘 다 직접 넣는다.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.areas.production_base.schemas import request_dates
from foms.areas.production_base.service import production_home_read_model as new_home
from foms.services.common import business_calendar
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import construction_dates, item_construction_done
from foms.services import production_home_read_model as old_home
from models import Order, ProductionRun, User
from tests.support.production_open_home import HOME
from tests.support.query_count import count_queries as _count_queries

HOME_URL = HOME
#: 파트 계정 태블릿의 도면 카드 판(2026-11-29 — 날짜 탭은 반장과 같은 줄 목록, 판은 [도면으로 보기] = ?tab=parts)
PART_URL = HOME_URL + "?tab=parts"

# 실측(2026-11-13, SQLite 레인, 파트 없는 생산팀 계정): small(4건) = 9, big(12건) = 9 → 차이 0.
# 아홉 = 로그인 사용자 · 바탕 주문 · 지난 주문 수 · 제작 회차 id · 설정 2(출고 설정 · 물어보기 설정) · 변경 알림
# 이벤트 · 묘비(취소 주문) · 협력사 이름 목록. 행마다 붙는 쿼리는 없다.
ALLOWED_DELTA = 2
# 절대 상한 = 실측 big(9) + 30% ≈ 11.
ABS_QUERY_CAP = 11


def _login(client) -> User:
    user = User(
        username="prod_home_qc", password=generate_password_hash("x"), role="STAFF",
        team="PRODUCTION", name="생산첫화면", is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user


def _seed_order(idx: int) -> int:
    """생산 단계 주문 1건 — 확정 도면 2장, 짝수는 제작 회차까지(제작 대기 · 만드는 중 섞기). 시공일 = 내일 ~ 닷새 뒤
    (``idx % 5 == 0`` 은 내일 = 처음 여는 장 — 띠의 날 줄은 내일부터, 사장님 2026-11-25)."""
    day = (get_today_kst() + datetime.timedelta(days=1 + idx % 5)).isoformat()
    sd = {
        "workflow": {"stage": "PRODUCTION"},
        "parties": {"customer": {"name": f"첫화면{idx}", "phone": f"010-3000-{idx:04d}"}},
        "site": {"address_full": f"서울시 생산구 {idx}"},
        "schedule": {"construction": {"date": day}},
        "items": [{"product_name": "붙박이장", "spec_width": "1500"}],
        "drawing_current_files": [
            {"key": f"orders/{idx}/drawing/a{j}.png", "filename": f"a{j}.png"} for j in range(2)
        ],
    }
    order = Order(
        received_date=get_today_kst().isoformat(), customer_name=f"첫화면{idx}", phone=f"010-3000-{idx:04d}",
        address=f"서울시 생산구 {idx}", product="붙박이장", status="PRODUCTION", manager_name="생산첫화면",
        is_erp_order=True, erp_stage_code="PRODUCTION", erp_construction_date=day, structured_data=sd,
    )
    db_session.add(order)
    db_session.flush()
    if idx % 2 == 0:
        db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    return order.id


#: 안 내려온 주문 씨앗(설계서 2026-11-22-production-drawing-arrival-upgrade §8): 도면 단계 담당 있음 · 없음 · 고객컨펌.
#: 막힌 까닭 · 담당 이름 · 도면 마감은 이미 읽은 행에서 만든다 — 이 주문이 늘어도 쿼리가 늘면 안 된다.
WAIT_KINDS = ("drawing_owner", "drawing_none", "confirm")


def _seed_wait(idx: int, kind: str) -> int:
    """안 내려온 주문 1건 — 내일 · 모레 시공(장에 기다림 칸으로 선다)."""
    day = (get_today_kst() + datetime.timedelta(days=1 + idx % 2)).isoformat()
    stage = "CONFIRM" if kind == "confirm" else "DRAWING"
    sd = {
        "workflow": {"stage": stage},
        "parties": {"customer": {"name": f"기다림{idx}", "phone": f"010-4000-{idx:04d}"}, "manager": {"name": "영업가짜"}},
        "schedule": {"construction": {"date": day}},
        "items": [{"product_name": "신발장", "spec_width": "900"}],
        "drawing_status": "CONFIRMED" if kind == "confirm" else "PENDING",
    }
    if kind != "drawing_none":
        sd["drawing_assignees"] = [{"id": 9000 + idx, "name": f"도면가짜{idx}", "team": "DRAWING"}]
        sd["assignments"] = {"drawing_assignee_user_ids": [9000 + idx]}
    order = Order(
        received_date=get_today_kst().isoformat(), customer_name=f"기다림{idx}", phone=f"010-4000-{idx:04d}",
        address="가짜시", product="신발장", status=stage, manager_name="영업가짜", is_erp_order=True,
        erp_stage_code=stage, erp_construction_date=day, structured_data=sd,
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _seed_waits(start: int, rounds: int) -> None:
    for r in range(rounds):
        for k, kind in enumerate(WAIT_KINDS):
            _seed_wait(start + r * len(WAIT_KINDS) + k, kind)




def test_production_home_query_count_does_not_grow_with_orders(client):
    """주문 4 → 12건으로 늘려도 첫 화면(날짜 탭) 쿼리 수가 늘지 않고, 절대 상한 안이다."""
    _login(client)
    for i in range(4):
        _seed_order(i)
    _seed_waits(500, 1)  # 도면 · 컨펌 기다림 3건(§8)
    warm = client.get(HOME_URL)
    assert warm.status_code == 200
    resp_small, q_small = _count_queries(lambda: client.get(HOME_URL))
    assert resp_small.status_code == 200
    assert "첫화면0" in resp_small.get_data(as_text=True)  # 시드가 실제로 화면에 섰다(빈 화면 재기 방지)

    for i in range(100, 108):  # +8 → 12건
        _seed_order(i)
    _seed_waits(510, 3)  # 기다림 3 → 12건
    resp_big, q_big = _count_queries(lambda: client.get(HOME_URL))
    assert resp_big.status_code == 200
    # 그날 장은 그날 주문만(2026-11-22 §5-2 — 미리 보기 없음): 내일 시공(idx % 5 == 0)인 새 주문이 장에 섰다
    assert "첫화면105" in resp_big.get_data(as_text=True)

    big_html = resp_big.get_data(as_text=True)
    assert "fph-wi__why" in big_html and "담당 없음" in big_html and "fph-sd__dw" in big_html  # 기다림 칸 · 띠 글이 섰다
    delta = q_big - q_small
    assert delta <= ALLOWED_DELTA, f"N+1 회귀 의심: 주문 8건 더해 쿼리 {delta}건 늘었어요(small={q_small}, big={q_big})"
    assert q_big <= ABS_QUERY_CAP, f"절대 쿼리 상한 넘음: big={q_big} > {ABS_QUERY_CAP}"


# 파트 화면(P15-5, 설계서 §15.6 '쿼리 수'): 파트 계정 + 태블릿 코호트는 표시 줄 읽기 한 번(``order_id IN (그날들 생산 주문)``)만
# 더 쓴다 — 카드 수(주문 4건 = 8장 대 12건 = 24장)가 늘어도 같다.
PART_SCREEN_EXTRA_QUERIES = 1


def test_production_home_part_screen_adds_one_query_only(client, monkeypatch):
    """재단 계정 + 태블릿: 카드가 그려진 첫 화면도 주문이 늘어 쿼리가 늘지 않고, 상한은 지금 계약 + 1."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    user = User(
        username="prod_home_qc_part", password=generate_password_hash("x"), role="STAFF",
        team="PRODUCTION", name="김재단", is_active=True, production_part="cut",
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    for i in range(4):
        _seed_order(i)
    _seed_waits(520, 1)
    assert client.get(PART_URL).status_code == 200
    resp_small, q_small = _count_queries(lambda: client.get(PART_URL))
    # 카드가 실제로 섰다(빈 판 재기 방지). 첫 응답은 고른 날(내일) 장만 그린다(11-14) — 내일 주문 1건 = 2장
    assert resp_small.get_data(as_text=True).count("data-pp-card ") == 2

    for i in range(200, 208):
        _seed_order(i)
    _seed_waits(530, 3)
    resp_big, q_big = _count_queries(lambda: client.get(PART_URL))
    assert resp_big.get_data(as_text=True).count("data-pp-card ") == 6  # 내일 3건 = 6장

    assert q_big - q_small <= ALLOWED_DELTA, f"N+1 회귀 의심: small={q_small}, big={q_big}"
    assert q_big <= ABS_QUERY_CAP + PART_SCREEN_EXTRA_QUERIES, f"파트 화면 쿼리 상한 넘음: big={q_big}"


# 날짜 한 장 조각(``?view=day&day=``, 11-14): 날을 누를 때 받는 길. 첫 화면과 같은 자료 경로에서 묘비(취소 주문) 읽기와
# 페이지 틀(셸 머리 · 메뉴)의 설정 읽기 2가 빠진다. 실측(2026-11-14, SQLite 레인, 재단 계정): 페이지 10 · 조각 7(4건 = 12건).
# 일곱 = 로그인 사용자 · 바탕 주문 · 지난 주문 수 · 제작 회차 id · 변경 알림 이벤트 · 협력사 이름 목록 · 표시 줄. 상한 = 7 + 30% ≈ 9.
DAY_PANE_QUERY_CAP = 9


def test_production_home_day_pane_fragment_query_count(client, monkeypatch):
    """재단 계정 + 태블릿: 그 날 장 조각은 그 날 카드만, 쿼리는 첫 화면보다 적고 주문이 늘어도 같다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    user = User(
        username="prod_home_qc_day", password=generate_password_hash("x"), role="STAFF",
        team="PRODUCTION", name="박재단", is_active=True, production_part="cut",
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    for i in range(4):
        _seed_order(i)
    _seed_waits(540, 1)
    day = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    url = f"{PART_URL}&day={day}&view=day"
    assert client.get(url).status_code == 200
    _, q_page = _count_queries(lambda: client.get(f"{PART_URL}&day={day}"))
    resp_small, q_small = _count_queries(lambda: client.get(url))
    assert resp_small.headers["X-FOMS-HOME-DAY"] == day
    assert resp_small.get_data(as_text=True).count("data-pp-card ") == 2  # 내일 주문 1건 = 2장
    assert q_small < q_page, f"조각이 페이지보다 쿼리가 많아요: page={q_page}, day={q_small}"

    for i in range(300, 308):  # +8 → 내일 주문 3건(idx % 5 == 1: 301, 306)
        _seed_order(i)
    _seed_waits(550, 3)
    resp_big, q_big = _count_queries(lambda: client.get(url))
    assert resp_big.get_data(as_text=True).count("data-pp-card ") == 6
    assert q_big - q_small <= ALLOWED_DELTA, f"N+1 회귀 의심: small={q_small}, big={q_big}"
    assert q_big <= DAY_PANE_QUERY_CAP, f"날 조각 쿼리 상한 넘음: big={q_big} > {DAY_PANE_QUERY_CAP}"


# PC(마우스) 첫 화면(설계서 2026-11-21-production-pc-viewer §6 · §11): ERP 둘째 줄 메뉴 · 시공일 칸 · 누가 · 언제 · 늦음 줄은 이미 읽은
# 행에서 만든다(쿼리 0). 날짜 · 찾기 탭 PC 응답도 같은 상한(11) 안이고 주문이 늘어도 늘지 않는다.
PC_COOKIES = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}


@pytest.mark.parametrize("tab", ["", "?tab=all", "?tab=steps"])
def test_production_home_pc_query_count_same_cap(client, monkeypatch, tab):
    """PC 관리자: 날짜 · 찾기 · 내 공정 탭 — 주문 4 → 12건에도 쿼리가 늘지 않고 상한 11 안."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    user = User(username=f"prod_home_qc_pc{tab[-3:]}", password=generate_password_hash("x"), role="ADMIN", team="CS",
                name="관리자", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    for name, value in PC_COOKIES.items():
        client.set_cookie(name, value, domain="localhost")
    for i in range(4):
        _seed_order(i)
    _seed_waits(560, 1)
    url = HOME_URL + tab
    assert client.get(url).status_code == 200
    resp_small, q_small = _count_queries(lambda: client.get(url))
    html = resp_small.get_data(as_text=True)
    assert "foms-prod-home is-pc" in html and '<nav class="erp-pro-nav"' in html and "data-foms-pc-due" in html
    for i in range(400, 408):
        _seed_order(i)
    _seed_waits(570, 3)
    resp_big, q_big = _count_queries(lambda: client.get(url))
    assert resp_big.status_code == 200
    assert q_big - q_small <= ALLOWED_DELTA, f"N+1 회귀 의심: small={q_small}, big={q_big}"
    assert q_big <= ABS_QUERY_CAP, f"PC 첫 화면 쿼리 상한 넘음({tab or 'date'}): big={q_big} > {ABS_QUERY_CAP}"


def _count_queries_and_marks(fn):
    """(결과, 전체 SQL 수, 표시 줄 표 ``production_part_marks`` 를 읽은 SQL 수)."""
    counter = {"n": 0, "marks": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        counter["n"] += 1
        counter["marks"] += "production_part_marks" in statement

    event.listen(engine, "before_cursor_execute", _before)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return result, counter["n"], counter["marks"]


def _fix_drawing(order_id: int) -> None:
    """생산 넘어간 주문 도면 수정 — 도면 2 를 고치는 중으로(자료를 직접 심는다, 2026-11-25 설계서 §3-2)."""
    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["drawing_fix"] = {"fixing": {f"file:{sd['drawing_current_files'][1]['key']}": {"no": 2, "by_name": "김도면"}}}
    order.structured_data = sd
    db_session.commit()


def test_production_home_steps_viewer_reads_marks_once_only_with_per_drawing_blocked_rows(client, monkeypatch):
    """보기만 사람(파트 · 반장 아님)의 '내 공정' 탭 — 도면별로 막힌 줄이 있을 때만 표시 줄 읽기 +1(남은 장이 고치는 도면뿐인 줄을
    [끝] 자리에 보이려고, 2026-11-25 D1 검토 판결 D). 막힌 줄 1개 · 4개는 같은 수(N+1 없음), 0개는 표시 줄 읽기 0(지금 그대로)."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    _login(client)
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    client.set_cookie("foms_vw", "narrow", domain="localhost")
    ids = [_seed_order(i) for i in (0, 2, 4, 6)]  # 짝수 = 제작 회차 있음 → '내 공정' 재단 줄
    url = HOME_URL + "?tab=steps"
    assert client.get(url).status_code == 200
    resp0, q0, m0 = _count_queries_and_marks(lambda: client.get(url))
    assert resp0.status_code == 200 and "첫화면0" in resp0.get_data(as_text=True) and m0 == 0
    _fix_drawing(ids[0])
    resp1, q1, m1 = _count_queries_and_marks(lambda: client.get(url))
    assert resp1.status_code == 200 and (q1, m1) == (q0 + 1, 1)
    for order_id in ids[1:]:
        _fix_drawing(order_id)
    resp4, q4, m4 = _count_queries_and_marks(lambda: client.get(url))
    assert resp4.status_code == 200 and (q4, m4) == (q1, 1), f"막힌 줄 4개: {q4} (1개: {q1})"


# 생산 도면 펜 기록(설계서 2026-11-28-production-pen-record §8 '쿼리' · §9-1): 스위치 꺼짐 = 지금 그대로(+0 — 기록 표를 안 읽고 판 설정에
# ``pen`` 이 없다), 켬 = 판 한 번에 기록 머리 읽기 +1(기록이 없어도 · 여러 장이어도 같다 — 카드 수와 무관).
PEN_SWITCH = "FOMS_PRODUCTION_PEN_RECORD"
PEN_EXTRA_QUERIES = 1


def _count_queries_and_notes(fn):
    """(결과, 전체 SQL 수, 펜 기록 표 ``production_drawing_notes`` 를 읽은 SQL 수)."""
    counter = {"n": 0, "notes": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        counter["n"] += 1
        counter["notes"] += "production_drawing_notes" in statement

    event.listen(engine, "before_cursor_execute", _before)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return result, counter["n"], counter["notes"]


def test_production_home_pen_record_off_adds_nothing_on_adds_one(client, monkeypatch):
    from models import ProductionDrawingNote  # noqa: PLC0415

    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    monkeypatch.delenv(PEN_SWITCH, raising=False)
    user = User(username="prod_home_qc_pen", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="김재단", is_active=True, production_part="cut", production_pen_write=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    ids = [_seed_order(i) for i in range(4)]
    assert client.get(PART_URL).status_code == 200
    resp_off, q_off, notes_off = _count_queries_and_notes(lambda: client.get(PART_URL))
    html_off = resp_off.get_data(as_text=True)
    assert html_off.count("data-pp-card ") == 2 and "data-foms-parts-config" in html_off
    assert notes_off == 0 and "&#34;pen&#34;" not in html_off  # 꺼짐 = 기록 표 0 · 판 설정 그대로

    monkeypatch.setenv(PEN_SWITCH, "on")
    resp_on, q_on, notes_on = _count_queries_and_notes(lambda: client.get(PART_URL))
    assert resp_on.status_code == 200 and "&#34;pen&#34;" in resp_on.get_data(as_text=True)
    assert (q_on, notes_on) == (q_off + PEN_EXTRA_QUERIES, 1), f"off={q_off}, on={q_on}"

    other = User(username="prod_home_qc_pen2", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                 name="오재단", is_active=True, production_pen_write=True)
    db_session.add(other)
    db_session.commit()
    for order_id in ids:  # 장마다 두 사람 기록이 있어도 같은 한 번(N+1 없음 — 설계서 2026-12-19 §5-2)
        for j in range(2):
            for owner in (user, other):
                db_session.add(ProductionDrawingNote(order_id=order_id, drawing_key=f"orders/{order_id - ids[0]}/drawing/a{j}.png",
                                                     objects=[], base_w=1478, base_h=1040, updated_by_name=owner.name,
                                                     owner_user_id=owner.id, owner_name=owner.name))
    db_session.commit()
    resp_many, q_many, notes_many = _count_queries_and_notes(lambda: client.get(PART_URL))
    assert resp_many.status_code == 200 and (q_many, notes_many) == (q_on, 1), f"on={q_on}, many={q_many}"
    assert q_many <= ABS_QUERY_CAP + PART_SCREEN_EXTRA_QUERIES + PEN_EXTRA_QUERIES


# 날짜 되풀이 고침 — 새 코드는 요청 하나에서 같은 날짜 글자를 한 번만 바꾸고, 답은 옛 코드와 같다.
def _count_date_texts(app, monkeypatch, build, user) -> tuple[list, list[str]]:
    """생산 홈의 행을 요청 하나 안에서 만들고, 그 행과 날짜로 바꾼 글자를 차례대로 준다."""
    seen: list[str] = []
    real = construction_dates.split_date_text
    with monkeypatch.context() as patch, app.test_request_context(HOME_URL):
        patch.setattr(construction_dates, "split_date_text", lambda raw: seen.append(raw) or real(raw))
        rows = build(db_session, user)[0]
    return rows, [raw for raw in seen if isinstance(raw, str)]


def test_new_home_turns_each_date_text_into_a_date_once(client, monkeypatch):
    user = _login(client)
    for i in range(12):
        _seed_order(i)
    _seed_waits(500, 2)
    old_rows, old_texts = _count_date_texts(client.application, monkeypatch, old_home.build_production_home, user)
    new_rows, new_texts = _count_date_texts(client.application, monkeypatch, new_home.build_production_home, user)
    assert len(new_rows) >= 12 and repr(new_rows) == repr(old_rows)
    assert len(old_texts) > len(set(old_texts))  # 옛 코드는 같은 글자를 되풀이한다
    assert len(new_texts) == len(set(new_texts)) and set(new_texts) == set(old_texts)


def test_request_dates_answer_the_same_as_the_old_functions(client):
    texts = ["2026-11-05, 2026-11-17", "2026/11/5,20261117", "2026-02-30", "", "없음", "2026-11-05,2026-11-05", None,
             20261105, ["2026-11-05"], True]
    docs = [None, [], {}, {"schedule": []}, {"schedule": {"construction": "2026-11-05"}}]
    docs += [{"schedule": {"construction": {"date": a}}, "items": [{"construction_date": b}, "글"]} for a in texts for b in texts]
    first = datetime.date(2025, 12, 20)
    days = [first + datetime.timedelta(days=n) for n in range(0, 420, 5)]
    with client.application.test_request_context("/"):
        for text in texts * 2:
            assert request_dates.split_date_text(text) == construction_dates.split_date_text(text)
        for doc in docs:
            assert request_dates.all_construction_dates(doc) == construction_dates.all_construction_dates(doc)
            assert request_dates.production_split_note(doc) == construction_dates.production_split_note(doc)
            assert request_dates.order_construction_dates(doc) == item_construction_done.order_construction_dates(doc)
        for start in days:
            for end in days:
                assert request_dates.business_days_between(start, end) == business_calendar.business_days_between(start, end)
        request_dates.split_date_text(texts[0]).clear()  # 받은 목록을 고쳐도 다음 답은 그대로다
        assert request_dates.split_date_text(texts[0]) == ["2026-11-05", "2026-11-17"]


def test_holidays_are_read_once_and_follow_a_changed_table(client, monkeypatch):
    turned: list[str] = []

    def read(text: str) -> datetime.date:
        turned.append(text)
        return datetime.date.fromisoformat(text)

    table = {2026: {"2026-11-04", "2026-11-07"}}  # 수요일과 토요일
    monkeypatch.setattr(business_calendar, "get_holidays_kr", lambda year: table[year])
    monkeypatch.setattr(request_dates, "datetime", SimpleNamespace(date=SimpleNamespace(fromisoformat=read)))
    monday, friday = datetime.date(2026, 11, 2), datetime.date(2026, 11, 6)
    with client.application.test_request_context("/"):
        assert [request_dates.business_days_between(monday, friday) for _ in range(50)] == [3] * 50
        assert sorted(turned) == ["2026-11-04", "2026-11-07"]
        table[2026] = {"2026-11-04", "2026-11-05"}
        assert request_dates.business_days_between(monday, friday) == 2
