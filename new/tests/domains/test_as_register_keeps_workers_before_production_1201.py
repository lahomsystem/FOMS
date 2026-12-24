"""만들기 전 주문은 AS 를 접수해도 시공자 칸을 안 비운다(사장님 2026-12-01 답 121 "만들기 전 주문은 시공자 유지").

도면 · 고객컨펌 단계 주문 = 생산 · 시공 단계와 같은 규칙(남은 시공일의 시공자라 그대로). 대조군: 완료 · CS 단계(시공이
끝난 주문)는 지금처럼 비우고 원장에 "시공 인원 → 비움" 이 남는다. 접수 · 실측 단계는 결정 밖이라 지금 동작(비움)
그대로다. 접수 도우미는 ``test_as_cancel.py`` 것. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.orders.as_cycle_service import WORKERS_KEPT_ON_REGISTER_STAGE_CODES, clears_workers_on_register
from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE
from foms.services.orders.schedule_row_kind import MAIN_FLOW_OPEN_STAGE_CODES, SHIPMENT_OPEN_STAGE_CODES
from models import OrderFieldChange
from tests.domains.test_as_cancel import _cancel, _login, _order, _register, _reload

WORKERS = {"construction_workers": ["가짜기사"]}


@pytest.mark.parametrize(("stage", "expected"), [
    ("DRAWING", False), ("도면", False), ("CONFIRM", False), ("고객컨펌", False),  # 만들기 전 — 이번에 바뀜(안 비움)
    ("PRODUCTION", False), ("생산", False), ("CONSTRUCTION", False), ("시공", False),  # 지금 그대로(안 비움)
    ("CS", True), ("COMPLETED", True), (None, True),  # 대조군: 시공이 끝난 주문은 지금처럼 비운다
    ("RECEIVED", True), ("주문접수", True), ("MEASURE", True), ("실측", True),  # 결정 밖 — 지금 동작(비움) 그대로
])
def test_clears_workers_only_after_the_main_flow(stage, expected) -> None:
    assert clears_workers_on_register(SimpleNamespace(erp_stage_code=stage), dict(WORKERS)) is expected
    assert clears_workers_on_register(SimpleNamespace(erp_stage_code=stage), {"construction_workers": []}) is False


def test_kept_stages_are_before_production_plus_open_main_flow() -> None:
    """지키는 단계 = 도면 · 고객컨펌 + 생산 · 시공(출고 날짜 단추가 세는 묶음과 같은 값). 시공 탭 줄 종류 묶음은 그대로."""
    assert set(WORKERS_KEPT_ON_REGISTER_STAGE_CODES) == set(SHIPMENT_OPEN_STAGE_CODES)
    assert {STAGE_NAME_TO_CODE["도면"], STAGE_NAME_TO_CODE["고객컨펌"]} <= set(WORKERS_KEPT_ON_REGISTER_STAGE_CODES)
    assert "DRAWING" not in MAIN_FLOW_OPEN_STAGE_CODES and "CONFIRM" not in MAIN_FLOW_OPEN_STAGE_CODES


def _worker_ledger(order_id: int) -> list[OrderFieldChange]:
    return (db_session.query(OrderFieldChange)
            .filter(OrderFieldChange.order_id == order_id, OrderFieldChange.path.like("shipment.construction_workers%"))
            .all())


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM"])
def test_register_on_order_before_production_keeps_workers(client, stage) -> None:
    """접수 API(주문 화면 · AS 화면 · 시공 화면이 같이 쓰는 길) — 칸 · 응답 · 원장 · 되돌릴 값 모두 그대로."""
    _login(client)
    oid = _order(stage=stage)
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 문짝 처짐"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert resp.get_json()["construction_workers"] == ["가짜기사"]  # 주문 화면이 이 값을 칸에 다시 넣는다
    saved = _reload(oid)
    assert saved.status == "AS_RECEIVED" and saved.erp_stage_code == stage
    assert saved.structured_data["shipment"]["construction_workers"] == ["가짜기사"]
    assert "construction_workers" not in saved.structured_data["as_lifecycle"]["cycles"][0]["pre_register"]
    assert _worker_ledger(oid) == []
    # 접수 취소도 시공자 칸을 건드리지 않는다(되돌릴 값이 없다).
    assert _cancel(client, oid).status_code == 200
    assert _reload(oid).structured_data["shipment"]["construction_workers"] == ["가짜기사"]


def test_register_after_the_main_flow_still_clears_workers(client) -> None:
    """대조군: CS(시공 끝) 주문은 지금처럼 비우고, 원장에 남고, 취소하면 되돌아온다."""
    _login(client)
    oid = _order(stage="CS")
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 문짝 처짐"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert resp.get_json()["construction_workers"] == []
    assert _reload(oid).structured_data["shipment"]["construction_workers"] == []
    assert _worker_ledger(oid), "원장에 시공 인원 비움이 남아야 한다"
    assert _cancel(client, oid).status_code == 200
    assert _reload(oid).structured_data["shipment"]["construction_workers"] == ["가짜기사"]


def test_measure_stage_is_unchanged_by_this_decision(client) -> None:
    """결정 밖(실측 단계) — 지금처럼 비운다. 바꾸려면 사장님께 따로 여쭌다."""
    _login(client)
    oid = _order(stage="MEASURE")
    _register(client, oid)
    assert _reload(oid).structured_data["shipment"]["construction_workers"] == []
