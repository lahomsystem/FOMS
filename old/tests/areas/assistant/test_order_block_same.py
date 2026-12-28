"""주문 칸 줄이 옛것과 새것에서 글자까지 같은지 견준다."""

from __future__ import annotations

import datetime
import itertools

import pytest

from tests.areas.assistant.old_and_new import NEW, OLD, outcome

DAY = datetime.date(2026, 11, 2)
#: 칸 하나씩의 값. 있는 것과 없는 것을 모두 짝지어 본다.
FILLED = {
    "stage": "실측", "stage_since": DAY, "measurement": DAY + datetime.timedelta(1), "measurement_time": "오전 10시",
    "self_measure": True, "construction": DAY + datetime.timedelta(9), "shipping": DAY + datetime.timedelta(8),
    "regional": True, "products": ("붙박이장", "거실장"), "as_state": "AS 접수됨",
    "as_visit": DAY + datetime.timedelta(20),
}


def _lines(side, **fields):
    return side.order_block.order_block(side.order_block.OrderFacts(order_id=7, **fields))


def test_no_order_gives_no_lines():
    assert OLD.order_block.order_block(None) == NEW.order_block.order_block(None) == []


def test_every_mix_of_filled_and_empty_fields_reads_the_same():
    for picked in itertools.product((False, True), repeat=len(FILLED)):
        fields = {name: value for (name, value), use in zip(FILLED.items(), picked) if use}
        assert _lines(OLD, basis="chat", **fields) == _lines(NEW, basis="chat", **fields), sorted(fields)


def test_a_full_order_keeps_the_line_order():
    lines = _lines(NEW, basis="number", **FILLED)
    heads = [line.split(":")[0] for line in lines[1 + len(NEW.order_block.ORDER_RULES):] if ":" in line]
    assert heads == ["단계", "실측 날", "실측 시간대(예정)", "실측", "시공 날", "배송 예정 날", "지역", "품목 이름", "AS"]
    assert lines == _lines(OLD, basis="number", **FILLED)


@pytest.mark.parametrize("basis", ["chat", "profile", "number", "contact", "모르는 근거"])
def test_each_way_of_finding_the_order(basis):
    assert outcome(_lines, OLD, basis=basis) == outcome(_lines, NEW, basis=basis)
