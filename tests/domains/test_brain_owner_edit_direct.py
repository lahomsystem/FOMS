"""사장님이 지식 카드에서 글을 고쳐 저장하면 바로 반영된다(2026-12-08 사장님) — 직원 저장은 승인 대기, 판 충돌은 거절."""

from __future__ import annotations

import datetime
import pathlib
import re

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.action_runner import perform
from foms.services.brain.constants import DIRECT_ACTION
from foms.services.brain.errors import BrainConflictError
from foms.services.brain.metrics import decision_metrics
from foms.services.brain.store import current_object
from tests.support.brain_review_support import review_world
from tests.support.brain_support import NOW, agent_judge

LATER = NOW + datetime.timedelta(minutes=5)


@pytest.fixture(autouse=True)
def _agent_judge():
    with agent_judge():
        yield


@pytest.fixture
def world(app):
    return review_world(db_session)


def _body(version=1, **extra):
    return {"key": "cs/tone/polite", "base_version": version, "after": {"text": "더 부드럽게"}, "reason": "고침", **extra}


def test_owner_save_applies_at_once_and_keeps_the_record(world):
    _a, out = perform(db_session, "propose_edit", actor=world["people"]["admin"], now=NOW, body=_body(direct=True))
    assert out["applied"] is True and out["message"] == "저장했습니다." and out["version"] == 2
    assert current_object(db_session, "cs/tone/polite").text == "더 부드럽게"
    row = db_session.get(BrainChange, out["change_id"])
    assert row.status == "applied" and row.decided_by == world["people"]["admin"].id
    assert row.fields["text"]["before"] != "더 부드럽게" and row.fields["text"]["after"] == "더 부드럽게"  # 전 · 후가 남는다
    assert row.proposed_by.startswith("user") and row.decided_action == DIRECT_ACTION


def test_staff_save_stays_pending_even_with_direct_flag(world):
    cs = world["people"]["cs_mgr"]
    _a, out = perform(db_session, "propose_edit", actor=cs, now=NOW, body=_body(direct=True))
    assert "applied" not in out and out["message"] == "승인 대기에 등록했습니다."
    assert db_session.get(BrainChange, out["change_id"]).status == "open"
    assert current_object(db_session, "cs/tone/polite").version == 1


def test_owner_save_without_direct_flag_still_waits(world):
    _a, out = perform(db_session, "propose_edit", actor=world["people"]["admin"], now=NOW, body=_body())
    assert "applied" not in out and current_object(db_session, "cs/tone/polite").version == 1


def test_owner_save_on_an_old_version_is_refused_and_leaves_nothing(world):
    count = lambda: len(db_session.execute(select(BrainChange.id)).all())  # noqa: E731
    before = count()
    with pytest.raises(BrainConflictError):
        perform(db_session, "propose_edit", actor=world["people"]["admin"], now=NOW, body=_body(version=9, direct=True))
    assert count() == before and current_object(db_session, "cs/tone/polite").version == 1


LEAKY = "운임 010-1234-5678 기준 99999원"


def _shipping(world, text=LEAKY, **extra):
    body = {"key": "common/shipping", "base_version": 1, "after": {"text": text}, "reason": "고침", "direct": True, **extra}
    return perform(db_session, "propose_edit", actor=world["people"]["admin"], now=NOW, body=body)[1]


def _change_count():
    return len(db_session.execute(select(BrainChange.id)).all())


def test_gate_failure_is_not_applied_and_says_why_in_owner_words(world):
    before_text, before_count = current_object(db_session, "common/shipping").text, _change_count()
    out = _shipping(world)
    assert out["applied"] is False and out["ask"] == "direct_gate" and "그래도 저장" in out["message"]
    assert "전화번호나 주소처럼 개인정보로 보이는 글이 있습니다." in out["warnings"]
    assert "이 숫자가 어디서 왔는지 회사 지식에서 찾지 못했습니다." in out["warnings"]
    cur = current_object(db_session, "common/shipping")
    assert cur.text == before_text and cur.version == 1 and _change_count() == before_count  # 제안 줄도 남기지 않는다


def test_gate_failure_is_applied_after_ack_and_is_marked_direct(world):
    out = _shipping(world, ack=True)
    assert out["applied"] is True and out["version"] == 2
    assert current_object(db_session, "common/shipping").text == LEAKY
    row = db_session.get(BrainChange, out["change_id"])
    assert row.status == "applied" and row.action == DIRECT_ACTION and row.decided_action == DIRECT_ACTION


def test_grade_b_item_saves_directly_when_no_gate_trips(world):
    out = _shipping(world, text="운임은 기사님과 따로 정합니다")
    assert out["applied"] is True and current_object(db_session, "common/shipping").text == "운임은 기사님과 따로 정합니다"
    assert db_session.get(BrainChange, out["change_id"]).grade == "B"


def test_direct_save_is_not_counted_as_an_approval_decision(world):
    before = decision_metrics(db_session, now=LATER)
    perform(db_session, "propose_edit", actor=world["people"]["admin"], now=NOW, body=_body(direct=True))
    after = decision_metrics(db_session, now=LATER)
    assert after["decisions"]["apply"] == before["decisions"]["apply"]
    assert after["decisions"]["proposal_age"] == before["decisions"]["proposal_age"] and after["by_bin"] == before["by_bin"]


def test_submit_button_says_save_only_for_text_edits():
    root = pathlib.Path(__file__).resolve().parents[2]
    form = (root / "templates/brain/ds/partials/item_form.html").read_text(encoding="utf-8")
    assert "data-save-label=\"{{ '저장' if is_admin else '승인 요청' }}\"" in form
    js = (root / "static/js/brain/brain-item-actions.js").read_text(encoding="utf-8")
    assert re.search(r"action === 'propose_edit' \? saveLabel : '승인 요청'", js) and "'그래도 저장'" in js
    assert "body.ack = true" in js
