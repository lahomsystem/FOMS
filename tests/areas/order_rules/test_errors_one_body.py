"""규칙 구역의 오류 클래스는 옛것과 새것이 같은 하나다.

스위치는 덩이마다 따로 켠다. 새 규칙이 던진 오류를 옛 라우트가 받는 때가 있고 거꾸로도 있다.
클래스가 두 벌이면 `except` 가 그냥 지나쳐 답이 500 이 된다.
"""

import importlib

import pytest

ERRORS = {
    "revision:mutation": [
        "RevisionError", "RevisionConflictError", "PreconditionRequiredError",
        "IdempotencyKeyExpiredError", "IdempotencyKeyConflictError", "OrderNotFoundError",
    ],
    "order_transition_service:transition_commands": [
        "TransitionError", "UnknownTransitionCommandError", "InvalidTransitionError",
        "StageConflictError", "DrawingGateBlockedError", "ItemsConstructionOpenError",
    ],
    "quest_transition_service:quest_transition": [
        "StandaloneStageAdvanceError", "QuestIncompleteError", "OrderNotFoundError",
    ],
    "items_construction_gate:items_construction_gate": ["ItemsConstructionOpen"],
    "draft_guard:draft_guard": ["DraftNotPromotedError"],
    "assignment:assignment": ["AssignmentError", "AssignmentValidationError", "AssignmentNotActiveError"],
    "construction_note:construction_note": ["NoteInputError"],
    "construction_schedule:construction_schedule": ["ScheduleInputError", "ScheduleConflict"],
}


@pytest.mark.parametrize(("pair", "name"), [(p, n) for p, names in ERRORS.items() for n in names])
def test_the_error_is_one_class(pair, name):
    old, new = pair.split(":")
    old_class = getattr(importlib.import_module(f"foms.services.orders.{old}"), name)
    new_class = getattr(importlib.import_module(f"foms.areas.order_rules.service.{new}"), name)
    assert new_class is old_class


def test_item_identity_error_is_one_class():
    from foms.areas.order_rules.queries.item_identity import ItemIdentityError
    from foms.services.orders import item_identity

    assert ItemIdentityError is item_identity.ItemIdentityError
