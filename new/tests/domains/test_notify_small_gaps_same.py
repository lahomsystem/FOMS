"""알림 구역의 드문 갈래(조회 실패 · 받는 사람 없음 · 못 읽는 값)가 옛 함수와 똑같은지 본다."""

import datetime as dt
import types

import pytest

from db import db_session
from foms.areas.notify.queries import (
    draft_reminder as reminder_rows, escalation as escalation_rows, muted, push as push_rows, recipients as people_rows,
)
from foms.areas.notify.schemas.cs_draft_link import NOTIFY_DRAFT_READY, alert_message, send_path
from foms.areas.notify.service import (
    badge, draft_reminder, drawing_deadline, drawing_deadline_plan, drawing_handoff_due, escalation, link_target,
    measure_same_day_payload, push_outbox, push_overlap, push_payload, push_queue, push_send, recipients,
    shipment_change, shipment_load_change,
)
from foms.services.notifications import (
    badge_cache as old_badge, draft_send_reminder as old_reminder, drawing_deadline_alert as old_deadline,
    drawing_deadline_plan as old_plan, drawing_handoff_due as old_handoff, escalation as old_escalation,
    link_target as old_link, measure_same_day_payload as old_measure, muted_teams as old_muted,
    notification_push_delivery as old_outbox, push_overlap as old_overlap, push_sender as old_push,
    recipients as old_people, shipment_change as old_change, shipment_load_change as old_load,
)
from models import DomainSideEffectOutbox, NotificationEvent, OrderFreelancerLink
from tests.support.notify_same import NOW, notice, order, person, receiver, same

pytestmark = pytest.mark.usefixtures("app")
UTC = dt.timezone.utc


class _Broken:
    """조회할 때마다 넘어지는 세션."""

    def query(self, *_columns):
        raise RuntimeError("DB 끊김")


def _both(monkeypatch, name, old, new, *calls, seed=lambda: None):
    """이름이 같은 함수를 옛 모듈 · 새 모듈에서 같은 인자로 부르고 새것의 답을 돌려준다.

    calls 의 하나는 심은 것을 받아 인자 튜플을 주는 함수다.
    """
    def run(module):
        return lambda made: [getattr(module, name)(*call(made)) for call in calls]
    return same(monkeypatch, seed, run(old), run(new))["answer"]


def _fixed(*args):
    return lambda _made: args


def test_short_phone_is_not_looked_up(monkeypatch):
    made = same(monkeypatch, order, lambda _row: old_reminder._same_phone_order_exists(db_session, "0101234", NOW),
                lambda _row: reminder_rows._same_phone_order_exists(db_session, "0101234", NOW))
    assert made["answer"] is False and made["steps"] == []


def test_already_told_people_with_strange_records(monkeypatch):
    def seed():
        row = notice()
        kind = old_escalation.NotificationEventType.ESCALATED
        for metadata in (None, ["글"], {}, {old_escalation._TARGETS_META_KEY: [3, "4", "글", None]}):
            db_session.add(NotificationEvent(notification_id=row.id, event_type=kind, metadata_json=metadata))
        return row
    assert _both(monkeypatch, "_already_notified_user_ids", old_escalation, escalation_rows,
                 lambda row: (db_session, row.id), seed=seed) == [{3, 4}]


def test_nobody_to_look_up(monkeypatch):
    assert _both(monkeypatch, "muted_user_ids", old_muted, muted, _fixed(db_session, []),
                 _fixed(db_session, [None])) == [set(), set()]
    assert _both(monkeypatch, "_unread_counts", old_push, push_rows, _fixed(db_session, [None])) == [{}]
    assert _both(monkeypatch, "still_waiting", old_plan, drawing_deadline_plan, _fixed(db_session, [])) == [[]]


@pytest.mark.parametrize("day, told", [(dt.date(2026, 3, 3), True), (dt.date(2026, 3, 15), False)])
def test_no_deadline_word_long_before_the_day(monkeypatch, day, told):
    """내다보는 날 안이어도 마감이 아직 멀면 알리지 않는다."""
    row = types.SimpleNamespace(id=7, structured_data={}, customer_name="홍길동", partner_org_id=None)
    for module in (old_plan, drawing_deadline_plan):
        monkeypatch.setattr(module, "ship_due_word", lambda *_args: (day, "시공"))
    today = dt.date(2026, 3, 2)
    made = same(monkeypatch, lambda: None, lambda _made: repr(old_plan._due_from_row(row, today)),
                lambda _made: repr(drawing_deadline_plan._due_from_row(row, today)))["answer"]
    assert (made != "None") is told


def test_push_goes_on_when_a_lookup_fails(monkeypatch):
    row = types.SimpleNamespace(order_id=7, target_user_id=3, notification_type="DRAWING_REVISION")
    assert _both(monkeypatch, "_order_customer_name", old_push, push_rows, _fixed(_Broken(), row)) == [""]
    row.notification_type = push_rows.INSTALLER_ASSIGNED
    assert _both(monkeypatch, "_installer_day", old_push, push_rows, _fixed(_Broken(), row)) == [""]
    row.notification_type = "FOMS_NOTICE"
    assert push_rows.is_notice_notification_type(row.notification_type)
    assert _both(monkeypatch, "_notice_recipient_is_partner", old_push, push_rows, _fixed(_Broken(), row)) == [False]


def test_notice_reader_is_partner(monkeypatch):
    def seed():
        inside, outside = person("staff", name="홍길동"), person("partner", name="김철수", role="PARTNER", partner_org_id=1)
        return [notice("FOMS_NOTICE", target_user_id=uid) for uid in (None, inside.id, outside.id)] + [
            notice(target_user_id=outside.id)]
    calls = [lambda rows, at=at: (db_session, rows[at]) for at in range(4)]
    assert _both(monkeypatch, "_notice_recipient_is_partner", old_push, push_rows, *calls,
                 seed=seed) == [False, False, True, False]


def test_badges_skip_strange_ids():
    for module in (old_badge, badge):
        old_badge._badge_cache.update({1: "가", 2: "나", 3: "다"})
        module.invalidate_badge_cache_for_user_ids(["글", None, [1], "1", 2])
        assert 1 not in old_badge._badge_cache and 2 not in old_badge._badge_cache
        module.invalidate_badge_cache_for_user_ids([])
        assert old_badge._badge_cache.pop(3) == "다"


def test_sent_time_and_writer(monkeypatch):
    raws = [None, "", "글", "2026-03-02T01:00:00", "2026-03-02T01:00:00Z", "2026-03-02T10:00:00+09:00"]
    assert _both(monkeypatch, "_parse_sent_at", old_reminder, draft_reminder,
                 *(_fixed(raw) for raw in raws)) == [None, None, None, NOW, NOW, NOW]
    assert _both(monkeypatch, "_author_name", old_reminder, draft_reminder, _fixed(db_session, None),
                 _fixed(db_session, 999), lambda user: (db_session, user.id),
                 seed=lambda: person("writer", name="홍길동")) == ["알 수 없음", "#999", "홍길동"]


def test_overdue_person_and_text(monkeypatch):
    def people():
        rows = [person("a", name="홍길동", team="CS"), person("b", name="김철수"), person("c", name=" ", team="CS"),
                person("d", name="", team="CS")]
        return [row.id for row in rows]
    calls = [_fixed(db_session, None), _fixed(db_session, 999),
             *(lambda ids, at=at: (db_session, ids[at]) for at in range(4))]
    assert _both(monkeypatch, "_owner_label", old_escalation, escalation, *calls, seed=people) == [
        "담당자 미상", "담당자 미상", "홍길동(CS)", "김철수", "담당자 미상", "d(CS)"]
    assert _both(monkeypatch, "_owner_name", old_escalation, escalation, *calls, seed=people) == [
        "", "", "홍길동", "김철수", "", "d"]
    texts = [None, "", " \n ", "가\n나  다", "가" * 500, "가 " * 300]
    short = _both(monkeypatch, "_shorten", old_escalation, escalation, *(_fixed(text) for text in texts),
                  _fixed("가나 다라", 4), _fixed("가나다라", 4))
    assert short[:4] == ["", "", "", "가 나 다"] and short[-2:] == ["가나…", "가나다라"]
    minutes = [None, NOW, NOW - dt.timedelta(minutes=9, seconds=59), NOW - dt.timedelta(minutes=61)]
    assert _both(monkeypatch, "_elapsed_minutes", old_escalation, escalation,
                 *(_fixed(made, NOW, 5) for made in minutes)) == [5, 5, 9, 61]


def test_escalation_facts_drop_strange_kinds(monkeypatch):
    kinds = ["URGENT_MENTION", "A" * 40, "A" * 41, "소문자", "a_b", "", None]
    made = _both(monkeypatch, "_escalation_facts", old_escalation, escalation,
                 *(_fixed("홍길동", 5, types.SimpleNamespace(notification_type=kind)) for kind in kinds),
                 _fixed("", 5, types.SimpleNamespace(notification_type="URGENT_MENTION")))
    assert [bool(facts.get("source_type")) for facts in made] == [True, True, False, False, False, False, False, True]


def test_deadline_times(monkeypatch):
    kst = dt.timezone(dt.timedelta(hours=9))
    plain, aware = dt.datetime(2026, 3, 2, 8, 2), dt.datetime(2026, 3, 1, 23, 2, tzinfo=UTC)
    made = _both(monkeypatch, "to_kst", old_plan, drawing_deadline_plan, _fixed(plain), _fixed(aware))
    assert made == [plain.replace(tzinfo=kst)] * 2 and {at.utcoffset() for at in made} == {dt.timedelta(hours=9)}
    day = dt.date(2026, 3, 2)
    assert _both(monkeypatch, "_when_label", old_deadline, drawing_deadline, *(_fixed(text) for text in (
        None, "글", "2026-03-02T08:02:00", "2026-03-02T12:30:00", "2026-03-02T09:01:00+00:00"))) == [
        None, None, (day, "아침 8:02"), (day, "아침 12:30"), (day, "저녁 6:01")]


def test_handoff_facts(monkeypatch):
    day = dt.date(2026, 3, 9)
    assert _both(monkeypatch, "_facts", old_handoff, drawing_handoff_due, _fixed(day))[0]

    def refuse(*_args, **_kwargs):
        raise ValueError("모르는 종류")
    for module in (old_handoff, drawing_handoff_due):
        monkeypatch.setattr(module, "make_facts", refuse)
    assert _both(monkeypatch, "_facts", old_handoff, drawing_handoff_due, _fixed(day)) == [None]


@pytest.mark.parametrize("phone", [False, True])
@pytest.mark.parametrize("freelancer", [False, True])
@pytest.mark.parametrize("team", ["CS", "SALES", "DRAWING", "PRODUCTION", "SHIPMENT", None])
def test_order_screen(phone, freelancer, team):
    for org in (None, 3):
        who = types.SimpleNamespace(team=team, partner_org_id=org, role="STAFF")
        old, new = (module.order_screen_url(7, {}, who, phone=phone, freelancer=freelancer)
                    for module in (old_link, link_target))
        assert new == old
        assert (new == "/partner/orders/7") is bool(org)


def test_measure_area(monkeypatch):
    def at(site, address=None):
        return _fixed(types.SimpleNamespace(structured_data={"site": site}, address=address))
    assert _both(monkeypatch, "_area", old_measure, measure_same_day_payload, at({}), at({"address_full": "-"}, " - "),
                 at({"address_full": "", "address_main": "서울 중구 세종대로"}), at(None, "부산 해운대구 우동")) == [
        "", "", "서울 중구", "부산 해운대구"]


def test_outbox_row_without_session(monkeypatch):
    row = DomainSideEffectOutbox(id=7, payload={"notification_id": 1})
    for module in (old_outbox, push_outbox):
        monkeypatch.setattr(module, "_ENV_WARNED", False)
    monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
    made = same(monkeypatch, lambda: None, *(lambda _made, module=module: (module._warn_missing_env_once(),
                                                                         module.handle_notification_push(row))
                                             for module in (old_outbox, push_outbox)))
    assert made["answer"] == ("NotificationPushDeliveryError", "outbox row 7 is not attached to a session")
    assert len(made["logs"]) == 1  # 두 번 불러도 경고는 한 번


def test_earlier_production_words(monkeypatch):
    def seed():
        first = order()
        values = {"target_type": "TEAM", "target_team": "PRODUCTION"}
        kind = "PRODUCTION_ORDER_CHANGED"
        both = [notice(title="앞 제목", order_id=first.id, minutes_ago=1, ntype=kind, **values),
                notice(title="제목", order_id=first.id, ntype=kind, **values)]
        reader = person("a", name="홍길동")
        for row in both:
            receiver(row, reader)
        return [*both, notice(title="제목", ntype=kind, **values),
                notice(title="제목", order_id=first.id, **values)]
    calls = [lambda rows, at=at: (db_session, rows[at]) for at in range(4)]
    made = _both(monkeypatch, "earlier_production_phrases", old_overlap, push_overlap, *calls, seed=seed)
    assert [len(words) for words in made] == [1, 2, 1, 1]


def test_consult_draft_tag(monkeypatch):
    messages = [alert_message(send_path(3, "chat_1-A"), "https://desk.example/1"), "글"]

    def seed():
        return [notice(NOTIFY_DRAFT_READY, message=message) for message in messages]

    def run(module):
        return lambda rows: [str(module._build_payload(row)) for row in rows]
    texts = same(monkeypatch, seed, run(old_push), run(push_payload))["answer"]
    assert "foms-cs-draft-chat_1-A" in texts[0] and "foms-cs-draft" not in texts[1]


def test_state_that_already_ended():
    done = sorted(push_send._TERMINAL_STATUSES)[0]
    for module in (old_push, push_send):
        for before, worked, after in ((done, False, done), ("pending", True, "push_attempted"),
                                      ("pending", False, "push_failed")):
            state = types.SimpleNamespace(last_delivery_status=before)
            module._update_state_status(state, worked)
            assert state.last_delivery_status == after


def test_queue_is_down(monkeypatch):
    def seed():
        row = notice()
        receiver(row, person("a", name="홍길동"))
        return row.id
    assert _both(monkeypatch, "_mark_queue_unavailable", old_push, push_queue, _fixed(db_session, 999)) == [None]
    run = same(monkeypatch, seed, lambda nid: old_push._mark_queue_unavailable(db_session, nid),
               lambda nid: push_queue._mark_queue_unavailable(db_session, nid))
    assert [state[3] for state in run["states"]] == ["queue_unavailable"] and len(run["events"]) == 1


def _freelancers(active=True, on=True, linked=True):
    """프리랜서 한 사람(계정 이름과 맞출 이름이 다르다)과 보통 직원, 걸린 주문 한 건."""
    def seed():
        free = person("free", name="김철수", team="SALES", is_active=on)
        person("staff", name="홍길동", team="SALES")
        row = order()
        snapshot = types.SimpleNamespace(active_ids={free.id} if active else set(), match_map={"이영희": free.id})
        for module in (old_people, people_rows, recipients):
            module.cached_snapshot = lambda _db: snapshot
        if linked:
            db_session.add_all(OrderFreelancerLink(order_id=row.id, user_id=free.id, relation=kind)
                               for kind in ("ORDERER", "CREATOR"))
        return row.id
    return seed


@pytest.fixture
def snapshots(monkeypatch):
    """바꿔 끼운 프리랜서 표를 시험이 끝나면 되돌린다."""
    for module in (old_people, people_rows, recipients):
        monkeypatch.setattr(module, "cached_snapshot", module.cached_snapshot)


def test_names_kept_for_freelancers(monkeypatch, snapshots):
    def kept(on):
        return _both(monkeypatch, "matching_manager_names", old_people, people_rows, _fixed(db_session, []),
                     _fixed(db_session, ["홍길동", "이영희", "없는사람"]), seed=_freelancers(on=on))
    assert kept(True) == [[], ["홍길동", "이영희"]]
    assert kept(False) == [[], ["홍길동"]]


@pytest.mark.parametrize("state, already, wanted, expected", [
    ({}, [], ["ORDERER", "CREATOR"], [("이영희", ["CREATOR", "ORDERER"])]),
    ({}, [], ["ORDERER"], [("이영희", ["ORDERER"])]),
    ({}, [], [], []),
    ({}, ["이영희"], ["ORDERER"], []),
    ({}, ["김철수"], ["ORDERER"], []),
    ({}, ["홍길동"], ["ORDERER"], [("이영희", ["ORDERER"])]),
    ({"active": False}, [], ["ORDERER"], []),
    ({"on": False}, [], ["ORDERER"], []),
    ({"linked": False}, [], ["ORDERER"], []),
])
def test_linked_freelancers(monkeypatch, snapshots, state, already, wanted, expected):
    def run(module):
        def call(order_id):
            found = module.linked_freelancers(db_session, order_id, wanted, already)
            return [(row.name, sorted(row.relations)) for row in found]
        return call
    assert same(monkeypatch, _freelancers(**state), run(old_people), run(recipients))["answer"] == expected


def test_order_number_that_is_not_a_number(monkeypatch, snapshots):
    def run(module):
        return lambda _order: [module.linked_freelancers(db_session, value, ["ORDERER"], []) for value in (None, "글", [])]
    assert same(monkeypatch, _freelancers(), run(old_people), run(recipients))["answer"] == [[], [], []]


def test_load_words(monkeypatch):
    made = _both(monkeypatch, "_move_text", old_load, shipment_load_change,
                 *(_fixed(before, after) for before, after in ((1, 2), (12, 1), (2, 12))))
    assert made[0] == "1 → 2" and all("나눠 싣기" in text for text in made[1:])


class _One:
    """무엇을 찾아도 정해 둔 한 줄을 주는 세션."""

    def __init__(self, row):
        self.row = row

    def query(self, *_columns):
        return self

    filter = order_by = query

    def first(self):
        return self.row


def test_notice_without_time_is_not_merged():
    empty = _One(types.SimpleNamespace(created_at=None))
    for module in (old_change, shipment_change):
        assert module._find_recent_notification(empty, 7, now=NOW) is None
    for module in (old_load, shipment_load_change):
        assert module._recent_notification(empty, 7, NOW, None) is None


def test_change_listener_is_not_added_twice(monkeypatch):
    added = []
    for module in (old_change, shipment_change):
        monkeypatch.setattr(module, "_LISTENERS_REGISTERED", True)
        monkeypatch.setattr(module, "event", types.SimpleNamespace(listens_for=lambda *args: added.append(args)))
        assert module.register_shipment_change_alert_listener() is None
    assert added == []
