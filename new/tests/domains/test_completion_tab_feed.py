"""완료 탭 시안(2026-12-14, completion-mock-v2): 보는 사람별 범위 · 최근 30일 · 기사님 메모 출처 · 사진 덧붙이기.

- 시공팀은 자기 주문만, 영업은 자기 고객만, 관리자는 전체(+ 시공 기사 · 영업 담당 고르기).
- 목록 기본은 최근 30일(시공일 기준), '더 지난 것 보기'는 period=older. 가야 할 AS 는 늘 최근 쪽.
- 기사님 메모(completion_note)는 시공 기록(OrderConstructionAttempt)에서 읽는다.
- 사진 더 올리기는 기존 사진을 지우지 않고 덧붙인다.
이름 · 번호는 모두 가짜다.
"""
from __future__ import annotations

import datetime
import io

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.api.files import order_routes
from foms.services.datetime_kst import get_today_kst
from models import Order, OrderAttachment, OrderConstructionAttempt, User
from tests.support.completion_paths import patch_target

_WORKER = "가짜기사갑"
_OTHER_WORKER = "가짜기사을"
_SALES = "가짜영업병"
_OTHER_SALES = "가짜영업정"


def _user(username: str, *, role: str, team: str, name: str) -> User:
    user = User(username=username, password=generate_password_hash("pw"), role=role, team=team, name=name)
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, username: str) -> None:
    client.post("/login", data={"username": username, "password": "pw"}, follow_redirects=True)


def _order(name: str, *, status: str = "COMPLETED", worker: str = _WORKER, manager: str = _SALES,
           days_ago: int = 2) -> Order:
    day = (get_today_kst() - datetime.timedelta(days=days_ago)).isoformat()
    order = Order(
        received_date="2026-11-01",
        customer_name=name,
        phone="010-0000-0000",
        address="가짜시 가짜로 1",
        product="붙박이장",
        status=status,
        manager_name=manager,
        is_erp_order=True,
        erp_construction_date=day,
        structured_data={
            "parties": {"customer": {"name": name}, "manager": {"name": manager}},
            "shipment": {"construction_workers": [worker]},
            "schedule": {"construction": {"date": day}},
        },
    )
    db_session.add(order)
    db_session.flush()
    return order


def _ids(client, **params) -> set[int]:
    res = client.get("/api/orders/completion", query_string=params)
    data = res.get_json()
    assert res.status_code == 200 and data["success"], data
    return {row["id"] for row in data["orders"]}


@pytest.fixture
def people(app):
    with app.app_context():
        _user("cmp_field", role="STAFF", team="CONSTRUCTION", name=_WORKER)
        _user("cmp_sales", role="STAFF", team="SALES", name=_SALES)
        _user("cmp_boss", role="ADMIN", team="CS", name="가짜관리자")
        mine = _order("가상고객하나")
        others = _order("가상고객둘", worker=_OTHER_WORKER, manager=_OTHER_SALES)
        db_session.commit()
        yield {"mine": mine.id, "others": others.id}


def test_field_sees_only_own_orders_and_mine_cannot_be_lifted(client, app, people):
    with app.app_context():
        _login(client, "cmp_field")
        ids = _ids(client, period="recent", mine="0")
        assert people["mine"] in ids and people["others"] not in ids
        assert client.get("/api/orders/completion").get_json()["data"]["view"] == "field"


def test_sales_sees_only_own_customers(client, app, people):
    with app.app_context():
        _login(client, "cmp_sales")
        ids = _ids(client, period="recent", mine="0")
        assert people["mine"] in ids and people["others"] not in ids
        assert client.get("/api/orders/completion").get_json()["data"]["view"] == "sales"


def test_boss_sees_all_and_can_pick_worker_or_manager(client, app, people):
    with app.app_context():
        _login(client, "cmp_boss")
        data = client.get("/api/orders/completion", query_string={"period": "recent"}).get_json()
        assert data["data"]["view"] == "boss"
        assert {people["mine"], people["others"]} <= {row["id"] for row in data["orders"]}
        assert {_WORKER, _OTHER_WORKER} <= set(data["data"]["options"]["workers"])
        assert {_SALES, _OTHER_SALES} <= set(data["data"]["options"]["managers"])
        assert _ids(client, period="recent", worker=_OTHER_WORKER) == {people["others"]}
        assert _ids(client, period="recent", manager=_SALES) == {people["mine"]}


def test_non_boss_cannot_pick_other_people(client, app, people):
    with app.app_context():
        _login(client, "cmp_field")
        assert people["others"] not in _ids(client, period="recent", worker=_OTHER_WORKER)


def test_recent_30_days_and_older_split(client, app):
    with app.app_context():
        _user("cmp_boss2", role="ADMIN", team="CS", name="가짜관리자둘")
        recent = _order("가상고객최근", days_ago=5)
        old = _order("가상고객지난", days_ago=60)
        old_as = _order("가상고객지난AS", status="AS_RECEIVED", days_ago=60)
        db_session.commit()
        _login(client, "cmp_boss2")
        recent_ids = _ids(client, period="recent")
        older_ids = _ids(client, period="older")
        assert recent.id in recent_ids and old.id not in recent_ids
        assert old_as.id in recent_ids  # 가야 할 AS 는 시공일이 지나도 늘 보인다
        assert old.id in older_ids and recent.id not in older_ids and old_as.id not in older_ids


def test_period_list_is_cut_by_construction_date_not_order_number(client, app, monkeypatch):
    """운영 12-21: 최근 30일 343건 · 200건 캡 · 주문 번호순 → 번호가 앞선 어제 완료 집 셋이 목록에서 빠졌다."""
    with app.app_context():
        _user("cmp_boss_cap", role="ADMIN", team="CS", name="가짜관리자캡")
        late_done = _order("가상고객어제시공", days_ago=1)  # 번호는 앞서지만 시공일은 최근
        early = [_order(f"가상고객이른{i}", days_ago=20) for i in range(3)]  # 번호는 뒤지만 시공일은 이름
        old_late = _order("가상고객지난최근쪽", days_ago=40)
        old_early = [_order(f"가상고객지난이른{i}", days_ago=90) for i in range(3)]
        db_session.commit()
        _login(client, "cmp_boss_cap")
        monkeypatch.setattr(*patch_target("_COMPLETION_RECENT_LIMIT"), 2)
        monkeypatch.setattr(*patch_target("_COMPLETION_BROWSE_LIMIT"), 2)
        recent_ids = _ids(client, period="recent")
        older_ids = _ids(client, period="older")
        # 시공일 최근순으로 자르므로 시공일이 가장 늦은 집이 늘 남는다(같은 날이면 번호 큰 쪽).
        assert recent_ids == {late_done.id, early[-1].id}
        assert older_ids == {old_late.id, old_early[-1].id}


def test_completion_note_comes_from_construction_attempt(client, app):
    with app.app_context():
        _user("cmp_boss3", role="ADMIN", team="CS", name="가짜관리자셋")
        order = _order("가상고객메모")
        order.structured_data = {
            **order.structured_data,
            "workflow": {"completion_note": "옛 칸 글"},
            "items": [{"product_name": "붙박이장"}, {"product_name": "화장대"}],
        }
        # SQLite 는 '열린 기록 1개' 부분 색인을 주문당 1개로 읽어 기록을 하나만 둔다.
        db_session.add(OrderConstructionAttempt(
            order_id=order.id, status="COMPLETED", completion_note="왼쪽 도어 수평 맞춤 끝",
            completed_at=datetime.datetime(2026, 12, 2, 5, 30),
        ))
        db_session.commit()
        _login(client, "cmp_boss3")
        rows = client.get("/api/orders/completion", query_string={"period": "recent"}).get_json()["orders"]
        row = next(r for r in rows if r["id"] == order.id)
        assert row["completion_note"] == "왼쪽 도어 수평 맞춤 끝"
        assert row["completed_at"] == "2026-12-02 14:30"  # UTC → KST
        assert row["items_label"] == "붙박이장 · 화장대"  # 시안 ①~⑤ 품목 줄은 가운데 점


class _FakeStorage:
    storage_type = "local"

    def upload_file(self, file, filename, folder):
        return {"success": True, "key": f"{folder}/{filename}"}

    def get_file_type(self, filename):
        return "image"


def test_upload_more_photos_keeps_existing(client, app, monkeypatch):
    monkeypatch.setattr(order_routes, "get_storage", lambda: _FakeStorage())
    with app.app_context():
        _user("cmp_field2", role="STAFF", team="CONSTRUCTION", name=_WORKER)
        order = _order("가상고객사진")
        db_session.add(OrderAttachment(
            order_id=order.id, filename="first.jpg", file_type="image", file_size=1,
            storage_key=f"orders/{order.id}/attachments/first.jpg", category="construction",
        ))
        db_session.commit()
        order_id = order.id
        _login(client, "cmp_field2")
        res = client.post(
            f"/api/orders/{order_id}/attachments",
            data={"file": (io.BytesIO(b"\xff\xd8\xff"), "second.jpg"), "category": "construction"},
            content_type="multipart/form-data",
        )
        assert res.status_code == 200 and res.get_json()["success"], res.get_json()
        rows = client.get("/api/orders/completion", query_string={"period": "recent"}).get_json()["orders"]
        row = next(r for r in rows if r["id"] == order_id)
        assert sorted(p["filename"] for p in row["construction_photos"]) == ["first.jpg", "second.jpg"]
        assert row["photo_count"] == 2


def test_signature_is_separate_from_photos(client, app):
    """고객 사인은 사진 칸 · 사진 수에서 빠지고, 주문에 걸린 사인 하나만 따로 온다(다시 서명한 옛 파일은 숨김)."""
    from sqlalchemy.orm.attributes import flag_modified

    with app.app_context():
        _user("cmp_sign", role="STAFF", team="CONSTRUCTION", name=_WORKER)
        order = _order("가상고객사인")
        atts = {}
        for name in ("after1.jpg", "signature_1_100.png", "signature_1_200.png"):
            att = OrderAttachment(
                order_id=order.id, filename=name, file_type="image", file_size=1,
                storage_key=f"orders/{order.id}/attachments/{name}", category="construction",
            )
            db_session.add(att)
            db_session.flush()
            atts[name] = att.id
        sd = dict(order.structured_data)
        sd["construction"] = {"evidence": {
            "after": [atts["after1.jpg"]], "signature_att_id": atts["signature_1_200.png"], "signed_by_name": "가상손님",
        }}
        order.structured_data = sd
        flag_modified(order, "structured_data")
        db_session.commit()
        order_id = order.id
        _login(client, "cmp_sign")
        rows = client.get("/api/orders/completion", query_string={"period": "recent"}).get_json()["orders"]
        row = next(r for r in rows if r["id"] == order_id)
        assert [p["filename"] for p in row["construction_photos"]] == ["after1.jpg"]
        assert row["photo_count"] == 1
        assert row["signature"]["id"] == atts["signature_1_200.png"]
        assert row["signature"]["signed_by_name"] == "가상손님"
