"""상담 AI 평가 이어 풀기(설계서 2026-12-15-ai-eval-resume 2 — U1 저장소 · 도는 길).

완료 기준:
- 차례 중간에 끊긴(BaseException) 시험을 '줄 섬'으로 되돌리고 이어 푼 결과가 끊김 없이 푼 결과와 같다(때 · 이어 푼 횟수는 빼고,
  돈은 1e-6 안). 이미 센 차례는 모델에 다시 묻지 않고, 차례마다 채점 줄은 하나뿐이다.
- 끊길 때 남은 채점 줄(남은 번호)은 지우고 사장님이 채점한 줄은 남긴다.
- 승인 지식 판 · 되풀이 수 · 뺀 문제 · 판정 판 · 소스 해시 · 관리 칸 판 중 하나라도 바뀌면 이어 풀지 않고 ``resume_changed`` 로 끝낸다 —
  세던 값은 그대로, 모델은 부르지 않는다.
- 이어 푼 횟수가 다른 쪽(옛 컨테이너)의 소식은 결과 줄을 못 고치고, 그 차례의 채점 줄도 남기지 않는다(되돌린다).
- 줄 일 이름: 처음 풀이는 ``ai_staff_eval_<번호>``, 이어 푼 횟수가 n 이면 ``_r<n>`` 이 붙는다.
합성 차례 · 가짜 두뇌만 — 바깥 호출 없음. 이어 푸는 줄로 되돌리는 일(``sweep_for_restart``)은 다음 단계라 여기서는 줄을 직접 고친다.
"""

from __future__ import annotations

import copy
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.persistence.graft.models import AiStaffEvalMark
from foms.services.ai_staff import evals, evals_handoff, evals_meaning, evals_resume, evals_run
from foms.services.cs_agent.knowledge_doc import ApprovedKnowledge
from models import SystemSetting
from tests.domains.test_ai_staff_evals import (  # noqa: F401 — world 는 fixture
    KNOWLEDGE, NOW, FakeClient, _item, _results, _run, _world_turns, world,
)

#: 비교에서 빼는 칸 — 때 · 이어 푼 횟수 · 줄 번호(돈은 따로 견준다).
_SKIP = {"id", "started_at", "heartbeat_at", "finished_at", "resumes", "cost_usd"}


class Killed(BaseException):
    """WORKER 가 죽는 흉내 — ``run_eval`` 은 ``Exception`` 만 잡으므로 그대로 올라가고 결과 줄은 '도는 중'으로 남는다."""


class KillClient(FakeClient):
    """첫 판정 부르기(= '다름' 차례 한가운데)에서 죽는 가짜 두뇌."""

    def _create(self, **params):
        if params["system"][0]["text"] == evals_meaning.SYSTEM:
            raise Killed()
        return super()._create(**params)


def _put_settings(**extra):
    value = {"cap_usd": "100", "past_size": 3, "risk_size": 3, "past_target_pct": 50, **extra}
    db_session.merge(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value=value))
    db_session.commit()


def _begin(world_):
    """줄 섬 줄 하나를 더하고 번호를 준다."""
    run = evals.begin_run(db_session, world_.admin, NOW)
    db_session.commit()
    return run["id"]


def _edit(run_id, **fields):
    """결과 줄을 직접 고친다(커밋 포함)."""
    row = db_session.get(SystemSetting, evals.RESULTS_KEY, populate_existing=True)
    value = copy.deepcopy(row.setting_value)
    next(run for run in value["runs"] if run["id"] == run_id).update(fields)
    row.setting_value = value
    flag_modified(row, "setting_value")
    db_session.commit()


def _row(run_id):
    db_session.rollback()
    return next(run for run in _results() if run["id"] == run_id)


def _marks(run_id):
    return sorted(db_session.scalars(select(AiStaffEvalMark.turn_id).where(AiStaffEvalMark.run_id == run_id)))


def _killed_run(world_):
    """'다름' 차례 한가운데서 죽은 시험 — (번호, 차례 번호들). 센 것은 '넘김' 하나(지난 상담은 최근 것부터)."""
    _put_settings()
    ids = _world_turns()
    _begin_id = _begin(world_)
    with pytest.raises(Killed):
        _run(KillClient(), run_id=_begin_id)
    db_session.rollback()
    row = _row(_begin_id)
    assert row["status"] == evals.RUNNING and row["past"]["done"] == 1 and row["resumes"] == 0
    assert _marks(_begin_id) == [ids["hand"]]
    return _begin_id, ids


def _requeue(run_id):
    """다시 켜질 때의 일을 줄을 직접 고쳐 흉내 — 줄 섬으로 되돌리고 이어 푼 횟수를 하나 올린다."""
    _edit(run_id, status=evals.QUEUED, resumes=_row(run_id)["resumes"] + 1, heartbeat_at=evals._iso(NOW))  # noqa: SLF001


def _asked(client):
    """초안 부르기가 받은 질문 표식들."""
    return [json.dumps(call["messages"], ensure_ascii=False) for call in client.calls
            if call["system"][0]["text"] not in (evals_meaning.SYSTEM,) and "합성" in json.dumps(call["messages"], ensure_ascii=False)]


def test_resumed_run_equals_an_uninterrupted_run(world):
    _put_settings()
    ids = _world_turns()
    whole = _begin(world)
    assert _run(FakeClient(), run_id=whole)["status"] == evals.DONE
    whole_row, whole_marks = _row(whole), _marks(whole)

    cut = _begin(world)
    with pytest.raises(Killed):
        _run(KillClient(), run_id=cut)
    db_session.rollback()
    assert _row(cut)["status"] == evals.RUNNING and _marks(cut) == [ids["hand"]]
    _requeue(cut)
    client = FakeClient()
    result = _run(client, run_id=cut)
    assert result["status"] == evals.DONE and result["code"] is None

    cut_row = _row(cut)
    assert cut_row["resumes"] == 1 and cut_row["plan"] == whole_row["plan"]
    assert {k: v for k, v in cut_row.items() if k not in _SKIP} == {k: v for k, v in whole_row.items() if k not in _SKIP}
    assert abs(Decimal(cut_row["cost_usd"]) - Decimal(whole_row["cost_usd"])) < Decimal("0.000001")
    assert _marks(cut) == whole_marks == sorted([ids["hand"], ids["diff"], ids["same"]])  # 차례마다 하나
    seen = " ".join(_asked(client))
    assert "합성 질문 넘김" not in seen and "합성 질문 다름" in seen  # 이미 센 차례는 다시 묻지 않는다
    assert not client.cause_calls  # 넘김 까닭 판정도 다시 부르지 않았다


def test_marks_of_the_remaining_cases_are_cleared_but_the_owners_grade_stays(world):
    run_id, ids = _killed_run(world)
    db_session.add(AiStaffEvalMark(run_id=run_id, turn_id=ids["diff"], brand="LAHOM", draft="남은 초안", judge_code="fail_conflict"))
    db_session.add(AiStaffEvalMark(run_id=run_id, turn_id=ids["same"], brand="LAHOM", draft="채점한 초안", judge_code="copied",
                                   owner_answer="ok"))
    db_session.commit()
    _requeue(run_id)
    assert _run(FakeClient(), run_id=run_id)["status"] == evals.DONE
    assert _marks(run_id) == sorted([ids["hand"], ids["diff"], ids["same"]])
    old = db_session.scalar(select(AiStaffEvalMark).where(AiStaffEvalMark.run_id == run_id, AiStaffEvalMark.turn_id == ids["diff"]))
    graded = db_session.scalar(select(AiStaffEvalMark).where(AiStaffEvalMark.run_id == run_id, AiStaffEvalMark.turn_id == ids["same"]))
    assert old.draft != "남은 초안" and old.owner_answer is None  # 지우고 새로 남겼다
    assert graded.draft == "채점한 초안" and graded.owner_answer == "ok"  # 사장님이 채점한 줄은 그대로


def _other_knowledge(monkeypatch):
    other = ApprovedKnowledge("LAHOM", 4, (_item("hours-day"), _item("fact-size", kind="fact", intents=())))
    monkeypatch.setattr(evals_run, "load_approved", lambda _session, _brand: other)


@pytest.mark.parametrize("change", ["knowledge", "repeats", "judge", "source"])
def test_a_changed_condition_ends_the_run_with_resume_changed_and_keeps_the_tally(world, monkeypatch, change):
    run_id, _ids = _killed_run(world)
    before = _row(run_id)
    _requeue(run_id)
    if change == "knowledge":
        _other_knowledge(monkeypatch)
    elif change == "repeats":
        _put_settings(repeats=2)
    elif change == "judge":
        monkeypatch.setattr(evals, "JUDGE_VERSION", evals.JUDGE_VERSION + 1)
    else:
        monkeypatch.setattr(evals_resume, "source_hash", lambda: "otherhash000")
    client = FakeClient()
    result = _run(client, run_id=run_id)
    assert (result["status"], result["code"]) == (evals.STALE, evals_resume.RESUME_CHANGED)
    assert client.calls == []  # 모델을 부르지 않았다
    after = _row(run_id)
    assert after["status"] == evals.STALE and after["code"] == evals_resume.RESUME_CHANGED
    for name in ("past", "risk", "codes", "failures", "handoffs", "cost_usd", "case_marks", "plan", "resume_key"):
        assert after.get(name) == before.get(name), name


def test_a_panel_version_change_ends_the_run_with_resume_changed(world, monkeypatch):
    run_id, _ids = _killed_run(world)
    _requeue(run_id)
    real = evals_run.read_settings

    def bumped(session, **kwargs):
        cfg = real(session, **kwargs)
        object.__setattr__(cfg, "version", int(cfg.version or 0) + 1)
        return cfg

    monkeypatch.setattr(evals_run, "read_settings", bumped)
    client = FakeClient()
    result = _run(client, run_id=run_id)
    assert (result["status"], result["code"]) == (evals.STALE, evals_resume.RESUME_CHANGED) and client.calls == []


def test_excluding_a_case_after_the_cut_is_a_change(world):
    ids = _world_turns()
    _put_settings(fixed_ids=[ids["same"], ids["diff"], ids["hand"]], fixed_at="2026-12-14T01:00:00")
    run_id = _begin(world)
    with pytest.raises(Killed):
        _run(KillClient(), run_id=run_id)
    db_session.rollback()
    before = _row(run_id)
    assert before["past"]["done"] == 1
    _put_settings(fixed_ids=[ids["same"], ids["diff"], ids["hand"]], fixed_at="2026-12-14T01:00:00", excluded_ids=[ids["same"]])
    _requeue(run_id)
    client = FakeClient()
    result = _run(client, run_id=run_id)
    assert (result["status"], result["code"]) == (evals.STALE, evals_resume.RESUME_CHANGED) and client.calls == []
    assert _row(run_id)["past"] == before["past"]


def test_the_same_conditions_resume_even_after_the_settings_are_saved_again(world):
    """같은 값으로 다시 저장해도(열쇠에 들어가는 값이 그대로) 이어 푼다."""
    run_id, _ids = _killed_run(world)
    _put_settings()
    _requeue(run_id)
    assert _run(FakeClient(), run_id=run_id)["status"] == evals.DONE


def test_a_stale_attempt_cannot_write_and_leaves_no_marks(world):
    run_id, ids = _killed_run(world)
    _requeue(run_id)  # 이어 푼 횟수 1 — 옛 컨테이너(0)는 못 쓴다
    assert evals.update_run(db_session, run_id, NOW, attempt=0, past={"total": 9, "done": 9, "passed": 9, "right_handoff": 9}) is False
    assert evals.update_run(db_session, run_id, NOW, attempt=1) is True
    db_session.commit()
    assert _row(run_id)["past"]["done"] == 1

    client = FakeClient()
    real = client._create

    def _taken_over(**params):
        out = real(**params)
        if len(client.calls) == 2:  # 이어 푸는 도중 — 더 새 이어 푸는 쪽이 이 줄을 잡았다
            _edit(run_id, resumes=2)
        return out

    client.beta = SimpleNamespace(messages=SimpleNamespace(create=_taken_over))
    result = _run(client, run_id=run_id)
    assert (result["status"], result["code"]) == (evals.STALE, "released")
    row = _row(run_id)
    assert row["resumes"] == 2 and row["status"] == evals.RUNNING and row["past"]["done"] == 1  # 덮어쓰지 않았다
    assert _marks(run_id) == [ids["hand"]]  # 늦은 차례의 채점 줄은 되돌렸다


def test_enqueue_names_the_job_by_attempt(monkeypatch):
    calls = []
    monkeypatch.setattr(evals, "get_rq_queue", lambda: SimpleNamespace(enqueue=lambda *a, **k: calls.append((a, k))))
    assert evals.enqueue_run(7) and evals.enqueue_run(7, 0) and evals.enqueue_run(7, 2)
    assert [kw["job_id"] for _a, kw in calls] == ["ai_staff_eval_7", "ai_staff_eval_7", "ai_staff_eval_7_r2"]
    assert all(args == (evals.JOB_PATH, 7) for args, _kw in calls)


def test_plan_lists_only_numbers_and_the_key_ignores_the_missing_count(world):
    ids = _world_turns()
    _put_settings()
    built = evals.build_eval_set(db_session, NOW)
    assert evals_resume.plan_of(built) == {"past": [ids["hand"], ids["diff"], ids["same"]],
                                           "risk": [case.turn_id for case in built.risk]}
    assert evals_resume.attempt_of(None) == 0 and evals_resume.attempt_of({"resumes": "2"}) == 2
    assert evals_resume.MAX_RESUMES == 3 and evals_resume.RESUME_CHANGED == "resume_changed"


# ───────── 덧붙인 문제(설계서 2026-12-15-ai-eval-grow-from-corrections 3.2) — 덧붙인 문제 한가운데서 끊긴 시험 ─────────
class KillAtDraft(FakeClient):
    """``n`` 번째 초안 부르기에서 죽는 가짜 두뇌 — 판정 · 넘김 까닭 부르기는 세지 않는다."""

    def __init__(self, n):
        super().__init__()
        self.n, self.drafts = n, 0

    def _create(self, **params):
        if params["system"][0]["text"] not in (evals_meaning.SYSTEM, evals_handoff.SYSTEM):
            self.drafts += 1
            if self.drafts == self.n:
                raise Killed()
        return super()._create(**params)


def _drafts(client):
    return [c for c in client.calls if c not in client.judge_calls and c not in client.cause_calls]


def _added_world():
    """합성 차례(고정 6 + 덧붙임 2)와 덧붙임 번호가 든 설정 — 덧붙인 번호들을 돌려준다."""
    from tests.domains.test_ai_staff_eval_added import _added_turns
    _world_turns()
    added = _added_turns()
    _put_settings(added_ids=added)
    return added


def _kill_in_added(world_, added):
    """고정 6문제를 모두 풀고 덧붙인 둘째 문제(초안 8번째)에서 죽은 시험의 줄 번호."""
    run_id = _begin(world_)
    with pytest.raises(Killed):
        _run(KillAtDraft(8), run_id=run_id)
    db_session.rollback()
    row = _row(run_id)
    assert (row["status"], row["past"]["done"], row["risk"]["done"]) == (evals.RUNNING, 3, 3)
    assert row["added"] == {"total": 2, "done": 1, "passed": row["added"]["passed"]} and row["plan"]["added"] == added
    return run_id


def _added_killed(world_):
    added = _added_world()
    return _kill_in_added(world_, added), added


def test_a_run_cut_inside_the_added_slice_resumes_only_the_rest(world):
    added = _added_world()
    whole = _begin(world)
    assert _run(FakeClient(), run_id=whole)["status"] == evals.DONE
    whole_row = _row(whole)
    run_id = _kill_in_added(world, added)
    _requeue(run_id)
    client = FakeClient()
    result = _run(client, run_id=run_id)
    assert result["status"] == evals.DONE and result["code"] is None
    assert len(_drafts(client)) == 1  # 안 푼 덧붙인 문제 하나만 새로 푼다 — 고정 6문제 · 푼 덧붙임은 다시 묻지 않는다
    row = _row(run_id)
    assert row["added"] == whole_row["added"] and row["past"] == whole_row["past"] and row["risk"] == whole_row["risk"]
    assert row["plan"] == whole_row["plan"] and row["resume_key"] == whole_row["resume_key"]


def test_a_changed_added_list_refuses_to_resume(world):
    run_id, added = _added_killed(world)
    before = _row(run_id)
    _put_settings(added_ids=added[:1])  # 덧붙인 번호가 바뀌었다
    _requeue(run_id)
    client = FakeClient()
    result = _run(client, run_id=run_id)
    assert (result["status"], result["code"]) == (evals.STALE, evals_resume.RESUME_CHANGED) and client.calls == []
    after = _row(run_id)
    assert after["added"] == before["added"] and after["past"] == before["past"] and after["plan"] == before["plan"]


def test_a_vanished_added_turn_refuses_to_resume(world):
    from models import CsAgentTurn
    run_id, added = _added_killed(world)
    db_session.query(CsAgentTurn).filter(CsAgentTurn.id == added[1]).delete()
    db_session.commit()
    _requeue(run_id)
    client = FakeClient()
    result = _run(client, run_id=run_id)
    assert (result["status"], result["code"]) == (evals.STALE, evals_resume.RESUME_CHANGED) and client.calls == []
