"""협력사 알림 · 실측 할 일 승인이 옛 코드와 새 코드에서 같게 도는지 본다. 알림 보내기는 가짜다."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from db import db_session
from foms.areas.partner_portal.service import drawing_confirm as new_confirm
from foms.areas.partner_portal.service import drawing_request as new_request
from foms.areas.partner_portal.service import notify as new_notify
from foms.areas.partner_portal.service import quest_approval as new_quest
from foms.services.partners import drawing_confirm as old_confirm
from foms.services.partners import drawing_request as old_request
from foms.services.partners import notify as old_notify
from models import Order, User
from tests.areas.partner_portal.routes_kit import boom, order_of
from tests.security.partner_fixtures import world  # noqa: F401
from tests.support.naver_twin import DB, Twin, same_answer

_PUSH = "foms.services.notifications.push_sender:enqueue_push_for_notification"
_FAN = "foms.services.notifications.recipients:fan_out_new_notification"


def _order(app: Any, world: dict, state: str = "sent") -> Order:
    order_id = order_of(app, world, state)
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _with_doc(order: Order, **changes: Any) -> None:
    sd = copy.deepcopy(order.structured_data or {})
    sd.update(changes)
    order.structured_data = sd
    db_session.commit()


def _pair(name: str) -> tuple[Any, Any]:
    return getattr(old_notify, name), getattr(new_notify, name)


BROKEN = {"ok": None, "create": _FAN, "enqueue": _PUSH}


@pytest.mark.parametrize("case", sorted(BROKEN))
def test_notify_staff(app, world, case):
    order = _order(app, world)
    twin = Twin(db_session, app)
    if BROKEN[case]:
        twin.swap(BROKEN[case], boom(RuntimeError("끊김")))
    seen = twin.same(_pair("notify_partner_staff"), DB, order, "PARTNER_DRAWING_READY")
    assert (seen.result == 0) is (case == "create")


HOOKS = ("notify_partner_drawing_ready", "notify_partner_as_visit", "notify_partner_construction_done",
         "notify_partner_construction_undone")


@pytest.mark.parametrize("name", HOOKS)
@pytest.mark.parametrize("who", ["partner", "ours", "none", "odd_doc"])
def test_notify_after_commit(app, world, name, who):
    order = _order(app, world)
    if who == "ours":
        order.partner_org_id = None
        db_session.commit()
    if who == "odd_doc":
        _with_doc(order, schedule={"as_visit": "x"}, drawing_status="PENDING")
    given = None if who == "none" else order
    Twin(db_session, app).same(_pair(name), DB, given)


def test_notify_when_deciding_fails(app, world):
    order = _order(app, world, "confirm")
    twin = Twin(db_session, app)
    twin.swap("foms.services.auth.partner_scope:partner_drawing_status", boom(RuntimeError("끊김")))
    seen = twin.same(_pair("notify_partner_drawing_ready"), DB, order)
    assert seen.result == 0


@pytest.mark.parametrize("stage_code", ["MEASURE", "COMPLETED", "없는 단계"])
def test_approve_stage_quest(app, world, stage_code):
    user = db_session.get(User, world["partner_a"])
    answers = []
    for new_side in (False, True):
        def run(doc: dict, now: Any) -> dict:
            if new_side:
                new_quest.approve_stage_quest(doc, stage_code, user, now)
            else:
                old_request._approve_measure_quest(doc, stage_code, f"{user.name} (협력사)", user.id, now)
            return doc
        answers.append(run)
    import datetime

    same_answer((answers[0], answers[1]), {"quests": []}, datetime.datetime(2026, 9, 1, 12, 0))
    assert new_request.approve_stage_quest is new_quest.approve_stage_quest


@pytest.mark.parametrize("found", [False, True], ids=["틀이 없음", "틀로 만듦"])
def test_confirm_when_the_step_is_missing(app, world, found):
    """주문에 도면 확인 할 일이 없으면 틀로 만들고, 틀도 없으면 확인했다고 하지 않는다."""
    order = _order(app, world, "confirm")
    _with_doc(order, quests=[])
    twin = Twin(db_session, app)
    if not found:
        twin.swap("foms.services.erp_policy:create_quest_from_template", lambda *_a, **_k: None)

    def approve(module: Any) -> Any:
        def run(db: Any, order_id: int) -> Any:
            user = db.get(User, world["partner_a"])
            return module.approve_partner_drawing(db, user, order_id).id
        return run

    twin.same((approve(old_confirm), approve(new_confirm)), DB, order.id,
              error=None if found else "PartnerConfirmError")
