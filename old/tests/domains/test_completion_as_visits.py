"""완료 탭 AS 방문 줄(as_visits): 날짜 KST · 자기 것만 · 사진 수 · 다음 회차."""

import datetime

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, OrderAttachment, User
from tests.support import completion_paths as paths

TODAY = datetime.date(2026, 12, 16)


def _log(extra_entries=None):
    entries = [
        {"id": "c1", "ts": "2026-12-15T15:30:00", "by": "김대수", "type": "completion", "round": 1, "text": "<p>다녀왔습니다</p>"},
        {"id": "v1", "ts": "2026-12-15T15:40:00", "by": "사무실", "type": "verdict", "round": 1, "verdict": "unresolved", "text": "<p>부품 필요</p>"},
        {"id": "v2", "ts": "2026-12-16T01:00:00", "by": "사무실", "type": "verdict", "round": 2, "verdict": "resolved", "text": ""},
    ]
    return entries + (extra_entries or [])


def _order(name="AS고객", log=None, workers=("김대수",), manager="영업A"):
    order = Order(
        received_date="2026-12-01", customer_name=name, phone="010-1111-2222", address="Suwon",
        product="붙박이", status="AS_COMPLETED", is_erp_order=True, as_axis_status="resolved",
        structured_data={
            "parties": {"customer": {"name": name}, "sales": {"name": manager}},
            "shipment": {"as_log": log if log is not None else _log(), "construction_workers": list(workers)},
        },
    )
    db_session.add(order)
    db_session.commit()
    return order


def _user(username, name, *, as_installer=False, role="ADMIN", team="CS"):
    u = User(username=username, password=generate_password_hash("x"), role=role, team=team, name=name)
    if as_installer:
        u.as_installer = True
    db_session.add(u)
    db_session.commit()
    return u


def test_kst_date_and_next_round(app) -> None:
    """UTC 15:40 은 KST 다음 날 00:40 — 날짜는 KST. 미결이면 다음 회차."""
    with app.app_context():
        order = _order("KST고객")
        admin = _user("av_admin1", "관리자1", as_installer=True)
        rows = paths.load_as_visits(db_session, admin, today=TODAY, period="recent")
        mine = [r for r in rows if r["order_id"] == order.id]
        by_round = {r["round"]: r for r in mine}
        assert by_round[1]["visit_date"] == "2026-12-16" and by_round[1]["visit_time"] == "00:40"
        assert by_round[1]["verdict"] == "unresolved" and by_round[1]["next_round"] == 2
        assert by_round[2]["verdict"] == "resolved" and by_round[2]["next_round"] is None
        assert by_round[1]["installer"] == "김대수"
        assert by_round[1]["installer_note"] == "다녀왔습니다"


def test_photo_count_only_for_that_round(app) -> None:
    """사진은 그 회차 기사 완료 기록에 묶인 AS 사진만 센다(지운 것 제외)."""
    with app.app_context():
        order = _order("사진고객")
        for i, (lid, gone) in enumerate([("c1", False), ("c1", False), ("c1", True), ("other", False)]):
            db_session.add(OrderAttachment(
                order_id=order.id, category="as", as_log_id=lid, filename=f"p{i}.jpg", file_type="image/jpeg", storage_key=f"k{order.id}-{i}",
                deleted_at=datetime.datetime(2026, 12, 16) if gone else None,
            ))
        db_session.commit()
        admin = _user("av_admin2", "관리자2", as_installer=True)
        rows = paths.load_as_visits(db_session, admin, today=TODAY, period="")
        by_round = {r["round"]: r for r in rows if r["order_id"] == order.id}
        assert by_round[1]["photo_count"] == 2
        assert by_round[2]["photo_count"] == 0


def test_only_own_visits_unless_as_installer(app) -> None:
    """AS 담당 아닌 사람은 자기 AS 방문만, AS 담당은 전부."""
    with app.app_context():
        order = _order("남의고객", manager="다른영업")
        other = _user("av_other", "박영업", role="STAFF", team="SALES")
        installer = _user("av_kim", "김대수", role="STAFF", team="CONSTRUCTION")
        boss = _user("av_boss", "김AS", as_installer=True, role="STAFF", team="CONSTRUCTION")
        ids = lambda u: {r["order_id"] for r in paths.load_as_visits(db_session, u, today=TODAY, period="")}
        assert order.id not in ids(other)
        assert order.id in ids(installer)  # 그 회차 AS 기사 본인
        assert order.id in ids(boss)


def test_no_verdict_orders_skipped_and_period(app) -> None:
    """판정이 없으면 줄이 없고, 기간 밖 판정은 recent 에서 빠진다."""
    with app.app_context():
        quiet = _order("조용", log=[{"id": "r1", "ts": "2026-12-10T01:00:00", "type": "reception", "round": 1, "text": "접수"}])
        old = _order("옛날", log=[{"id": "v9", "ts": "2026-01-10T01:00:00", "type": "verdict", "round": 1, "verdict": "resolved", "text": ""}])
        admin = _user("av_admin3", "관리자3", as_installer=True)
        recent = {r["order_id"] for r in paths.load_as_visits(db_session, admin, today=TODAY, period="recent")}
        older = {r["order_id"] for r in paths.load_as_visits(db_session, admin, today=TODAY, period="older")}
        assert quiet.id not in recent and quiet.id not in older
        assert old.id not in recent and old.id in older


def test_completion_api_carries_as_visits(client, app) -> None:
    """GET /api/orders/completion 응답에 as_visits 배열이 실린다."""
    with app.app_context():
        seen_now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat()  # 화면은 오늘을 기준으로 거른다
        order = _order("API고객", log=[{"id": "v1", "ts": seen_now, "type": "verdict", "round": 1, "verdict": "resolved"}])
        _user("av_api", "API관리자", as_installer=True)
        client.post("/login", data={"username": "av_api", "password": "x"}, follow_redirects=True)
        body = client.get("/api/orders/completion?period=recent").get_json()
        assert body["success"] is True
        assert isinstance(body["as_visits"], list)
        assert any(v["order_id"] == order.id and v["verdict"] in ("resolved", "unresolved") for v in body["as_visits"])


def test_completion_api_passes_what_the_pg_test_passes(client, app, monkeypatch) -> None:
    """화면이 넘기는 인자 — 진짜 계정 행 · ``view_url`` · 미리 거르기 기본값(넘기지 않음).

    PG 시험(``tests/postgres/test_completion_as_visits_pg.py`` 의 화면 인자 시험)이 이 인자 그대로 부른다.
    화면이 넘기는 것이 바뀌면 여기서 깨져, PG 시험도 같이 바꾸게 한다.
    """
    calls = []
    real = paths.load_as_visits

    def spy(db, user, **kwargs):
        calls.append((user, kwargs))
        return real(db, user, **kwargs)

    monkeypatch.setattr(*paths.patch_target("load_as_visits"), spy)
    with app.app_context():
        _order("인자고객")
        _user("av_args", "인자관리자", as_installer=True)
        client.post("/login", data={"username": "av_args", "password": "x"}, follow_redirects=True)
        assert client.get("/api/orders/completion?period=recent&q=인자").get_json()["success"] is True
    assert len(calls) == 1
    user, kwargs = calls[0]
    assert isinstance(user, User) and user.username == "av_args"
    assert kwargs["view_url"] is paths._att_view_url
    assert "prefilter" not in kwargs
    assert set(kwargs) == {"today", "period", "scope_filter", "focus_order_id", "query_text", "view_url"}
    # 기간 · 찾는 말은 화면이 받은 그대로 넘긴다(기간을 빼고 불러 나중에 깎으면 줄째 읽기가 늘어난다).
    assert kwargs["period"] == "recent" and kwargs["query_text"] == "인자"
    assert kwargs["focus_order_id"] is None


def test_completion_api_hands_period_and_focus_to_the_loader(client, app, monkeypatch) -> None:
    """화면의 ``period`` · ``focus_order`` 가 줄 읽는 함수까지 그대로 가고, 돌려준 줄도 그 기간 · 그 주문뿐이다.

    기간이나 주문 하나 보기를 빼고 전부 읽은 뒤 화면에서 깎으면 결과는 같아도 읽는 양이 는다 — 넘긴 인자를 직접 잰다.
    날짜는 실제 오늘 기준이다(서버가 오늘을 정한다).
    """
    calls = []
    real = paths.load_as_visits

    def spy(db, user, **kwargs):
        calls.append(kwargs)
        return real(db, user, **kwargs)

    monkeypatch.setattr(*paths.patch_target("load_as_visits"), spy)
    now = datetime.datetime.now().replace(microsecond=0)
    fresh = now.isoformat()
    stale = (now - datetime.timedelta(days=200)).isoformat()
    with app.app_context():
        recent = _order("최근AS", log=[_verdict("pr1", fresh)])
        older = _order("지난AS", log=[_verdict("po1", stale)])
        both = _order("둘다AS", log=[_verdict("pb1", fresh), _verdict("pb2", stale, "unresolved", 2)])
        _user("av_args2", "인자관리자2", as_installer=True)
        client.post("/login", data={"username": "av_args2", "password": "x"}, follow_redirects=True)
        want = {"recent": {recent.id, both.id}, "older": {older.id, both.id}}
        for period, orders in want.items():
            body = client.get(f"/api/orders/completion?period={period}").get_json()
            assert body["success"] is True
            assert calls[-1]["period"] == period and calls[-1]["focus_order_id"] is None
            assert {v["order_id"] for v in body["as_visits"]} == orders, period
        body = client.get(f"/api/orders/completion?period=older&focus_order={older.id}").get_json()
        assert calls[-1]["period"] == "older" and calls[-1]["focus_order_id"] == older.id
        assert {v["order_id"] for v in body["as_visits"]} == {older.id}
        body = client.get(f"/api/orders/completion?focus_order={both.id}").get_json()
        assert calls[-1]["period"] == "" and calls[-1]["focus_order_id"] == both.id
        assert {v["order_id"] for v in body["as_visits"]} == {both.id}


def _old_load_as_visits(db, user, *, today, period="", query_text=""):
    """2026-12-19 고치기 전 본문(맞대기용): 줄이 될 기록이 있는 주문을 기간과 상관없이 전부 통째로 읽는다.

    2026-12-22(C7)부터 판정 없이 [AS 처리 완료]로 끝낸 방문도 줄이 되므로 판정 · 완료 기록 둘 다 본다.
    """
    from foms.services.erp_display import _ensure_dict

    def has_verdict(log):
        if isinstance(log, str):
            log = paths._loads(log)
        return isinstance(log, list) and any(
            isinstance(e, dict) and e.get("type") in (paths.VERDICT_TYPE, "completion") and not e.get("deleted") for e in log)

    q = db.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True), Order.as_axis_status.isnot(None))
    slim = q.with_entities(Order.id, Order.structured_data["shipment"]["as_log"]).all()
    hit_ids = [oid for oid, log in slim if has_verdict(log)]
    if not hit_ids:
        return []
    rows = []
    needle = (query_text or "").strip().lower()
    for order in db.query(Order).filter(Order.id.in_(hit_ids)).all():
        sd = _ensure_dict(order.structured_data)
        entries = paths.as_log_entries(sd)
        workers = [str(w) for w in (sd.get("shipment") or {}).get("construction_workers") or [] if w]
        for e in paths.visit_entries(entries):
            row = paths.build_visit_row(order, sd, entries, e, workers)
            if not row or not paths._in_period(row["visit_date"], period, today):
                continue
            if not paths.can_see_visit(user, order, row["installer"]):
                continue
            if needle and needle not in f"{row['customer_name']} {order.id}".lower():
                continue
            rows.append(row)
    paths.attach_photos(db, rows, lambda key: key)
    for r in rows:
        r.pop("_completion_ids", None)
    rows.sort(key=lambda r: (r["visit_date"], r["visit_time"], r["id"]), reverse=True)
    return rows


def _verdict(vid, ts, verdict="resolved", round_no=1, **extra):
    return {"id": vid, "ts": ts, "by": "사무실", "type": "verdict", "round": round_no, "verdict": verdict, **extra}


def test_new_path_matches_old_path_and_skips_out_of_period_orders(app) -> None:
    """옛 길 · 새 길 줄 목록이 순서까지 같고, 최근 화면은 기간에 줄이 없는 주문을 통째로 읽지 않는다."""
    from sqlalchemy import event

    with app.app_context():
        samples = {
            "최근두회차": _log(),
            "지난판정": [_verdict("o1", "2025-03-02T03:00:00")],
            "지운최근판정": [_verdict("d1", "2026-12-14T03:00:00", deleted=True), _verdict("d2", "2025-01-02T03:00:00")],
            "경계30일": [_verdict("b1", f"{paths.feed.recent_cutoff_iso(TODAY)}T01:00:00")],
            "경계직전": [_verdict("b2", "2026-10-01T01:00:00")],
            "판정없음": [{"id": "c9", "ts": "2026-12-15T01:00:00", "type": "completion", "round": 1}],
            "이상한판정값": [_verdict("x1", "2026-12-15T01:00:00", verdict="maybe")],
            "시각없음": [_verdict("t1", "")],
            "섞임": [_verdict("m1", "2024-05-05T01:00:00"), _verdict("m2", "2026-12-10T01:00:00", verdict="unresolved", round_no=2)],
        }
        orders = {name: _order(f"맞대기{name}", log=log) for name, log in samples.items()}
        weird = _order("맞대기목록아님", log=[])
        sd = dict(weird.structured_data)
        sd["shipment"] = {"as_log": {"not": "a list"}}
        weird.structured_data = sd
        db_session.commit()
        boss = _user("av_cmp_boss", "맞대기AS", as_installer=True)
        sales = _user("av_cmp_sales", "영업A", role="STAFF", team="SALES")

        for user in (boss, sales):
            for period in ("recent", "older", ""):
                for text in ("", "섞임", str(orders["지난판정"].id)):
                    old = _old_load_as_visits(db_session, user, today=TODAY, period=period, query_text=text)
                    new = paths.load_as_visits(db_session, user, today=TODAY, period=period, query_text=text)
                    assert new == old, (user.username, period, text)

        full_reads: list[tuple] = []

        def _grab(conn, cursor, statement, params, context, executemany):
            if "orders.raw_order_text" in statement:  # 주문 줄째 읽기
                full_reads.append(tuple(params or ()))

        engine = db_session.get_bind()
        event.listen(engine, "before_cursor_execute", _grab)
        try:
            rows = paths.load_as_visits(db_session, boss, today=TODAY, period="recent")
        finally:
            event.remove(engine, "before_cursor_execute", _grab)
        want = {orders[n].id for n in ("최근두회차", "경계30일", "섞임", "판정없음")}
        assert {r["order_id"] for r in rows} == want
        assert len(full_reads) == 1
        assert {p for p in full_reads[0] if isinstance(p, int)} == want


def _verdict(vid, ts, verdict="resolved", round_no=1, **extra):
    return {"id": vid, "ts": ts, "by": "사무실", "type": "verdict", "round": round_no, "verdict": verdict, "text": "", **extra}


def seed_prefilter_samples(session, tag):
    """옛 길 · 새 길 맞대기용 표본 — 판정 없음 · 지운 판정 · 30일 안팎 · 회차 여러 번 · 목록 아닌 as_log."""
    shapes = {
        # 판정 없이 [AS 처리 완료]로 끝낸 방문 — C7 부터 줄이 된다(recent r1 과 같은 날, 한 시간 앞이라 순서가 정해진다).
        "none": [{"id": "c1", "ts": "2026-12-15T09:00:00", "type": "completion", "round": 1}],
        "deleted": [_verdict("d1", "2026-12-15T10:00:00", deleted=True)],
        "recent": [_verdict("r1", "2026-12-15T10:00:00")],
        "older": [_verdict("o1", "2026-10-01T10:00:00")],
        "rounds": [_verdict("m1", "2026-12-10T10:00:00", "unresolved", 1), _verdict("m2", "2026-12-14T10:00:00", "resolved", 2),
                   _verdict("m3", "2026-09-01T10:00:00", "resolved", 3)],
        "bad_value": [_verdict("b1", "2026-12-15T10:00:00", verdict="maybe")],
        # 판정 말고 다른 기록만 있는 주문 — 미리 거르기가 판정 말고 다른 type 까지 받아들이면(느슨해지면) 걸린다.
        "memo_only": [{"id": "n1", "ts": "2026-12-15T10:00:00", "type": "memo", "text": "메모"}],
        "reception_only": [{"id": "a1", "ts": "2026-12-15T10:00:00", "type": "reception", "text": "접수"}],
        "not_list": {"type": "verdict"},
        "text_log": "verdict",
        "empty": [],
    }
    ids = {}
    for key, log in shapes.items():
        order = Order(received_date="2026-12-01", customer_name=f"{tag}-{key}", phone="010-1111-2222", address="Suwon",
                      product="붙박이", status="AS_COMPLETED", is_erp_order=True, as_axis_status="resolved",
                      structured_data={"parties": {"customer": {"name": f"{tag}-{key}"}},
                                       "shipment": {"as_log": log, "construction_workers": ["김대수"]}})
        session.add(order)
        session.flush()
        ids[key] = order.id
    return ids


def seed_out_of_scope_as_orders(session, tag):
    """줄이 되면 안 되는 주문 — 지운 주문 · ERP 아닌 주문 · 초안 · AS 판정(as_axis_status) 없는 주문.

    모두 최근(2026-12-15) 판정 기록이 든 as_log 를 가졌다. 읽기 범위 조건(지움 · ERP · 초안 · AS 판정)을 하나라도 빼면
    이 주문이 첫 읽기 · 줄째 읽기에 섞이거나 줄이 되어, 읽은 주문 번호 · 줄 목록을 맞대는 시험이 걸린다.
    """
    kinds = {
        "no_axis": dict(status="COMPLETED", is_erp_order=True, as_axis_status=None),
        "deleted": dict(status="DELETED", is_erp_order=True, as_axis_status="resolved", deleted_at="2026-12-10 00:00:00"),
        "not_erp": dict(status="AS_COMPLETED", is_erp_order=False, as_axis_status="resolved"),
        "draft": dict(status="DRAFT", is_erp_order=True, as_axis_status="resolved"),
    }
    ids = {}
    for key, attrs in kinds.items():
        order = Order(received_date="2026-12-01", customer_name=f"{tag}-out-{key}", phone="010-1111-2222", address="Suwon",
                      product="붙박이", structured_data={
                          "parties": {"customer": {"name": f"{tag}-out-{key}"}},
                          "shipment": {"as_log": [_verdict("z1", "2026-12-15T10:00:00"),
                                                  _verdict("z2", "2026-09-01T10:00:00", "unresolved", 2)],
                                       "construction_workers": ["김대수"]}}, **attrs)
        session.add(order)
        session.flush()
        ids[key] = order.id
    return ids


def _line_ids(rows):
    return [r["id"] for r in rows]


def test_prefilter_on_off_same_lines(app) -> None:
    """미리 거르는 길과 안 거르는 길의 줄 목록이 순서까지 같다(기간 · 찾는 말 · 주문 하나만 보기 포함)."""
    with app.app_context():
        ids = seed_prefilter_samples(db_session, "PF")
        db_session.commit()
        admin = _user("av_pf_admin", "관리자PF", as_installer=True)
        cases = [dict(period=""), dict(period="recent"), dict(period="older"), dict(period="", query_text="PF-rounds"),
                 dict(period="", focus_order_id=ids["rounds"]), dict(period="", focus_order_id=ids["not_list"])]
        for kwargs in cases:
            new = paths.load_as_visits(db_session, admin, today=TODAY, prefilter=True, **kwargs)
            old = paths.load_as_visits(db_session, admin, today=TODAY, prefilter=False, **kwargs)
            assert _line_ids(new) == _line_ids(old), kwargs
        everything = paths.load_as_visits(db_session, admin, today=TODAY, period="")
        by_order = {}
        for r in everything:
            by_order.setdefault(r["order_id"], []).append(r["round"])
        assert sorted(by_order[ids["rounds"]]) == [1, 2, 3]
        assert ids["recent"] in by_order and ids["older"] in by_order
        assert by_order[ids["none"]] == [1]  # 판정 없이 [AS 처리 완료]로 끝낸 방문도 줄이 된다(C7)
        for key in ("deleted", "bad_value", "not_list", "text_log", "empty", "memo_only", "reception_only"):
            assert ids[key] not in by_order, key


def test_prefilter_condition_is_not_narrower_than_python_rule(app) -> None:
    """DB 조건(as_log 가 목록이고 type 이 정확히 verdict 나 completion 인 기록이 있다)은 줄이 생기는 주문을 하나도 빠뜨리지 않는다."""
    with app.app_context():
        ids = seed_prefilter_samples(db_session, "PN")
        db_session.commit()
        admin = _user("av_pn_admin", "관리자PN", as_installer=True)
        rows = paths.load_as_visits(db_session, admin, today=TODAY, period="", prefilter=False)
        for oid in {r["order_id"] for r in rows}:
            log = db_session.get(Order, oid).structured_data["shipment"]["as_log"]
            assert isinstance(log, list) and any(isinstance(e, dict) and e.get("type") in ("verdict", "completion") for e in log)
        assert ids  # 표본이 비지 않았다


def test_first_read_is_only_the_as_log_branch(app) -> None:
    """첫 읽기는 허용 목록 그대로다 — 주문 번호 · 상태와 as_log · AS 차수 목록 두 가지뿐이다.

    칸을 하나라도 더 싣거나(표 이름 없는 칸 · 다른 이름 · 함수로 감싼 문서) 경로를 바꾸면(shipment 통째)
    깨진다. AS 담당 계정 · 일반 직원 모두 같은 첫 읽기를 낸다.
    """
    import json

    from tests.support.whole_document_sql import assert_thin_read, capture_reads

    with app.app_context():
        ids = seed_prefilter_samples(db_session, "FR")
        db_session.commit()
        logs = {oid: db_session.get(Order, oid).structured_data["shipment"]["as_log"] for oid in ids.values()}
        boss = _user("av_fr_boss", "첫읽기AS", as_installer=True)
        staff = _user("av_fr_staff", "김대수", role="STAFF", team="CS")
        for user in (boss, staff):
            _, reads = capture_reads(db_session.get_bind(),
                                     lambda: paths.load_as_visits(db_session, user, today=TODAY, period=""))
            first = reads[0]
            branch = "JSON_QUOTE(JSON_EXTRACT(JSON_QUOTE(JSON_EXTRACT(orders.structured_data, ?)), ?)) AS "
            assert_thin_read(first, columns=["orders.id AS orders_id", "orders.status AS orders_status",
                                             branch + "anon_1", branch + "anon_2"],
                             binds=['$."shipment"', '$."as_log"', '$."as_lifecycle"', '$."cycles"'],
                             names=["orders_id", "orders_status", "anon_1", "anon_2"])
            got = {row[0]: json.loads(row[2]) for row in first.rows}
            assert got == logs, user.username


def _order_ids_in(read):
    """읽기가 DB 에서 실제로 받아 온 첫 칸(주문 번호)들."""
    return sorted(int(row[0]) for row in read.rows)


def test_out_of_scope_orders_are_never_read_nor_listed(app) -> None:
    """범위 밖 주문(지운 · ERP 아님 · 초안 · AS 판정 없음)을 함께 심어도 읽은 주문 번호 · 줄 목록은 범위 안 것뿐이다.

    첫 읽기가 DB 에서 받은 주문 번호가 범위 안 표본 전부와 정확히 같고(범위 조건을 첫 읽기에서 빼고 두 번째
    읽기에서만 다시 걸어도 깨진다), 줄째 읽기 번호도 기간에 줄이 생기는 주문뿐이다. 줄 목록은 옛 길과 같다.
    """
    from tests.support.whole_document_sql import capture_reads

    with app.app_context():
        ids = seed_prefilter_samples(db_session, "OS")
        outsiders = seed_out_of_scope_as_orders(db_session, "OS")
        db_session.commit()
        boss = _user("av_os_boss", "범위밖AS", as_installer=True)
        in_scope = sorted(ids.values())
        hit = {"": ["none", "recent", "older", "rounds"], "recent": ["none", "recent", "rounds"], "older": ["older", "rounds"]}
        for period, keys in hit.items():
            rows, reads = capture_reads(db_session.get_bind(),
                                        lambda: paths.load_as_visits(db_session, boss, today=TODAY, period=period))
            reads = [r for r in reads if "FROM orders" in r.sql]  # 계정 표 읽기(사람 이름 맞추기)는 뺀다
            assert _order_ids_in(reads[0]) == in_scope, period
            assert len(reads) == 2, (period, [r.sql[:80] for r in reads])
            assert _order_ids_in(reads[1]) == sorted(ids[k] for k in keys), period
            assert not {r["order_id"] for r in rows} & set(outsiders.values()), period
            assert rows == _old_load_as_visits(db_session, boss, today=TODAY, period=period), period
        # 주문 하나만 보기(밖 주문 번호)는 첫 읽기도 비고 두 번째 읽기도 없다.
        for oid in outsiders.values():
            rows, reads = capture_reads(db_session.get_bind(), lambda: paths.load_as_visits(
                db_session, boss, today=TODAY, period="", focus_order_id=oid))
            reads = [r for r in reads if "FROM orders" in r.sql]
            assert rows == [] and len(reads) == 1 and reads[0].rows == [], oid
