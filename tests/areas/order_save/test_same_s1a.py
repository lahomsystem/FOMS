"""저장 때 지키는 규칙이 옛 코드와 같은 답 · 같은 structured_data 를 내는지 DB 없이 나란히 돌려 본다."""

from __future__ import annotations

import copy
import itertools
from types import SimpleNamespace
from typing import Any

import pytest

from foms.api import erp_orders_structured as old_api
from foms.areas.order_save.service import form_projection as new_form
from foms.areas.order_save.service import preserve as new_preserve
from foms.areas.order_save.service import put_guards as new_guards
from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from foms.services.orders import structured_form_projection as old_form
from foms.services.orders import structured_put_guards as old_guards

ORDERERS: tuple[Any, ...] = (
    None, {}, {"orderer": None}, {"orderer": {}}, {"orderer": {"name": ""}}, {"orderer": {"name": " 라홈 "}},
    {"orderer": {"name": "하우드"}}, {"orderer": {"name": "라홈점"}}, {"orderer": "라홈"}, {"orderer": "다른곳"},
    {"orderer": 3}, "글자",
)

CONFIRMED = {
    "deposit_confirmed": True, "deposit_confirmed_at": "2030-01-01T00:00:00", "deposit_confirmed_by": "가",
    "deposit_confirmed_by_user_id": 840_001, "balance_confirmed": False, "balance_method": None,
}
PAYMENTS: tuple[Any, ...] = (
    "없음", None, "글자", {}, {"deposit": 1000}, dict(CONFIRMED),
    {**CONFIRMED, "deposit_confirmed": False, "deposit_confirmed_by": "나"},
    {"deposit_confirmed": "Yes", "balance_confirmed": "on", "balance_method": "card", "balance_method_text": "x"},
    {"deposit_confirmed": "no", "balance_confirmed": 1, "balance_method": "other", "balance_method_text": "나눠 냄"},
    {"balance_confirmed": True, "balance_method": "cash", "deposit_confirmed_by_user_id": 840_002},
)


def _sd(payment: Any) -> dict:
    return {} if payment == "없음" else {"payment": copy.deepcopy(payment)}


def _both(old_call, new_call, *dicts: Any) -> Any:
    """같은 자료의 사본을 양쪽에 넣고 답과 고쳐진 자료를 견준다."""
    old_args, new_args = copy.deepcopy(dicts), copy.deepcopy(dicts)
    old_answer, new_answer = old_call(*old_args), new_call(*new_args)
    assert new_answer == old_answer, dicts
    assert new_args == old_args, dicts
    return old_answer


def test_lahom_like_orderer() -> None:
    seen = set()
    for parties in ORDERERS:
        sd = {} if parties is None else {"parties": parties}
        seen.add(_both(old_api._is_lahom_like_orderer, new_preserve._is_lahom_like_orderer, sd))
    seen.add(_both(old_api._is_lahom_like_orderer, new_preserve._is_lahom_like_orderer, None))
    assert seen == {True, False}


def test_regress_to_received() -> None:
    seen = set()
    stages = ("MEASURE", "실측", "RECEIVED", "DRAWING", "")
    for had, erp, stage, date, parties in itertools.product(
            (True, False), (True, False), stages, ("", "2030-02-01"), ORDERERS):
        sd = {"workflow": {"stage": stage}, "schedule": {"measurement": {"date": date}}, "parties": parties}
        order = SimpleNamespace(is_erp_order=erp, raw_order_string=None, structured_data=sd)
        answer = old_api._should_auto_regress_to_received(order, had)
        assert new_preserve._should_auto_regress_to_received(order, had) == answer, (had, erp, stage, date, parties)
        seen.add(answer)
    assert seen == {True, False}


def test_default_orderer_comes_from_company(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(new_preserve, "current_company", lambda: SimpleNamespace(default_orderer="다른곳"))
    assert new_preserve._is_lahom_like_orderer({"parties": {"orderer": {"name": "다른곳"}}})
    assert new_preserve._is_lahom_like_orderer({})
    assert not new_preserve._is_lahom_like_orderer({"parties": {"orderer": {"name": "라홈"}}})


@pytest.mark.parametrize("draft", (False, True))
@pytest.mark.parametrize("user", (None, SimpleNamespace(id=840_003)))
def test_payment_confirmation(draft: bool, user: Any) -> None:
    for old_pay, new_pay in itertools.product(PAYMENTS, PAYMENTS):
        keywords = {"draft": draft, "user": user, "actor_name": "다", "now_iso": "2030-03-01T01:02:03"}
        _both(lambda o, n: old_guards.guard_payment_confirmation(o, n, **keywords),
              lambda o, n: new_guards.guard_payment_confirmation(o, n, **keywords), _sd(old_pay), _sd(new_pay))


@pytest.mark.parametrize("draft", (False, True))
def test_lock_payment_confirmation_odd_input(draft: bool) -> None:
    actor = (840_004, "라", "2030-03-01T01:02:03")
    for old_sd, new_sd in itertools.product((None, "글자", {}, _sd(CONFIRMED)), (None, "글자", {}, _sd(CONFIRMED))):
        for who in (None, actor):
            _both(lambda o, n: old_form.lock_payment_confirmation(o, n, draft=draft, actor=who),
                  lambda o, n: new_form.lock_payment_confirmation(o, n, draft=draft, actor=who), old_sd, new_sd)


def test_missing_required_fields() -> None:
    names = (None, "", "손님", *old_api._CUSTOMER_PLACEHOLDERS)
    phones = (None, "", "010-0000-0001", old_api.ERP_DRAFT_PLACEHOLDER_PHONE)
    sites = (None, "글자", {}, {"address_full": "-"}, {"address_main": " 서울 어딘가 "})
    products = (None, "", "붙박이장", *old_api._PRODUCT_PLACEHOLDERS)
    for name, phone, site, product in itertools.product(names, phones, sites, products):
        sd = {"parties": {"customer": {"name": name, "phone": phone}}, "site": site,
              "items": [{"product_name": product}]}
        _both(old_api._missing_required_structured_fields, new_preserve._missing_required_structured_fields, sd)


def _locked_samples() -> list[Any]:
    """서버 소유 칸을 '없음 · 값 하나 · 값 둘'로 채운 자료."""
    samples: list[Any] = [None, "글자", {}]
    for value in ({"a": 1}, {"a": 2}, None):
        sd: dict = {key: copy.deepcopy(value) for key in old_form.SERVER_LOCKED_KEYS}
        for parent, subkeys in old_form.SERVER_LOCKED_SUBKEYS.items():
            sd[parent] = {key: copy.deepcopy(value) for key in subkeys}
        samples.append(sd)
    samples.append({parent: "글자" for parent in old_form.SERVER_LOCKED_SUBKEYS})
    partner = {"partner_intake": {"by": "가"}, "source": PARTNER_SOURCE_MARKER,
               "parties": {"orderer": {"name": "협력사"}, "manager": {"name": "담당"}}}
    samples += [partner, {"partner_intake": {"by": "나"}, "parties": "글자"},
                {"source": "x", "parties": {"orderer": {"name": "다른곳"}, "manager": {"name": "다른 담당"}}}]
    return samples


def test_server_owned_keys() -> None:
    samples = _locked_samples()
    ignored: set[str] = set()
    for old_sd, new_sd in itertools.product(samples, samples):
        ignored.update(_both(old_form.lock_server_owned_keys, new_form.lock_server_owned_keys, old_sd, new_sd))
    assert {"parties.manager", "parties.orderer", "partner_intake", "source"} <= ignored
