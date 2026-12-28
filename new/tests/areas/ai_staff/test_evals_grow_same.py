"""시험 문제 후보를 찾는 걸음이 옛 자리와 새 자리에서 같은 답 · 저장 · 차례를 내는지 본다. 두뇌는 가짜이고 글은 모두 지어낸 것이다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from decimal import Decimal
from types import ModuleType, SimpleNamespace
from typing import Any, Callable, Optional

import pytest

from db import db_session
from foms.areas.ai_staff.service.evals import grow as new_grow
from foms.services.ai_staff import evals, evals_meaning, evals_run
from foms.services.ai_staff import evals_grow as old_grow
from foms.services.ai_staff.evals_settings import ADDED_CAP
from foms.services.cs_agent import settings as panel
from foms.services.cs_agent import turns
from foms.services.cs_agent.brain_spend import BrainNotReady, SpendCapReached
from foms.services.cs_agent.drafting_read import FILE_NOTE
from foms.services.cs_agent.handoff_learn_settings import EVAL_GROW_FIELD
from foms.services.cs_agent.state import KST
from models import CsAgentTurn, SystemSetting
from tests.areas.ai_staff.evals_pair import clear, share_imports, stored, watched
from tests.domains.test_ai_staff_evals import KNOWLEDGE

NOW = datetime.datetime(2026, 5, 20, 14, 0, tzinfo=KST)
DAY = "2026-05-20"
REPLY = "합성 직원이 고쳐 쓴 안내 답변입니다 확인해 드렸어요"
FAIL, OTHER_FAIL, PASS = evals_meaning.FAILS[0], evals_meaning.FAILS[1], evals_meaning.PASS
UNKNOWN, LEAK = evals_meaning.UNKNOWN, evals_meaning.MASK_LEAK


def question(n: int) -> str:
    """번호마다 글자가 다른 합성 질문."""
    return " ".join("".join(chr(0xAC00 + (n * 131 + k * 17 + j * 53) % 2000) for j in range(4)) for k in range(5))


def turn(n: int, **over: Any) -> dict[str, Any]:
    """차례 하나의 칸. 번호가 클수록 새 차례다."""
    link = over.pop("link", None)
    return {"id": n, "brand": "LAHOM", "chat_id": f"pair-chat-{n}", "last_user_message_id": f"pair-m-{n}", "state": "posted",
            "masked_question": question(n), "masked_context": "합성 앞 대화", "staff_reply_masked": REPLY,
            "masked_draft": "합성 옛 초안", "outcome": "edited",
            "knowledge_link": {"v": 1, "key": link, "conf": 0.9} if link else None,
            "created_at": datetime.datetime(2026, 5, 20, 1, 0) + datetime.timedelta(minutes=n), **over}


def item(n: int, state: str) -> dict[str, Any]:
    return {"id": n, "state": state, "code": "x", "at": "2026-05-01T00:00:00"}


@dataclass
class Case:
    """걸음 하나를 돌릴 자료와, 새 자리가 내야 할 답의 한 부분."""

    turns: list[dict[str, Any]] = field(default_factory=list)
    expect: dict[str, Any] = field(default_factory=dict)
    votes: dict[int, list[Any]] = field(default_factory=dict)  # 차례 번호 → 풀이 두 번의 코드
    default: Any = PASS
    spend: str = "0"
    eval_settings: dict[str, Any] = field(default_factory=dict)
    on: bool = True
    switch: dict[str, str] = field(default_factory=lambda: {"loop": "on", "draft": "memo"})
    pool: Optional[dict[str, Any]] = None
    busy: Optional[str] = None  # 도는 중인 시험의 마지막 소식
    clock: Callable[[int], float] = float  # 몇 번째로 시계를 봤는지 → 초
    own_client: bool = False  # 두뇌 손님을 걸음이 직접 연다
    ready: Optional[BaseException] = None
    breaks: Optional[str] = None  # 이 이름의 함수가 터진다
    alike: Optional[float] = None  # 두 질문이 닮은 만큼을 이 값으로 못 박는다
    fill_midway: bool = False  # 푸는 사이 사람이 덧붙인 문제를 가득 채운다


FULL = list(range(9001, 9001 + ADDED_CAP))
CASES: dict[str, Case] = {
    "꺼짐": Case([turn(1)], {"off": "switch_off"}, on=False),
    "비상 정지": Case([turn(1)], {"off": "emergency_stop"}, switch={"loop": "off", "draft": "memo"}),
    "초안 끔": Case([turn(1)], {"off": "draft_off"}, switch={"loop": "on", "draft": "off"}),
    "돈 상한 없음": Case([turn(1)], {"off": "no_cap"}, eval_settings={"cap_usd": "0"}),
    "덧붙인 문제 가득": Case([turn(1)], {"off": "added_full"}, eval_settings={"added_ids": FULL}),
    "기다리는 후보 가득": Case([turn(1)], {"off": "pending_full"}, pool={"items": [item(5000 + n, "pending") for n in range(50)]}),
    "기다리는 후보 하나 모자람": Case([turn(1), turn(2)], {"halted": "pending_full", "pending": 1}, votes={2: [FAIL, PASS]},
                             pool={"items": [item(5000 + n, "pending") for n in range(49)]}),
    "오늘 몫을 다 봄": Case([turn(1)], {"off": "day_done"}, pool={"items": [], "day": DAY, "checks": 10, "done": False}),
    "오늘은 닫힘": Case([turn(1)], {"off": "day_done"}, pool={"items": [], "day": DAY, "checks": 1, "done": True}),
    "어제 닫힘": Case([turn(1)], {"checked": 1}, pool={"items": [], "day": "2026-05-19", "checks": 10, "done": True}),
    "시험이 도는 중": Case([turn(1)], {"off": "eval_busy"}, busy="2026-05-20T04:59:00"),
    "시험 소식이 끊김": Case([turn(1)], {"checked": 1}, busy="2026-05-20T01:00:00"),
    "볼 차례 없음": Case([], {"checked": 0, "halted": None}),
    "표 갈래": Case([turn(1), turn(2), turn(3), turn(4), turn(5), turn(6, staff_reply_masked=f"{REPLY} {FILE_NOTE}"), turn(7), turn(8)],
                 {"auto": 1, "pending": 3, "skipped": 3, "checked": 8, "halted": None},
                 votes={1: [FAIL, FAIL], 2: [FAIL, PASS], 3: [PASS, PASS], 4: [FAIL, OTHER_FAIL], 5: [LEAK, FAIL], 6: [FAIL, FAIL],
                        7: ["handoff", "handoff"], 8: ["timeout", FAIL]}),
    "못 받음이 잇달음": Case([turn(1), turn(2), turn(3)], {"halted": UNKNOWN, "checked": 2, "skipped": 0}, default=UNKNOWN),
    "못 받음 사이에 답": Case([turn(1), turn(2), turn(3)], {"halted": None, "checked": 3}, votes={2: [PASS, PASS]}, default=UNKNOWN),
    "하루 열 건": Case([turn(n) for n in range(1, 6)], {"halted": "day_cap", "checked": 3},
                   pool={"items": [], "day": DAY, "checks": 7, "done": False}),
    "덧붙이다 가득": Case([turn(1), turn(2)], {"halted": "added_full", "auto": 1}, default=FAIL, eval_settings={"added_ids": FULL[1:]}),
    "푸는 사이 가득": Case([turn(1)], {"auto": 1}, default=FAIL, fill_midway=True),
    "시간 다 됨": Case([turn(1), turn(2)], {"halted": "time", "checked": 1}, clock=lambda n: 0.0 if n < 3 else 480.5),
    "시간 딱 맞음": Case([turn(1), turn(2)], {"halted": None, "checked": 2}, clock=lambda n: 1000.0 if n < 3 else 1480.0),
    "돈을 다 씀": Case([turn(1), turn(2), turn(3)], {"halted": "money_cap", "checked": 2, "spent_usd": "100"}, spend="25"),
    "돈이 조금 남음": Case([turn(1), turn(2), turn(3)], {"halted": None, "checked": 3, "spent_usd": "149.94"}, spend="24.99"),
    "하루 상한에서 멈춤": Case([turn(1), turn(2)], {"halted": "brain_eval_cap", "checked": 1}, votes={1: [PASS, SpendCapReached("eval_cap")]}),
    "두뇌 준비 안 됨": Case([turn(1)], {"halted": "brain_no_key", "checked": 0}, ready=BrainNotReady("no_key"), own_client=True),
    "직접 연 손님 닫기": Case([turn(1), turn(2)], {"checked": 2}, own_client=True),
    "푸는 사이 터짐": Case([turn(1), turn(2)], {"error": "RuntimeError"}, votes={1: [RuntimeError("합성 실패")]}, own_client=True),
    "훑다가 터짐": Case([turn(1)], {"error": "RuntimeError"}, breaks="_scan"),
    "그날 닫기도 터짐": Case([turn(1)], {"error": "RuntimeError"}, breaks="_close_day"),
    "이미 아는 번호": Case([turn(n) for n in range(1, 6)], {"checked": 1},
                     eval_settings={"fixed_ids": [1], "excluded_ids": [2], "added_ids": [3]}, pool={"items": [item(4, "skipped")]}),
    "같은 상담": Case([turn(1, chat_id="same"), turn(2, chat_id="same"), turn(3, chat_id="both"), turn(4, chat_id="both")],
                  {"checked": 3, "auto": 1, "skipped": 2}, votes={2: [FAIL, FAIL]}),
    "덧붙인 문제와 같은 상담": Case([turn(1, chat_id="same"), turn(2, chat_id="same")], {"checked": 0}, eval_settings={"added_ids": [1]}),
    "지식 이음 셋까지": Case([turn(n, link="link-a") for n in range(1, 6)] + [turn(6, link="link-b")], {"checked": 4, "auto": 4}, default=FAIL),
    "기다리는 후보의 이음도 셈": Case([turn(n, link="link-a") for n in range(1, 6)], {"checked": 1, "auto": 1}, default=FAIL,
                          eval_settings={"added_ids": [1]}, pool={"items": [item(2, "pending")]}),
    "덧붙인 문제와 비슷함": Case([turn(1), turn(2, masked_question=question(1) + "?")], {"skipped": 1, "checked": 0},
                        eval_settings={"added_ids": [1]}),
    "방금 넣은 후보와 비슷함": Case([turn(1), turn(2, masked_question=question(1) + "?")], {"skipped": 1, "pending": 1},
                         votes={2: [FAIL, PASS]}),
    "돈 상한이 1 달러": Case([turn(1)], {"checked": 1, "halted": None}, eval_settings={"cap_usd": "1"}),
    "날이 바뀌면 열 건을 새로 봄": Case([turn(n) for n in range(1, 12)], {"checked": 10, "halted": "day_cap"},
                          pool={"items": [], "day": "2026-05-19", "checks": 4, "done": False}),
    "이음 없는 후보는 셋을 넘겨도 봄": Case([turn(n) for n in range(1, 6)], {"checked": 5, "auto": 5}, default=FAIL),
    "겹친 후보 다음도 봄": Case([turn(1), turn(2)], {"checked": 1}, eval_settings={"fixed_ids": [2]}),
    "비슷한 후보 다음도 봄": Case([turn(1), turn(2, masked_question=question(3) + "?"), turn(3)], {"checked": 1, "skipped": 2},
                         eval_settings={"added_ids": [3]}),
    "닮은 만큼이 딱 경계": Case([turn(1), turn(2)], {"checked": 0, "skipped": 1}, eval_settings={"added_ids": [1]}, alike=old_grow.SIMILAR),
    "질문이 비어 있음": Case([turn(1, masked_question=None), turn(2, masked_question=""), turn(3, masked_question="")],
                     {"checked": 2, "auto": 2}, default=FAIL, eval_settings={"added_ids": [1]}),
    "지나간 후보와 비슷함": Case([turn(1), turn(2, masked_question=question(1) + "?")], {"skipped": 2, "checked": 2}),
}


def seed(case: Case) -> None:
    """자료를 심는다. 번호를 정해 두어 두 자리가 같은 번호를 본다."""
    clear()
    db_session.add_all([CsAgentTurn(**values) for values in case.turns])
    lines = {evals.SETTINGS_KEY: {"cap_usd": "100", "past_size": 3, "risk_size": 3, "past_target_pct": 50, **case.eval_settings},
             panel.SETTINGS_KEY: {**panel.DEFAULTS, EVAL_GROW_FIELD: case.on}, turns.SWITCH_KEY: case.switch}
    if case.pool is not None:
        lines[old_grow.POOL_KEY] = case.pool
    db_session.add_all([SystemSetting(setting_key=key, setting_value=value) for key, value in lines.items()])
    db_session.commit()
    db_session.remove()


def walk(monkeypatch: pytest.MonkeyPatch, module: ModuleType, case: Case) -> dict[str, Any]:
    """한 자리에서 걸음 한 번을 돌리고 답 · 저장 · 일어난 차례를 모은다."""
    seed(case)
    votes = {number: list(codes) for number, codes in case.votes.items()}
    with monkeypatch.context() as patch, watched(old_grow, new_grow) as seen:
        ticks: list[int] = []

        def clock() -> float:
            ticks.append(1)
            seen.append("시계")
            return case.clock(len(ticks))

        def attempt(run: Any, asked: Any) -> tuple[None, bool, str]:
            seen.append(("풀기", asked.turn_id, asked.kind, run.run_id, run.started, run.fixed_now, run.cfg.get(EVAL_GROW_FIELD)))
            queue = votes.get(asked.turn_id)
            code = queue.pop(0) if queue else case.default
            if isinstance(code, BaseException):
                raise code
            if case.fill_midway:
                row = db_session.get(SystemSetting, evals.SETTINGS_KEY)
                row.setting_value = {**row.setting_value, "added_ids": FULL}
                db_session.commit()
            run.tally.spent += Decimal(case.spend)
            return None, code == PASS, code

        def prepare(_session: Any, client: Any) -> tuple[dict[str, Any], Any]:
            seen.append(("준비", client is None))
            if case.ready is not None:
                raise case.ready
            return {"LAHOM": KNOWLEDGE}, SimpleNamespace(close=lambda: seen.append("손님 닫기"))

        def broken(*_args: Any, **_kwargs: Any) -> None:
            seen.append("터짐")
            raise RuntimeError("합성 실패")

        patch.setattr(module, "_monotonic", clock)
        patch.setattr(evals_run, "_attempt", attempt)
        patch.setattr(evals_run, "_prepare", prepare)
        if case.alike is not None:
            patch.setattr(module, "text_similarity", lambda _one, _other: case.alike)
        if case.breaks:
            patch.setattr(module, case.breaks, broken)
        if case.busy:
            alive = {"status": evals.RUNNING, "heartbeat_at": case.busy}
            patch.setattr(evals, "latest_results", lambda _session: seen.append("시험 줄 읽기") or [alive])
        answer = module.run_eval_grow(db_session, now=NOW, client=None if case.own_client else object())
        happened = list(seen)
    return {"답": answer, "차례": happened, "저장": stored()}


@pytest.mark.parametrize("name", CASES)
def test_the_step_is_the_same_in_both_places(app: Any, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    share_imports(monkeypatch, old_grow, new_grow)
    case = CASES[name]
    old = walk(monkeypatch, old_grow, case)
    new = walk(monkeypatch, new_grow, case)
    assert new["답"] == old["답"]
    assert new["차례"] == old["차례"]
    assert new["저장"] == old["저장"]
    assert case.expect.items() <= new["답"].items()  # 자료가 정말 그 갈래를 지났는지
