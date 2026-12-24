"""AI 시험에 '비슷한 지난 상담' 칸 넣기(2026-12-08 — 관리 칸 ``eval_cases_enabled``, 처음 끔).

여기서 보는 것: ① 사례 고르기의 ``before``(그 차례보다 앞선 사례만) · ``exclude_chat``(같은 상담 뺌) — 둘 다 비우면 예전 그대로,
② 시험이 칸을 켰을 때만 사례를 싣고, 끄면 AI 에 보내는 글이 예전과 바이트까지 같다. 글은 모두 지어낸 것이다.
"""

from __future__ import annotations

import datetime
import json

from db import db_session
from foms.services.cs_agent import case_material
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.brain_cases import CASES_HEAD
from foms.services.datetime_kst import now_utc_naive
from models import CsAgentTurn, SystemSetting
from tests.domains.test_ai_staff_evals import (  # noqa: F401 — world 는 시험 틀(fixture)
    ASKED, FakeClient, _results, _run, _settings, _turn, _world_turns, world,
)

QUESTION = f"{ASKED} 합성 질문 같음"
HOUR = datetime.timedelta(hours=1)


def _case(chat, message, answer, *, ago):
    """끝난 사례 하나(떼어 두지 않음 · 고침) — ``ago`` 시간 전에 생긴 차례."""
    row = CsAgentTurn(brand="LAHOM", chat_id=chat, last_user_message_id=message, state="posted",
                      masked_question=QUESTION, staff_reply_masked=answer, held_out=False, outcome="edited",
                      created_at=now_utc_naive() - ago * HOUR)
    db_session.add(row)
    db_session.commit()
    return row.id


def _answers(found):
    return sorted(answer for _question, answer in found)


def _switch(on):
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, setting_value={**st.DEFAULTS, "eval_cases_enabled": on}))
    db_session.commit()


def test_before_and_exclude_chat_narrow_the_cases_and_default_is_unchanged(world):
    _case("c-old", "m1", "합성 옛 답 하나입니다", ago=5)
    _case("c-same", "m2", "합성 같은 상담 답입니다", ago=4)
    _case("c-late", "m3", "합성 나중 답 하나입니다", ago=0)
    cut = now_utc_naive() - HOUR
    pick = case_material.similar_cases_for_question
    assert _answers(pick(db_session, "LAHOM", QUESTION)) == [
        "합성 같은 상담 답입니다", "합성 나중 답 하나입니다", "합성 옛 답 하나입니다"]  # 예전 그대로 — 아무것도 안 자름
    assert _answers(pick(db_session, "LAHOM", QUESTION, before=cut)) == ["합성 같은 상담 답입니다", "합성 옛 답 하나입니다"]
    assert _answers(pick(db_session, "LAHOM", QUESTION, before=cut, exclude_chat="c-same")) == ["합성 옛 답 하나입니다"]
    assert _answers(pick(db_session, "LAHOM", QUESTION, exclude_chat="c-late")) == [
        "합성 같은 상담 답입니다", "합성 옛 답 하나입니다"]
    aware = cut.replace(tzinfo=datetime.timezone.utc)  # 시각대가 붙은 시각도 같은 자르기
    assert _answers(pick(db_session, "LAHOM", QUESTION, before=aware)) == _answers(pick(db_session, "LAHOM", QUESTION, before=cut))
    assert pick(db_session, "LAHOM", "", before=cut) == ()


def test_eval_gets_cases_only_when_the_switch_is_on_and_off_is_byte_identical(world):
    _world_turns()
    _settings(target=50)
    _case("c-old", "m1", "합성 옛 답 하나입니다", ago=5)
    _case("ev-chat-1", "m2", "합성 같은 상담 답입니다", ago=4)  # 시험 문제 1번과 같은 상담
    _case("c-late", "m3", "합성 나중 답 하나입니다", ago=0)  # 문제가 생긴 때(1시간 전)보다 나중

    off = FakeClient()
    _run(off)
    off_text = json.dumps(off.calls, ensure_ascii=False)
    assert CASES_HEAD not in off_text and "합성 옛 답" not in off_text  # 끔 — 사례 칸 없음

    _switch(True)
    on = FakeClient()
    _run(on)
    on_text = json.dumps(on.calls, ensure_ascii=False)
    assert CASES_HEAD in on_text and "합성 옛 답 하나입니다" in on_text  # 앞선 다른 상담 사례는 들어간다
    assert "합성 나중 답" not in on_text  # 문제가 생긴 뒤의 사례는 어느 문제에도 안 샌다
    first = [json.dumps(call["messages"], ensure_ascii=False) for call in on.calls
             if "합성 앞 말" in json.dumps(call["messages"], ensure_ascii=False)
             and CASES_HEAD in json.dumps(call["messages"], ensure_ascii=False)]  # 1번 문제(같은 상담 사례가 있는 문제)의 초안
    assert len(first) == 1 and "합성 옛 답 하나입니다" in first[0] and "합성 같은 상담 답" not in first[0]
    assert "합성 같은 상담 답" in on_text  # 다른 상담의 문제에는 그 사례가 간다(상담이 다르므로)
    assert on_text != off_text

    # 끈 것 = 사례가 하나도 없는 때와 바이트까지 같다(켜도 고를 사례가 없으면 같은 글이라는 뜻이기도 하다)
    db_session.query(CsAgentTurn).filter(CsAgentTurn.last_user_message_id.in_(["m1", "m2", "m3"])).delete(
        synchronize_session=False)
    db_session.commit()
    _switch(False)
    off_again = FakeClient()
    _run(off_again)
    assert json.dumps(off_again.calls, ensure_ascii=False) == off_text
    assert _results()[0]["status"] == "done"


def test_result_line_records_case_switch_knowledge_versions_and_case_turn_count(world):
    """결과 줄에 사례 칸 켬 여부 · 브랜드별 승인 지식 판 번호 · 사례가 실린 차례 수가 남는다(판이 다른 시험을 섞어 견주지 않게)."""
    _world_turns()
    _settings(target=50)
    _case("c-old", "m1", "합성 옛 답 하나입니다", ago=5)
    _run(FakeClient())
    off = _results()[0]
    assert off["eval_cases_enabled"] is False and off["case_turns"] == 0
    assert set(off["knowledge_versions"]) >= {"LAHOM"} and all(isinstance(v, int) for v in off["knowledge_versions"].values())
    _switch(True)
    _run(FakeClient())
    on = _results()[0]
    assert on["eval_cases_enabled"] is True and on["case_turns"] >= 1
