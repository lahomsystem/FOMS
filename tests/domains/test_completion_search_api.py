"""Completion dashboard API: search q + focus_order must not depend on browse window."""

import json
from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, User
from tests.support.whole_document_sql import assert_thin_read, capture_reads, whole_document_refs
from tests.support.whole_document_sql import self_check as _whole_document_self_check

# 초성 찾기 1번 읽기 허용 목록(SQLite 꼴) — 맞춰 볼 칸 일곱과 parties.customer 가지 하나.
CHOSUNG_FIRST_READ_COLUMNS = [
    "orders.id AS orders_id", "orders.customer_name AS orders_customer_name", "orders.phone AS orders_phone",
    "orders.erp_phone_digits AS orders_erp_phone_digits", "orders.product AS orders_product",
    "orders.address AS orders_address", "orders.manager_name AS orders_manager_name",
    "JSON_QUOTE(JSON_EXTRACT(JSON_QUOTE(JSON_EXTRACT(orders.structured_data, ?)), ?)) AS customer_branch",
]
CHOSUNG_FIRST_READ_NAMES = ["orders_id", "orders_customer_name", "orders_phone", "orders_erp_phone_digits",
                            "orders_product", "orders_address", "orders_manager_name", "customer_branch"]


def _login(client, username: str = "completion_search_user") -> None:
    user = User(
        username=username,
        password=generate_password_hash("admin"),
        role="ADMIN",
        team="CS",
        name="Completion Search User",
    )
    db_session.add(user)
    db_session.commit()
    client.post(
        "/login",
        data={"username": username, "password": "admin"},
        follow_redirects=True,
    )


def _seed_completion_orders(count: int, *, customer_prefix: str = "고객") -> list[Order]:
    rows: list[Order] = []
    for idx in range(count):
        order = Order(
            received_date="2026-01-01",
            customer_name=f"{customer_prefix}{idx}",
            phone=f"010-1000-{idx:04d}",
            address="Seoul",
            product="붙박이",
            status="COMPLETED",
            is_erp_order=True,
            structured_data={
                "parties": {"customer": {"name": f"{customer_prefix}{idx}", "phone": f"010-1000-{idx:04d}"}}
            },
        )
        db_session.add(order)
        rows.append(order)
    db_session.commit()
    return rows


def test_completion_api_search_q_not_limited_by_browse_window(client, app) -> None:
    """q= filter hits old orders outside latest browse window."""
    with app.app_context():
        _login(client)
        old = Order(
            received_date="2024-01-01",
            customer_name="장성민",
            phone="010-4781-6447",
            address="Busan",
            product="주방",
            status="COMPLETED",
            is_erp_order=True,
            structured_data={
                "parties": {"customer": {"name": "장성민", "phone": "010-4781-6447"}}
            },
        )
        db_session.add(old)
        db_session.commit()
        old_id = old.id
        _seed_completion_orders(250, customer_prefix="최근")

        browse = client.get("/api/orders/completion")
        assert browse.status_code == 200
        browse_ids = {row["id"] for row in browse.get_json()["orders"]}
        assert old_id not in browse_ids

        searched = client.get("/api/orders/completion?q=장성민")
        assert searched.status_code == 200
        hits = searched.get_json()["orders"]
        assert len(hits) == 1
        assert hits[0]["id"] == old_id
        assert hits[0]["customer_name"] == "장성민"


def test_completion_fragment_includes_search_dataset_attrs(client, app) -> None:
    """Shell fragment must embed q/focus_order for API bootstrap (history timing safe)."""
    with app.app_context():
        _login(client, "completion_fragment_user")
        order = Order(
            received_date="2024-01-01",
            customer_name="에잇포인트",
            phone="010-9102-8202",
            address="Seoul",
            product="책장",
            status="COMPLETED",
            is_erp_order=True,
            structured_data={
                "parties": {"customer": {"name": "에잇포인트", "phone": "010-9102-8202"}},
            },
        )
        db_session.add(order)
        db_session.commit()
        order_id = order.id
        resp = client.get(
            f"/erp/completion?q=에잇포인트&focus_order={order_id}&view=fragment",
            headers={"X-FOMS-ERP-SHELL": "1", "X-Requested-With": "XMLHttpRequest"},
        )
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert 'data-search-q="에잇포인트"' in body
        assert f'data-focus-order="{order_id}"' in body


def test_completion_api_bootstrap_forwards_global_mine_query() -> None:
    root = Path(__file__).resolve().parents[2]
    script = (root / "static/js/cs/completion-feed.js").read_text(
        encoding="utf-8"
    )

    assert "var mineParam = (pageParams.get('mine') || '').trim();" in script
    assert "if (mineParam) apiParams.set('mine', mineParam);" in script


def test_completion_api_focus_order_with_q_shows_only_focused_row(client, app) -> None:
    """q= broad match + focus_order= must not list sibling orders (same customer name)."""
    with app.app_context():
        _login(client, "completion_focus_q_user")
        shared_sd = {
            "parties": {"customer": {"name": "소마디자인", "phone": "010-3377-5193"}},
            "site": {"address_full": "Seoul Gangnam"},
        }
        first = Order(
            received_date="2024-01-01",
            customer_name="소마디자인",
            phone="010-3377-5193",
            address="Seoul Gangnam",
            product="주방",
            status="AS_COMPLETED",
            is_erp_order=True,
            structured_data=shared_sd,
        )
        second = Order(
            received_date="2024-02-01",
            customer_name="소마디자인",
            phone="010-3377-5193",
            address="Gyeonggi Anyang",
            product="주방",
            status="AS_COMPLETED",
            is_erp_order=True,
            structured_data={
                **shared_sd,
                "site": {"address_full": "Gyeonggi Anyang"},
            },
        )
        db_session.add(first)
        db_session.add(second)
        db_session.commit()
        focus_id = first.id
        sibling_id = second.id

        broad = client.get("/api/orders/completion?q=소마")
        assert broad.status_code == 200
        assert len(broad.get_json()["orders"]) == 2

        focused = client.get(f"/api/orders/completion?q=소마&focus_order={focus_id}")
        assert focused.status_code == 200
        hits = focused.get_json()["orders"]
        assert len(hits) == 1
        assert hits[0]["id"] == focus_id
        assert sibling_id not in {row["id"] for row in hits}


def test_completion_api_returns_as_content_text_without_html_tags(client, app) -> None:
    """Rich AS HTML must serialize as plain as_content_text (no raw tags in display field)."""
    with app.app_context():
        _login(client, "completion_as_text_user")
        order = Order(
            received_date="2026-06-15",
            customer_name="AS고객",
            phone="010-5555-1234",
            address="Seoul",
            product="주방",
            status="AS_RECEIVED",
            is_erp_order=True,
            structured_data={
                "parties": {"customer": {"name": "AS고객", "phone": "010-5555-1234"}},
                "shipment": {
                    "as_content": "<div>6/24 해피콜 완료<script>alert(1)</script></div><br/><div>문짝 교체 필요</div>",
                },
            },
        )
        db_session.add(order)
        db_session.commit()
        order_id = order.id

        resp = client.get(f"/api/orders/completion?focus_order={order_id}")
        assert resp.status_code == 200
        payload = resp.get_json()
        assert payload["success"] is True
        row = payload["orders"][0]
        assert row["id"] == order_id
        assert "<div>" not in row["as_content_text"]
        assert "<script>" not in row["as_content_text"]
        assert "6/24 해피콜 완료" in row["as_content_text"]
        assert "문짝 교체 필요" in row["as_content_text"]
        assert row["as_content"].startswith("<div>")


def test_completion_scripts_renders_as_content_as_plain_text() -> None:
    root = Path(__file__).resolve().parents[2]
    # 완료 탭 시안(2026-12-14): AS 내용은 서버가 글자만 뽑은 as_content_text 를 쓰고, 화면에 넣을 때 escape 한다.
    script = (root / "static/js/cs/completion-cards.js").read_text(
        encoding="utf-8"
    )
    assert "ns.asText = function (o) { return String(o.as_content_text || '').trim(); };" in script
    assert "escapeHtml(ns.asText(o) || '적힌 내용이 없습니다')" in script
    assert "o.as_content)" not in script and "o.as_content +" not in script


def test_completion_api_focus_order_outside_browse_window(client, app) -> None:
    """focus_order= PK fetch — works even when order id is below browse cutoff."""
    with app.app_context():
        _login(client, "completion_focus_user")
        target = Order(
            received_date="2024-06-01",
            customer_name="장성민",
            phone="010-4781-6447",
            address="Daegu",
            product="거실",
            status="AS_RECEIVED",
            is_erp_order=True,
            structured_data={
                "parties": {"customer": {"name": "장성민", "phone": "010-4781-6447"}}
            },
        )
        db_session.add(target)
        db_session.commit()
        target_id = target.id
        _seed_completion_orders(250, customer_prefix="신규")

        resp = client.get(f"/api/orders/completion?focus_order={target_id}")
        assert resp.status_code == 200
        orders = resp.get_json()["orders"]
        assert orders[0]["id"] == target_id
        assert orders[0]["customer_name"] == "장성민"


# ── 초성 찾기: 옛 길(2,000건 줄째 읽기) ↔ 새 길(필요한 칸만 읽고 맞은 주문만 줄째) 맞대기 ──

def _old_chosung_ids(base, query: str) -> list[int]:
    """옛 길 그대로: 최신 2,000건을 줄째 읽어 같은 맞춤 함수로 거르고 500건에서 자른다."""
    from foms.api.cs import dashboard as dash

    candidates = base.order_by(Order.id.desc()).limit(dash._COMPLETION_CHOSUNG_SCAN_LIMIT).all()
    return [
        o.id for o in candidates if dash._completion_order_matches_query(o, query)
    ][: dash._COMPLETION_SEARCH_LIMIT]


def _mk_order(name, *, phone="010-2000-0000", address="서울", product="붙박이", manager=None, sd="auto"):
    if sd == "auto":
        sd = {"parties": {"customer": {"name": name, "phone": phone}}}
    order = Order(
        received_date="2026-01-01",
        customer_name=name,
        phone=phone,
        address=address,
        product=product,
        manager_name=manager,
        status="COMPLETED",
        is_erp_order=True,
        structured_data=sd,
    )
    db_session.add(order)
    return order


def test_chosung_new_path_matches_old_path_in_ids_and_order(app) -> None:
    from foms.api.cs import dashboard as dash

    with app.app_context():
        _mk_order("홍길동")                                             # 이름만
        _mk_order("김철수", address="가나다동 12")                        # 주소만(ㄱㄴㄷ)
        _mk_order("박영희", manager="가나다")                            # 담당자만
        _mk_order("이순신", phone="가나다")                              # 전화 칸 글자
        _mk_order("가나다라", sd={"parties": {"customer": "문자열"}})      # customer 가 사전 아님
        _mk_order("가나다마", sd={"parties": {"customer": {"name": 123}}})  # 이름이 글자 아님
        _mk_order("가나다바", sd={"parties": {"customer": {"name": "사아자", "phone": None}}})
        _mk_order("가나다사", sd=None)
        _mk_order("가나다아", sd={"parties": ["x"]})
        _mk_order("무관한사람", address="부산", product="책장")
        db_session.commit()

        base = dash._completion_base_query(db_session)
        for q in ("ㅎㄱㄷ", "ㄱㄴㄷ", "ㅂㅇㅎ", "ㅇㅅㅅ", "ㅅㅇㅈ", "ㅁㄱㅎ", "ㅋㅋㅋ"):
            new_ids = [o.id for o in dash._load_chosung_matches(base, q)]
            assert new_ids == _old_chosung_ids(base, q), q
        assert [o.customer_name for o in dash._load_chosung_matches(base, "ㅎㄱㄷ")] == ["홍길동"]
        assert len(dash._load_chosung_matches(base, "ㄱㄴㄷ")) >= 4


def test_chosung_new_path_caps_at_500_and_keeps_order(app) -> None:
    from foms.api.cs import dashboard as dash

    with app.app_context():
        for i in range(520):
            _mk_order(f"가나다{i}", phone=f"010-3000-{i:04d}")
        db_session.commit()
        base = dash._completion_base_query(db_session)
        new_ids = [o.id for o in dash._load_chosung_matches(base, "ㄱㄴㄷ")]
        assert len(new_ids) == dash._COMPLETION_SEARCH_LIMIT
        assert new_ids == _old_chosung_ids(base, "ㄱㄴㄷ")
        assert new_ids == sorted(new_ids, reverse=True)


def test_chosung_new_path_respects_narrowed_base_like_mine_filter(app) -> None:
    """내 것만 보기·협력사 거르기는 base 에 걸려 있다 — 줄인 base 로도 옛 길과 같아야 한다."""
    from foms.api.cs import dashboard as dash

    with app.app_context():
        rows = [_mk_order(f"가나다{i}") for i in range(6)]
        db_session.commit()
        mine_ids = [rows[1].id, rows[4].id]
        base = dash._completion_base_query(db_session).filter(Order.id.in_(mine_ids))
        new_ids = [o.id for o in dash._load_chosung_matches(base, "ㄱㄴㄷ")]
        assert new_ids == _old_chosung_ids(base, "ㄱㄴㄷ") == sorted(mine_ids, reverse=True)


def test_chosung_search_reads_whole_rows_only_for_matched_orders(app) -> None:
    """줄째(structured_data 통째) 읽는 쿼리는 맞은 주문 번호만 건다 — 2,000건 줄째 읽기 금지."""

    from foms.api.cs import dashboard as dash

    with app.app_context():
        for i in range(30):
            _mk_order(f"가나다{i}" if i < 3 else f"마바사{i}")
        db_session.commit()
        found, reads = capture_reads(db_session.get_bind(),
                                     lambda: dash._load_completion_orders(db_session, search_q="ㄱㄴㄷ"))
        assert len(found) == 3
        order_selects = [r for r in reads if "FROM orders" in r.sql and r.sql.lstrip().upper().startswith("SELECT")]
        assert len(order_selects) == 2
        # 1번: 허용 목록 그대로 — 맞춰 볼 칸 일곱과 parties.customer 가지 하나. 칸을 하나라도 더 싣거나
        # 경로를 바꾸면 깨지고, 받은 값도 그 칸 값뿐이다.
        first = order_selects[0]
        assert_thin_read(first, columns=CHOSUNG_FIRST_READ_COLUMNS, binds=['$."parties"', '$."customer"'],
                         names=CHOSUNG_FIRST_READ_NAMES)
        assert len(first.rows) == 30
        for row in first.rows:
            order = db_session.get(Order, row[0])
            assert row[1:7] == (order.customer_name, order.phone, order.erp_phone_digits, order.product,
                                order.address, order.manager_name)
            assert json.loads(row[7]) == order.structured_data["parties"]["customer"]
        assert whole_document_refs(order_selects[1].sql)   # 2번: 맞은 주문만 줄째
        # DB 가 2번 읽기에서 실제로 돌려준 주문이 맞은 셋뿐이다(훑은 30건을 줄째 읽고 나중에 깎아도 깨진다).
        second = order_selects[1]
        got_ids = sorted(row[second.names.index("orders_id")] for row in second.rows)
        assert got_ids == sorted(o.id for o in found)
        assert sorted(db_session.get(Order, i).customer_name for i in got_ids) == ["가나다0", "가나다1", "가나다2"]


CHOSUNG_OUTSIDE = 60      # 가장 오래된(번호 낮은) 주문 — 훑는 최신 2,000건 창 밖
CHOSUNG_WINDOW = 2000     # 창 안 주문 수(= COMPLETION_CHOSUNG_SCAN_LIMIT)
CHOSUNG_SPECIAL = (7, 507, 1007, 1507, 1999)   # 창 안에서 "홍길동" 인 다섯 건(창 안 순번)


def seed_chosung_window(session) -> dict[int, str]:
    """초성 찾기 한계를 재는 표본 2,060건 — ``{주문 번호: 이름}``(번호 낮은 순).

    가장 오래된 60건은 훑는 창(최신 2,000건) 밖이라 "가나다외N"(맞는 이름) 또는 "홍길동"(맞는 이름)이다.
    창 안 2,000건 중 600건은 "가나다N"(ㄱㄴㄷ 에 맞음 — 상한 500건을 넘는다), 다섯 건은 "홍길동", 나머지는 안 맞는
    "마바사N" 이다. 훑는 건수 · 맞은 건수 상한 · 줄째 읽기 번호를 맞대는 시험이 쓴다.
    """
    from sqlalchemy import insert

    names: list[str] = []
    for n in range(CHOSUNG_OUTSIDE):
        names.append("홍길동" if n in (3, 40) else f"가나다외{n}")
    for i in range(CHOSUNG_WINDOW):
        if i in CHOSUNG_SPECIAL:
            names.append("홍길동")
        elif i % 10 < 3:
            names.append(f"가나다{i}")
        else:
            names.append(f"마바사{i}")
    rows = [
        dict(received_date="2026-01-01", customer_name=name, phone="010-2000-0000", address="부산", product="책장",
             status="COMPLETED", is_erp_order=True,
             structured_data={"parties": {"customer": {"name": name, "phone": "010-2000-0000"}}})
        for name in names
    ]
    session.execute(insert(Order), rows)
    session.flush()
    return {oid: name for oid, name in session.query(Order.id, Order.customer_name).order_by(Order.id).all()}


def _order_selects(reads):
    return [r for r in reads if "FROM orders" in r.sql and r.sql.lstrip().upper().startswith("SELECT")]


def test_chosung_scan_window_cap_and_second_read_with_thousands_of_orders(app) -> None:
    """주문이 2,060건일 때 — 첫 읽기는 최신 2,000건만, 결과는 맞은 최신 500건, 줄째 읽기는 그 번호만.

    첫 읽기 번호가 정확히 최신 2,000건(창 밖 60건 제외)이고, 맞은 주문이 600건이어도 결과 · 줄째 읽기 번호는 가장 새 500건이다.
    맞은 주문이 다섯 건뿐이면 줄째 읽기도 그 다섯 건만이다(훑은 주문이 30건을 넘어도 전부 줄째 읽지 않는다).
    """
    from foms.api.cs import dashboard as dash

    with app.app_context():
        named = seed_chosung_window(db_session)
        db_session.commit()
        assert len(named) == CHOSUNG_OUTSIDE + CHOSUNG_WINDOW
        in_window = sorted(named)[-CHOSUNG_WINDOW:]
        base = dash._completion_base_query(db_session)
        cases = {
            "ㄱㄴㄷ": [i for i in sorted(in_window, reverse=True) if named[i].startswith("가나다")][:500],
            "ㅎㄱㄷ": [i for i in sorted(in_window, reverse=True) if named[i] == "홍길동"],
        }
        assert len(cases["ㄱㄴㄷ"]) == 500 and len(cases["ㅎㄱㄷ"]) == len(CHOSUNG_SPECIAL)
        for q, want in cases.items():
            found, reads = capture_reads(db_session.get_bind(),
                                         lambda: dash._load_completion_orders(db_session, search_q=q))
            selects = _order_selects(reads)
            assert len(selects) == 2, (q, [r.sql[:100] for r in selects])
            first, second = selects
            assert_thin_read(first, columns=CHOSUNG_FIRST_READ_COLUMNS, binds=['$."parties"', '$."customer"'],
                             names=CHOSUNG_FIRST_READ_NAMES)
            assert len(first.rows) == CHOSUNG_WINDOW, q
            assert sorted(row[0] for row in first.rows) == in_window, q
            assert [o.id for o in found] == want == _old_chosung_ids(base, q), q
            assert whole_document_refs(second.sql), q
            assert sorted(row[second.names.index("orders_id")] for row in second.rows) == sorted(want), q


def test_whole_document_detector_catches_renamed_and_wrapped_columns() -> None:
    """얇은 읽기 허용 목록 도우미 자체 확인 — 정해 둔 칸만 통과하고, 통째 문서를 어떤 꼴로 실어도 막는다."""
    _whole_document_self_check()
