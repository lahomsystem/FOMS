"""AI 직원이 올린 '단계 넘기기'를 승인할 때도 보류한 주문이면 먼저 묻는다."""

from __future__ import annotations

from db import db_session
from foms.core.clock import now_utc_naive
from foms.persistence.graft.models import ErpActionProposal
from foms.services.ai_staff.registry import SETTINGS_KEY
from foms.services.erp_actions.lifecycle import propose
from foms.services.orders.erp_policy_quests import create_quest_from_template
from models import SystemSetting
from tests.areas.order_hold.moves import WAYS, make
from tests.areas.order_hold.scene import Scene
from tests.support.graft_switches import switches  # noqa: F401


def test_approval_asks_and_can_be_pressed_again(scene: Scene, code: str, switches: None) -> None:  # noqa: F811
    approved = {**create_quest_from_template("MEASURE", "", {}), "status": "COMPLETED", "completed_at": "2026-12-01T10:00:00"}
    make(scene, WAYS[0]._replace(stage="MEASURE"), quests=[approved])
    scene.hold()
    db_session.add(SystemSetting(setting_key=SETTINGS_KEY, setting_value={"ops": {"advance_stage": 1}}))
    row = propose(db_session, action="advance_stage", proposed_by="agent:ops", order=scene.order, params={}, reason="시험",
                  evidence=[], source_kind="sweep", source_ref="1", level=1, now=now_utc_naive())
    db_session.commit()
    number, version = row.id, row.base_version

    def approve(**more: str) -> tuple[int, dict]:
        answer = scene.client.post(f"/api/erp-actions/proposals/{number}/approve", json={"base_version": version, **more})
        return answer.status_code, answer.get_json()

    status, body = approve()
    assert (status, body["code"], body["data"]["next_stage"]) == (409, "HOLD_CONFIRM", "DRAWING"), body
    db_session.expire_all()
    assert (db_session.get(ErpActionProposal, number).status, scene.order.erp_stage_code) == ("open", "MEASURE")
    status, body = approve(hold_choice="keep")
    assert status == 200, body
    assert (scene.order.erp_stage_code, scene.order.status, scene.saved["active"]) == ("DRAWING", "ON_HOLD", True)
