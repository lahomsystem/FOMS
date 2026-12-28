"""PC AS 목록 — 미결 뒤 다시 잡지 않은 건은 방문일 칸이 '날짜 미정'(폰과 같은 규칙)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from tests.support.as_board_paths import apply_as_dashboard_row_display_fields, patch_target


_VISIT = "2026-12-10"


def _row(as_log: list[dict], visit: str = _VISIT) -> SimpleNamespace:
    sd = {"schedule": {"as_visit": {"date": visit}}, "shipment": {"as_log": as_log}}
    return SimpleNamespace(
        id=1, structured_data=sd, status="CONSTRUCTION", as_visit_date=visit, as_received_date="2026-12-01",
        as_completed_date=None, as_pending=False,
    )


def _processed(row: SimpleNamespace) -> SimpleNamespace:
    """행 가공을 돌린다 — 쿼리가 필요한 도우미는 가짜로 막는다."""
    db = MagicMock()
    with patch.object(*patch_target("apply_erp_display_fields_to_orders")), \
            patch.object(*patch_target("batch_resolve_as_thumbnail_urls"), return_value={}), \
            patch.object(*patch_target("apply_schedule_link_drift_fields"), return_value={}), \
            patch.object(*patch_target("apply_sales_delivery_display_fields"), return_value={}):
        apply_as_dashboard_row_display_fields([row], db, mobile_v2_active=False)
    return row


def _verdict() -> dict:
    return {"id": "v1", "type": "verdict", "verdict": "unresolved", "round": 1,
            "ts": "2026-12-12T01:00:00", "text": "다시 가야 함"}


def test_unresolved_without_new_date_shows_undated() -> None:
    row = _processed(_row([_verdict()]))
    assert row.as_visit_date is None
    assert row.as_visit_dday is None


def test_unresolved_then_new_date_keeps_it() -> None:
    again = {"id": "s1", "type": "system", "text": "방문일 확정: 2026-12-20", "ts": "2026-12-13T01:00:00"}
    row = _processed(_row([_verdict(), again], visit="2026-12-20"))
    assert row.as_visit_date == "2026-12-20"


def test_no_verdict_keeps_visit_date() -> None:
    assert _processed(_row([])).as_visit_date == _VISIT
