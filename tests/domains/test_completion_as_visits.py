"""완료 탭 AS 방문 줄(as_visits): 날짜 KST · 자기 것만 · 사진 수 · 다음 회차."""

import datetime

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.cs import completion_as_visits as av
from models import Order, OrderAttachment, User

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
        rows = av.load_as_visits(db_session, admin, today=TODAY, period="recent")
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
        rows = av.load_as_visits(db_session, admin, today=TODAY, period="")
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
        ids = lambda u: {r["order_id"] for r in av.load_as_visits(db_session, u, today=TODAY, period="")}
        assert order.id not in ids(other)
        assert order.id in ids(installer)  # 그 회차 AS 기사 본인
        assert order.id in ids(boss)


def test_no_verdict_orders_skipped_and_period(app) -> None:
    """판정이 없으면 줄이 없고, 기간 밖 판정은 recent 에서 빠진다."""
    with app.app_context():
        quiet = _order("조용", log=[{"id": "r1", "ts": "2026-12-10T01:00:00", "type": "reception", "round": 1, "text": "접수"}])
        old = _order("옛날", log=[{"id": "v9", "ts": "2026-01-10T01:00:00", "type": "verdict", "round": 1, "verdict": "resolved", "text": ""}])
        admin = _user("av_admin3", "관리자3", as_installer=True)
        recent = {r["order_id"] for r in av.load_as_visits(db_session, admin, today=TODAY, period="recent")}
        older = {r["order_id"] for r in av.load_as_visits(db_session, admin, today=TODAY, period="older")}
        assert quiet.id not in recent and quiet.id not in older
        assert old.id not in recent and old.id in older


def test_completion_api_carries_as_visits(client, app) -> None:
    """GET /api/orders/completion 응답에 as_visits 배열이 실린다."""
    with app.app_context():
        order = _order("API고객")
        _user("av_api", "API관리자", as_installer=True)
        client.post("/login", data={"username": "av_api", "password": "x"}, follow_redirects=True)
        body = client.get("/api/orders/completion?period=recent").get_json()
        assert body["success"] is True
        assert isinstance(body["as_visits"], list)
        assert any(v["order_id"] == order.id and v["verdict"] in ("resolved", "unresolved") for v in body["as_visits"])


def _old_load_as_visits(db, user, *, today, period="", query_text=""):
    """2026-12-19 고치기 전 본문(맞대기용): 판정 기록이 있는 주문을 기간과 상관없이 전부 통째로 읽는다."""
    from foms.services.erp_display import _ensure_dict

    def has_verdict(log):
        if isinstance(log, str):
            log = av._loads(log)
        return isinstance(log, list) and any(
            isinstance(e, dict) and e.get("type") == av.VERDICT_TYPE and not e.get("deleted") for e in log)

    q = db.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True), Order.as_axis_status.isnot(None))
    slim = q.with_entities(Order.id, Order.structured_data["shipment"]["as_log"]).all()
    hit_ids = [oid for oid, log in slim if has_verdict(log)]
    if not hit_ids:
        return []
    rows = []
    needle = (query_text or "").strip().lower()
    for order in db.query(Order).filter(Order.id.in_(hit_ids)).all():
        sd = _ensure_dict(order.structured_data)
        entries = av.as_log_entries(sd)
        workers = [str(w) for w in (sd.get("shipment") or {}).get("construction_workers") or [] if w]
        for e in entries:
            if e.get("type") != av.VERDICT_TYPE:
                continue
            row = av.build_visit_row(order, sd, entries, e, workers)
            if not row or not av._in_period(row["visit_date"], period, today):
                continue
            if not av.can_see_visit(user, order, row["installer"]):
                continue
            if needle and needle not in f"{row['customer_name']} {order.id}".lower():
                continue
            rows.append(row)
    av.attach_photos(db, rows, lambda key: key)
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
            "경계30일": [_verdict("b1", f"{av.feed.recent_cutoff_iso(TODAY)}T01:00:00")],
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
                    new = av.load_as_visits(db_session, user, today=TODAY, period=period, query_text=text)
                    assert new == old, (user.username, period, text)

        full_reads: list[tuple] = []

        def _grab(conn, cursor, statement, params, context, executemany):
            if "orders.raw_order_text" in statement:  # 주문 줄째 읽기
                full_reads.append(tuple(params or ()))

        engine = db_session.get_bind()
        event.listen(engine, "before_cursor_execute", _grab)
        try:
            rows = av.load_as_visits(db_session, boss, today=TODAY, period="recent")
        finally:
            event.remove(engine, "before_cursor_execute", _grab)
        want = {orders[n].id for n in ("최근두회차", "경계30일", "섞임")}
        assert {r["order_id"] for r in rows} == want
        assert len(full_reads) == 1
        assert {p for p in full_reads[0] if isinstance(p, int)} == want
