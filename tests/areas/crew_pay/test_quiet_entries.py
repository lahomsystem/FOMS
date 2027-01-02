"""거리 직접 넣기 · 추가 금액 나누기 · 폰 화면 줄에서 지나가지 않던 곳을 옛 코드와 견준다."""
from __future__ import annotations

import copy
import importlib
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from db import db_session
from models import Order
from tests.domains._crew_pay_money_support import answer, boom, new, old, step, twice, user
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 - 바깥을 막는 준비물
from tests.domains._crew_pay_plant_support import item, order, save_settings
from tests.domains._installer_pay_support import D

MODULE = {old: "foms.services.installer_pay.", new: "foms.areas.crew_pay.service."}


def home(service, name):
    """그 쪽(옛 · 새)의 진짜 모듈."""
    return importlib.import_module(MODULE[service] + name)


def _house(**kw) -> int:
    return order("가짜손님", item(), workers=("김일", "이이"), **kw)


@pytest.mark.parametrize("case", ["글", "목록", "no_hash", "no_origin", "no_order", "ok_twice", "race"])
def test_set_manual_distance(quiet, monkeypatch, case):
    def story(service):
        boss = user()
        over = {"origin": {"address": ""}} if case == "no_origin" else {}
        save_settings(service, **over)
        number = _house(address_hash=None if case == "no_hash" else "a" * 64)
        put = home(service, "entries").set_manual_distance
        payload = {"order_id": 99_999 if case == "no_order" else number, "km": "12.5", "reason": "직접 잼"}
        if case in ("글", "목록"):
            payload = case if case == "글" else [payload]
        with monkeypatch.context() as patch:
            if case == "race":
                patch.setattr(db_session, "flush", boom(IntegrityError("insert", {}, Exception("겹침"))))
            said = [step(put, db_session, payload, actor_user_id=boss)]
        if case == "ok_twice":
            said.append(step(put, db_session, {**payload, "km": "20"}, actor_user_id=boss))
        return said

    twice(monkeypatch, story, sent=quiet)


def _extra(number, **kw) -> dict:
    return {"kind": "EXTRA", "work_date": D, "worker_name": "김일", "extra_key": "etc", "amount": 10_001,
            "order_id": number, "item_ref": "idx:0", "reason": "사다리", **kw}


def _made(service, made) -> list:
    entry_dict = home(service, "entries").entry_dict
    return [[None if row is None else entry_dict(row) for row in pair] for pair in made]


@pytest.mark.parametrize("missing", ["order_id", "item_ref"])
def test_split_without_a_line(quiet, monkeypatch, missing):
    def story(service):
        boss = user()
        save_settings(service)
        single = {k: v for k, v in _extra(_house()).items() if k != missing}
        if missing == "order_id":
            single.pop("item_ref")
        split = home(service, "extra_split")
        return step(split.create_extra, db_session, single, "SPLIT", actor_user_id=boss)

    said = twice(monkeypatch, story, sent=quiet)
    assert said["답"]["오류"] == "EntryError"


def test_split_again_after_the_crew_changed(quiet, monkeypatch):
    def story(service):
        boss = user()
        save_settings(service)
        number = _house()
        split = home(service, "extra_split")
        marks = iter(uuid.UUID(int=n) for n in range(1, 9))   # 묶음 표시는 무작위라 같은 값으로 맞춘다
        monkeypatch.setattr(split.uuid, "uuid4", lambda: next(marks))
        said = []
        first = step(lambda: _made(service, split.create_extra(db_session, _extra(number), "SPLIT",
                                                               actor_user_id=boss)))
        said.append(first)
        row = db_session.get(Order, number)
        body = copy.deepcopy(row.structured_data)
        body["shipment"]["construction_workers"] = ["김일", "박삼"]
        row.structured_data = body
        db_session.commit()
        again = _extra(number, amount=30_000, replaces=first[0][0]["id"])
        said.append(step(lambda: _made(service, split.create_extra(db_session, again, "SPLIT", actor_user_id=boss))))
        return said

    said = twice(monkeypatch, story, sent=quiet)
    assert len(said["답"][1]) == 2


def test_void_a_group_of_one(quiet, monkeypatch):
    def story(service):
        boss = user()
        save_settings(service)
        split = home(service, "extra_split")
        made = split.create_extra(db_session, _extra(_house()), "ONE", actor_user_id=boss)
        db_session.commit()
        number = int(made[0][0].id)
        return step(lambda: [r.id for r in split.void_extra_group(db_session, number, reason="잘못",
                                                                  actor_user_id=boss)])

    said = twice(monkeypatch, story, sent=quiet)
    assert len(said["답"]) == 1


@pytest.mark.parametrize("line", [{"overridden": True, "order_id": 1}, {"units_overridden": True}, {}, "글"])
def test_line_without_its_edit(quiet, monkeypatch, line):
    def story(service):
        return answer(home(service, "phone_edits")._line_with_edit, line, [])

    twice(monkeypatch, story, sent=quiet)


def test_attach_orders_skips_a_vanished_order(quiet, monkeypatch):
    def story(service):
        user()
        number = _house()
        days = [{"key": D, "lines": [{"kind": "item", "ref": {"order_id": n}} for n in (99_999, number, None)]}]
        home(service, "phone_orders").attach_orders(db_session, days, "김일")
        return answer(lambda: days)

    said = twice(monkeypatch, story, sent=quiet)
    assert "customer" not in said["답"][0]["lines"][0] and said["답"][0]["lines"][1]["customer"] == "가짜손님"
