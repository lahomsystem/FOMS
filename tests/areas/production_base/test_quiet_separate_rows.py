"""별도 시공 주문을 가리는 함수가 새 코드와 옛 코드에서 같은 답을 내는지 견준다."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from foms.areas.production_base.service import separate_rows as new
from foms.services.production import separate_rows as old


def _order(order_id: int) -> SimpleNamespace:
    return SimpleNamespace(id=order_id, structured_data={"shipment": {"construction_workers": ["홍길동"]}})


def _patch(module, monkeypatch: pytest.MonkeyPatch, *, outsource: bool, started: set[int]) -> None:
    monkeypatch.setattr(module, "current_sep_map", lambda: {})
    monkeypatch.setattr(module, "stored_sep_map", lambda _db: {})
    monkeypatch.setattr(module, "is_outsource_order", lambda *_args: outsource)
    monkeypatch.setattr(module, "fetch_production_current_run_ids", lambda _db, _orders: started)


def test_row_without_its_order_is_left_alone_like_old_code() -> None:
    rows_old, rows_new = [{"id": 5, "ship_days": []}], [{"id": 5, "ship_days": []}]
    old.attach_separate(rows_old, {}, {})
    new.attach_separate(rows_new, {}, {})
    assert rows_new == rows_old == [{"id": 5, "ship_days": []}]


@pytest.mark.parametrize("outsource, started, kept", [(False, set(), [1, 2]), (True, {2}, [2]), (True, set(), [])])
def test_unstarted_outsource_orders_are_dropped_like_old_code(outsource: bool, started: set[int], kept: list[int],
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    orders = [_order(1), _order(2)]
    answers = []
    for module in (old, new):
        _patch(module, monkeypatch, outsource=outsource, started=started)
        answers.append([o.id for o in module.drop_unmade_outsource(None, orders)])
    assert answers[1] == answers[0] == kept


@pytest.mark.parametrize("outsource, started, expected", [(False, set(), False), (True, set(), True), (True, {7}, False)])
def test_unmade_outsource_answers_like_old_code(outsource: bool, started: set[int], expected: bool,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    answers = []
    for module in (old, new):
        _patch(module, monkeypatch, outsource=outsource, started=started)
        answers.append(module.unmade_outsource(None, _order(7)))
    assert answers[1] == answers[0] == expected
