"""15분 바퀴의 학습 몫 — 사진 설명 뽑기(:mod:`.photo_desc`) · 주간 고침 안(:mod:`.weekly_fix`) · 사진 학습 → 회사 지식 제안
(:mod:`.photo_learning` — 설계서 17.11.1 의 7) · 넘긴 상담 배우기 → 회사 지식 제안(:mod:`.handoff_learning` — 사장님 11-11) ·
새 Opus · Sonnet 찾기(:mod:`.latest_model_check` — 사장님 12-22, 하루 한 번) ·
쌓인 엇갈림 카드 다시 가르기(:mod:`.handoff_learning_resort` — 사장님 11-21 · 11-23, 판마다 한 번) · 'AI 시험' 매주 한 번 줄 넣기
(:mod:`foms.services.ai_staff.evals_weekly` — 사장님 11-22, KST 월요일) · 직원이 고친 답에서 AI 시험 문제 후보 찾기
(:mod:`foms.services.ai_staff.evals_grow` — 사장님 12-15, 마지막 걸음이고 처음엔 꺼져 있다)를 차례로 부른다(설계서 17.6.1).

감시 루프(:mod:`.loop`)가 초안 스위치가 꺼지지 않은 바퀴에서만 부른다 — 빠른 길(:mod:`.realtime`)은 부르지 않는다. 두 길은 각자
패널 칸 · 비상 정지 · 학습 돈 상한을 다시 본다. 학습 몫이 실패해도 바퀴(보정 · 아침 보고 · 초안)는 이어 간다 — 실패는 길 이름과
예외 종류 코드로 경고 로그에 남긴다(글 · 상담 id 없음). TERM 멈춤은 그대로 올린다.
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, Callable, Optional

from sqlalchemy.exc import SQLAlchemyError

from foms.services.brain import word_search
from foms.services.brain.case_link import run_case_link
from foms.services.ai_staff.evals_grow import run_eval_grow
from foms.services.ai_staff.evals_weekly import run_weekly_eval
from foms.services.cs_agent.brain_spend import BrainError
from foms.services.cs_agent.handoff_learning import run_handoff_learning
from foms.services.cs_agent.handoff_learning_day import run_link_day
from foms.services.cs_agent.handoff_learning_resort import resort_cards
from foms.services.cs_agent.latest_model_check import run_latest_models
from foms.services.cs_agent.photo_desc import run_photo_desc
from foms.services.cs_agent.photo_learning import run_photo_learning
from foms.services.cs_agent.weekly_fix import run_weekly_fix

logger = logging.getLogger(__name__)

__all__ = ["run_learning"]

#: 학습 몫이 바퀴를 깨지 않게 받는 실패 — 두뇌 · DB · 저장소(입출력) · 그림 꼴. 그 밖의 예외는 버그라 그대로 올린다.
_HANDLED = (BrainError, SQLAlchemyError, OSError, ValueError)


def _quiet(result: dict[str, Any]) -> bool:
    """꺼진 길(``off``)이면 요약에 싣지 않는다 — 끈 동안 바퀴 요약은 예전 그대로."""
    return set(result) == {"off"}


def run_learning(session: Any, *, now: datetime.datetime, stop_check: Callable[[], None],
                 client: Any = None, storage: Any = None, reader: Any = None) -> Optional[dict[str, Any]]:
    """학습 몫 한 번. 돈 길이 있으면 ``{"photo_desc": {...}, "weekly_fix": {...}, "photo_learning": {...},
    "handoff_learning": {...}, "handoff_link_day": {...}, "case_link": {...}, "card_resort": {...},
    "latest_models": {...}, "weekly_eval": {...}, "eval_grow": {...}}``(숫자 · 코드만 — 켜진 길만), 모두 꺼졌으면
    ``None``. ``reader`` 는 상담 전체 대화(설계서 17.11.2)를 읽는 감시 바퀴의 채널톡 읽기 도우미다."""
    out: dict[str, Any] = {}
    steps = (("photo_desc", lambda: run_photo_desc(session, now=now, client=client, storage=storage)),
             ("weekly_fix", lambda: run_weekly_fix(session, now=now, client=client, reader=reader)),
             ("photo_learning", lambda: run_photo_learning(session, now=now, client=client, reader=reader)),
             ("handoff_learning", lambda: run_handoff_learning(session, now=now, client=client, reader=reader)),
             ("handoff_link_day", lambda: run_link_day(session, now=now, client=client)),
             ("case_link", lambda: run_case_link(session, now=now, client=client)),
             ("card_resort", lambda: resort_cards(session, now=now)),
             ("latest_models", lambda: run_latest_models(session, now=now, client=client)),
             ("weekly_eval", lambda: run_weekly_eval(session, now=now)),
             ("eval_grow", lambda: run_eval_grow(session, now=now, client=client)))
    for name, step in steps:
        stop_check()  # 길마다 앞에서 TERM 을 본다(멈춤은 그대로 올라간다)
        try:
            result = step()
        except _HANDLED as exc:
            session.rollback()
            logger.warning("[CS 학습] %s 실패 — 바퀴는 이어 간다 code=%s", name,
                           exc.code if isinstance(exc, BrainError) else type(exc).__name__)
            result = {"error": type(exc).__name__}
        if not _quiet(result):
            out[name] = result
    word_search.release()  # 놓을 자리 판정이 읽은 형태소 모델을 바퀴 사이에 쥐고 있지 않는다(낱말 기억은 남는다)
    return out or None
