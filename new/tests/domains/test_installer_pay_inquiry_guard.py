"""설치 시공비 — 문의 줄 확인과 폰 기억 비우기, 히어로 글(2026-12-19 검토 결함 A · C · E).

- E. 보낸 줄이 정말 그 기사님 몫이어야 하고, 같은 줄에 답 안 한 문의가 있으면 또 보낼 수 없다.
- C. 가불 · 마감 · 거리 다시 재기 뒤에는 폰 기억을 전부 비운다(다음 달 넘김이 바뀔 수 있어서).
- A. 큰 숫자가 가불을 빼기 전 값이면 '가불 … 뺌' 글을 붙이지 않는다.
준비 방식은 ``test_installer_pay_closing.py`` 를 따른다. 이름 · 금액은 지어낸 값이다.
"""
from __future__ import annotations

from datetime import date

import pytest

from db import db_session
from foms.services.installer_pay import live_cache, phone_view
from foms.services.installer_pay.phone_view_lines import _day_lines
from models import InstallerPayInquiry
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes · ctx 는 픽스처
    DAY, MONTH, URL, _check_all, _close, _order, ctx, fakes, settings_payload,
)

MSG_DUP = "이 줄은 이미 문의하셨습니다. 답을 기다려 주세요."
MSG_BAD = "문의할 줄을 알아볼 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요."
MSG_DUP_MONTH = "이 달 문의는 이미 보내셨습니다. 답을 기다려 주세요."


@pytest.fixture(autouse=True)
def _fresh_cache():
    live_cache.drop()
    yield
    live_cache.drop()


def _ref(worker: str, kind="item", month=MONTH) -> dict:
    """그 기사님 줄 하나의 ref(폰 화면이 data-ref 로 싣는 것과 같다)."""
    person = next(p for p in live_cache.month(db_session, month)["people"] if p["worker_key"] == worker)
    for day in person["days"]:
        for ln in _day_lines(day, True):
            if ln["kind"] == kind:
                return dict(ln["ref"])
    raise AssertionError("줄이 없습니다")


def _ask(client, ref, month=MONTH):
    return client.post(f"{URL}/my/inquiries", json={"month": month, "line_ref": ref, "reason": "UNITS", "message": "확인"})


def test_inquiry_must_point_at_my_own_line_and_not_repeat_while_open(ctx):
    mine, theirs = _ref("가가"), _ref("나나")
    assert mine["order_id"] != theirs["order_id"]
    resp = _ask(ctx.client, theirs)                         # 남의 줄
    assert resp.status_code == 400 and resp.get_json()["error"] == MSG_BAD
    resp = _ask(ctx.client, {**mine, "item_name": "없는 물건"})   # 화면에 없는 줄
    assert resp.status_code == 400 and resp.get_json()["error"] == MSG_BAD
    assert _ask(ctx.client, mine).status_code == 201
    resp = _ask(ctx.client, mine)                           # 답 기다리는 같은 줄
    assert resp.status_code == 400 and resp.get_json()["error"] == MSG_DUP
    assert db_session.query(InstallerPayInquiry).count() == 1
    row = db_session.query(InstallerPayInquiry).one()
    row.status = "DONE"                                     # 답이 오면 다시 물을 수 있다
    db_session.commit()
    assert _ask(ctx.client, mine).status_code == 201
    assert _ask(ctx.client, {}).status_code == 201          # 달 전체 문의(빠진 날 등)는 줄이 없어도 된다


def test_month_wide_inquiry_cannot_repeat_while_open(ctx):
    """달 전체 문의는 답을 기다리는 동안 같은 달에 또 보낼 수 없다. 답이 오면 다시, 다른 달은 따로."""
    assert _ask(ctx.client, {}).status_code == 201
    resp = _ask(ctx.client, {})
    assert resp.status_code == 400 and resp.get_json()["error"] == MSG_DUP_MONTH
    assert db_session.query(InstallerPayInquiry).count() == 1
    assert _ask(ctx.client, _ref("가가")).status_code == 201     # 줄 문의는 달 문의와 따로 센다
    assert _ask(ctx.client, {}, month="2031-02").status_code == 201   # 다른 달은 막지 않는다
    row = db_session.query(InstallerPayInquiry).filter_by(month=MONTH).order_by(InstallerPayInquiry.id).first()
    row.status = "DONE"
    db_session.commit()
    assert _ask(ctx.client, {}).status_code == 201


def test_inquiry_on_closed_month_checks_against_the_snapshot(ctx):
    mine = _ref("가가")
    _check_all(ctx.client)
    assert _close(ctx.client).status_code == 201
    live_cache.drop()
    assert _ask(ctx.client, mine).status_code == 201
    resp = _ask(ctx.client, {**mine, "order_id": 987_654})
    assert resp.status_code == 400 and resp.get_json()["error"] == MSG_BAD


def _primed() -> bool:
    return bool(live_cache._CACHE)


def test_advance_and_void_drop_the_whole_phone_cache(ctx):
    ctx.today["value"] = date(2031, 4, 20)
    live_cache.month(db_session, "2031-05")
    assert _primed()
    resp = ctx.client.post(f"{URL}/entries", json={"kind": "ADVANCE", "work_date": DAY, "worker_name": "가가",
                                                   "amount": 100, "reason": "생활비"})
    assert resp.status_code == 201
    assert not _primed()                                    # 3월 가불은 5월 넘김까지 바꾼다 — 달 가리지 않고 전부
    live_cache.month(db_session, "2031-05")
    entry_id = resp.get_json()["data"]["entry"]["id"]
    assert ctx.client.post(f"{URL}/entries/{entry_id}/void", json={"reason": "잘못 적음"}).status_code == 200
    assert not _primed()


def test_closing_and_distance_refresh_drop_the_whole_phone_cache(ctx):
    live_cache.month(db_session, "2031-05")
    _check_all(ctx.client)
    live_cache.month(db_session, "2031-05")
    assert _close(ctx.client).status_code == 201
    assert not _primed()
    payload = settings_payload(user_id=ctx.user.id)
    payload["origin"] = {"address": "본사 어딘가", "lat": 37.1, "lng": 127.1}
    resp = ctx.client.put(f"{URL}/settings", json={"base_version": 1, "settings": payload})
    assert resp.status_code == 200, resp.get_json()
    live_cache.month(db_session, "2031-05")
    assert _primed()
    resp = ctx.client.post(f"{URL}/distances/refresh", json={"order_ids": [ctx.orders[0]]})
    assert resp.status_code == 200, resp.get_json()
    assert not _primed()


@pytest.mark.parametrize("after, shown", [(None, False), (900, True)])
def test_hero_says_advance_taken_off_only_when_big_number_is_after_advance(after, shown):
    person = {"pay": None, "total": 1_000, "advances": [{"amount": 100}], "pay_after_advance": after}
    summary = {"gross": "1,000원", "tax_label": "세금 없음", "taxes": []}
    hero = phone_view._hero(person, phone_view.STATE_LIVE, "wait", MONTH, summary, True)
    assert ("가불 100원 뺌" in hero["sub"]) is shown
    assert hero["net"] == ("900" if shown else "1,000")
