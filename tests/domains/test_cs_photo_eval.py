"""주간 시험에 사진 설명 싣기 — 초안 요청 · 판정 재료(사장님 2026-12-06 "시험에도 사진 설명 싣기", "채점 AI 에게도 보여 주기").

운영이 저장해 둔 사진 읽기(``cs_agent_image_reads``)만 꺼내 싣고 사진 읽기 모델은 부르지 않는다. 합성 글 · 가짜 모델만.
"""

from __future__ import annotations

import json

import pytest

from db import db_session
from foms.services.ai_staff import evals, evals_meaning
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.brain_photos import PHOTOS_HEAD
from foms.services.cs_agent.photo_step import stored_photos
from models import CsAgentTurn
from tests.domains import test_ai_staff_evals as ev
from tests.domains.test_ai_staff_evals import world  # noqa: F401 — fixture
from tests.domains.test_cs_photo_cases import read_row
from tests.support.cs_image_support import image_switch

MAIN = "합성 질문 다름"  # 판정자를 거치는 문제(가짜 두뇌 답이 어긋남)
CHAT = "ev-chat-2"
NEAR, FAR, OWN = "합성 앞차례 사진 설명", "합성 답 앞 사진 설명", "합성 이번 사진 설명"


def _before(n, *, answered):
    """같은 상담의 앞 차례(직원 답이 붙었거나 아직 안 붙음)."""
    row = CsAgentTurn(brand="LAHOM", chat_id=CHAT, last_user_message_id=f"ev-b-{n}", state="posted",
                      staff_reply_masked="합성 직원 답 앞" if answered else None, outcome="as_is" if answered else None)
    db_session.add(row)
    db_session.commit()
    return row.id


def _world(*, with_photos=True):
    """앞 차례 둘(직원 답 붙음 → 안 붙음) + 시험 차례 하나. 사진은 세 차례에 한 장씩."""
    far, near = _before(1, answered=True), _before(2, answered=False)
    main = ev._turn(2, MAIN, held_out=True, reply="합성 직원 답 둘입니다")
    assert far < near < main
    if with_photos:
        for turn_id, text in ((far, FAR), (near, NEAR), (main, OWN)):
            read_row(turn_id, chat=CHAT, summary=text, about="")
    ev._settings(past=1, risk=0)
    return main


def _run():
    client = ev.FakeClient()
    assert ev._run(client)["status"] == evals.DONE
    drafts = [c for c in client.calls if c not in client.judge_calls and c not in client.cause_calls]
    return client, json.dumps(drafts[0]["messages"], ensure_ascii=False), drafts


def test_draft_gets_photo_block_with_earlier_turns_and_marks_the_ones_before_the_staff_reply(world):  # noqa: F811
    image_switch("draft")
    _world()
    client, text, drafts = _run()
    assert PHOTOS_HEAD in text and OWN in text and NEAR in text  # 같은 상담 앞 차례 사진도 싣는다
    assert FAR in text and "앞서 받은" in text  # 직원 답 앞 사진도 7일 안이면 '앞서 받은 사진'(12-07 결정)
    assert ev._results()[0]["photo_cases"] == 1
    assert len(drafts) == 1  # 사진 읽기 모델 호출 0번(초안 하나 말고 다른 두뇌 호출 없음)


@pytest.mark.parametrize("mode", ["note", "off"])
def test_other_modes_carry_no_photo_block(world, mode):  # noqa: F811
    image_switch(mode)
    _world()
    client, text, _drafts = _run()
    assert PHOTOS_HEAD not in text and OWN not in text
    assert ev._results()[0]["photo_cases"] == 0
    assert all(OWN not in json.dumps(c["messages"], ensure_ascii=False) for c in client.judge_calls)


def test_stored_photos_without_chat_id_is_the_old_one_turn_read(world):  # noqa: F811
    image_switch("draft")
    main = _world()
    cfg = st.read_settings(db_session)
    assert [p.text for p in stored_photos(db_session, main, cfg)] == [f"{OWN}"]
    assert [p.text for p in stored_photos(db_session, main, cfg, chat_id=CHAT)] == [FAR, NEAR, OWN]  # 앞서 받은 것(오래된 것부터) 뒤에 이 차례 것


def test_judge_material_has_photo_description_and_no_photo_means_no_block(world):  # noqa: F811
    image_switch("draft")
    _world()
    client, _text, _drafts = _run()
    (judged,) = client.judge_calls
    user = json.dumps(judged["messages"], ensure_ascii=False)
    assert "[손님 사진 설명]" in user and OWN in user and NEAR in user and FAR in user
    assert "근거 있는 말" in evals_meaning.SYSTEM
    assert evals_meaning._user("질문", "답", "초안", "") .count("[손님 사진 설명]") == 0  # 사진 없으면 칸 없음


def test_judge_version_is_the_constant(world):  # noqa: F811
    image_switch("draft")
    _world()
    _run()
    assert ev._results()[0]["judge"] == evals.JUDGE_VERSION


def test_stored_outcome_is_a_database_only_batch_result_for_the_quote_drawing_hook(world):  # noqa: F811
    from foms.services.cs_agent.photo_step import stored_outcome

    image_switch("draft")
    main = _world()
    got = stored_outcome(db_session, main)
    assert got is not None and got.reused is True and got.images == 1 and got.usage is None  # 모델 0번 · 읽어 둔 줄 그대로
    assert stored_outcome(db_session, main + 1000) is None  # 읽어 둔 줄이 없으면 결과 없음
