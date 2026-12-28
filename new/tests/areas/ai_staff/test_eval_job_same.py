"""AI 시험 줄 일과 정해진 때 도는 일이 옛 자리와 새 자리에서 같은 일을 하는지 본다 — 남은 줄 · AI 에 보낸 글 · 알림 수.

바깥은 네트워크 문에서 가짜로 받고, 글은 모두 지어낸 것이다."""

from __future__ import annotations

import datetime
import importlib
import json
import re
from collections.abc import Callable
from functools import partial
from typing import Any, NamedTuple

import pytest
from sqlalchemy import select

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_actions import preview
from foms.services.graft_flags import FLAGS
from models import AiStaffEvalMark, CsAgentTurn, SystemSetting, User
from tests.areas.ai_staff.test_evals_grow_same import NOW as GROW_NOW
from tests.areas.ai_staff.test_evals_grow_same import turn as grow_turn
from tests.areas.assistant.old_and_new import outcome
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.areas.assistant.support.outbound import Doors
from tests.areas.assistant.support.scenes import NOW as MONDAY
from tests.areas.assistant.support.scenes import SIDES, prepare, without_clock
from tests.domains.test_ai_staff_evals import _settings, _world_turns
from tests.domains.test_ai_staff_evals_restart import _plan_run, _put_runs, _run
from tests.domains.test_ai_staff_sweeps import _day, _order
from tests.support.ai_staff_paths import _MODULES, evals, evals_handoff
from tests.support.assistant_paths import settings as panel
from tests.support.assistant_paths import turns

#: 시험을 돌린 때에서 나온 날(씨앗이 사흘 전까지 적는다) — 이 날의 시각은 돌릴 때마다 다르다.
LATELY = "|".join(str(now_utc_naive().date() + datetime.timedelta(days=days)) for days in range(-4, 2))
Side = Callable[[str], Any]  # 짧은 이름 → 옛 모듈이나 새 모듈


class Job(NamedTuple):
    """일 하나 — 씨앗, 부르기(모듈 찾는 함수를 받는다), 돌려준 값에 꼭 들어 있을 글, AI 를 부른 수, 줄에 넣은 수."""

    seed: Callable[[], Any]
    call: Callable[[Side], Any]
    told: str
    ai: int = 0
    queued: int = 0
    writes: bool = True
    broken: dict[str, int] = {}
    key: str = "synthetic-placeholder"  # AI 열쇠
    cut_at: int = 0  # 이만큼째 AI 를 부를 때 프로세스가 죽는다


def _exam() -> None:
    _world_turns()
    _settings(cap="100", past=3, risk=3)
    evals.begin_run(db_session, db_session.query(User).filter_by(role="ADMIN").first(), now_utc_naive())
    db_session.commit()


def _grow() -> None:
    _settings(cap="100", past=0, risk=1)
    db_session.add_all([
        SystemSetting(setting_key=panel.SETTINGS_KEY, setting_value={**panel.DEFAULTS, "eval_grow_enabled": True}),
        SystemSetting(setting_key=turns.SWITCH_KEY, setting_value={"loop": "on", "draft": "memo"}),
        CsAgentTurn(**grow_turn(1)), CsAgentTurn(**grow_turn(2, masked_question="합성 질문 다름")),
        CsAgentTurn(**grow_turn(3, masked_question="합성 질문 갈림"))])
    db_session.commit()


def _orders() -> None:
    wish = {"partner_intake": {"requested_construction": {"date": _day(5), "time": "오후"}}}
    measure = [("MEASURE", {"schedule": {"measurement": {"date": _day(days)}}}) for days in (1, 1, 2)]
    for stage, extra in [("PRODUCTION", {"partner": True, **wish}), ("CONSTRUCTION", {"partner": True, **wish}), *measure,
                         ("DRAWING", {"stage_days": 3}), ("DRAWING", {"stage_days": 1})]:
        _order(stage, **extra)


def _restart(side: Side) -> Any:
    """다시 켜질 때처럼 끊긴 시험을 가르고, 다시 넣지 못한 것을 푼다."""
    restart = side("evals_restart")
    again = restart.sweep_for_restart(db_session, MONDAY)
    gone = restart.give_up(db_session, MONDAY, again)
    db_session.commit()
    return list(again), again.released, gone


def _sweep(side: Side, **limit: int) -> Any:
    result = side("sweeps").run_sweep(db_session, **limit)
    db_session.commit()
    return result


def _exam_job(side: Side) -> Any:
    return side("evals_run").run_eval_job(1)


def _cut_and_again(side: Side) -> Any:
    """푸는 사이 프로세스가 죽고(세지 못한 채점 줄 하나가 남는다), 다시 켜진 뒤 남은 문제를 이어 푼다."""
    with pytest.raises(KeyboardInterrupt):
        _exam_job(side)
    db_session.rollback()
    left = {1, 2, 3} - set(db_session.scalars(select(AiStaffEvalMark.turn_id)))
    db_session.add(AiStaffEvalMark(run_id=1, turn_id=min(left), brand="LAHOM", judge_code="합성 남은 줄"))
    again = side("evals_restart").sweep_for_restart(db_session, now_utc_naive())
    db_session.commit()
    return list(again), _exam_job(side)


JOBS = {
    "시험 한 번": Job(_exam, _exam_job, "'status': 'done'", ai=11),
    "시험 AI 오류": Job(_exam, _exam_job, "'status':", ai=6, broken={"ai": 500}),
    "끊긴 시험 이어 풀기": Job(_exam, _cut_and_again, "'status': 'done'", ai=14, cut_at=5),
    "시험 열쇠 없음": Job(_exam, _exam_job, "no_api_key", key=""),
    "월요일 시험 넣기": Job(_settings, lambda side: side("evals_weekly").run_weekly_eval(db_session, now=MONDAY),
                    "'queued': 1", queued=1),
    "화요일은 쉼": Job(_settings, lambda side: side("evals_weekly").run_weekly_eval(
        db_session, now=MONDAY + datetime.timedelta(days=1)), "not_monday", writes=False),
    "끊긴 시험 거두기": Job(lambda: _put_runs([_run(1, evals.DONE), _plan_run(2), _run(3, evals.RUNNING),
                                        _plan_run(4, evals.QUEUED, resumes=3)]), _restart, "[2, 1]"),
    "고친 답에서 문제 찾기": Job(_grow, lambda side: side("evals_grow").run_eval_grow(db_session, now=GROW_NOW),
                        "'pending': 1", ai=18),
    "할 일 훑기": Job(_orders, _sweep, "'created': 4"),
    "훑기 자리가 모자람": Job(_orders, lambda side: _sweep(side, limit=2), "'O1': 1, 'O2': 0, 'O3': 1"),
}


def _answers(doors: Doors, cut_at: int, asked: dict[str, Any]) -> dict[str, Any]:
    """물은 글에 맞는 답 — 넘김 판정 · 뜻 판정 · 초안."""
    if cut_at and doors.count("ai") == cut_at:
        raise KeyboardInterrupt
    text, rule = json.dumps(asked["messages"], ensure_ascii=False), asked["system"][0]["text"]
    wrong = "합성 질문 다름" in text or "합성 질문 갈림" in text and doors.count("ai") > 4  # 맨 먼저 풀고, 두 번째 풀이만 틀린다
    verdict = "missing" if rule == evals_handoff.SYSTEM else "fail_conflict" if wrong else "pass"
    handoff = "합성 질문 넘김" in text
    return {"verdict": verdict, "why": "합성 까닭", "intent": "hours", "evidence_ids": [] if handoff else ["shelf-depth"],
            "handoff": handoff, "handoff_reason": "unsure" if handoff else "none", "staff_note": "",
            "draft": "" if handoff else "결제 취소해 드리겠습니다" if "위험 막힘" in text else "선반 깊이 안내드립니다"}


def _plain(value: Any) -> Any:
    """돌린 때가 찍힌 글은 '지금'으로, 코드 파일로 만든 지문은 '지문'으로 바꾼다(두 자리는 파일이 다르다)."""
    text = json.dumps(without_clock(value), ensure_ascii=False, default=str, sort_keys=True)
    text = re.sub(rf"({LATELY})[T ]\d\d:\d\d(:\d\d(\.\d+)?)?", "지금", text)
    return json.loads(re.sub(r'"resume_key": "[0-9a-f]{8,}"', '"resume_key": "지문"', text))


@pytest.mark.parametrize("name", JOBS)
def test_old_and_new_job_do_the_same(app, monkeypatch, name):
    job, seen = JOBS[name], []
    for column in range(len(SIDES)):
        with monkeypatch.context() as patch:
            prepare(patch)
            for env in FLAGS.values():
                patch.delenv(f"{env}_COHORT", raising=False)
            patch.setenv("FOMS_GRAFT_PROPOSERS_ENABLED", "1")
            patch.setattr(preview, "_ineligible_reason", lambda order, sd: None)  # 알림톡 발송 자격은 통과로 둔다
            patch.setenv("ANTHROPIC_API_KEY", job.key)
            doors = Doors().install(patch)
            doors.answers, doors.broken = partial(_answers, doors, job.cut_at), dict(job.broken)
            start_over()
            job.seed()
            before = saved_rows()
            returned = outcome(job.call, lambda short: importlib.import_module(_MODULES[short][column]))
            seen.append((_plain(returned), _plain(doors.sent), _plain(saved_rows())))
        assert not doors.unknown and job.told in str(returned), returned
        assert (doors.count("ai"), doors.count("queue")) == (job.ai, job.queued), doors.sent
        assert (saved_rows() != before) is job.writes
    for old, new in zip(*seen, strict=True):
        assert new == old
