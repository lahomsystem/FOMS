"""생산 → 시공 자동 넘김 밤 단계 PostgreSQL 계약 (설계서 docs/specs/2026-12-09-construction-team-flow-without-production_SPEC.md).

* 스위치 env 가 없거나 ``--apply`` 가 없으면 쓰기 0. 대상이 상한을 넘으면 exit 3, 쓰기 0.
* 시공일이 오늘 + 2일 이하(지난 날짜 포함)인 생산 주문 → 시공 대기. 공정 칸 기록이 없는 주문(빈 칸만 있는 주문 포함)과
  검수까지 다 끝낸 주문은 넘어간다. 공장이 칸을 켜다 만 주문은 ``production_in_progress`` 로 건너뛴다(2026-12-16).
* 사흘 뒤 · 생산이 아닌 단계(도면 · 컨펌 제외) → 대상 밖. 시공일이 된 도면 · 컨펌 주문은 시공으로 옮긴다(2026-12-22). 보류 · AS → 건너뜀(음성 대조군).
* 이벤트 ``source_screen`` 에 배치 이름. 같은 날 두 번째 실행은 넘길 것 0.
"""
from __future__ import annotations

import datetime
import time

import pytest
from werkzeug.security import generate_password_hash

from models import Order, OrderEvent, ProductionRun, User
from tests.postgres._helpers import pg_session as _session
from tests.support.production_steps_seed import inspected_steps
from tools.cron import auto_advance_production as cron

TODAY = datetime.date(2026, 12, 9)
# 처음 값에 기대지 않고 그날 시공분만(0)을 직접 정한다(운영 코드 처음 값이 아직 2여도 같은 결과).
ON = {cron.SWITCH_ENV: "1", cron.DAYS_ENV: "0"}


def _day(delta: int) -> str:
    return (TODAY + datetime.timedelta(days=delta)).isoformat()


def _blank_steps() -> list[dict]:
    return [{**step, "done": False, "at": None, "by_name": None} for step in inspected_steps()]


def _seed(pg_engine) -> tuple[int, dict[str, int]]:
    tag = int(time.time() * 1000) % 1000000
    s = _session(pg_engine)
    try:
        actor = User(username=f"adv_{tag}", password=generate_password_hash("pw"), role="ADMIN", name="자동넘김",
                     is_active=True)
        s.add(actor)
        s.flush()

        def order(key: str, *, cons: str, stage: str = "PRODUCTION", status: str = "PRODUCTION",
                  as_axis: str | None = None, production: dict | None = None) -> int:
            sd = {"workflow": {"stage": stage}, "parties": {"customer": {"name": "가짜고객"}}}
            if production is not None:
                sd["production"] = production
            o = Order(received_date="2026-11-01", customer_name=f"가짜{key}", phone="010-0000-0000", address="가짜시",
                      product="가짜장", status=status, is_erp_order=True, erp_stage_code=stage,
                      erp_construction_date=cons, as_axis_status=as_axis, structured_data=sd)
            s.add(o)
            s.flush()
            if stage == "PRODUCTION":
                s.add(ProductionRun(order_id=o.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
            return o.id

        ids = {
            "soon": order("soon", cons=_day(0)),
            "blank": order("blank", cons=_day(0), production={"steps": _blank_steps()}),   # 만들어만 둔 빈 칸 = 기록 없음
            "finished": order("finished", cons=_day(0), production={"steps": inspected_steps()}),
            "working": order("working", cons=_day(0), production={"steps": inspected_steps(upto="cut")}),
            "past": order("past", cons=_day(-5)),
            "later": order("later", cons=_day(1)),   # 처음 값 0(자정에 그날분만) — 내일 것은 남는다
            # 앞 단계(2026-12-22) — 시공일이 된 도면 · 컨펌 주문은 시공으로 옮긴다. 내일 것 · 실측 · 보류 · AS 는 그대로(음성 대조군).
            "drawing": order("drawing", cons=_day(0), stage="DRAWING", status="DRAWING"),
            "confirm_past": order("confirm_past", cons=_day(-1), stage="CONFIRM", status="CONFIRM"),
            "drawing_later": order("drawing_later", cons=_day(1), stage="DRAWING", status="DRAWING"),
            "measure": order("measure", cons=_day(0), stage="MEASURE", status="MEASURE"),
            "drawing_hold": order("drawing_hold", cons=_day(0), stage="DRAWING", status="DRAWING",
                                  production={"hold": {"active": True, "reason": "x"}}),
            "drawing_as": order("drawing_as", cons=_day(0), stage="DRAWING", status="DRAWING", as_axis="RECEIVED"),
            "hold": order("hold", cons=_day(0), production={"hold": {"active": True, "reason": "x"}}),
            "as": order("as", cons=_day(0), status="AS_RECEIVED", as_axis="RECEIVED"),
        }
        s.commit()
        return actor.id, ids
    finally:
        s.close()


def _stages(pg_engine, ids: dict[str, int]) -> dict[str, str]:
    s = _session(pg_engine)
    try:
        return {k: s.get(Order, v).erp_stage_code for k, v in ids.items()}
    finally:
        s.close()


def _run(pg_engine, **kwargs):
    s = _session(pg_engine)
    try:
        return cron.run(s, today=TODAY, **kwargs)
    finally:
        s.close()


@pytest.fixture(scope="module")
def seeded(pg_engine):
    return _seed(pg_engine)


def test_guards_write_nothing(pg_engine, seeded):
    actor, ids = seeded
    env = {**ON, cron.ACTOR_ENV: str(actor)}
    before = _stages(pg_engine, ids)
    code, out = _run(pg_engine, apply=True, environ={cron.ACTOR_ENV: str(actor)})   # 스위치 꺼짐
    assert code == 0 and out["switch"] is False and out["advanced"] == []
    code, out = _run(pg_engine, apply=False, environ=env)                            # --apply 없음
    assert code == 0 and out["advanced"] == []
    code, out = _run(pg_engine, apply=True, environ=env, max_rows=1)                 # 상한 초과
    assert code == cron.GUARD_EXIT and out["advanced"] == []
    code, out = _run(pg_engine, apply=True, environ=ON)                              # 행위자 없음
    assert code == cron.GUARD_EXIT and out["advanced"] == []
    assert _stages(pg_engine, ids) == before


def test_advances_only_near_production_orders(pg_engine, seeded, monkeypatch):
    actor, ids = seeded
    monkeypatch.setenv("FOMS_AUTO_ADVANCE_WAIT_FACTORY", "1")  # 공장이 하는 중 규칙 켬(처음 값은 꺼짐, 2026-12-17)
    env = {**ON, cron.ACTOR_ENV: str(actor)}
    code, out = _run(pg_engine, apply=True, environ=env)
    assert code == 0, out
    assert set(out["advanced"]) == {ids["soon"], ids["past"], ids["blank"], ids["finished"]}
    assert out["skipped"] == {"on_hold": 1, "as": 1, "production_in_progress": 1}
    stages = _stages(pg_engine, ids)
    assert stages["soon"] == "CONSTRUCTION" and stages["past"] == "CONSTRUCTION"
    assert stages["blank"] == "CONSTRUCTION" and stages["finished"] == "CONSTRUCTION"
    assert stages["working"] == "PRODUCTION"
    assert stages["later"] == "PRODUCTION" and stages["hold"] == "PRODUCTION" and stages["as"] == "PRODUCTION"
    assert out["early_candidates"] == 4 and set(out["early_moved"]) == {ids["drawing"], ids["confirm_past"]}
    assert out["early_skipped"] == {"on_hold": 1, "as": 1}
    assert stages["drawing"] == "CONSTRUCTION" and stages["confirm_past"] == "CONSTRUCTION"
    assert stages["drawing_later"] == "DRAWING" and stages["measure"] == "MEASURE"
    assert stages["drawing_hold"] == "DRAWING" and stages["drawing_as"] == "DRAWING"

    s = _session(pg_engine)
    try:
        events = s.query(OrderEvent).filter(OrderEvent.order_id == ids["soon"]).all()
        assert any((e.payload or {}).get("source_screen") == f"advance-{TODAY.isoformat()}" for e in events)
        assert s.query(ProductionRun).filter_by(order_id=ids["soon"], is_current=True).count() == 0
        moved = s.query(OrderEvent).filter(OrderEvent.order_id == ids["drawing"],
                                           OrderEvent.event_type == "STAGE_OVERRIDE").all()
        assert len(moved) == 1 and moved[0].created_by_user_id == actor
        assert moved[0].payload["batch"] == f"advance-{TODAY.isoformat()}" and moved[0].payload["auto_advance"] is True
        assert moved[0].payload["from"] == "DRAWING" and moved[0].payload["to"] == "CONSTRUCTION"
        assert s.get(Order, ids["drawing"]).structured_data["workflow"]["stage"] == "CONSTRUCTION"
    finally:
        s.close()

    code, again = _run(pg_engine, apply=True, environ=env)
    assert code == 0 and again["advanced"] == [] and again["candidates"] == 3   # 보류 · AS · 공장이 하는 중만 남음
    assert again["early_moved"] == [] and again["early_candidates"] == 2          # 앞 단계도 보류 · AS 만 남음
