"""현장 알람 규칙이 드물게 타는 갈래에서 새 코드와 옛 코드가 같은 알람을 정하는지 견준다."""
from __future__ import annotations

import datetime
from typing import Any

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.areas.production_base.queries.floor_alarm_reads import Plan as NewPlan
from foms.areas.production_base.service import floor_alarm_rules as new_rules
from foms.areas.production_base.service.floor_alarm_reads import Reads as NewReads
from foms.services.production import floor_alarm_rules as old_rules
from foms.services.production.floor_alarm_reads import Reads as OldReads
from models import Order
from tests.support.production_part_claim_seed import Person, Seed, finish, login, make_order, make_user

NOW = datetime.datetime(2027, 3, 10, 1, 0)
TODAY = datetime.date(2027, 3, 10)


def _both(note: dict[str, Any]) -> list[list[tuple[Any, ...]]]:
    """같은 사건을 옛 규칙과 새 규칙에 넣고, 정한 알람을 견줄 수 있는 모양으로 돌려준다."""
    plans = [old_rules.plan(OldReads(db_session, NOW, TODAY), dict(note)),
             new_rules.plan(NewReads(db_session, NOW, TODAY), dict(note))]
    assert len(plans[1].close) == len(plans[0].close)
    return [sorted((a.user_id, a.ntype, a.title, a.message, a.numbers, a.quiet) for a in p.alarms) for p in plans]


def _note(kind: str, order: Seed, actor: Person, **material: Any) -> dict[str, Any]:
    return {"kind": kind, "order_id": order.id, "by": actor.id, "by_name": actor.name, "m": material}


def _change(order: Seed, *, stage: str | None = None, erp: bool = True) -> None:
    row = db_session.get(Order, order.id)
    if stage:
        row.structured_data = {**row.structured_data, "workflow": {"stage": stage}}
        row.status = row.erp_stage_code = stage
        flag_modified(row, "structured_data")
    row.is_erp_order = erp
    db_session.commit()


@pytest.fixture
def people(app, client) -> tuple[Person, Person]:
    worker, boss = make_user("홍길동", part="cut"), make_user("김철수", lead=True)
    login(client, worker)
    return worker, boss


@pytest.mark.parametrize("stage", [None, "CONSTRUCTION"])
def test_replaced_drawing_tells_those_who_finished_like_old_code(stage: str | None, client, people) -> None:
    worker, boss = people
    order = make_order(2)
    assert finish(client, order, 0, "cut").status_code == 200
    _change(order, stage=stage)
    old_alarms, new_alarms = _both(_note("drawing_replaced", order, boss, drawing_keys=[order.keys[0]]))
    assert new_alarms == old_alarms
    assert worker.id in {row[0] for row in new_alarms}


@pytest.mark.parametrize("kind, material", [
    ("drawing_revising", {}),
    ("factory_moved", {"to_factory": 2}),
    ("date_changed", {"detail": "3/20 → 3/30"}),
    ("no_such_kind", {}),
])
def test_event_with_nothing_to_say_makes_no_alarm_like_old_code(kind: str, material: dict[str, Any], people) -> None:
    order = make_order(2, extra={"schedule": {"construction": {"date": "2027-03-11"}}})
    old_alarms, new_alarms = _both(_note(kind, order, people[1], **material))
    assert new_alarms == old_alarms == []


def test_date_change_for_unmade_outsource_order_is_quiet_like_old_code(people, monkeypatch: pytest.MonkeyPatch) -> None:
    order = make_order(2, extra={"schedule": {"construction": {"date": "2027-03-11"}}})
    note = _note("date_changed", order, people[1], detail="3/12 → 3/11")
    old_alarms, new_alarms = _both(note)
    assert new_alarms == old_alarms and new_alarms
    for module in (old_rules, new_rules):
        monkeypatch.setattr(module, "unmade_outsource", lambda *_args: True)
    old_alarms, new_alarms = _both(note)
    assert new_alarms == old_alarms == []


def test_order_outside_erp_makes_no_plan_like_old_code(people) -> None:
    order = make_order(1)
    _change(order, erp=False)
    note = _note("defect", order, people[1], label="재단")
    old_alarms, new_alarms = _both(note)
    assert new_alarms == old_alarms == []
    assert new_rules.plan(NewReads(db_session, NOW, TODAY), note) == NewPlan()
