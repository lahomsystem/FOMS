"""완료 화면 초성 찾기 — 필요한 칸만 읽는 새 길이 옛 길(줄째 읽기)과 같은 주문을 같은 순서로 돌려준다 (PGTEST-00 lane).

SQLite 시험은 ``structured_data["parties"]["customer"]`` 가 JSON 글자로 돌아온다. PostgreSQL 에서는
``->`` 연쇄로 나가고 드라이버가 사전으로 풀어 준다. 그 모양에서도 맞춤 결과가 같은지는 여기서만 잴 수 있다.
``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest).
"""
from __future__ import annotations

from foms.api.cs import dashboard as dash
from foms.services.cs.completion_chosung_scan import completion_order_matches_query, load_chosung_matches
from models import Order
from tests.domains.test_completion_search_api import CHOSUNG_SPECIAL, CHOSUNG_WINDOW, seed_chosung_window
from tests.support.whole_document_sql import assert_thin_read, capture_reads, whole_document_refs

# 1번 읽기 허용 목록 — 맞춰 볼 칸 일곱과 parties.customer 가지 하나.
FIRST_READ_COLUMNS = [
    "orders.id AS orders_id", "orders.customer_name AS orders_customer_name", "orders.phone AS orders_phone",
    "orders.erp_phone_digits AS orders_erp_phone_digits", "orders.product AS orders_product",
    "orders.address AS orders_address", "orders.manager_name AS orders_manager_name",
    "(orders.structured_data -> %(structured_data_1)s) -> %(param_1)s AS customer_branch",
]
FIRST_READ_NAMES = ["orders_id", "orders_customer_name", "orders_phone", "orders_erp_phone_digits",
                    "orders_product", "orders_address", "orders_manager_name", "customer_branch"]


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


def _branch(sd):
    """PostgreSQL ``(sd -> 'parties') -> 'customer'`` 와 같은 값 — 객체가 아니면 NULL."""
    parties = sd.get("parties") if isinstance(sd, dict) else None
    return parties.get("customer") if isinstance(parties, dict) else None


def test_chosung_first_read_never_carries_the_whole_document(pg_session):
    """1번 읽기(최신 2,000건)는 허용 목록 그대로다 — 정해 둔 칸 · 경로만, DB 가 돌려준 값도 그 칸 값뿐이다.

    칸 목록 글자 · 경로 바인드 값 · 돌려받은 칸 이름을 맞대고, 받은 줄을 표본에서 계산한 줄과 맞댄다.
    통째 문서를 어떤 이름 · 함수 · 바인드로 한 칸 더 싣거나 경로를 바꾸면 깨진다. 2번 읽기만 줄째다.
    """
    made = [_mk(pg_session, "홍길동"), _mk(pg_session, "무관한사람", address="부산", product="책장"),
            _mk(pg_session, "가나다라", sd={"parties": {"customer": "문자열"}}),
            _mk(pg_session, "가나다사", sd=None), _mk(pg_session, "가나다아", sd={"parties": ["x"]})]
    pg_session.flush()
    found, reads = capture_reads(pg_session.get_bind(),
                                 lambda: load_chosung_matches(dash._completion_base_query(pg_session), "ㅎㄱㄷ"))
    assert [o.customer_name for o in found] == ["홍길동"]
    assert len(reads) == 2, [r.sql for r in reads]
    assert_thin_read(reads[0], columns=FIRST_READ_COLUMNS, binds=["parties", "customer"], names=FIRST_READ_NAMES)
    want = [(o.id, o.customer_name, o.phone, o.erp_phone_digits, o.product, o.address, o.manager_name,
             _branch(o.structured_data)) for o in sorted(made, key=lambda o: o.id, reverse=True)]
    assert reads[0].rows == want
    assert whole_document_refs(reads[1].sql) and _order_ids_of(reads[1]) == [o.id for o in found]


def _order_ids_of(read):
    """줄째 읽기가 DB 에서 실제로 받아 온 주문 번호들(받은 차례 그대로)."""
    assert read.names and read.rows is not None, read.sql
    pos = read.names.index("orders_id")
    return [r[pos] for r in read.rows]


def test_screen_search_reads_whole_rows_only_for_matched_orders_any_length(pg_session):
    """화면 길(``_load_completion_orders``)로 초성 1~5자를 찾을 때마다 읽기 둘 — 얇은 1번 · 맞은 주문만 2번.

    2번 읽기가 DB 에서 받아 온 주문 번호는 표본에서 따로 정한 "맞는 주문"과 정확히 같다. 훑은 주문을
    다 줄째 읽거나(결과만 나중에 깎아도) 초성이 길 때 옛 길(2,000건 통째)로 돌아가면 깨진다.
    """
    want_names = {
        "ㄱ": None,  # 한 자는 맞는 주문이 많다 — 옛 길(통째 읽고 같은 맞춤 함수)로 따로 셈한다
        "ㄱㄴ": None,
        "ㄱㄴㄷ": ["가나다라마", "가나다라", "가나다"],
        "ㄱㄴㄷㄹ": ["가나다라마", "가나다라"],
        "ㄱㄴㄷㄹㅁ": ["가나다라마"],
        "ㅎㄱㄷㅅㅇ": [],
        "ㅋㅋㅋㅋ": [],
    }
    for name in ("가나다", "가나다라", "가나다라마", "홍길동"):
        _mk(pg_session, name, address="부산", product="책장")
    for i in range(20):
        _mk(pg_session, f"마바사{i}", address="부산", product="책장")
    pg_session.flush()
    base = dash._completion_base_query(pg_session)
    by_id = {o.id: o.customer_name for o in base.all()}
    for q, names in want_names.items():
        want = _old_ids(base, q) if names is None else [i for i in sorted(by_id, reverse=True) if by_id[i] in names]
        if names is None:
            assert 0 < len(want) < len(by_id), (q, want)
        found, reads = capture_reads(pg_session.get_bind(),
                                     lambda: dash._load_completion_orders(pg_session, search_q=q))
        assert [o.id for o in found] == want, q
        order_reads = [r for r in reads if r.names is not None]
        assert_thin_read(order_reads[0], columns=FIRST_READ_COLUMNS, binds=["parties", "customer"],
                         names=FIRST_READ_NAMES)
        assert len(order_reads[0].rows) == len(by_id), q
        if want:
            assert len(order_reads) == 2, (q, [r.sql[:120] for r in order_reads])
            assert whole_document_refs(order_reads[1].sql), q
            assert sorted(_order_ids_of(order_reads[1])) == sorted(want), q
        else:
            assert len(order_reads) == 1, (q, [r.sql[:120] for r in order_reads])


def test_chosung_scan_window_cap_and_second_read_with_thousands_of_orders_pg(pg_session):
    """주문 2,060건 — 첫 읽기는 최신 2,000건만, 결과는 맞은 최신 500건, 줄째 읽기는 그 번호만(PostgreSQL).

    창 밖 60건(번호 낮은 쪽)은 이름이 맞아도 읽지도 돌려주지도 않는다. 맞은 주문이 600건이어도 500건에서 끊고,
    다섯 건뿐이면 줄째 읽기도 그 다섯 건이다(훑은 2,000건을 줄째 읽으면 깨진다).
    """
    named = seed_chosung_window(pg_session)
    assert len(named) == 2060
    in_window = sorted(named)[-CHOSUNG_WINDOW:]
    base = dash._completion_base_query(pg_session)
    cases = {
        "ㄱㄴㄷ": [i for i in sorted(in_window, reverse=True) if named[i].startswith("가나다")][:500],
        "ㅎㄱㄷ": [i for i in sorted(in_window, reverse=True) if named[i] == "홍길동"],
    }
    assert len(cases["ㄱㄴㄷ"]) == 500 and len(cases["ㅎㄱㄷ"]) == len(CHOSUNG_SPECIAL)
    for q, want in cases.items():
        found, reads = capture_reads(pg_session.get_bind(),
                                     lambda: dash._load_completion_orders(pg_session, search_q=q))
        order_reads = [r for r in reads if r.names is not None]
        assert len(order_reads) == 2, (q, [r.sql[:100] for r in order_reads])
        first, second = order_reads
        assert_thin_read(first, columns=FIRST_READ_COLUMNS, binds=["parties", "customer"], names=FIRST_READ_NAMES)
        assert len(first.rows) == CHOSUNG_WINDOW, q
        assert sorted(row[0] for row in first.rows) == in_window, q
        assert [o.id for o in found] == want == _old_ids(base, q), q
        assert whole_document_refs(second.sql), q
        assert sorted(_order_ids_of(second)) == sorted(want), q
