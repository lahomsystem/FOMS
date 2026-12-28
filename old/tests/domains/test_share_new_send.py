"""공유 링크 보내기: 옛 함수와 새 함수에 같은 일을 시켜 업체가 받은 값 · 저장한 것 · 그 차례가 같은지 견준다.

알림톡 · 문자 · 채널톡은 모두 가짜다. 밖으로 나가는 것은 없다.
"""

from __future__ import annotations

import copy
import datetime
import itertools
import json
import re
import secrets
import time
from types import SimpleNamespace

import pytest
from sqlalchemy import event as sa_event

import foms.api.share as old_share
import foms.areas.share.routes.send as new_routes
import foms.areas.share.service.bundle_send as new_bundle
import foms.areas.share.service.regional_auto_share as new_regional
import foms.areas.share.service.send_variables as new_variables
import foms.services.order_share as old_token
import foms.services.orders.regional_auto_share as old_regional
import foms.services.orders.share_bundle_send as old_bundle
from db import db_session
from foms.areas.share.schemas.token import SnapshotTooLargeError
from foms.services import audit_writer, channel_client
from foms.services import kakao_alimtalk as ka
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderEvent,
    OrderShareToken,
    PartnerOrg,
    SecurityLog,
    SystemSetting,
    User,
)
from tests.support.rate_limit_test_env import reset_limiter

NOW = datetime.datetime(2026, 12, 16, 5, 0, 0)
_PHONE = "010-0000-0000"
_ENV = {
    "FOMS_BASE_URL": "https://foms.test",
    **{f"SOLAPI_PF_ID_{b}": f"PF-{b}" for b in ("HAUD", "LAHOM")},
    **{f"SOLAPI_TEMPLATE_SHARE_ID_{b}": f"ONE-{b}" for b in ("HAUD", "LAHOM")},
    **{f"SOLAPI_SENDER_PHONE_{b}": phone for b, phone in (("HAUD", "0200000001"), ("LAHOM", "0200000002"))},
    **{f"SOLAPI_SENDER_FALLBACK_{b}": "01000000009" for b in ("HAUD", "LAHOM")},
}
_OPTIONAL = [f"SOLAPI_TEMPLATE_SHARE_{form}_ID_{b}" for form in ("BOTH", "CONSULT") for b in ("HAUD", "LAHOM")]
_FORMS = {"link": {}, "both": {f"SOLAPI_TEMPLATE_SHARE_BOTH_ID_{b}": f"TWO-{b}" for b in ("HAUD", "LAHOM")}}
_FORMS["consult"] = {**_FORMS["both"],
                     **{f"SOLAPI_TEMPLATE_SHARE_CONSULT_ID_{b}": f"ASK-{b}" for b in ("HAUD", "LAHOM")}}
_numbers = itertools.count(1)
_TIME = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?")


def _save(row):
    db_session.add(row)
    db_session.commit()
    return row


def _order(**more):
    sd = {"parties": {"customer": {"name": "김철수", "phone": _PHONE}},
          "items": [{"product_name": "붙박이장", "price": 100000, "quantity": 1}], **more.pop("sd", {})}
    return _save(Order(**{"received_date": "2026-12-16", "customer_name": "김철수", "phone": _PHONE, "address": "서울",
                          "product": "붙박이장", "status": "RECEIVED", "is_erp_order": True, "manager_name": "이영희",
                          "structured_data": sd, **more})).id


def _share(order_id, kind="drawing"):
    snapshot = old_token.build_estimate_snapshot(db_session.get(Order, order_id)) if kind != "drawing" else None
    row, token = old_token.create_share_token(db_session, order_id, kind, snapshot=snapshot)
    db_session.commit()
    return row.id, token


def _person(role="STAFF", **more):
    return _save(User(**{"username": f"send-new-{next(_numbers)}", "password": "x", "role": role, "name": "홍길동",
                         "is_active": True, "team": "CS", **more})).id


class _TooLarge(old_token.SnapshotTooLargeError, SnapshotTooLargeError):
    """사본이 너무 크다는 예외. 옛 코드와 새 코드가 저마다 제 이름으로 잡는다."""


class _World:
    """가짜 업체와, 업체를 부르고 저장한 차례를 적는 줄."""

    def __init__(self):
        self.line = []
        self.fail = {}
        self.now = 2_000_000.0

    def _seen(self, name, given):
        """업체를 부른 순간 이미 저장돼 있던 것까지 함께 적는다."""
        db = db_session()
        stored = [(row.event_type, (row.payload or {}).get("status")) for row in db.query(OrderEvent).order_by(OrderEvent.id)]
        waiting = [(row.effect_type, row.status, row.dedupe_key)
                   for row in db.query(DomainSideEffectOutbox).order_by(DomainSideEffectOutbox.id)]
        self.line.append((name, given, stored, waiting, not db.new and not db.dirty))
        count = sum(1 for entry in self.line if entry[0] == name)
        return count in self.fail.get(name, ())

    def alimtalk(self, **given):
        if self._seen("알림톡", given):
            raise RuntimeError("vendor down")
        return "ATA-1"

    def sms(self, *, to, from_, text):
        if self._seen("문자", (to, from_, text)):
            raise RuntimeError("vendor down")
        return "SMS-1"

    def chat(self, user_chat_id, plain_text, *, bot_name="FOMS", private=False, channel_id=""):
        name = "메모" if private else "상담 글"
        failed = self._seen(name, (user_chat_id, plain_text, bot_name, channel_id))
        return {"success": not failed, "message_id": None if failed else f"m{len(self.line)}",
                "error": "provider_error" if failed else None}

    def buttons(self, brand, user_chat_id, plain_text, buttons, *, bot_name="FOMS"):
        failed = self._seen("단추", (brand, user_chat_id, plain_text, list(buttons), bot_name))
        return {"success": not failed, "message_id": None if failed else "b1", "error": "http_422" if failed else None}

    def label(self, brand, **given):
        self._seen("이름표", (brand, given))


@pytest.fixture
def world(app, monkeypatch):
    fake = _World()
    for name in _OPTIONAL + ["SOLAPI_SENDER_PHONE"]:
        monkeypatch.delenv(name, raising=False)
    for name, value in _ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(ka, "_solapi_send", fake.alimtalk)
    monkeypatch.setattr(ka, "_solapi_send_text", fake.sms)
    monkeypatch.setattr(channel_client, "send_user_chat_message", fake.chat)
    monkeypatch.setattr(channel_client, "send_user_chat_buttons", fake.buttons)
    monkeypatch.setattr(channel_client, "label_user_chat", fake.label)
    monkeypatch.setattr(time, "time", lambda: fake.now)

    def note(name):
        return lambda *_args: fake.line.append((name,))

    marks = {"after_commit": note("저장"), "after_soft_rollback": note("되돌림")}
    with app.app_context():
        load_erp_shipment_settings()  # 처음 읽을 때 기본값을 저장한다. 견주기에 섞이지 않게 미리 읽는다.
        for name, mark in marks.items():
            sa_event.listen(db_session, name, mark)
        yield fake
        for name, mark in marks.items():
            sa_event.remove(db_session, name, mark)
        db_session.rollback()


_LEFT = (
    (OrderEvent, ("id", "order_id", "event_type", "payload", "created_by_user_id")),
    (DomainSideEffectOutbox, ("id", "source_domain", "order_event_id", "effect_type", "payload", "dedupe_key", "status")),
    (OrderShareToken, ("id", "order_id", "kind", "token_hash", "snapshot", "revoked_at", "created_by_user_id")),
    (SecurityLog, ("action", "user_id", "message", "target_type", "target_id", "detail")),
    (Order, ("id", "structured_data")),
)


def _columns(model):
    return [column.key for column in model.__mapper__.column_attrs]


def _copy_all():
    db_session.expire_all()
    return {model: [{name: copy.deepcopy(getattr(row, name)) for name in _columns(model)}
                    for row in db_session.query(model).order_by(model.id)] for model, _names in _LEFT}


def _put_back(kept):
    """다음 차례가 같은 번호를 쓰게, 이번에 바뀐 것을 처음대로 되돌린다."""
    db_session.rollback()
    for model in (DomainSideEffectOutbox, OrderEvent, OrderShareToken, SecurityLog):
        ids = [row["id"] for row in kept[model]]
        db_session.query(model).filter(model.id.notin_(ids)).delete(synchronize_session=False)
    db_session.commit()
    db_session.expire_all()
    for model, rows in kept.items():
        for row in rows:
            db_session.query(model).filter(model.id == row["id"]).update(row, synchronize_session=False)
    db_session.commit()
    db_session.expire_all()


def _plain(value):
    return _TIME.sub("시각", json.dumps(value, ensure_ascii=False, default=str, sort_keys=True))


def _run(app, monkeypatch, world, work, module):
    reset_limiter(app)
    audit_writer.reset_dedupe_cache()
    kept = _copy_all()
    keys = itertools.count(1)
    world.line.clear()
    world.now = 2_000_000.0
    with monkeypatch.context() as swap:
        swap.setattr(secrets, "token_urlsafe", lambda _size=32: f"link-{next(keys)}")
        swap.setattr(secrets, "choice", lambda letters: letters[next(keys) % len(letters)])
        try:
            answer = work(module)
        except Exception as error:
            answer = (type(error).__name__, str(error))
    line = list(world.line)
    after = _copy_all()
    left = {model.__name__: [{name: row[name] for name in names} for row in after[model]] for model, names in _LEFT}
    _put_back(kept)
    return SimpleNamespace(answer=answer, line=line, left=left)


def _both(app, monkeypatch, world, work, old, new):
    """같은 일을 옛 모듈과 새 모듈로 시키고, 답 · 업체가 받은 값과 차례 · 남은 줄이 같은지 본다."""
    before = _run(app, monkeypatch, world, work, old)
    after = _run(app, monkeypatch, world, work, new)
    assert _plain(after.answer) == _plain(before.answer)
    assert [_plain(entry) for entry in after.line] == [_plain(entry) for entry in before.line]
    for name, rows in before.left.items():
        assert _plain(after.left[name]) == _plain(rows), name
    return after


def _calls(got, name):
    return [entry for entry in got.line if entry[0] == name]


def _events(got, kind):
    return [row["payload"] for row in got.left["OrderEvent"] if row["event_type"] == kind]


def _post(app, monkeypatch, world, channel, share_id, who, times=1, every=0.0, **body):
    """보내는 주소를 ``every`` 초마다 ``times`` 번 부르고, 답을 모두 돌려준다."""
    endpoint = f"api_share_send_{channel}"

    def work(module):
        with monkeypatch.context() as swap:
            swap.setitem(app.view_functions, f"share_api.{endpoint}", getattr(module, endpoint))
            client = app.test_client()
            if who:
                with client.session_transaction() as session:
                    session["user_id"] = who
            path = f"/api/share/send-{channel}/{share_id}"
            answers = []
            for turn in range(times):
                world.now = 2_000_000.0 + turn * every
                answers.append(client.post(path, json=body))
        return [(answer.status_code, answer.get_json(silent=True)) for answer in answers]

    return _both(app, monkeypatch, world, work, old_share, new_routes)


# --- 화면에서 보내기 -------------------------------------------------------------


@pytest.mark.parametrize("form", _FORMS)
@pytest.mark.parametrize("kind", ["drawing", "estimate", "bundle"])
@pytest.mark.parametrize("more", [{}, {"consult": False}, {"split": True}], ids=str)
def test_alimtalk_form_for_every_kind(app, monkeypatch, world, form, kind, more):
    for name, value in _FORMS[form].items():
        monkeypatch.setenv(name, value)
    number, token = _share(_order(), kind)
    got = _post(app, monkeypatch, world, "alimtalk", number, _person(), token=token, **more)
    assert got.answer[0][0] == 200 and got.answer[0][1]["data"]["sent"] is True
    (call,) = _calls(got, "알림톡")
    used = "ONE" if form == "link" else "ASK" if form == "consult" and "consult" not in more \
        else "TWO" if kind == "bundle" else "ONE"
    assert call[1]["template_id"].startswith(used)
    assert call[1].get("disable_sms", False) is (used == "ASK")


@pytest.mark.parametrize("channel", ["sms", "alimtalk"])
@pytest.mark.parametrize("fail", [(), (1,), (1, 2)], ids=str)
def test_record_goes_in_before_the_vendor_is_called(app, monkeypatch, world, channel, fail):
    """업체를 부를 때 이벤트와 대기열 줄이 이미 저장돼 있다. 문자는 예비 번호로 한 번만 더 보낸다."""
    vendor = {"sms": "문자", "alimtalk": "알림톡"}[channel]
    world.fail = {vendor: fail}
    number, token = _share(_order())
    got = _post(app, monkeypatch, world, channel, number, _person(), token=token)
    calls = _calls(got, vendor)
    assert len(calls) == (2 if channel == "sms" and fail else 1)
    for call in calls:
        kind = f"SHARE_{channel.upper()}"
        assert call[2] == [(kind, "in_flight")]
        assert [row[:2] for row in call[3]] == [(kind, "PENDING")]
        assert call[4] is True
    assert ("저장",) in got.line[:got.line.index(calls[0])]
    sent = channel == "sms" and fail != (1, 2) or not fail
    assert got.answer[0][1]["data"]["sent"] is sent
    assert [row["status"] for row in got.left["DomainSideEffectOutbox"]] == ["DONE"]


@pytest.mark.parametrize("channel", ["sms", "alimtalk"])
def test_second_press_within_five_seconds_is_refused(app, monkeypatch, world, channel):
    number, token = _share(_order())
    got = _post(app, monkeypatch, world, channel, number, _person(), token=token, times=2)
    assert [answer[0] for answer in got.answer] == [200, 409]
    assert got.answer[1][1]["error"] == "duplicate_send"
    assert len(_calls(got, "문자") + _calls(got, "알림톡")) == 1


@pytest.mark.parametrize("channel", ["sms", "alimtalk"])
def test_five_seconds_later_it_can_be_sent_again(app, monkeypatch, world, channel):
    number, token = _share(_order())
    got = _post(app, monkeypatch, world, channel, number, _person(), token=token, times=3, every=2.5)
    assert [answer[0] for answer in got.answer] == [200, 409, 200]


@pytest.mark.parametrize("channel", ["sms", "alimtalk"])
@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "STAFF", "VIEWER", None])
def test_who_may_send(app, monkeypatch, world, channel, role):
    number, token = _share(_order())
    who = _person(role) if role else None
    got = _post(app, monkeypatch, world, channel, number, who, token=token)
    assert (got.answer[0][0] == 200) is (role in ("ADMIN", "MANAGER", "STAFF"))
    assert bool(_calls(got, "문자") + _calls(got, "알림톡")) is (role in ("ADMIN", "MANAGER", "STAFF"))


@pytest.mark.parametrize("channel", ["sms", "alimtalk"])
def test_freelancer_cannot_send_someone_elses_link(app, monkeypatch, world, channel):
    number, token = _share(_order())
    who = _person(team="FREELANCER")
    monkeypatch.setattr(old_share, "_share_hidden_from_user", lambda _row: True)
    monkeypatch.setattr(new_routes, "share_hidden_from_user", lambda _row: True)
    got = _post(app, monkeypatch, world, channel, number, who, token=token)
    assert got.answer[0][0] in (403, 404) and not _calls(got, "문자") + _calls(got, "알림톡")


def _break(name, monkeypatch, number, order_id):
    row, order = db_session.get(OrderShareToken, number), db_session.get(Order, order_id)
    if name == "revoked":
        old_token.revoke_token(row)
    elif name == "expired":
        row.expires_at = old_token.now_utc_naive() - datetime.timedelta(seconds=1)
    elif name == "deleted":
        order.status, order.deleted_at = "DELETED", "2026-12-16 10:00:00"
    elif name == "partner":
        order.partner_org_id = _save(PartnerOrg(name="협력사")).id
        order.structured_data = {**order.structured_data, "source": "PARTNER"}
    elif name == "phone":
        order.phone = ""
        order.structured_data = {"parties": {"customer": {"name": "김철수"}}}
    elif name == "config":
        for key in list(_ENV)[1:]:
            monkeypatch.delenv(key, raising=False)
        monkeypatch.setattr(ka, "_env", lambda *_a, **_k: "")
    db_session.commit()


@pytest.mark.parametrize("channel", ["sms", "alimtalk"])
@pytest.mark.parametrize("trouble, status", [
    ("revoked", 410), ("expired", 410), ("deleted", 404), ("partner", 409), ("phone", 400), ("config", None),
    ("token", 400), ("no_token", 400), ("number", 404),
])
def test_refused_before_anything_is_sent(app, monkeypatch, world, channel, trouble, status):
    order_id = _order()
    number, token = _share(order_id)
    who = _person()
    _break(trouble, monkeypatch, number, order_id)
    token = {"token": "other", "no_token": ""}.get(trouble, token)
    got = _post(app, monkeypatch, world, channel, 999999 if trouble == "number" else number, who, token=token)
    if status:
        assert got.answer[0][0] == status
        assert not _calls(got, "문자") + _calls(got, "알림톡")
        assert got.left["OrderEvent"] == []
    elif channel == "alimtalk":
        assert got.answer[0][0] == 503


@pytest.mark.parametrize("channel", ["sms", "alimtalk"])
@pytest.mark.parametrize("phone", ["010-0000-0001", "02-000-0000", "", 5, None])
def test_number_typed_in_the_window(app, monkeypatch, world, channel, phone):
    number, token = _share(_order())
    _post(app, monkeypatch, world, channel, number, _person(), token=token, to_phone=phone, phone=phone,
          round=2, round_at="2026-12-16", source_screen="drawing")


def test_copy_too_large_for_two_buttons(app, monkeypatch, world):
    for name, value in _FORMS["both"].items():
        monkeypatch.setenv(name, value)
    number, token = _share(_order(), "bundle")
    who = _person()

    def too_large(_order):
        raise _TooLarge("큼")

    monkeypatch.setattr(old_token, "build_estimate_snapshot", too_large)
    monkeypatch.setattr(new_variables, "build_estimate_snapshot", too_large)
    got = _post(app, monkeypatch, world, "alimtalk", number, who, token=token)
    assert got.answer[0][0] == 400 and got.answer[0][1]["error"] == "snapshot_too_large"
    assert not _calls(got, "알림톡") and len(got.left["OrderShareToken"]) == 1


# --- 도면과 계약서를 한 번에 ---------------------------------------------------------


def _bundle(app, monkeypatch, world, order_id, trigger, **more):
    return _both(app, monkeypatch, world,
                 lambda module: module.send_bundle_alimtalk(order_id, actor_user_id=None, trigger=trigger, **more),
                 old_bundle, new_bundle)


@pytest.mark.parametrize("trigger", ["manual", "drawing_transfer", "admin_ask", "other"])
@pytest.mark.parametrize("form", _FORMS)
@pytest.mark.parametrize("fail", [(), (1,)], ids=str)
def test_bundle_is_sent_the_same_way(app, monkeypatch, world, trigger, form, fail):
    for name, value in _FORMS[form].items():
        monkeypatch.setenv(name, value)
    world.fail = {"알림톡": fail}
    got = _bundle(app, monkeypatch, world, _order(), trigger, outbox_id=7)
    if trigger == "other":
        assert got.answer[0] == "ValueError"
        return
    assert got.answer["status"] == ("failed" if fail else "sent")
    (call,) = _calls(got, "알림톡")
    assert call[2] == [("SHARE_ALIMTALK", "in_flight")]
    assert ("auto" in _events(got, "SHARE_ALIMTALK")[0]) is (trigger != "manual")
    assert ("저장",) in got.line[:got.line.index(call)]


@pytest.mark.parametrize("trigger", ["manual", "drawing_transfer"])
@pytest.mark.parametrize("trouble", ["deleted", "partner", "phone", "config", "too_large", "too_large_pair"])
def test_bundle_is_blocked(app, monkeypatch, world, trigger, trouble):
    order_id = _order()
    _break(trouble, monkeypatch, _share(order_id)[0], order_id)
    if trouble.startswith("too_large"):
        for name, value in _FORMS["both"].items():
            monkeypatch.setenv(name, value)
        real, seen = old_token.build_estimate_snapshot, itertools.count(1)

        def too_large(order):
            if trouble == "too_large_pair" and next(seen) % 2:
                return real(order)
            raise _TooLarge("큼")

        monkeypatch.setattr(old_token, "build_estimate_snapshot", too_large)
        monkeypatch.setattr(new_bundle, "build_estimate_snapshot", too_large)
        monkeypatch.setattr(new_variables, "build_estimate_snapshot", too_large)
    got = _bundle(app, monkeypatch, world, order_id, trigger)
    assert got.answer["ok"] is False and not _calls(got, "알림톡")
    recorded = trigger != "manual" and trouble not in ("deleted", "partner")
    assert len(_events(got, "SHARE_ALIMTALK")) == (1 if recorded else 0)


@pytest.mark.parametrize("broken", ["record_share_history", "record_security_log"])
def test_bundle_was_sent_but_writing_it_down_failed(app, monkeypatch, world, broken):
    """이미 보냈으니 다시 보내지 않게 '보냈다'로 답하고, 결과 상태만이라도 다시 적는다."""
    def boom(*_args, **given):
        if given.get("action") != "SHARE_LINK_CREATED":
            raise RuntimeError("기록 실패")

    if broken == "record_share_history":
        monkeypatch.setattr(ka, broken, boom)
    else:
        monkeypatch.setattr(old_bundle, broken, boom)
        monkeypatch.setattr(new_bundle, broken, boom)
    got = _bundle(app, monkeypatch, world, _order(), "drawing_transfer")
    assert (got.answer["ok"], got.answer["record_error"]) == (True, True)
    assert [row["status"] for row in _events(got, "SHARE_ALIMTALK")] == ["sent"]
    assert [row["status"] for row in got.left["DomainSideEffectOutbox"]] == ["DONE"]


def test_bundle_is_booked_once(app, monkeypatch, world):
    order_id = _order()

    def work(module):
        order = db_session.get(Order, order_id)
        given = {"round": 1, "transfer_count": 1, "trigger": "drawing_transfer"}
        booked = [module.enqueue_auto_bundle_send(db_session, order, transfer_marker=mark, **given)
                  for mark in ("m1", "m1", "m2")]
        db_session.commit()
        return booked

    assert _both(app, monkeypatch, world, work, old_bundle, new_bundle).answer == [True, False, True]


@pytest.mark.parametrize("value", [None, True, False, {"enabled": True}, {"enabled": False}, {"enabled": 1}, [], "on"],
                         ids=str)
def test_regional_switch(app, world, value):
    if value is not None:
        _save(SystemSetting(setting_key=old_regional.SETTING_KEY, setting_value=value))
    assert new_regional.SETTING_KEY == old_regional.SETTING_KEY
    assert new_regional.is_enabled(db_session) is old_regional.is_enabled(db_session)
