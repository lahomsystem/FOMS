"""알림톡 주소가 고른 주문만 다루고, 보낸 기록을 정해진 글로 남기는지 본다. 옛 코드와 새 코드로 한 번씩 돌린다."""
import datetime

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from models import Order, SecurityLog
from tests.support import alimtalk_paths as ka
from tests.support.db_fixture import db  # noqa: F401
from tests.support.session_login import login_new_user
from tests.support.solapi_fixtures import solapi_env, stub_solapi_ok  # noqa: F401

API = "/api/kakao/alimtalk"
ROUTES = (("get", "preview"), ("post", "send-manual"), ("post", "confirm-channel"))


def _order(name: str, **columns) -> int:
    order = Order(
        received_date=datetime.date(2026, 7, 4), customer_name=name, phone="010-0000-0001", address="서울", product="가구",
        status="RECEIVED", is_erp_order=True,
        structured_data={
            "parties": {"customer": {"name": name, "phone": "010-0000-0001"}, "orderer": {"name": "라홈시스템"}},
            "schedule": {"measurement": {"date": "2026-08-14", "time": "3시 30분"}},
            "items": [{"product_name": "무몰딩 여닫이"}]},
    )
    for column, value in columns.items():
        setattr(order, column, value)
    db_session.add(order)
    db_session.commit()
    return order.id


def _logs(action: str) -> list[tuple]:
    db_session.expire_all()
    rows = db_session.query(SecurityLog).filter(SecurityLog.action == action).order_by(SecurityLog.id)
    return [(row.message, row.user_id, row.target_type, row.target_id, row.detail) for row in rows]


def _record(user_id: int, order_id: int, words: str, **detail) -> tuple:
    """'김철수' 주문에 남아야 하는 기록 한 줄."""
    detail |= {"template": "measure", "customer_name": "김철수", "order_type": "주문"}
    return f"주문 #{order_id} (김철수) — {words}", user_id, "order", order_id, detail


@pytest.mark.parametrize(("method", "route"), ROUTES)
def test_other_and_deleted_orders_are_not_used(client, db, solapi_env, stub_solapi_ok, method, route):  # noqa: F811
    """없는 번호와 지운 주문은 다른 주문이 있어도 못 찾음이다."""
    login_new_user(client, "alimtalk-scope", role="STAFF")
    kept = _order("홍길동")
    deleted = _order("김철수", deleted_at=now_utc_naive().isoformat(), status="DELETED")
    for order_id in (kept + 1000, deleted):
        reply = getattr(client, method)(f"{API}/{route}/{order_id}")
        assert (reply.status_code, reply.get_json()) == (404, {"success": False, "data": None, "error": "order_not_found"})
    assert stub_solapi_ok == []


def test_preview_shows_the_asked_order(client, db, solapi_env):  # noqa: F811
    login_new_user(client, "alimtalk-pick", role="STAFF")
    first, second = _order("홍길동"), _order("김철수")
    for order_id, name in ((second, "김철수"), (first, "홍길동")):
        assert name in client.get(f"{API}/preview/{order_id}").get_json()["data"]["text"]


def test_send_leaves_one_record(client, db, solapi_env, stub_solapi_ok):  # noqa: F811
    uid = login_new_user(client, "alimtalk-log", role="STAFF")
    _order("홍길동")
    order_id = _order("김철수")
    client.post(f"{API}/send-manual/{order_id}")
    assert _logs("ALIMTALK_MANUAL_SENT") == [_record(uid, order_id, "알림톡 수동 발송", sent=True, error=None)]


def test_failed_send_leaves_the_reason(client, db, solapi_env, monkeypatch):  # noqa: F811
    def refuse(**_kwargs):
        raise ConnectionError("timeout")

    monkeypatch.setattr(*ka.patch_target("_solapi_send"), refuse)
    uid = login_new_user(client, "alimtalk-log-fail", role="STAFF")
    order_id = _order("김철수")
    client.post(f"{API}/send-manual/{order_id}")
    assert _logs("ALIMTALK_MANUAL_SENT") == [_record(uid, order_id, "알림톡 수동 발송: 실패: network", sent=False, error="network")]


@pytest.mark.parametrize(("channel", "word"), [("LMS", "문자 대체발송"), ("ATA", "ATA"), (None, "확인 불가")])
def test_confirmed_channel_leaves_one_record(client, db, solapi_env, monkeypatch, channel, word):  # noqa: F811
    monkeypatch.setattr(*ka.patch_target("_solapi_lookup_channel"), lambda _message_id: channel)
    uid = login_new_user(client, "alimtalk-log-channel", role="STAFF")
    order_id = _order("김철수")
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "alimtalk_measurement": {"message_id": "MSG-1", "sent_at": "2026-07-04T00:00:00"}}
    db_session.commit()
    for _ in range(2):  # 두 번째는 적어 둔 답을 돌려주고 기록하지 않는다
        client.post(f"{API}/confirm-channel/{order_id}")
    assert _logs("ALIMTALK_CHANNEL_CONFIRMED") == [_record(uid, order_id, f"알림톡 발송 채널 확인: {word}", channel=channel)]
