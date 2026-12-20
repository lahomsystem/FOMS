"""완료 화면 초성 찾기 — 필요한 칸만 읽는 새 길이 옛 길(줄째 읽기)과 같은 주문을 같은 순서로 돌려준다 (PGTEST-00 lane).

SQLite 시험은 ``structured_data["parties"]["customer"]`` 가 JSON 글자로 돌아온다. PostgreSQL 에서는
``->`` 연쇄로 나가고 드라이버가 사전으로 풀어 준다. 그 모양에서도 맞춤 결과가 같은지는 여기서만 잴 수 있다.
``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest).
"""
from __future__ import annotations

from sqlalchemy import event

from foms.api.cs import dashboard as dash
from foms.services.cs.completion_chosung_scan import completion_order_matches_query, load_chosung_matches
from models import Order
from tests.support.whole_document_sql import whole_document_refs


def _mk(session, name, *, phone="010-2000-0000", address="서울", product="붙박이", manager=None, sd="auto"):
    if sd == "auto":
        sd = {"parties": {"customer": {"name": name, "phone": phone}}}
    order = Order(received_date="2026-01-01", customer_name=name, phone=phone, address=address, product=product,
                  manager_name=manager, status="COMPLETED", is_erp_order=True, structured_data=sd)
    session.add(order)
    return order


def _old_ids(base, query):
    candidates = base.order_by(Order.id.desc()).limit(dash._COMPLETION_CHOSUNG_SCAN_LIMIT).all()
    return [o.id for o in candidates if completion_order_matches_query(o, query)][: dash._COMPLETION_SEARCH_LIMIT]


def test_chosung_new_path_matches_old_path_on_postgres(pg_session):
    _mk(pg_session, "홍길동")
    _mk(pg_session, "김철수", address="가나다동 12")
    _mk(pg_session, "박영희", manager="가나다")
    _mk(pg_session, "이순신", phone="가나다")
    _mk(pg_session, "가나다라", sd={"parties": {"customer": "문자열"}})
    _mk(pg_session, "가나다마", sd={"parties": {"customer": {"name": 123}}})
    _mk(pg_session, "다른이름", sd={"parties": {"customer": {"name": "사아자", "phone": None}}})
    _mk(pg_session, "가나다사", sd=None)
    _mk(pg_session, "가나다아", sd={"parties": ["x"]})
    _mk(pg_session, "무관한사람", address="부산", product="책장")
    pg_session.flush()

    base = dash._completion_base_query(pg_session)
    for q in ("ㅎㄱㄷ", "ㄱㄴㄷ", "ㅂㅇㅎ", "ㅇㅅㅅ", "ㅅㅇㅈ", "ㄷㄹㅇㄹ", "ㅋㅋㅋ"):
        assert [o.id for o in load_chosung_matches(base, q)] == _old_ids(base, q), q
    assert [o.customer_name for o in load_chosung_matches(base, "ㅅㅇㅈ")] == ["다른이름"]


def test_chosung_first_read_never_carries_the_whole_document(pg_session):
    """1번 읽기(최신 2,000건)는 문서 통째를 어떤 이름 · 어떤 함수로도 싣지 않는다. 2번 읽기만 줄째다."""
    _mk(pg_session, "홍길동")
    _mk(pg_session, "무관한사람", address="부산", product="책장")
    pg_session.flush()
    seen: list[str] = []

    def grab(conn, cursor, statement, *args):
        seen.append(statement)

    engine = pg_session.get_bind()
    event.listen(engine, "before_cursor_execute", grab)
    try:
        found = load_chosung_matches(dash._completion_base_query(pg_session), "ㅎㄱㄷ")
    finally:
        event.remove(engine, "before_cursor_execute", grab)
    assert [o.customer_name for o in found] == ["홍길동"]
    assert len(seen) == 2, seen
    assert "->" in seen[0] and whole_document_refs(seen[0]) == [], seen[0]
    assert whole_document_refs(seen[1]) and " IN " in seen[1].split("WHERE", 1)[1]
