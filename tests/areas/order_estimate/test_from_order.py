"""주문 문서 수천 가지를 옛 함수와 새 함수에 넣어 견적서 값이 글자까지 같은지 본다."""
from __future__ import annotations

import copy
import random
from types import SimpleNamespace

import pytest

from foms.areas.order_estimate.service import from_order as new
from foms.services import estimate_service as old

_AMOUNTS = [None, "", 0, 1, 990, 15000, "15,000", "15000원", -3000, "-3,000", 1234567, "글자", 10.5]
_TEXTS = [None, "", "배송비 30,000", "사다리차 120000원\n폐가구 -20,000", "그냥 글", "추가 1만\n\n 옵션:5000 "]
_NAMES = [None, "", "홍길동", "라홈", "주식회사 라홈시스템", "하우드", "김철수 "]
_FLAGS = [None, {}, {"factory2": True}, {"factory2": "yes"}, {"factory2": 0}, {"factory2": "no"}, "글"]


def _spec_rows(rng: random.Random) -> list[dict]:
    keys = rng.choice([("spec_width", "spec_depth", "spec_height"), ("w", "d", "h")])
    return [{key: rng.choice([None, "", 600, "2400", " 600 "]) for key in keys} for _ in range(rng.randint(0, 3))]


def _item(rng: random.Random) -> object:
    if rng.random() < 0.05:
        return "깨진 줄"
    return {
        "product_name": rng.choice(_NAMES), "spec": rng.choice([None, "", "2400x600"]), "spec_rows": _spec_rows(rng),
        "color": rng.choice([None, "", "화이트"]), "option_detail": rng.choice([None, "손잡이"]),
        "quantity": rng.choice([None, 0, 1, 3, "2"]), "price": rng.choice([None, 0, 1000, "250000", 990.7, "1,200,000원", "협의"]),
    }


def _manual(rng: random.Random) -> object:
    if rng.random() < 0.05:
        return None
    return {
        "id": rng.choice([None, "", " a1 "]), "after_index": rng.choice([None, "x", -5, -1, 0, 1, 99]),
        "product_name": rng.choice(_NAMES), "spec": rng.choice([None, " 규격 "]), "quantity": rng.choice([None, 2, " 1식 "]),
        "amount": rng.choice(_AMOUNTS), "affects_total": rng.choice([None, True, False, 1, "on", "off", []]),
    }


def _document(rng: random.Random) -> dict:
    name = lambda: {"name": rng.choice(_NAMES), "phone": rng.choice([None, "", "010-0000-0001"])}  # noqa: E731
    def free_input() -> object:
        return rng.choice([rng.choice(_TEXTS), {"value": rng.choice(_TEXTS), "raw": rng.choice(_TEXTS)}, 5000])

    def some(values: dict) -> object:
        return rng.choice(["글", None]) if rng.random() < 0.05 else {k: v for k, v in values.items() if rng.random() < 0.7}

    document = {
        "parties": {who: name() for who in ("customer", "manager", "orderer") if rng.random() < 0.8},
        "site": {"address_full": rng.choice([None, "", "서울 어딘가"])},
        "schedule": rng.choice([{}, {"construction": None}, {"construction": {"date": "2027-01-02"}}]),
        "items": rng.choice([None, [_item(rng) for _ in range(rng.randint(0, 4))]]),
        "estimate_preview": rng.choice([None, "글", {"manual_rows": "글"}, {"manual_rows": [_manual(rng) for _ in range(rng.randint(0, 4))]}]),
        "payment": some({"deposit": rng.choice(_AMOUNTS), "discount": rng.choice(_AMOUNTS), "free_input": rng.choice(_TEXTS)}),
        "payments": some({"deposit": rng.choice(_AMOUNTS), "free_input": free_input()}),
        "totals": some({"discount_amount": rng.choice(_AMOUNTS), "free_input_amount": rng.choice(_AMOUNTS)}),
        "flags": rng.choice(_FLAGS),
    }
    return {key: value for key, value in document.items() if rng.random() < 0.95}


@pytest.fixture(autouse=True)
def measurement_phones(monkeypatch: pytest.MonkeyPatch) -> None:
    """담당 '홍길동'만 실측 설정에 전화가 있다."""
    phones = lambda name: "010-0000-0009" if name == "홍길동" else ""  # noqa: E731
    monkeypatch.setattr(old, "resolve_manager_phone_from_measurement_settings", phones)
    monkeypatch.setattr(new, "resolve_manager_phone_from_measurement_settings", phones)


def _said(module, order) -> object:
    try:
        return module.extract_estimate_data_from_order(order)
    except (TypeError, ValueError, AttributeError) as error:
        return repr(error)


def test_same_estimate_for_many_orders() -> None:
    rng = random.Random(20261227)
    good = 0
    for _ in range(4000):
        document = rng.choice([_document(rng)] * 30 + [None])
        order = SimpleNamespace(structured_data=document, customer_name=rng.choice(_NAMES), phone="010-0000-0002", address=None, manager_name=rng.choice(_NAMES))
        before = copy.deepcopy(document)
        expected = _said(old, order)
        assert _said(new, order) == expected
        assert document == before
        good += isinstance(expected, dict)
    assert good > 3500
