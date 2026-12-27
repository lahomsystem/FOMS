"""통합 검색의 옛 코드와 새 코드가 같은 자료에 똑같이 답하는지.

자료 답과 화면 조각의 글자뿐 아니라 응답 머리, DB 에 보낸 SQL 과 값, 그 차례와 횟수까지 견준다.
SQL 과 값이 같으면 DB 가 찾는 길도 같다.
"""

from __future__ import annotations

import datetime
import json
from typing import Any, NamedTuple
from urllib.parse import quote

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.areas.search.queries import orders as new_orders
from foms.areas.search.schemas import terms as new_terms
from foms.areas.search.service import candidates as new_candidates
from foms.areas.search.service import hits as new_hits
from foms.areas.search.service import match as new_match
from foms.platform import area_switch
from foms.services import foms_unified_search as old_search
from foms.services.common import menu_choice
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import PARTNER_ROLE, Order, OrderFreelancerLink, PartnerOrg
from tests.domains.test_auth_finance import _login, _make_user

URL = "/api/foms/search"
#: 부를 때마다 값이 달라지는 머리글. 이름이 있는지만 견준다.
CHANGING_HEADERS = {"Server-Timing", "X-FOMS-REQ-DIAG", "X-Request-ID", "Set-Cookie", "Date"}
ACCOUNTS = [
    ("ADMIN", None), ("MANAGER", "CS"), ("STAFF", "SALES"), ("STAFF", "DRAWING"), ("STAFF", "PRODUCTION"),
    ("STAFF", "SHIPMENT"), ("STAFF", "CONSTRUCTION"), ("VIEWER", None), ("FREELANCER", "SALES"),
]
#: 갈래마다 검색어. 뒤의 답은 관리자가 물었을 때 무엇이 걸려야 하는지다(None 은 아무것도 걸리지 않음).
KINDS: dict[str, dict[str, int | None]] = {
    "한 글자": {"김": 101, "7": 7788},
    "두 글자": {"가나": 201, "김가": 101},
    "초성": {"ㄱㄱㄴ": 101, "ㅇㅅ": 401, "ㄱ ㄱ": 101},
    "전화 뒤 네 자리": {"5678": 101, "9911": 301},
    "주문 번호": {"7788": 7788, "#7788": 7788, "# 301": None},
    "주소": {"부산 언덕길": 301, "언덕길 부산": 301},
    "없는 말": {"없는말": None, "ㅋㅋㅋ": None, "#999999": None},
    "지난 주문만": {"옛손님": 401, "제주 옛집": 401},
}
WORDS = [word for words in KINDS.values() for word in words]
ODD_WORDS = [
    "", "   ", "%", "_", "'", "<b>", "\\", "#", "  김가나  ", "010-1234-5678", "01012345678", "1234", "김가나 부산", "부산 김가나",
    "김가나 없는말", "김가나 5678", "부산 9911", "DRAWING", "2000000000", "2000000001", "0", "-5", "주문자", "맡은사람", "2026-04-05", "시공날", "붙박이", "속품목",
    "2026-05-06", "사는이", "010-7777-8888", "큰길", "작은길", "협력손님", "지운손님", "도면손님", "그림손님", "칸이름", "문서이름", "빈손님",
    "가나 도면장", "ERP Order", "ㄱ나", "ㅈㅇㅅㄴ", "신발장", "긴주소",
]
GROUPS = ["", "all", "customer", "order", "drawing", "DRAWING", " order ", "xyz"]


class Answer(NamedTuple):
    """한 번 불러 나온 모든 것."""

    status: int
    body: bytes
    headers: list[tuple[str, str]]
    sql: list[tuple[str, str]]


def _doc(name: str | None = None, phone: str | None = None, **parts: Any) -> dict[str, Any]:
    return {"parties": {"customer": {"name": name, "phone": phone}, **parts.pop("people", {})}, **parts}


def _order(number: int, name: str = "", *, is_mine: bool = False, **columns: Any) -> Order:
    given = {
        "received_date": "2026-03-01", "phone": "", "address": "", "product": "", "status": "RECEIVED", "is_erp_order": True,
        "erp_stage_code": columns.get("status", "RECEIVED"), "manager_name": "맡은사람" if is_mine else "남의담당", "structured_data": None,
        "created_at": datetime.datetime(2026, 2, 1) + datetime.timedelta(hours=number), **columns,
    }
    return Order(id=number, customer_name=name, **given)


def _orders(partner: int) -> list[Order]:
    """이름 · 전화 · 주소 · 도면이 여러 꼴로 적힌 주문."""
    stages = ["RECEIVED", "DRAWING", "MEASURE", "COMPLETED", "CONSTRUCTION"]
    crowd = [
        _order(101 + at, "김가나", is_mine=at % 2 == 0, status=stages[at % 5], phone="010-1234-5678", address="부산 바닷가 7",
               product="붙박이장", structured_data=_doc("김가나", "010-1234-5678", workflow={"stage": stages[at % 5]}))
        for at in range(12)
    ]
    older = [
        _order(401 + at, "옛손님", is_mine=at % 3 == 0, is_erp_order=False, status="COMPLETED", phone="010-0000-4433",
               address="제주 옛집 4", product="신발장", structured_data=_doc("옛손님"),
               created_at=datetime.datetime(2025, 1, 30) - datetime.timedelta(days=at))
        for at in range(10)
    ]
    dates = {"measurement": {"date": "2026-04-05"}, "construction": {"date": "2026-05-06"}}
    people = {"manager": {"name": "맡은사람"}, "orderer": {"name": "주문자"}, "buyer": {"name": "사는이", "phone": "010-7777-8888"}}
    return [
        *crowd, *older,
        # 이름이 같은 것 · 앞이 같은 것 · 가운데가 같은 것 · 이름이 아닌 칸만 같은 것. 최근 것일수록 덜 맞는다.
        _order(201, "가나", is_mine=True, structured_data=_doc("가나")),
        _order(202, "가나다", structured_data=_doc("가나다")),
        _order(203, "새가나", is_mine=True, structured_data=_doc("새가나")),
        _order(204, "박다라", product="가나 도면장", status="DRAWING", structured_data=_doc("박다라", items=[{"name": "속품목"}, "글"])),
        _order(301, "박다라", is_mine=True, phone="010-0000-9911", address="부산 언덕길 8", product="신발장",
               structured_data=_doc("박다라", "010-0000-9911", schedule=dates, people=people, site={"address_full": "부산 언덕길 8"})),
        _order(302, "칸이름", address="큰길 1", structured_data=_doc("문서이름", site={"address_main": "작은길 2"}, schedule=dates)),
        _order(303, "도면손님", status="D. 도면", erp_stage_code=None, structured_data=_doc("도면손님"), address="-"),
        _order(304, "그림손님", blueprint_image_url="/plan.png", structured_data=_doc("그림손님"), address="ERP Order"),
        _order(305, "그림손님", structured_data=_doc("그림손님", drawing={"status": "DONE"}), product="붙박이 그림손님"),
        _order(306, "", product="빈손님", status="DRAWING", structured_data={"parties": [], "site": None, "schedule": "", "items": {}}),
        _order(307, "긴주소", address="긴주소 " + "가" * 200, phone="010-1234-0000", structured_data={"schedule": {"measurement": None}}),
        _order(308, "협력손님", partner_org_id=partner, status="MEASURE", structured_data=_doc("협력손님", "010-1234-5678", schedule=dates)),
        _order(309, "지운손님", status="DELETED", structured_data=_doc("지운손님")),
        _order(310, "옛손님", is_erp_order=False, status="DELETED"),
        _order(311, "김빈날", is_mine=True, is_erp_order=False, status="MEASURED", created_at=None, product="붙박이장"),
        # 번호와 똑같은 숫자가 다른 주문의 전화에 있다. 번호가 같은 것이 먼저다.
        _order(7788, "번호손님", structured_data=_doc("번호손님"), created_at=datetime.datetime(2025, 1, 1)),
        *(_order(7801 + at, "이전화", is_mine=True, phone=f"010-{7788 + at % 2}-{7788 - at % 2}",
                 structured_data=_doc("이전화", f"010-{7788 + at % 2}-{7788 - at % 2}")) for at in range(9)),
    ]


@pytest.fixture()
def world(app) -> dict[str, Any]:
    """누구의 주문인지 · 단계 · 자료 꼴이 고루 섞인 주문."""
    partner = PartnerOrg(name="가짜협력사")
    db_session.add(partner)
    db_session.flush()
    orders = _orders(partner.id)
    db_session.add_all(orders)
    db_session.commit()
    return {"ids": [order.id for order in orders], "partner": partner.id}


@pytest.fixture()
def ask(app, client, monkeypatch):
    """같은 주소를 옛 코드와 새 코드에 보내 모두 같은지 보고, 그 답을 돌려준다."""
    seen: list[tuple[str, str]] = []
    warm: list[bool] = []
    for limiter in app.extensions["limiter"]:  # 수백 번 불러도 '너무 많이 불렀다'는 답끼리 견주지 않게.
        monkeypatch.setattr(limiter, "enabled", False)

    def note(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        if "area_switches" not in str(parameters):
            seen.append((statement, "" if "SET last_login" in statement else str(parameters)))

    def once(url: str, areas: str, signed_in: dict[str, Any]) -> Answer:
        monkeypatch.setenv(area_switch.LOCAL_ENV, areas)
        menu_choice.clear_cache()  # 메뉴 기본값은 30초 동안 기억된다. 매번 비워야 읽는 횟수가 흔들리지 않는다.
        with client.session_transaction() as session:
            session.clear()
            session.update(signed_in)
        db_session.remove()
        seen.clear()
        got = client.get(url)
        headers = sorted((name, "" if name in CHANGING_HEADERS else value) for name, value in got.headers)
        return Answer(got.status_code, got.data, headers, list(seen))

    def both(word: str | None, group: str = "", kind: str = "") -> Answer:
        given = {"q": word, "group": group or None}
        url = f"{URL}{kind}?" + "&".join(f"{name}={quote(value)}" for name, value in given.items() if value is not None)
        with client.session_transaction() as session:
            signed_in = dict(session)
        if not warm:  # 처음 한 번만 읽어 담아 두는 값을 채워 옛것과 새것의 처지를 같게 한다.
            once(f"{URL}/fragment?q=1", "", signed_in)
            warm.append(True)
        old, new = (once(url, areas, signed_in) for areas in ("", "search"))
        for field in Answer._fields:
            assert getattr(new, field) == getattr(old, field), f"{url}: {field}"
        return new

    event.listen(engine, "before_cursor_execute", note)
    yield both
    event.remove(engine, "before_cursor_execute", note)


def _log_in(client, world: dict[str, Any], role: str, team: str | None) -> None:
    is_freelancer = role == "FREELANCER"
    user = _make_user("STAFF" if is_freelancer else role, team)
    user.name = "맡은사람"
    db_session.commit()
    if is_freelancer:
        save_freelancer(
            db_session, user.id,
            {"match_name": "맡은사람", "start_month": "2020-01", "tax_type": "NONE", "active": True},
            base_version=load_settings(db_session)[0], actor_user_id=None,
        )
        db_session.add_all(
            OrderFreelancerLink(order_id=order_id, user_id=user.id, relation="CREATOR") for order_id in world["ids"][::2]
        )
        db_session.commit()
    _login(client, user)


def _found(answer: Answer) -> set[int]:
    return {line["order_id"] for lines in json.loads(answer.body)["data"].values() for line in lines}


def test_parts_are_the_same(world) -> None:
    """주소로는 닿지 않는 값까지, 함수끼리 바로 견준다."""
    words = [*WORDS, *ODD_WORDS, "ㄲㅎ", "가 나", "12345", "박다라 신발장", "박다라 301", "박다라 9911", "그림손님 305", "그림손님 붙박이"]
    texts = [None, "", "까힣", "가나 다", "ABC 가", "ㄱㄴ", "힣각", "가\n나", *words]
    for word in words:
        assert new_terms._search_tokens(word) == old_search._search_tokens(word)
        assert new_terms._is_four_digit_query(word) == old_search._is_four_digit_query(word)
        assert new_terms.is_chosung_query(word) == old_search.is_chosung_query(word)
        assert new_terms._to_chosung(word) == old_search._to_chosung(word)
        for text in texts:
            assert new_match.matches_query(text, word) == old_search.matches_query(text, word), (text, word)
            for digits in (None, "", "01012345678"):
                assert new_match._matches_phone(text, digits, word) == old_search._matches_phone(text, digits, word)
    # 저장하지 않은 주문으로 단계 칸이 서로 다르거나, 소문자이거나, 둘 다 빈 때까지 본다.
    odd_stages = [("DRAWING", "RECEIVED"), ("RECEIVED", "DRAWING"), (None, "drawing"), ("drawing", None), (None, None)]
    unsaved = [_order(900 + at, "김가나", erp_stage_code=code, status=status) for at, (code, status) in enumerate(odd_stages)]
    for order in [*db_session.query(Order).all(), *unsaved]:
        for name in ("_order_customer_name", "_order_phone", "_order_address", "_order_extra_text_fields"):
            assert getattr(new_match, name)(order) == getattr(old_search, name)(order), (order.id, name)
        for name in ("_order_stage_label", "_order_schedule_dates", "_order_schedule_summary"):
            assert getattr(new_hits, name)(order) == getattr(old_search, name)(order), (order.id, name)
        for word in words:
            assert new_match._classify_order_hit(order, word) == old_search._classify_order_hit(order, word), (order.id, word)
            assert new_hits._relevance_rank(order, word) == old_search._relevance_rank(order, word), (order.id, word)
        for matched in ({"customer"}, {"order"}, {"drawing"}, {"customer", "order", "drawing"}):
            made = []
            for module in (old_search, new_hits):
                buckets: dict[str, list[dict[str, Any]]] = {"customer": [], "order": [], "drawing": []}
                for _twice in range(2):
                    module._append_order_hits(buckets, order, matched, "김가나", limit_per_group=1)
                made.append(buckets)
            assert json.dumps(made[0]) == json.dumps(made[1]), order.id


def test_address_without_a_word_is_the_same(client, ask, world) -> None:
    """검색어나 묶음을 아예 적지 않은 주소."""
    _log_in(client, world, "ADMIN", None)
    for kind in ("", "/fragment"):
        for group in ("", "order", " DRAWING "):
            assert ask(None, group, kind).status == 200
            ask("그림손님", group, kind)


def test_each_kind_of_word_finds_its_order(client, ask, world) -> None:
    """검색어 여덟 갈래가 저마다 정말로 걸리는지. 옛것과 새것이 함께 비어 있으면 견준 것이 아니다."""
    _log_in(client, world, "ADMIN", None)
    for kind, words in KINDS.items():
        for word, expected in words.items():
            found = _found(ask(word))
            if expected is None:
                assert not found, (kind, word)
            elif expected == 401:  # 옛손님은 열 명이라 여덟 건까지만 나온다. 다른 손님이 섞이지 않는지 본다.
                assert found and found <= set(range(401, 411)), (kind, word)
            elif len(word) == 1 or expected == 101:
                assert found, (kind, word)  # 여덟 건이 넘게 걸려 어느 주문인지는 자리에 따라 다르다.
            else:
                assert expected in found, (kind, word)


def test_no_way_to_know_my_orders_is_the_same(client, ask, world, monkeypatch) -> None:
    """누구 주문인지 가릴 조건이 하나도 없으면 한 건도 보여 주지 않는다."""
    _log_in(client, world, "STAFF", "CONSTRUCTION")
    for module in (old_search, new_orders):
        monkeypatch.setattr(module, "build_mine_sql_filter", lambda _user: [])
    assert not _found(ask("김가나"))


def test_wide_name_match_is_checked_again(client, ask, world, monkeypatch) -> None:
    """DB 조건이 남의 주문까지 잡아도 한 번 더 걸러 내 것만 보인다."""
    _log_in(client, world, "STAFF", "CONSTRUCTION")
    for module in (old_search, new_orders):
        monkeypatch.setattr(module, "build_mine_sql_filter", lambda _user: [Order.id > 0])
    assert _found(ask("김가나")) and 102 not in _found(ask("김가나"))
    assert _found(ask("옛손님")) == {401, 404, 407, 410}


def test_row_limits_are_the_same(client, ask, world, monkeypatch) -> None:
    """읽는 줄 수의 한도에 걸릴 때도 같은지. 한도를 낮춰 이 자료로도 걸리게 한다."""
    assert new_orders._MAX_SQL_ROWS == old_search._MAX_SQL_ROWS
    assert new_orders._MAX_HISTORY_FALLBACK_ROWS == old_search._MAX_HISTORY_FALLBACK_ROWS
    assert new_candidates._MAX_CHOSUNG_HITS == old_search._MAX_CHOSUNG_HITS
    _log_in(client, world, "ADMIN", None)
    for rows, history in ((1, 200), (3, 200), (5, 4), (12, 200), (13, 3), (300, 2), (300, 1)):
        for module in (old_search, new_orders, new_hits):
            monkeypatch.setattr(module, "_MAX_SQL_ROWS", rows)
        for module in (old_search, new_candidates):
            monkeypatch.setattr(module, "_MAX_HISTORY_FALLBACK_ROWS", history)
        for word in ("김가나", "가나", "김", "신발장", "붙박이", "5678", "7788"):
            ask(word)


def test_partner_and_signed_out_are_the_same(client, ask, world) -> None:
    assert {ask("김가나", kind=kind).status for kind in ("", "/fragment")} <= {302, 401}
    user = _make_user("STAFF", "SALES")
    user.role, user.partner_org_id = PARTNER_ROLE, world["partner"]
    db_session.commit()
    _login(client, user)
    assert {ask(word, kind=kind).status for word in ("협력손님", "김가나") for kind in ("", "/fragment")} == {403}


@pytest.mark.parametrize("role, team", [("ADMIN", None), ("STAFF", "CONSTRUCTION")])
def test_one_group_is_the_same(client, ask, world, role, team) -> None:
    _log_in(client, world, role, team)
    for word in ("김가나", "가나", "7788", "ㄱ", "그림손님", "옛손님", "없는말", ""):
        for group in GROUPS:
            for kind in ("", "/fragment"):
                assert ask(word, group, kind).status == 200


def test_candidates_are_the_same(world) -> None:
    """후보를 고르는 함수가 같은 주문을 같은 차례로 주는지."""
    scope = Order.manager_name == "맡은사람"
    for word in [*WORDS, *ODD_WORDS]:
        for limit in (1, 2, 500):
            for chosen in (None, scope):
                old, new = (
                    module.chosung_matching_order_ids(db_session, word, scope=chosen, limit=limit)
                    for module in (old_search, new_candidates)
                )
                assert new == old, word
        for chosen in (None, scope):
            old_rows, old_terms = old_search._base_orders_query(db_session, word, chosen)
            new_rows, new_term_rows = new_candidates._base_orders_query(db_session, word, chosen)
            assert (new_rows, new_term_rows) == (old_rows, old_terms), word
            for erp_rows in (None, old_terms):
                old = old_search._history_style_orders_query(db_session, word, chosen, erp_rows=erp_rows)
                assert new_candidates._history_style_orders_query(db_session, word, chosen, erp_rows=erp_rows) == old, word


def test_reading_stops_at_the_same_place(world) -> None:
    """세 묶음이 다 차면 지난 주문은 읽지 않고, 빈 검색어는 아무것도 읽지 않는다. 답과 보낸 SQL 을 함께 견준다."""
    sent: list[tuple[str, str]] = []

    def note(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        sent.append((statement, str(parameters)))

    def told(find: Any, word: str, **options: Any) -> tuple[Any, list[tuple[str, str]]]:
        db_session.expire_all()
        sent.clear()
        return find(db_session, word, **options), list(sent)

    event.listen(engine, "before_cursor_execute", note)
    try:
        reads = {}
        for word in ("", "김가나", "옛손님", "그림손님"):
            for limit in (1, 8):
                new = told(new_hits._collect_search_hits, word, limit_per_group=limit)
                assert new == told(old_search._collect_search_hits, word, limit_per_group=limit), (word, limit)
                reads[word, limit] = len(new[1])
            assert told(new_hits.search_unified, word) == told(old_search.search_unified, word), word
    finally:
        event.remove(engine, "before_cursor_execute", note)
    assert reads["", 8] == 0 < reads["그림손님", 1] < reads["그림손님", 8]


@pytest.mark.parametrize("role, team", ACCOUNTS)
def test_search_is_the_same(client, ask, world, role, team) -> None:
    _log_in(client, world, role, team)
    found = {word: _found(ask(word)) for word in [*WORDS, *ODD_WORDS]}
    pieces = [ask(word, kind="/fragment").body.decode() for word in [*WORDS, *ODD_WORDS]]
    # 같은 것이 빈 답끼리 같은 것이 아닌지: 찾은 조각과 못 찾은 조각이 함께 있어야 한다.
    assert any("data-search-result" in piece for piece in pieces) and any("검색 결과가 없습니다." in piece for piece in pieces)
    assert any("전체 결과 보기" in piece for piece in pieces) == (team != "CONSTRUCTION")
    everything = set().union(*found.values())
    assert not everything & {309, 310}
    if role == "FREELANCER":
        assert everything and everything <= set(world["ids"][::2])
    elif team == "CONSTRUCTION":
        assert everything and 302 not in everything and 201 in everything
    else:
        assert {102, 302, 308} <= everything
