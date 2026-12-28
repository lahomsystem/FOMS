"""상담 먼저와 대신 보내는 문자: 옛 함수와 새 함수에 같은 일을 시켜 업체가 받은 값 · 저장한 것 · 그 차례가 같은지 견준다."""

from __future__ import annotations

import datetime

import pytest

import foms.api.share as old_share
import foms.api.share_sms_fallback as old_sweep
import foms.areas.share.service.alimtalk_form as new_form
import foms.areas.share.service.consult as new_consult
import foms.areas.share.service.consult_sms as new_sweep
import foms.areas.share.service.send_variables as new_variables
import foms.services.order_share as old_token
import foms.services.share_consult as old_consult
from db import db_session
from foms.services import kakao_alimtalk as ka
from models import (
    Order,
    OrderEvent,
)
from tests.domains.test_share_new_send import (  # noqa: F401 — 준비물은 pytest 가 이름으로 찾는다
    NOW,
    _both,
    _break,
    _calls,
    _events,
    _order,
    _save,
    _share,
    _TooLarge,
    world,
)


def _asked(order_id, *, kind="bundle", split=False, minutes_ago=3, **more):
    record = {**old_consult.build_consult_record(order_id=order_id, code="ABC234", kind=kind, split=split, now=NOW),
              **more.pop("consult", {})}
    return _save(OrderEvent(order_id=order_id, event_type="SHARE_ALIMTALK",
                            created_at=NOW - datetime.timedelta(minutes=minutes_ago),
                            payload={"status": "sent", "kind": kind, "round": 1, "round_at": "R1", "consult": record,
                                     **more})).id


def _message(order_id, code="ABC234", **more):
    text = f"주문번호 : {order_id}\n확인코드 : {code}"
    return {"entity": {"chatType": "userChat", "personType": "user", "chatId": "chat-1", "channelId": "ch-1",
                       "personId": "p-1", "plainText": text, **more}}


def _chat(app, monkeypatch, world, payload, times=1):
    def work(module):
        return [module.handle_user_chat_message(db_session, payload, now=NOW) for _ in range(times)]

    return _both(app, monkeypatch, world, work, old_consult, new_consult)


@pytest.mark.parametrize("kind", ["drawing", "estimate", "bundle"])
@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("fail", [{}, {"단추": (1, 2)}, {"단추": (1, 2), "상담 글": (1,)}, {"단추": (1, 2), "상담 글": (2,)}],
                         ids=str)
def test_chat_answers_with_links(app, monkeypatch, world, kind, split, fail):
    order_id = _order()
    _asked(order_id, kind=kind, split=split)
    world.fail = fail
    got = _chat(app, monkeypatch, world, _message(order_id))
    assert got.answer[0] in ("delivered", "partial", "send_failed")
    if not fail:
        assert got.answer == ["delivered"] and _calls(got, "이름표")
    if fail.get("상담 글") == (1,):
        assert got.answer == ["send_failed"]
        assert _events(got, "SHARE_ALIMTALK")[0]["consult"]["deliveries"] == 0
        assert all(row["revoked_at"] for row in got.left["OrderShareToken"])
    if fail.get("상담 글") == (2,) and split and kind == "bundle":
        assert got.answer == ["partial"]
        assert [bool(row["revoked_at"]) for row in got.left["OrderShareToken"]] == [False, True]


def test_chat_stops_after_the_limit(app, monkeypatch, world):
    order_id = _order()
    _asked(order_id)
    many = old_consult.MAX_DELIVERIES + 1
    got = _chat(app, monkeypatch, world, _message(order_id), times=many)
    assert got.answer == ["delivered"] * (many - 1) + ["limit"]


@pytest.mark.parametrize("trouble", ["code", "expired", "revoked", "no_order", "deleted", "partner", "base_url", "too_large"])
def test_chat_refuses(app, monkeypatch, world, trouble):
    order_id = _order()
    number, _token = _share(order_id, "bundle")
    late = {"consult": {"expires_at": "2026-12-01T00:00:00"}} if trouble == "expired" else {}
    _asked(order_id, share_id=number, **late)
    _break(trouble, monkeypatch, number, order_id)
    if trouble == "base_url":
        monkeypatch.setattr(old_consult, "get_base_url", lambda: "")
        monkeypatch.setattr(new_consult, "get_base_url", lambda: "")
    if trouble == "too_large":
        def too_large(_order):
            raise _TooLarge("큼")
        monkeypatch.setattr(old_token, "build_estimate_snapshot", too_large)
        monkeypatch.setattr(new_consult, "build_estimate_snapshot", too_large)
    asked = _message(999999 if trouble == "no_order" else order_id, "ZZZ999" if trouble == "code" else "ABC234")
    got = _chat(app, monkeypatch, world, asked)
    assert got.answer == ["send_failed" if trouble in ("base_url", "too_large") else "rejected"]
    assert not _calls(got, "상담 글") and not _calls(got, "단추") and len(_calls(got, "메모")) == 1
    if trouble in ("code", "expired", "revoked"):
        assert _events(got, "SHARE_CONSULT_REJECTED")[0]["reason"] == (
            "revoked" if trouble == "revoked" else "code_mismatch_or_expired")
    assert not _events(got, "SHARE_ALIMTALK")[0]["consult"].get("deliveries")


@pytest.mark.parametrize("payload", [{}, {"entity": None}, {"entity": {"chatType": "group"}}], ids=str)
def test_chat_from_elsewhere_is_ignored(app, monkeypatch, world, payload):
    assert _chat(app, monkeypatch, world, payload).answer == ["ignored_not_user_chat"]


@pytest.mark.parametrize("more, name", [({"personType": "manager"}, "ignored_not_customer"),
                                        ({"chatId": ""}, "ignored_no_code"),
                                        ({"plainText": "안녕하세요"}, "ignored_no_code")], ids=str)
def test_chat_without_a_code_is_ignored(app, monkeypatch, world, more, name):
    got = _chat(app, monkeypatch, world, _message(_order(), **more))
    assert got.answer == [name] and not [entry for entry in got.line if entry[0] not in ("저장", "되돌림")]


# --- 카톡이 안 갔을 때의 문자 ---------------------------------------------------------


def _sweep(app, monkeypatch, world, code, times=1):
    def lookup(_message_id):
        if isinstance(code, Exception):
            raise code
        return code

    def work(module):
        return [module.run_consult_sms_sweep(db_session, now=NOW, lookup=lookup) for _ in range(times)]

    return _both(app, monkeypatch, world, work, old_sweep, new_sweep)


@pytest.mark.parametrize("code", ["4000", "2000", "3000", "3104", None, RuntimeError("vendor down")], ids=str)
@pytest.mark.parametrize("minutes_ago", [1, 3, 29, 30, 39, 41])
def test_sweep_judges_the_same(app, monkeypatch, world, code, minutes_ago):
    _asked(_order(), minutes_ago=minutes_ago, consult={"message_id": "M-1"})
    got = _sweep(app, monkeypatch, world, code, times=2)
    assert len(_calls(got, "문자")) == (1 if code == "3104" and 1 < minutes_ago < 41 else 0)


@pytest.mark.parametrize("kind", ["drawing", "estimate", "bundle"])
@pytest.mark.parametrize("fail", [(), (1,), (1, 2)], ids=str)
def test_sweep_sends_the_link_by_sms(app, monkeypatch, world, kind, fail):
    _asked(_order(), kind=kind, consult={"message_id": "M-1"})
    world.fail = {"문자": fail}
    got = _sweep(app, monkeypatch, world, "3104")
    calls = _calls(got, "문자")
    assert len(calls) == (2 if fail else 1)
    assert calls[0][2][-1] == ("SHARE_SMS", "in_flight") and calls[0][4] is True
    assert "https://foms.test/s/link-1" in calls[0][1][2]
    assert [bool(row["revoked_at"]) for row in got.left["OrderShareToken"]] == [fail == (1, 2)]
    assert got.answer == [{"sms_failed" if fail == (1, 2) else "sms_sent": 1}]


@pytest.mark.parametrize("trouble", ["deleted", "partner", "phone", "override", "sender", "base_url", "too_large", "history"])
def test_sweep_skips(app, monkeypatch, world, trouble):
    order_id = _order()
    _break(trouble, monkeypatch, _share(order_id)[0], order_id)
    _asked(order_id, consult={"message_id": "M-1"}, **({"to_phone_override": True} if trouble == "override" else {}))

    def broken(error):
        def run(*_args, **_more):
            raise error
        return run

    if trouble == "base_url":
        monkeypatch.setattr(old_sweep, "get_base_url", lambda: "")
        monkeypatch.setattr(new_sweep, "get_base_url", lambda: "")
    elif trouble == "sender":
        monkeypatch.setattr(old_share, "_resolve_sender", lambda *_a: (None, None))
        monkeypatch.setattr(new_sweep, "resolve_sender", lambda *_a: (None, None))
    elif trouble == "too_large":
        monkeypatch.setattr(old_token, "build_estimate_snapshot", broken(_TooLarge("큼")))
        monkeypatch.setattr(new_sweep, "build_estimate_snapshot", broken(_TooLarge("큼")))
    elif trouble == "history":
        monkeypatch.setattr(ka, "record_share_history", broken(RuntimeError("기록 실패")))
    got = _sweep(app, monkeypatch, world, "3104")
    result = _events(got, "SHARE_ALIMTALK")[0]["consult"]["sms_fallback"]
    assert result["status"] == ("failed" if trouble == "history" else "skipped")
    assert len(_calls(got, "문자")) == (1 if trouble == "history" else 0)


# --- 글자와 번호 -----------------------------------------------------------------


@pytest.mark.parametrize("brand", ["HAUD", "LAHOM"])
@pytest.mark.parametrize("env", [{}, {"SOLAPI_SENDER_PHONE": "0200000003"}, {"SOLAPI_SENDER_PHONE_HAUD": None,
                                                                         "SOLAPI_SENDER_PHONE_LAHOM": None}], ids=str)
@pytest.mark.parametrize("kind", ["drawing", "estimate", "bundle"])
def test_message_words_and_sender(app, monkeypatch, world, brand, env, kind):
    for name, value in env.items():
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    order = db_session.get(Order, _order())
    assert new_variables.resolve_sender(order, brand) == old_share._resolve_sender(order, brand)
    assert new_sweep.share_link_message(order, kind=kind, url="https://foms.test/s/x", brand=brand) == \
        old_share.share_link_message(order, kind=kind, url="https://foms.test/s/x", brand=brand)
    form = new_form.choose_form(order, kind)
    assert form is None or form.brand in ("HAUD", "LAHOM")
