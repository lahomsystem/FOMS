"""직원이 링크를 만들고 보고 회수하는 주소: 옛 함수와 같은 요청을 보내 답과 남는 기록이 같은지 견준다."""

from __future__ import annotations

import datetime
import itertools
import json
import re
from types import SimpleNamespace
import pytest
import foms.api.share as old_share
import foms.areas.share.routes.staff as new_staff
import foms.areas.share.service.token as new_token
import foms.services.order_share as old_token
from db import db_session
from models import (
    Order,
    OrderShareSnapshot,
    OrderShareToken,
    PartnerOrg,
)
from tests.domains.test_share_new_routes import (  # noqa: F401 — 준비물은 pytest 가 이름으로 찾는다
    _KINDS,
    _ask,
    _both,
    _fresh,
    _numbers,
    _order,
    _person,
    _plain,
    _save,
    _share,
)


@pytest.fixture
def staff():
    mine = _save(PartnerOrg(name=f"협력사 {next(_numbers)}")).id
    number = _order()
    freelancer = _person("FREELANCER")
    return SimpleNamespace(order=number, partner_order=_order(partner_org_id=mine), freelancer=freelancer,
                           people=[None, _person(), _person("ADMIN"), _person("MANAGER"), _person("VIEWER"),
                                   _person("PARTNER", mine), freelancer])


def test_create_link_for_every_person(app, monkeypatch, staff):
    # 링크 열쇠는 부를 때마다 달라서 하나로 묶고, 끝나는 때도 시각을 묶어 견준다.
    now = old_token.now_utc_naive()
    for module in (old_token, new_token):
        monkeypatch.setattr(module, "now_utc_naive", lambda: now)
        monkeypatch.setattr(module.secrets, "token_urlsafe", lambda *_a: "same-token-for-both")
    seen = set()
    for who, order, body in itertools.product(
            staff.people, (staff.order, staff.partner_order, 999999),
            ({"kind": "drawing"}, {"kind": "estimate"}, {"kind": "bundle"}, {}, {"kind": "x"})):
        old = _ask(app, monkeypatch, False, "POST", f"/api/share/create/{order}", who=who, json=body)
        new = _ask(app, monkeypatch, True, "POST", f"/api/share/create/{order}", who=who, json=body)
        mask = re.compile(rb'"share_id":\s*\d+')
        assert (new.status, mask.sub(b"", new.data)) == (old.status, mask.sub(b"", old.data)), (who, order, body)
        assert new.left == old.left
        seen.add(new.status)
        if new.status == 200:
            assert (b'"sms_text":""' in new.data.replace(b" ", b"")) is (order == staff.partner_order)
            assert "same-token" not in str(new.left["staff"])
            assert new.left["links"][-1][5] is None or body["kind"] != "drawing"
    assert {200, 400, 404} <= seen


@pytest.mark.parametrize("sent, status", [
    ({}, 200), ({"data": "{깨진 글", "content_type": "application/json"}, 200), ({"data": "kind=estimate"}, 200),
    ({"json": None}, 200), ({"json": []}, 200),
])
def test_create_link_without_a_usable_body_makes_a_drawing_link(app, monkeypatch, staff, sent, status):
    answers = [_ask(app, monkeypatch, new, "POST", f"/api/share/create/{staff.order}", who=staff.people[2], **sent)
               for new in (False, True)]
    assert [answer.status for answer in answers] == [status] * 2
    assert all(b'"kind":"drawing"' in answer.data.replace(b" ", b"") for answer in answers)


def test_trashed_order_gets_no_link(app, monkeypatch, staff):
    trashed = _order(status="DELETED", deleted_at="2026-12-16 10:00:00")
    answer = _both(app, monkeypatch, "POST", f"/api/share/create/{trashed}", who=staff.people[2], json={})
    assert (answer.status, b"order_not_found" in answer.data) == (404, True)


def test_contract_too_large_to_keep_gets_no_link(app, monkeypatch, staff):
    large = _order(files=(), sd={"items": [{"product_name": "가" * 400_000, "price": 1, "quantity": 1}]})
    answer = _both(app, monkeypatch, "POST", f"/api/share/create/{large}", who=staff.people[2], json={"kind": "estimate"})
    assert (answer.status, answer.left["links"]) == (400, [])


def test_link_is_saved_before_it_is_written_down(app, monkeypatch, staff):
    kept = []

    def look(*_args, **_more):
        db_session.rollback()
        kept.append(db_session.query(OrderShareToken).filter_by(order_id=staff.order).count())

    for module in (old_share, new_staff):
        monkeypatch.setattr(module, "log_access", look)
    for new in (False, True):
        _ask(app, monkeypatch, new, "POST", f"/api/share/create/{staff.order}", who=staff.people[2], json={})
    assert kept == [1, 1]


def test_list_shows_the_latest_twenty_of_that_order_only(app, monkeypatch, staff):
    mine = [_share(staff.order, "drawing", "alive")[0] for _ in range(22)]
    _share(staff.partner_order, "drawing", "alive")
    answer = _both(app, monkeypatch, "GET", f"/api/share/list/{staff.order}", who=staff.people[2])
    assert [item["share_id"] for item in json.loads(answer.data)["data"]["items"]] == mine[:1:-1]


def test_list_history_and_revoke_for_every_person(app, monkeypatch, staff):
    share_ids = [_share(staff.order, kind, state)[0] for kind in _KINDS for state in ("alive", "revoked", "expired")]
    snapshot = old_token.build_estimate_snapshot(db_session.get(Order, staff.order))
    for who in staff.people:
        got = _both(app, monkeypatch, "GET", f"/api/share/list/{staff.order}", who=who)
        for number in (*share_ids, 999999):
            _both(app, monkeypatch, "GET", f"/api/share/history/{number}", who=who)
            _both(app, monkeypatch, "POST", f"/api/share/revoke/{number}", who=who)
        for source, content in (("live", snapshot), ("stored", {}), ("live", None)):
            pages = []
            for new in (False, True):
                row = _save(OrderShareSnapshot(share_token_id=share_ids[3], order_id=staff.order, kind="estimate",
                                               source=source, content_hash="h", snapshot=content or {},
                                               first_viewed_at=datetime.datetime(2026, 12, 16), view_count=2,
                                               last_viewed_at=datetime.datetime(2026, 12, 17)))
                answer = _ask(app, monkeypatch, new, "GET", f"/api/share/history/{row.id}/page", who=who)
                pages.append((answer.status, _plain(answer.data), [log[:4] for log in answer.left["staff"]]))
            assert pages[0] == pages[1], who
    assert got.status in (200, 302, 403)
