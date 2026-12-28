"""날짜 완료 표시 하나 지우기 운영 도구(``tools/ops/clear_production_date_done.py``, Opus 검토 빈틈 7).

되돌리면 실패: 미리 보기가 표시를 지움 · ``--apply`` 가 다른 날 표시까지 지움 · 버전이 안 오름 · 주문 이력에 안 남음 ·
처리자 없이 ``--apply`` 가 돎 · 시공 대기 주문의 표시를 지움.
"""
from __future__ import annotations

import argparse
import copy

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.areas.production_steps.queries import date_done_clear as new_clearing
from foms.services.production import date_done_clear as clearing
from foms.services.production.date_groups import date_groups, write_date_done
from models import Order, OrderEvent
from tests.domains.test_production_date_done_api import D16, D17, people, split_order  # noqa: F401 - 픽스처
from tests.support.production_part_claim_seed import fresh
from tests.support.production_steps_read import answer_and_rows
from tools.ops import clear_production_date_done as tool

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch, client):  # client = 앱 · 시험 DB 표를 띄운다
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


def _marked(who) -> int:
    seed = split_order()
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    for group in date_groups(sd):
        write_date_done(sd, group, who, source="auto")
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return seed.id


def _table(oid: int) -> dict:
    return (fresh(oid).structured_data.get("production") or {}).get("date_done") or {}


def _args(oid: int, day: str, *, apply: bool = False, actor=None) -> argparse.Namespace:
    return argparse.Namespace(order_id=oid, date=day, apply=apply, actor_user_id=actor)


def test_dry_run_writes_nothing(people, capsys):
    oid = _marked(people["insp"])
    before = copy.deepcopy(fresh(oid).structured_data)
    version = int(fresh(oid).mutation_version or 0)
    assert tool._run(db_session, _args(oid, D16)) == 0
    assert "지울 표시: 윤검수" in capsys.readouterr().out
    assert fresh(oid).structured_data == before and int(fresh(oid).mutation_version or 0) == version


def test_apply_clears_only_that_day_and_records(people, capsys):
    oid = _marked(people["insp"])
    version = int(fresh(oid).mutation_version or 0)
    assert tool._run(db_session, _args(oid, D16, apply=True, actor=people["admin"].id)) == 0
    assert "지웠습니다" in capsys.readouterr().out
    assert set(_table(oid)) == {D17}                                   # 다른 날은 그대로
    assert int(fresh(oid).mutation_version or 0) == version + 1
    [event] = db_session.query(OrderEvent).filter_by(order_id=oid, event_type="PRODUCTION_DATE_UNCOMPLETED").all()
    assert event.payload["date"] == D16 and event.payload["source"] == "ops_cli"
    assert event.payload["cleared"]["source"] == "auto" and event.created_by_user_id == people["admin"].id
    assert tool._run(db_session, _args(oid, D16, apply=True, actor=people["admin"].id)) == 0   # 다시 = 지울 것 없음
    assert "표시가 없습니다" in capsys.readouterr().out


def test_not_production_order_is_skipped(people):
    oid = _marked(people["insp"])
    order = db_session.get(Order, oid)
    order.erp_stage_code = "CONSTRUCTION"
    sd = copy.deepcopy(order.structured_data)
    sd.setdefault("workflow", {})["stage"] = "CONSTRUCTION"
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    result = clearing.clear_date_mark(db_session, oid, D16, people["admin"], apply=True)
    assert result["status"] == clearing.NOT_PRODUCTION and set(_table(oid)) == {D16, D17}


def test_apply_needs_actor():
    assert tool.main(["--order-id", "1", "--date", "2026-12-16", "--apply"]) == 2
    with pytest.raises(SystemExit):
        tool.build_parser().parse_args(["--order-id", "1", "--date", "12/16"])


@pytest.mark.parametrize("day,stage,status,apply,answer", [
    (D16, "PRODUCTION", "PRODUCTION", True, "cleared"), (D16, "PRODUCTION", "PRODUCTION", False, "would_clear"),
    ("2026-12-18", "PRODUCTION", "PRODUCTION", True, "no_mark"), (D16, "CONSTRUCTION", "CONSTRUCTION", True, "not_production"),
    (D16, "PRODUCTION", "DELETED", True, "not_found"),
])
def test_new_code_clears_a_mark_the_same(people, monkeypatch, day, stage, status, apply, answer):
    oid = _marked(people["insp"])
    order = db_session.get(Order, oid)
    order.status, order.erp_stage_code = status, stage
    order.structured_data = {**order.structured_data, "workflow": {"stage": stage}}
    db_session.commit()
    old, new = (answer_and_rows(monkeypatch, lambda m=module: m.clear_date_mark(db_session, oid, day, people["admin"], apply=apply))
                for module in (clearing, new_clearing))
    assert new == old and new[0]["status"] == answer and new[2] is (answer == "cleared")


def test_new_code_passes_on_a_failed_clear_the_same(people, monkeypatch):
    oid = _marked(people["insp"])
    nobody = argparse.Namespace(id=0, name=None)  # 없는 사람 번호
    for module in (clearing, new_clearing):
        monkeypatch.setattr(module, "clear_date_done", lambda *_args: 1 / 0)
    old, new = (answer_and_rows(monkeypatch, lambda m=module: m.clear_date_mark(db_session, oid, D16, nobody, apply=True))
                for module in (clearing, new_clearing))
    assert new == old and new[0][0] == "ZeroDivisionError" and new[2] is False
