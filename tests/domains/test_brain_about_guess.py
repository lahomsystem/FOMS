"""③ 질문 카드 — 근거에 ``about:`` 가 없는 옛 카드(``plan:`` 만 있음)도 카드 글에서 관련 지식을 찾아 화면 · 답 저장에 쓴다.

대조군: 근거에 ``about:`` 가 있는 새 카드는 그 지식 그대로(찾지 않는다) · 카드 글에 맞는 지식이 없으면 못 찾아 빈 목록."""

from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.services.brain import question_answer as qa
from foms.services.brain.about_items import guess_keys
from foms.services.brain.apply import apply_change
from foms.services.brain.errors import BrainTargetError
from foms.services.brain.inbox import inbox
from foms.services.brain.proposals import Proposer, propose_create, propose_update
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_object
from tests.support.brain_review_support import review_world
from tests.support.brain_support import NOW, REASON, agent_judge, values

SOON = NOW + datetime.timedelta(minutes=5)
DOOR = "common/door"
OLD = "합성 문짝 받침은 한 줄로 둡니다"


@pytest.fixture(autouse=True)
def _agent_judge():
    with agent_judge():
        yield


@pytest.fixture
def admin(app):
    admin = review_world(db_session)["people"]["admin"]
    door = current_object(db_session, DOOR)
    edit = propose_update(db_session, key=DOOR, base_version=door.version, after={"text": f"합성 안내. {OLD}. 끝."},
                          reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="")
    apply_change(db_session, edit.id, actor=admin, now=NOW)
    db_session.commit()
    return admin


def _card(admin, text, evidence, n=1):
    card = propose_create(db_session, key=f"conflict/lahom-synth-guess-{n}", brand="COMMON", layer="common",
                          item_type="conflict", reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="",
                          values=values(f"합성 엇갈림 {n}", text=text), evidence=evidence)
    db_session.commit()
    return card


def _view(admin, card):
    got = inbox(db_session, viewer_of(admin), now=SOON)["cards"]
    return next(c for c in got if c["main"]["id"] == card.id)["main"]


def test_old_card_without_about_finds_the_knowledge_from_the_quoted_phrase(admin):
    card = _card(admin, f"어긋남 — 회사 지식 「{OLD}」 ↔ 직원 「받침은 두 줄입니다」\n합성 받침은 두 줄입니다.", ["plan:synth#c1"])
    assert guess_keys(db_session, viewer_of(admin), card) == [DOOR]
    about = _view(admin, card)["about"]
    assert [(a["key"], a["guessed"]) for a in about] == [(DOOR, True)]
    assert OLD in about[0]["text"]


def test_card_with_about_keeps_it_and_is_not_guessed(admin):
    card = _card(admin, f"어긋남 — 회사 지식 「{OLD}」", ["plan:synth#c1", f"about:{DOOR}"], n=2)
    about = _view(admin, card)["about"]
    assert [a["key"] for a in about] == [DOOR] and "guessed" not in about[0]


def test_nothing_found_gives_an_empty_list_and_a_plain_error_on_write(admin):
    card = _card(admin, "어긋남 — 회사 지식 「어디에도 없는 합성 구절입니다」", ["plan:synth#c1"], n=3)
    assert guess_keys(db_session, viewer_of(admin), card) == []
    assert _view(admin, card)["about"] == []
    with pytest.raises(BrainTargetError):
        qa.answer_question(db_session, card.id, actor=admin, code="outside_right", text="맞는 말", base_version=1, now=SOON)


def test_typed_text_on_an_old_card_rewrites_the_found_knowledge(admin):
    card = _card(admin, f"어긋남 — 회사 지식 「{OLD}」", ["plan:synth#c1"], n=4)
    door = current_object(db_session, DOOR)
    got = qa.answer_question(db_session, card.id, actor=admin, code="outside_right", text="합성 받침은 두 줄입니다",
                             base_version=door.version, now=SOON)
    db_session.commit()
    assert got["saved"] is True and current_object(db_session, DOOR).text == "합성 받침은 두 줄입니다"
