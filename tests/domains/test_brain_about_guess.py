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


TITLES = ["배송 · 시공 기간", "몸통 폭", "주말 시공", "무몰딩 천고", "예약 기준 답"]
REAL_CARDS = [
    ("배송 · 시공 기간: 스토어 상세 '2주 이내(지방 더 김)'와 '실측 뒤 영업일 5~7일'(D84 ③) — 기준 단계가 다르다.", "배송 · 시공 기간"),
    ("몸통 폭 규격: 매크로 목록 · 상품 상세 목록 · 리폼 결정 '1150 최대'가 서로 다르다(새 4).", "몸통 폭"),
    ("주말 시공: 승인 '토 가능 · 일 · 공휴일 불가'와 매크로 '주말도 가능' · 상품 상세 '토 · 일 · 공휴일도(이웃 동의)'.", "주말 시공"),
    ("무몰딩 천고 한도를 네 항목이 글로 되풀이한다 — 새 규격 항목 하나를 정본으로 두고 가리킨다.", "무몰딩 천고"),
    ("예약 기준 답이 정본 값(예약금 · 계좌 · 실측 시간 · 시공 요일)을 글로 박았다.", "예약 기준 답"),
]


def _items(admin):
    from foms.services.brain.proposals import propose_create as pc
    for n, title in enumerate(TITLES):
        change = pc(db_session, key=f"common/synth-guess-title-{n}", brand="COMMON", layer="common", item_type="spec",
                    reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="",
                    values=values(title, text=f"합성 안내 {n} 입니다. 지금 값을 적어 둔 글입니다."))
        apply_change(db_session, change.id, actor=admin, now=NOW)
    db_session.commit()


@pytest.mark.parametrize("text,title", REAL_CARDS)
def test_real_card_title_shapes_find_the_item_by_name(admin, text, title):
    _items(admin)
    card = _card(admin, text, ["plan:synth#c1"], n=10 + REAL_CARDS.index((text, title)))
    keys = guess_keys(db_session, viewer_of(admin), card)
    names = [current_object(db_session, k).name for k in keys]
    assert title in names


def test_generic_words_find_weaker_matches_and_unrelated_card_finds_none(admin):
    _items(admin)
    card = _card(admin, "기준 답은 '실측 후 현장에서 시공일 협의'만 말하고 정책은 확답 가능.", ["plan:synth#c1"], n=30)
    names = [current_object(db_session, k).name for k in guess_keys(db_session, viewer_of(admin), card)]
    assert "예약 기준 답" in names
    other = _card(admin, "전혀 다른 말입니다 가나다라마바사.", ["plan:synth#c1"], n=31)
    assert guess_keys(db_session, viewer_of(admin), other) == []
