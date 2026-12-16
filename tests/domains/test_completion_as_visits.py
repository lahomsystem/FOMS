"""완료 탭 AS 방문 줄(as_visits): 날짜 KST · 자기 것만 · 사진 수 · 다음 회차."""

import datetime
from types import SimpleNamespace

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
