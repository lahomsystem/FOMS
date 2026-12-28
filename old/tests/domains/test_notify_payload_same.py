"""나눈 알림 내용 만들기와 옛 알림 채우기가 옛 함수와 똑같은 것을 내놓는지 본다."""

import datetime as dt
import itertools
from types import SimpleNamespace

import pytest

from db import db_session
from foms.areas.notify.service import backfill as new_fill, push_payload
from foms.services.notifications import backfill as old_fill, push_sender
from foms.services.notifications.facts import PRODUCTION_CHANGE_KINDS
from foms.services.notifications.partner_push import PARTNER_NOTIFICATION_TYPES
from foms.services.notifications.type_catalog import DEFAULT_P1_TYPES
from models import Notification, NotificationEvent
from tests.support.notify_same import NOW, notice, person, receiver, same

KINDS = sorted(DEFAULT_P1_TYPES | PARTNER_NOTIFICATION_TYPES | {
    "FOMS_NOTICE", "ANNOUNCEMENT", "URGENT_ANNOUNCEMENT", "URGENT_MENTION", "ERP_ORDER_CHANGED", "BRAIN_ASK_TEAM", "",
})
MESSAGES = ("", "영업팀에 물어봤어요", "시공일 바꾸기 · 주문 #12 · 제안 #3", "주문 #12 새 글 /erp/cs?chat=abc")


def _row(ntype, order_id, urgent, message, title, facts):
    return SimpleNamespace(id=31, notification_type=ntype, order_id=order_id, is_urgent=urgent, message=message,
                           title=title, facts=facts, created_by_name="이영희")


@pytest.mark.parametrize("ntype", KINDS)
def test_payload_of_every_kind(ntype):
    facts = [None, {"kind": "installer_pay", "month": "2026-03", "worker_key": "w1"},
             *({"kind": kind, "date": "2026-03-05"} for kind in PRODUCTION_CHANGE_KINDS)]
    for order_id, urgent, message, title, fact in itertools.product(
        (None, 12), (False, True), MESSAGES, ("", "반품 요청 — 확인", "도면 바로 반영 — 문"), facts,
    ):
        row = _row(ntype, order_id, urgent, message, title, fact)
        for name, partner, phrases in (("", False, None), (" 홍길동 ", True, ["시공일 3/5"]),
                                       ("홍길동", False, ["시공일 3/5", "도면 바뀜"])):
            options = {"partner_recipient": partner, "production_phrases": phrases, "construction_day": "2026-03-05"}
            assert push_payload._build_payload(row, name, **options) == push_sender._build_payload(row, name, **options)


def test_kinds_do_not_share_one_text():
    row = _row("PRODUCTION_ORDER_CHANGED", 12, False, "", "", {"kind": "construction_date"})
    alone = push_payload._build_payload(row, "홍길동", production_phrases=["시공일 3/5"])
    joined = push_payload._build_payload(row, "홍길동", production_phrases=["시공일 3/5", "도면 바뀜"])
    assert alone["body"] != joined["body"]
    assert "도면 바뀜" in joined["body"]


def _old_notice(read, by_whom, already, marked):
    """옛 알림 한 줄. 누가 읽었는지 · 받는 줄이 이미 있는지 · 알 수 없다는 기록이 있는지를 고른다."""
    def seed():
        target, other = person("a", team="SALES"), person("b", team="SALES")
        reader = {"target": target.id, "other": other.id, None: None}[by_whom]
        notif = notice(minutes_ago=90, target_user_id=target.id, is_read=read, read_by_user_id=reader,
                       read_at=NOW - dt.timedelta(minutes=5) if by_whom else None)
        if already:
            receiver(notif, target)
        if marked:
            db_session.add(NotificationEvent(notification_id=notif.id, event_type="legacy_read_ambiguous"))
        return notif.id
    return seed


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("read, by_whom", [(False, None), (True, None), (True, "target"), (True, "other")])
@pytest.mark.parametrize("already", [True, False])
@pytest.mark.parametrize("marked", [True, False])
def test_fill_one_old_notice(app, monkeypatch, dry_run, read, by_whom, already, marked):
    def call(module):
        return lambda nid: module.process_notification(db_session, db_session.get(Notification, nid), dry_run=dry_run)

    seen = same(monkeypatch, _old_notice(read, by_whom, already, marked), call(old_fill), call(new_fill))
    assert seen["answer"] == {"states_created": int(not already),
                              "ambiguous_events": int(read and by_whom is None and not marked)}
    assert len(seen["states"]) == int(already or not dry_run)


@pytest.mark.parametrize("dry_run, start", [(False, 0), (True, 0), (False, 1)])
def test_fill_all_in_pieces(app, monkeypatch, dry_run, start):
    def seed():
        user = person("a", team="SALES")
        for read in (False, True, False):
            notice(minutes_ago=60, target_user_id=user.id, is_read=read)

    def call(module):
        def fill(_seeded):
            told = []
            totals = module.run_backfill(db_session, chunk_size=2, dry_run=dry_run, start_id=start,
                                         progress=lambda last, now: told.append((last, now)))
            return totals, told
        return fill

    seen = same(monkeypatch, seed, call(old_fill), call(new_fill))
    assert seen["answer"][0]["scanned"] == 3 - start
    ends = [step[0] for step in seen["steps"] if step[0] != "sql"]
    assert ends == ["rollback" if dry_run else "commit"] * len(seen["answer"][1])
