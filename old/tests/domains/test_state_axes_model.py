"""다축 상태 read model·legacy alias·projection (STATE-MODEL-00).

순수 read-only 파생이라 DB가 필요 없다 — SimpleNamespace order로 계약을 고정한다.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any, Dict

import pytest

from foms.services.orders.state_axes import (
    AXIS_AS,
    AXIS_DELETE,
    AXIS_HOLD,
    AXIS_LOGISTICS,
    AXIS_MAIN,
    OrderStateAxes,
    classify_status_to_axes,
    is_legacy_display_alias,
    legacy_status_projection,
    read_state_axes,
)
from tests.fixtures.state_axes_projection import PROJECTION_CASES


def _order(**kwargs: Any) -> SimpleNamespace:
    """Order-like fake. 기본값으로 상태 칸 읽기에 필요한 속성을 모두 채운다."""
    base: Dict[str, Any] = {
        "id": kwargs.pop("id", 1),
        "status": None,
        "deleted_at": None,
        "erp_stage_code": None,
        "is_erp_order": False,
        "structured_data": None,
    }
    base.update(kwargs)
    return SimpleNamespace(**base)


# --- 1. 다축 read + projection fixture 계약 --------------------------------------
@pytest.mark.parametrize("case", PROJECTION_CASES, ids=lambda c: c["id"])
def test_projection_fixture_contract(case: Dict[str, Any]) -> None:
    """fixture의 각 case: read_state_axes 축 값 + legacy projection이 계약과 일치."""
    order = _order(**copy.deepcopy(case["order"]))
    axes = read_state_axes(order)
    expected = case["axes"]
    assert axes.main == expected["main"], case["id"]
    assert axes.logistics == expected["logistics"], case["id"]
    assert axes.hold == expected["hold"], case["id"]
    assert axes.as_status == expected["as_status"], case["id"]
    assert axes.deleted == expected["deleted"], case["id"]
    assert axes.construction == expected["construction"], case["id"]
    assert legacy_status_projection(axes) == case["projection"], case["id"]


def test_projection_priority_delete_over_all() -> None:
    """우선순위 DELETED > ON_HOLD > AS > logistics > main."""
    axes = OrderStateAxes(
        main="PRODUCTION",
        logistics="SCHEDULED",
        hold="HELD",
        as_status="IN_PROGRESS",
        deleted="DELETED",
        construction="NONE",
    )
    assert legacy_status_projection(axes) == "DELETED"


def test_projection_priority_hold_over_as_logistics_main() -> None:
    axes = OrderStateAxes("PRODUCTION", "SCHEDULED", "HELD", "IN_PROGRESS", "NONE", "NONE")
    assert legacy_status_projection(axes) == "ON_HOLD"


def test_projection_priority_as_over_logistics_main() -> None:
    axes = OrderStateAxes("PRODUCTION", "SCHEDULED", "NONE", "COMPLETED", "NONE", "NONE")
    assert legacy_status_projection(axes) == "AS_COMPLETED"


# --- 2. legacy alias → canonical mapping ---------------------------------------
@pytest.mark.parametrize(
    "status,axis,value",
    [
        ("MEASURED", AXIS_LOGISTICS, "MEASURED"),
        ("REGIONAL_MEASURED", AXIS_LOGISTICS, "REGIONAL_MEASURED"),
        ("SCHEDULED", AXIS_LOGISTICS, "SCHEDULED"),
        ("SHIPPED_PENDING", AXIS_LOGISTICS, "SHIPPED_PENDING"),
        ("ON_HOLD", AXIS_HOLD, "HELD"),
        ("AS_RECEIVED", AXIS_AS, "RECEIVED"),
        ("AS", AXIS_AS, "IN_PROGRESS"),
        ("AS_COMPLETED", AXIS_AS, "COMPLETED"),
        ("DELETED", AXIS_DELETE, "DELETED"),
        ("PRODUCTION", AXIS_MAIN, "PRODUCTION"),
        ("생산", AXIS_MAIN, "PRODUCTION"),
    ],
)
def test_classify_status_single_axis(status: str, axis: str, value: str) -> None:
    """대표 legacy status는 정확히 1개 canonical 축으로 매핑된다."""
    matches = classify_status_to_axes(status)
    assert matches == [(axis, value)]


def test_classify_unmapped_and_display_alias() -> None:
    assert classify_status_to_axes("BOGUS_XYZ") == []
    assert classify_status_to_axes("") == []
    assert is_legacy_display_alias("HAPPYCALL") is True
    assert is_legacy_display_alias("SHIPMENT") is True
    assert is_legacy_display_alias("MEASURED") is False

