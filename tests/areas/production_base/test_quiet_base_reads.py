"""생산 바탕에서 주문을 건너뛰거나 읽기만 하는 드문 갈래를 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.areas.production_base.service import production_change as new_change
from foms.areas.production_base.service import production_change_alerts as new_alerts
from foms.areas.production_base.service import production_dashboard_display as new_display
from foms.areas.production_base.service import production_home_read_model as new_home
from foms.areas.production_base.service import production_sheet_view as new_sheet
from foms.services import production_change_alerts as old_alerts
from foms.services import production_dashboard_display as old_display
from foms.services import production_home_read_model as old_home
from foms.services import production_sheet_view as old_sheet
from foms.services.notifications import production_change as old_change
from models import Order, User
from tests.support.production_part_claim_seed import make_order, make_user, patch_sd

TODAY = datetime.date(2027, 3, 10)


@pytest.mark.parametrize("erp, stage", [(False, "PRODUCTION"), (True, "MEASURE"), (True, None)])
def test_change_outside_production_sends_nothing_like_old_code(erp: bool, stage: str | None) -> None:
    order = SimpleNamespace(id=1, is_erp_order=erp, erp_stage_code=stage)
    answers = [module.apply_production_change_alert(None, order, "item_cancelled", "붙박이장", actor_user_id=1, actor_name="홍길동")
               for module in (old_change, new_change)]
    assert answers[1] == answers[0] == ([], False)


def test_order_before_production_has_no_entry_time_like_old_code() -> None:
    order = SimpleNamespace(erp_stage_code="CONFIRM")
    assert new_alerts._production_entry_floor(order, []) is old_alerts._production_entry_floor(order, []) is None


def test_unsaved_order_is_skipped_while_collecting_changes_like_old_code(app) -> None:
    order = db_session.get(Order, make_order(1).id)
    orders = [SimpleNamespace(id=None), order]
    answers = [module.collect_production_change_alerts(db_session, orders, None) for module in (old_alerts, new_alerts)]
    assert answers[1] == answers[0]
    assert None not in answers[1]


@pytest.mark.parametrize("status", ["", "AS", "MEASURE"])
def test_home_rows_skip_orders_outside_production_like_old_code(status: str, app) -> None:
    order = SimpleNamespace(id=1, structured_data={}, status=status, is_erp_order=True, erp_stage_code=status or None,
                            original_status=None)
    answers = [module.build_production_home_enriched_rows([order]) for module in (old_display, new_display)]
    assert answers[1] == answers[0] == []


def test_home_rows_only_helper_returns_same_rows_as_old_code(app) -> None:
    seed = make_order(2)
    user = db_session.get(User, make_user("김철수", lead=True).id)
    answers = [module.build_production_home_rows(db_session, user, today=TODAY) for module in (old_home, new_home)]
    assert [row["id"] for row in answers[1]] == [row["id"] for row in answers[0]] == [seed.id]
    assert {key: answers[1][0][key] for key in answers[0][0]} == answers[0][0]


def test_sheet_of_picked_rework_counts_cards_like_old_code(app) -> None:
    seed = make_order(2)
    patch_sd(seed.id, rework={"active": True, "keys": [seed.keys[0]]})
    order = db_session.get(Order, seed.id)
    user = db_session.get(User, make_user("김철수", lead=True).id)
    answers: list[dict[str, Any]] = [module.build_production_sheet_view(db_session, order, user, full=True, today=TODAY)
                                     for module in (old_sheet, new_sheet)]
    for key in ("uses_cards", "complete_why", "steps_locked", "can_revert", "can_finish", "steps_all_done", "rework_pick"):
        assert answers[1][key] == answers[0][key], key
    assert answers[1]["uses_cards"] is True and answers[1]["complete_why"]
