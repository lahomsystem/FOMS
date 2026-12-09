"""은퇴(AI 에게 안 닿는) 항목에는 글 고침 · 연결 더하기 제안을 받지 않는다(2026-12-09 사장님 '안 쓰는 항목 고치기 막기').

합쳐서 은퇴한 항목이면 합친 곳 키를 말에 싣고, 연결 끊기 · 판 되돌리기(되살리기)는 막지 않는다. 합성 항목 · 합성 계정만.
"""

from __future__ import annotations

import pytest

from db import db_session
from foms.services.brain.action_runner import perform
from foms.services.brain.apply import apply_change
from foms.services.brain.errors import BrainRetiredError
from foms.services.brain.proposals import IMPORT_PROPOSER, Proposer, propose_link, propose_retire, propose_rollback, propose_update
from foms.services.brain.store import current_link, current_object
from tests.support.brain_review_support import review_world
from tests.support.brain_support import NOW, REASON, agent_judge, create, link

MERGED = "내용을 cs/tone/polite 에 합침"


@pytest.fixture(autouse=True)
def _agent_judge():
    with agent_judge():
        yield


@pytest.fixture
def world(app):
    who = review_world(db_session)
    admin = who["people"]["admin"]
    create(db_session, admin, "obs/case/a", item_type="case", layer="cs", name="합성 사례", confidence="observed")
    link(db_session, admin, "evidence_of", "obs/case/a", "cs/lesson/photo")
    db_session.commit()
    return who


def _retire(admin, key, reason):
    made = propose_retire(db_session, key=key, base_version=current_object(db_session, key).version, reason=reason,
                          proposer=Proposer.user(admin.id), now=NOW)
    apply_change(db_session, made.id, actor=admin, now=NOW)
    return current_object(db_session, key)


def _edit(admin, key, version):
    return perform(db_session, "propose_edit", actor=admin, now=NOW,
                   body={"key": key, "base_version": version, "after": {"text": "새 글"}, "reason": "고침"})


def test_retired_item_edit_is_refused_with_merge_target(world):
    admin = world["people"]["admin"]
    row = _retire(admin, "cs/lesson/photo", MERGED)
    with pytest.raises(BrainRetiredError) as raised:
        _edit(admin, "cs/lesson/photo", row.version)
    assert raised.value.merged_into == "cs/tone/polite"
    assert raised.value.merged_name == "부드러운 말투"  # 화면에는 키가 아니라 이름을 보인다
    assert raised.value.screen_message == ("이 지식은 '부드러운 말투' 지식에 합쳐져 지금은 쓰지 않습니다. "
                                           "합친 지식을 고쳐 주세요.")


def test_retired_item_edit_without_merge_target_gets_plain_message(world):
    admin = world["people"]["admin"]
    row = _retire(admin, "cs/lesson/photo", REASON)
    with pytest.raises(BrainRetiredError) as raised:
        _edit(admin, "cs/lesson/photo", row.version)
    assert raised.value.merged_into is None
    assert raised.value.screen_message == "이 지식은 지금 쓰지 않아서 고칠 수 없습니다."


def test_link_add_with_retired_end_is_refused_but_remove_and_revive_are_not(world):
    admin = world["people"]["admin"]
    row = _retire(admin, "cs/lesson/photo", MERGED)
    create(db_session, admin, "obs/case/b", item_type="case", layer="cs", name="합성 사례 둘", confidence="observed")
    who = Proposer.user(admin.id)
    with pytest.raises(BrainRetiredError):  # 끝이 은퇴
        propose_link(db_session, op="link_add", kind="evidence_of", from_key="obs/case/b", to_key="cs/lesson/photo",
                     reason=REASON, proposer=who, now=NOW)
    old = current_link(db_session, "evidence_of", "obs/case/a", "cs/lesson/photo")
    assert old is not None  # 대조군: 은퇴 끝에 붙은 옛 연결은 그대로 있고
    cut = propose_link(db_session, op="link_remove", kind="evidence_of", from_key="obs/case/a",
                       to_key="cs/lesson/photo", reason=REASON, proposer=who, base_version=old.version, now=NOW)
    assert cut.status == "open"  # 끊기는 된다
    revive = propose_rollback(db_session, key="cs/lesson/photo", to_version=1, reason=REASON, proposer=who, now=NOW)
    assert revive.status == "open" and revive.base_version == row.version  # 되살리기(판 되돌리기)도 된다


def test_link_add_from_retired_start_is_refused(world):
    admin = world["people"]["admin"]
    _retire(admin, "obs/case/a", MERGED)
    with pytest.raises(BrainRetiredError):
        propose_link(db_session, op="link_add", kind="evidence_of", from_key="obs/case/a", to_key="cs/lesson/hidden",
                     reason=REASON, proposer=Proposer.user(admin.id), now=NOW)


def test_plan_runner_link_add_to_retired_end_is_refused_too(world):
    """계획 실행기(import 이름)도 은퇴 항목에 연결을 더하지 못한다(12-09 — 합쳐진 항목에 붙은 연결이 남던 일)."""
    admin = world["people"]["admin"]
    _retire(admin, "obs/case/a", MERGED)
    with pytest.raises(BrainRetiredError):
        propose_link(db_session, op="link_add", kind="evidence_of", from_key="obs/case/a", to_key="cs/lesson/hidden",
                     reason=REASON, proposer=IMPORT_PROPOSER, now=NOW)


def test_live_item_edit_still_works(world):
    admin = world["people"]["admin"]
    _a, out = _edit(admin, "cs/lesson/photo", 1)
    assert out["message"] == "승인 대기에 등록했습니다."
    live = propose_update(db_session, key="cs/tone/polite", base_version=1, after={"text": "더 부드럽게"},
                          reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="")
    assert live.status == "open"


def test_screen_reply_carries_the_merge_message(app):
    from foms.api.brain_review import _error_reply
    with app.test_request_context():
        reply, status = _error_reply(BrainRetiredError("cs/lesson/photo", "cs/tone/polite"))
    body = reply.get_json()
    assert status == 409 and body["success"] is False and body["data"]["code"] == "BRAIN_RETIRED"
    assert "cs/tone/polite 지식에 합쳐져" in body["error"]  # 이름을 모르면 키
