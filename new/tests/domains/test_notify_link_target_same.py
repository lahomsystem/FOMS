"""알림을 누르면 갈 곳이 옛 함수와 똑같은지 종류 · 받는 사람 · 폰과 PC · 주문이 있고 없음을 모두 넣어 본다."""

import datetime as dt
import itertools
from types import SimpleNamespace

import pytest

from foms.areas.notify.schemas.link_urls import KNOWN_TYPES
from foms.areas.notify.service import link_target as new, shipment_load_change as new_load
from foms.services import datetime_kst
from foms.services.notifications import link_target as old, shipment_load_change as old_load
from foms.services.orders.remake_state import RECEIVED
from tests.support.notify_same import NOW

TODAY = dt.date(2026, 3, 2)
KINDS = sorted(KNOWN_TYPES | {"PRODUCTION_FLOOR_STOP_DATE", "PRODUCTION_FLOOR_", "NOT_A_KIND", ""})


def _person(team=None, role="STAFF", partner_org_id=None):
    return SimpleNamespace(team=team, role=role, partner_org_id=partner_org_id)


PEOPLE = [
    None, _person(), _person("SALES"), _person("measure"), _person("CS"), _person("DRAWING"), _person("PRODUCTION"),
    _person("SHIPMENT"), _person("CONSTRUCTION"), _person("SALES", "MANAGER"), _person(role="ADMIN"),
    _person("DRAWING", "ADMIN"), _person("SHIPMENT", "ADMIN"), _person("SALES", partner_org_id=3), _person(role="PARTNER"),
]
FACTS = [
    None, {"date_to": "2026-03-09", "date": "2026-03-08"}, {"draft_key": "new.a b", "step": 3}, {"draft_key": "new.a", "step": 9},
    {"link_id": 7}, {"kind": "naver_auto_dispatch"}, {"month": "2026-03", "worker_key": "홍길동", "link_id": 5},
]
ORDERS = [
    None,
    {"schedule": {"construction": {"date": "2026-03-03"}}},
    {"partner_intake": {"requested_construction": {"date": "2026-03-20"}}},
    {"schedule": {"construction": {"date": "2026-02-03"}},
     "remake": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "status": RECEIVED, "visit": {"date": "2026-03-12"}}]}},
    {"drawing_transfer_history": [
        {"action": "TRANSFER", "at": "2026-03-01 09:00:00", "by_user_id": 1, "target_drawing_number": 2},
        {"action": "TRANSFER", "at": "잘못된 시각", "by_user_id": 1},
        {"action": "REQUEST_REVISION", "transferred_at": "2026-03-02 01:00:00", "replace_target_number": "두 번"},
        {"action": "ERP_ORDER_CHANGED"},
    ]},
]
MESSAGES = [
    None,
    "주문 77 새 글\n[상담] https://desk.channel.io/#/channels/1/user_chats/abc",
    "[문장으로 고치기] /brain/requests/3\n[물어보기] /brain/ask?question=4\n[보내기 화면] /cs-agent/turns/5/send?c=abc",
    "시공일 바꾸기 · 주문 #12 · 제안 #3",
]


@pytest.fixture(autouse=True)
def _fixed(monkeypatch):
    for module in (datetime_kst, old, new, old_load, new_load):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)


def _notice(ntype, oid=12, facts=None, message=None, days_ago=1, nid=31):
    return SimpleNamespace(id=nid, notification_type=ntype, order_id=oid, facts=facts, message=message,
                           created_at=NOW - dt.timedelta(days=days_ago))


def _urls(notification, order_sd, person, **where):
    """옛것과 새것이 같은지 보고 주소를 돌려준다."""
    targets = []
    for name in ("notification_target", "open_target"):
        before = getattr(old, name)(notification, order_sd, person, **where)
        after = getattr(new, name)(notification, order_sd, person, **where)
        assert after.as_api_dict() == before.as_api_dict(), (name, vars(notification), order_sd, person, where)
        targets.append(after.url)
    return targets


@pytest.mark.parametrize("ntype", KINDS)
def test_every_kind_for_everyone(ntype):
    where = [{"phone": phone, "freelancer": free} for phone in (False, True) for free in (False, True)]
    for person, place, oid, order_sd, facts in itertools.product(PEOPLE, where, (None, 12), ORDERS, FACTS):
        _urls(_notice(ntype, oid, facts), order_sd, person, **place)
    for person, place, oid, message, days_ago, nid in itertools.product(
        PEOPLE, where, (None, 12), MESSAGES, (1, 13, 40), (None, 31),
    ):
        _urls(_notice(ntype, oid, None, message, days_ago, nid), None, person, **place)


@pytest.mark.parametrize("source", [*KINDS, " drawing_revision ", None])
def test_told_again_goes_where_the_first_one_went(source):
    facts = [{"source_type": source}, {"source_type": source, "date_to": "2026-03-09", "draft_key": "new.a", "link_id": 7}]
    for person, phone, free, oid, order_sd, fact, message in itertools.product(
        PEOPLE, (False, True), (False, True), (None, 12), ORDERS, facts, MESSAGES,
    ):
        _urls(_notice("URGENT_ESCALATION", oid, fact, message), order_sd, person, phone=phone, freelancer=free)


@pytest.mark.parametrize("ntype, oid, person, url", [
    ("PRODUCTION_FLOOR_STOP_DATE", None, None, "/erp/production/home"),
    ("CS_MORNING_REPORT", None, None, "/erp/dashboard?open_notif=31"),
    ("CS_WEBHOOK_PENDING", None, None, "/admin/cs-agent"),
    ("CONSTRUCTION_DONE", 12, None, "/erp/completion?focus_order=12"),
    ("REGIONAL_SHARE_ASK", 12, None, "/regional_dashboard?search_query=12"),
    ("REGIONAL_SHARE_ASK", None, None, "/erp/dashboard"),
    ("PARTNER_ORDER_DELETED", 12, _person(role="MANAGER"), "/trash"),
    ("NOT_A_KIND", 12, _person("DRAWING"), "/erp/drawing-workbench/12"),
])
def test_known_places(ntype, oid, person, url):
    assert _urls(_notice(ntype, oid), None, person, phone=False)[0] == url


@pytest.mark.parametrize("at", ["2026-13-01 09:00:00", "2026-03-01T09:00:00", 20260301, ["2026"], {"at": 1}, True])
def test_odd_history_times(at):
    """옛 도면 기록의 시각이 이상해도 둘 다 없는 것으로 본다."""
    assert old._parse_history_time(at) is None
    assert new._parse_history_time(at) is None


def test_odd_ids_and_types():
    for oid, nid, ntype in itertools.product(("12", "열둘", -1, 0), ("31", "x", -1), (" remake_made ", None, "ANNOUNCEMENT")):
        _urls(_notice(ntype, oid, nid=nid), None, _person("SHIPMENT"), phone=True)
