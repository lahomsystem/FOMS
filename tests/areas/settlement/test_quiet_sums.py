"""정산의 작은 셈을 옛 자리와 새 자리에 같은 값으로 물어 같은 답이 나오는지 본다."""

from __future__ import annotations

import datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import column
from sqlalchemy.dialects.postgresql import JSONB

from foms.areas.settlement.queries import orders as settle_queries
from foms.areas.settlement.service import deductions, order_money
from foms.areas.settlement.service.channel import export
from foms.services import settlement_channel_export as old_export
from foms.services import settlement_deduction_service as old_deductions
from foms.services import settlement_rows as old_rows
from foms.services import settlement_source as old_source

TODAY = datetime.date(2027, 1, 5)


def said(fn: Any, *args: Any) -> Any:
    try:
        return "답", fn(*args)
    except Exception as err:  # noqa: BLE001 - 오류도 옛것과 같아야 한다
        return type(err).__name__, str(err)


def same(old: Any, new: Any, *args: Any) -> Any:
    want = said(old, *args)
    assert said(new, *args) == want
    return want


MONEY = [None, "", 0, "0", -389000, "1234.56", "1234.50", Decimal("10.000"), 10.0, "12,000", "원", "1e3",
         "NaN", "Infinity", True, [1], {"a": 1}, " 7 "]


@pytest.mark.parametrize("value", MONEY, ids=repr)
def test_money_text(value):
    same(old_export._fmt_money, export._money_text, value)


@pytest.mark.parametrize("day", ["", None, "2027-01-01", "2027-13-01", "2027-02-30", "어제", "2027-01-1", "20270101"])
def test_elapsed_days(day):
    same(old_rows._elapsed_days, order_money.elapsed_days, day, TODAY)


BODIES = [None, {}, {"resources": None}, {"resources": []}, {"resources": [{"order_id": 2, "resulting_version": 9}]},
          {"resources": [{"order_id": 2}, {"order_id": 1, "resulting_version": 4}]},
          {"resources": [{"order_id": 1}]}]


@pytest.mark.parametrize("body", BODIES, ids=repr)
def test_saved_version(body):
    old = lambda number: old_deductions._resulting_version(SimpleNamespace(body=body), number)  # noqa: E731
    same(old, lambda number: deductions._saved_version(body, number), 1)


@pytest.mark.parametrize("key", ["a-b", "a1", "a b", "'", "", "키"])
def test_projection_key_with_other_letters_is_refused(key):
    doc = column("doc", JSONB)
    want = same(old_source._node, settle_queries._trim_sql, doc, {key: None})
    assert want[0] == "ValueError"
