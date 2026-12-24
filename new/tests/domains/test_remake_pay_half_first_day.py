"""재시공 품목은 처음 시공한 날 시공비를 절반만 센다(사장님 2026-12-21).

사장님 원문: "한 집의 3개 제품 시공 중 2개 완료, 1개는 재시공의 경우 > 시공비 정산은 재시공 1건의 경우 원 시공비의 절반을
정산 해 줘야 한다 / 따라서 해당 일의 정산 내역에 전부 표기가 되야 한다. / 이후 그 건의 재시공은 원 시공자 or 다른 시공자
별도로 재시공일자로 정산이 돼야 한다". 재방문 날 금액은 지금처럼 담당이 [정하기]로 넣는다(질문 창 답 "담당이 정하기").
이름은 지어낸 것.
"""
from __future__ import annotations

import pytest

from foms.services.installer_pay.export import _line_note
from foms.services.installer_pay.order_input import order_from_structured
from foms.services.installer_pay.remake_lines import is_remake_item, remake_item_keys
from foms.services.orders import remake_state as rs
from foms.services.orders.structured_item_uid import ITEM_UID_KEY
from tests.domains._installer_pay_support import D, calc, day_of, it, lines_of, od

VISIT_DAY = "2026-12-10"
U = {n: f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3)}   # 진짜 꼴 uid(36자)


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _sd(status: str = rs.RECEIVED, visit: bool = False) -> dict:
    cycle = {"cycle_id": "c1", "no": 1, "status": status, "items": [{"name": "붙박이장 3번", "ref": U[3], "uid": U[3]}],
             "first_installers": {"day": D, "workers": ["김일"]},
             "visit": {"date": VISIT_DAY, "workers": ["이이"]} if visit else {}, "pay": {}}
    return {"items": [{"product_name": f"붙박이장 {n}번", ITEM_UID_KEY: U[n]} for n in (1, 2, 3)],
            "schedule": {"construction": {"date": D}},
            "remake": {"current_cycle_id": "c1", "cycles": [cycle]}}


def _order(sd: dict):
    return order_from_structured(7, sd, units_of=lambda item: 2, workers_of=lambda item: (("김일",), True))


def test_three_items_one_remake_only_that_one_is_half_and_all_three_show() -> None:
    c = calc([_order(_sd(visit=True))])
    rows = sorted(lines_of(c, "김일"), key=lambda x: x.item_name)
    assert [(x.day, x.item_name, x.amount, x.remake_half) for x in rows] == [
        (D, "붙박이장 1번", 20_000, False), (D, "붙박이장 2번", 20_000, False), (D, "붙박이장 3번", 10_000, True)]
    assert day_of(c, "김일").units == 6            # 그날 자수 · 내역에는 세 품목 다(절반은 돈만)
    remake = [(x.worker, x.day, x.amount, x.decided) for x in c.lines.remake_lines]
    assert remake == [("이이", VISIT_DAY, 0, False)]   # 재방문 날은 따로 — 담당이 정하기 전 0원


def test_cancelled_remake_goes_back_to_full_pay() -> None:
    rows = lines_of(calc([_order(_sd(status="CANCELLED"))]), "김일")
    assert sorted(x.amount for x in rows) == [20_000, 20_000, 20_000]
    assert not any(x.remake_half for x in rows)


def test_switch_off_keeps_full_pay(monkeypatch) -> None:
    monkeypatch.setenv(rs.FLAG, "false")
    assert remake_item_keys(_sd()) == frozenset()
    assert sorted(x.amount for x in lines_of(calc([_order(_sd())]), "김일")) == [20_000, 20_000, 20_000]


def test_item_match_uses_uid_first_then_ref() -> None:
    keys = frozenset({"uid:u3", "ref:idx:9"})
    assert is_remake_item(keys, "u3", "idx:0") and is_remake_item(keys, None, "idx:9")
    assert not is_remake_item(keys, "u1", "idx:0") and not is_remake_item(frozenset(), "u3", "idx:2")


def test_split_between_two_workers_each_gets_half_of_their_share() -> None:
    order = od(8, it("idx:0", 2, ("김일", "이이"), uid="u3"), remake_items=frozenset({"uid:u3"}))
    c = calc([order])
    assert sorted((x.worker, x.amount) for x in lines_of(c)) == [("김일", 5_000), ("이이", 5_000)]


def test_excel_note_says_half() -> None:
    note, excluded = _line_note({"remake_half": True, "amount": 10_000, "checks": []})
    assert note == "재시공이라 절반" and excluded is False
