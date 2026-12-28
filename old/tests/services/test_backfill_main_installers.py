"""옛 AS 주문 본 시공자 칸 채우기 도구 — 설계서 2026-12-15-as-main-installer-and-as-pay §2.7."""
from __future__ import annotations

import copy
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

_PATH = Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "backfill_main_installers.py"
_spec = importlib.util.spec_from_file_location("backfill_main_installers", _PATH)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)


class _Session:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def _cycle(before, items=None):
    pre = {"construction_workers": {"before": before, "after": []}}
    if items is not None:
        pre["item_workers"] = {"before": items, "after": None}
    return {"cycle_id": "c", "pre_register": pre}


def _order(oid, cycles, shipment=None):
    sd = {"as_lifecycle": {"cycles": cycles}, "shipment": shipment if shipment is not None else {"construction_workers": []}}
    return SimpleNamespace(id=oid, customer_name="홍길동", structured_data=sd, mutation_version=3)


@pytest.fixture
def run_tool(monkeypatch):
    flagged = []
    monkeypatch.setattr("sqlalchemy.orm.attributes.flag_modified", lambda o, k: flagged.append((o.id, k)))

    def _run(orders, **kw):
        monkeypatch.setattr(tool, "_load_orders", lambda session, order_id: orders)
        session = _Session()
        out = io.StringIO()
        stats = tool.run(session, out=out, **kw)
        return stats, session, out.getvalue(), flagged

    return _run


def test_second_clear_uses_first_before(run_tool):
    order = _order(1, [_cycle([]), _cycle(["김철수"]), _cycle(["이AS"])])
    stats, session, _, flagged = run_tool([order], apply=True)
    assert order.structured_data["shipment"]["main_installers"] == ["김철수"]
    assert stats == {"found": 1, "written": 1}
    assert session.commits == 1 and flagged == [(1, "structured_data")]
    assert order.mutation_version == 4


def test_skips_when_main_already_set(run_tool):
    order = _order(2, [_cycle(["김철수"])], {"construction_workers": [], "main_installers": ["박본"]})
    stats, _, _, _ = run_tool([order], apply=True)
    assert order.structured_data["shipment"]["main_installers"] == ["박본"]
    assert stats == {"found": 0, "written": 0}


def test_copies_item_workers(run_tool):
    items = {"1": ["김철수"], "2": ["최둘"]}
    order = _order(3, [_cycle(["김철수", "최둘"], items)])
    _, _, text, _ = run_tool([order], apply=True)
    shipment = order.structured_data["shipment"]
    assert shipment["main_item_workers"] == items
    assert shipment["main_item_workers"] is not items
    assert "품목 칸=있음" in text


def test_dry_run_writes_nothing_and_keeps_workers(run_tool):
    order = _order(4, [_cycle(["김철수"])], {"construction_workers": ["이AS"]})
    before = copy.deepcopy(order.structured_data)
    stats, session, text, flagged = run_tool([order])
    assert order.structured_data == before and order.mutation_version == 3
    assert stats == {"found": 1, "written": 0}
    assert session.commits == 0 and flagged == []
    assert "order_id=4" in text and "홍길동" in text and "이AS" in text and "김철수" in text


def test_apply_keeps_current_workers_cell(run_tool):
    order = _order(5, [_cycle(["김철수"])], {"construction_workers": ["이AS"]})
    run_tool([order], apply=True)
    assert order.structured_data["shipment"]["construction_workers"] == ["이AS"]


def test_no_cycle_before_is_not_target(run_tool):
    order = _order(6, [_cycle([]), _cycle(None)])
    stats, _, _, _ = run_tool([order])
    assert stats["found"] == 0


def test_writes_received_day_of_that_cycle(run_tool):
    first = dict(_cycle(["김철수"]), received_date="2026-11-02")
    order = _order(7, [dict(_cycle([]), received_date="2026-10-01"), first, dict(_cycle(["이AS"]), received_date="2026-12-01")])
    _, _, text, _ = run_tool([order], apply=True)
    assert order.structured_data["shipment"]["main_installers_until"] == "2026-11-02"
    assert "접수 날=2026-11-02" in text


def test_no_received_day_writes_no_until(run_tool):
    order = _order(8, [dict(_cycle(["김철수"]), received_date="모름")])
    run_tool([order], apply=True)
    shipment = order.structured_data["shipment"]
    assert shipment["main_installers"] == ["김철수"] and "main_installers_until" not in shipment
