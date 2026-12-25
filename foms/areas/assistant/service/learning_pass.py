"""15분 바퀴의 학습 몫."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Callable, Optional

from sqlalchemy.exc import SQLAlchemyError

from foms.areas.ai_staff.service.evals.grow import run_eval_grow
from foms.areas.ai_staff.service.evals.weekly import run_weekly_eval
from foms.areas.assistant.service.ai.spend import BrainError
from foms.areas.assistant.service.handoff_learning.day import run_link_day
from foms.areas.assistant.service.handoff_learning.resort import resort_cards
from foms.areas.assistant.service.handoff_learning.run import run_handoff_learning
from foms.areas.assistant.service.latest_model_check import run_latest_models
from foms.areas.assistant.service.photo.desc import run_photo_desc
from foms.areas.assistant.service.photo.learning import run_photo_learning
from foms.areas.assistant.service.weekly_fix.run import run_weekly_fix
from foms.core.settings import SettingConflictError
from foms.services.brain import word_search
from foms.services.brain.case_link import run_case_link
from foms.services.brain.embeddings import BrainError as SharedBrainError

logger = logging.getLogger("foms.services.cs_agent.learning_pass")
__all__ = ["run_learning"]

#: 학습 몫이 바퀴를 깨지 않게 받는 실패 — 두뇌 · DB · 저장소(입출력) · 그림 꼴. 그 밖의 예외는 버그라 그대로 올린다.
#: 회사 지식(``foms.services.brain``)은 제가 쓰는 두뇌 오류를 내고, 설정 줄을 처음 만드는 순간이 겹치면 설정 충돌이 난다.
_BRAIN_ERRORS = (BrainError, SharedBrainError)
_HANDLED = (*_BRAIN_ERRORS, SettingConflictError, SQLAlchemyError, OSError, ValueError)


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
                           exc.code if isinstance(exc, _BRAIN_ERRORS) else type(exc).__name__)
            result = {"error": type(exc).__name__}
        if not _quiet(result):
            out[name] = result
    word_search.release()  # 놓을 자리 판정이 읽은 형태소 모델을 바퀴 사이에 쥐고 있지 않는다(낱말 기억은 남는다)
    return out or None
