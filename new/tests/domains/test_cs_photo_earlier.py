"""같은 상담에서 앞서 받은 사진(7일 안)을 두뇌 사진 칸에 '앞서 받은' 표시로 싣기(사장님 2026-12-07 '최근 7일 사진까지 보여 주기').

3137 에 평면도 · 3139 에 "슬라이딩 가능?" 꼴 — 실제 초안 길(:func:`.photo_step.read_photos`)과 주간 시험 길
(:func:`.photo_step.stored_photos`) 둘 다. 합성 글 · 합성 그림 읽기 줄만(모델 0번).
"""

from __future__ import annotations

import datetime

from db import db_session
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.brain_photos import EARLIER_LABEL, photo_block
from foms.services.cs_agent.photo_step import MAX_FILES, stored_photos
from models import CsAgentImageRead, CsAgentTurn
from tests.domains.test_cs_drafting import channel, customer  # noqa: F401 — channel 은 fixture
from tests.domains.test_cs_image_flow import chan, drafted  # noqa: F401 — chan 은 fixture
from tests.domains.test_cs_photo_cases import read_row
from tests.domains.test_cs_photo_draft import ASK  # noqa: F401
from tests.domains.test_cs_photo_read import photo, with_photos  # noqa: F401
from tests.support.cs_agent_fakes import FakeAnthropic, keys  # noqa: F401 — fixture
from tests.support.cs_image_support import image_switch

CHAT = "uc-earlier"
PLAN = "합성 평면도 — 방 둘 · 안방 붙박이장 자리 표시"
NOW_NAIVE = datetime.datetime(2026, 12, 7, 3, 0)


def _turn(n, *, answered, created=NOW_NAIVE, chat=CHAT):
    row = CsAgentTurn(brand="LAHOM", chat_id=chat, last_user_message_id=f"m-e-{n}", state="posted",
                      staff_reply_masked="합성 직원 답" if answered else None, outcome="as_is" if answered else None,
                      created_at=created)
    db_session.add(row)
    db_session.commit()
    return row.id


def _read(turn_id, *, days_old=0, summary=PLAN, kind="floor_plan", seq=0):
    read_row(turn_id, chat=CHAT, summary=summary, about="", kind=kind, seq=seq)
    db_session.query(CsAgentImageRead).order_by(CsAgentImageRead.id.desc()).first().created_at = (
        NOW_NAIVE - datetime.timedelta(days=days_old))
    db_session.commit()


def _cfg():
    return st.read_settings(db_session)


def test_3137_plan_shows_as_earlier_in_3139_where_no_photo_came(app):
    image_switch("draft")
    plan_turn = _turn(3137, answered=True)
    _read(plan_turn)
    this_turn = _turn(3139, answered=False)
    got = stored_photos(db_session, this_turn, _cfg(), chat_id=CHAT)
    assert [(e.number, e.earlier, e.kind) for e in got] == [(1, True, "floor_plan")]
    text = "\n".join(photo_block(got))
    assert f"사진 1({EARLIER_LABEL} · 평면도 · 확신 보통):" in text and PLAN in text


def test_eight_day_old_and_later_turn_photos_are_left_out_and_this_turn_comes_last(app):
    image_switch("draft")
    old, recent = _turn(1, answered=True), _turn(2, answered=True)
    this_turn = _turn(3, answered=False)
    later = _turn(4, answered=False)
    _read(old, days_old=8, summary="합성 여드레 전 사진", seq=1)
    _read(recent, days_old=6, summary="합성 엿새 전 사진", seq=2)
    _read(this_turn, summary="합성 이번 사진", seq=3)
    _read(later, summary="합성 뒤 차례 사진", seq=4)  # 이 차례보다 뒤 — 답이 샌다
    got = stored_photos(db_session, this_turn, _cfg(), chat_id=CHAT)
    assert [(e.number, e.earlier, e.text) for e in got] == [(1, True, "합성 엿새 전 사진"), (2, False, "합성 이번 사진")]


def test_cap_keeps_this_turn_photos_and_drops_the_oldest_earlier_ones(app):
    image_switch("draft")
    first = _turn(1, answered=True)
    this_turn = _turn(2, answered=False)
    for i in range(MAX_FILES):
        _read(first, summary=f"합성 앞 사진 {i}", seq=i)
    for i in range(3):
        _read(this_turn, summary=f"합성 이번 사진 {i}", seq=100 + i)
    got = stored_photos(db_session, this_turn, _cfg(), chat_id=CHAT)
    assert len(got) == MAX_FILES and [e.number for e in got] == list(range(1, MAX_FILES + 1))
    assert [e.text for e in got[-3:]] == [f"합성 이번 사진 {i}" for i in range(3)] and not any(e.earlier for e in got[-3:])
    assert [e.text for e in got[:2]] == ["합성 앞 사진 3", "합성 앞 사진 4"]  # 가장 오래된 앞 사진 셋이 빠짐


def test_live_draft_turn_without_new_photo_carries_the_earlier_plan(chan):  # noqa: F811
    image_switch("draft", quote_calc_enabled=False)
    prior = _turn(1, answered=True, chat="uc-1", created=datetime.datetime.now(datetime.UTC).replace(tzinfo=None) - datetime.timedelta(days=1))
    read_row(prior, chat="uc-1", summary=PLAN, about="", kind="floor_plan")
    customer(chan, "uc-1", text="슬라이딩 가능한가요")
    brain_fn, _, _ = drafted(chan, FakeAnthropic(with_photos(photo(0))))
    (request,) = brain_fn.requests
    assert [(e.earlier, e.kind, e.text) for e in request.photos] == [(True, "floor_plan", PLAN)]
