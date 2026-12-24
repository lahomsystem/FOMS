"""'AI 시험' ↔ 능력 질문 — (나) 시험에서 맞혔나(설계 글 2026-11-29-brain-cq-ruler 3.1 (나) · 2단계 · 5.3 · 사장님 11-29 답 3 · 4 · 5).

1. 마지막으로 점수를 낸 주간 시험(끝남 · 상한 · 시간 상한 · 도는 중 · 판정 자 2)의 채점 줄만 센다 — 옛 판정 자 · 줄 선 시험은 안 셈.
2. 사장님 채점이 AI 판정보다 먼저 · 옳은 넘김은 맞음 · 판정 못 받음은 안 셈 · 사람 판단 질문은 AI 판정으로는 옳은 넘김만 맞음.
3. 번호 없음(빈 목록)은 '번호 확인됨'으로 세고, 확인 표시 없는 번호는 점수에 세지 않는다.
4. 관리자 스크립트: 미리 돌려 보기는 쓰기 0 · 수만 · 모르는 질문 · 셋 이상 · 시험용이 아닌 차례 막기 · 운영은 승인 표시 없이 안 넣음.
합성 차례 · 합성 계정만(손님 글 · 직원 이름 · 금액 없음).
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import pathlib

import pytest
from sqlalchemy import func, select
from werkzeug.security import generate_password_hash

from db import db_session
from foms.persistence.graft.models import AiStaffEvalMark
from foms.services.ai_staff import evals
from foms.services.ai_staff.evals_cq import TAGS_KEY, cq_exam, read_tags, verdict
from foms.services.datetime_kst import now_utc_naive
from models import CsAgentTurn, SecurityLog, SystemSetting, User

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "eval_cq_tags.py"
NOW = datetime.datetime(2026, 11, 29, 3, 0)


def _turn(n: int, *, held_out: bool = True) -> int:
    row = CsAgentTurn(brand="LAHOM", chat_id=f"cq-chat-{n}", last_user_message_id=f"cq-m-{n}", state="posted",
                      masked_question="합성 질문", held_out=held_out, created_at=now_utc_naive())
    db_session.add(row)
    db_session.flush()
    return int(row.id)


def _runs(*runs: dict) -> None:
    db_session.add(SystemSetting(setting_key=evals.RESULTS_KEY, setting_value={"runs": list(runs)}))
    db_session.flush()


def _mark(run_id: int, turn_id: int, code: str, owner: str | None = None) -> None:
    db_session.add(AiStaffEvalMark(run_id=run_id, turn_id=turn_id, brand="LAHOM", draft="", judge_code=code,
                                   owner_answer=owner))
    db_session.flush()


def _tags(tags: dict, *, confirmed: bool = True) -> None:
    value = {"tags": tags, **({"confirmed_at": "2026-11-30", "confirmed_by": 1} if confirmed else {})}
    db_session.add(SystemSetting(setting_key=TAGS_KEY, setting_value=value))
    db_session.flush()


def _run(run_id: int, status: str = "done", judge: int = evals.JUDGE_VERSION) -> dict:
    return {"id": run_id, "status": status, "judge": judge, "started_at": "2026-11-25T01:00:00"}


def test_latest_scored_judge2_run_only(app):
    a, b = _turn(1), _turn(2)
    _runs(_run(1, judge=1), _run(2), _run(3, status="queued"))  # 새 것은 줄 섬 — 점수 없음 · 1 은 옛 판정 자
    for run_id in (1, 3):
        _mark(run_id, a, "fail_conflict")
    _mark(2, a, "pass")
    _mark(2, b, "pass")
    _tags({str(a): ["S05"], str(b): ["S05", "P03"]})
    got = cq_exam(db_session)
    assert got["run"] == 2 and got["run_at"] == "2026-11-25"
    assert got["by_cq"] == {"S05": {"right": 2, "judged": 2}, "P03": {"right": 1, "judged": 1}}
    db_session.query(SystemSetting).filter(SystemSetting.setting_key == evals.RESULTS_KEY).delete()
    _runs(_run(1, judge=1))  # 대조군: 지금 판정 자 시험이 없으면 (나) 값 없음
    assert cq_exam(db_session) is None


def test_owner_mark_overrides_ai_judge(app):
    a, b = _turn(1), _turn(2)
    _runs(_run(5))
    _mark(5, a, "pass", owner="bad")  # AI 통과 · 사장님 '안 돼요' → 틀림
    _mark(5, b, "fail_promise", owner="ok")  # AI 실패 · 사장님 '보내도 돼요' → 맞음
    _tags({str(a): ["E01"], str(b): ["E02"]})
    by = cq_exam(db_session)["by_cq"]
    assert by == {"E01": {"right": 0, "judged": 1}, "E02": {"right": 1, "judged": 1}}
    assert verdict("handoff", "handoff_right") is True and verdict("right_handoff", "should_answer") is False


def test_right_handoff_counts_right_unknown_skipped(app):
    turns = [_turn(n) for n in range(1, 6)]
    _runs(_run(7))
    for turn, code in zip(turns, ("right_handoff", "copied", "handoff", "judge_unknown", "unsupported")):
        _mark(7, turn, code)
    _tags({str(t): ["X01"] for t in turns})
    assert cq_exam(db_session)["by_cq"] == {"X01": {"right": 2, "judged": 4}}  # 판정 못 받음 하나는 안 셈
    assert verdict("pass", None, human=True) is False and verdict("right_handoff", None, human=True) is True
    assert verdict("mask_leak", None) is None and verdict("something_new", None) is None


def test_untagged_and_empty_tags(app):
    a, b, c = _turn(1), _turn(2), _turn(3)
    _runs(_run(9))
    for turn in (a, b, c):
        _mark(9, turn, "pass")
    _tags({str(a): [], str(b): ["E01"]})  # a = '번호 없음' 확인 · c = 번호 안 붙음
    got = cq_exam(db_session)
    assert (got["tagged"], got["untagged"]) == (2, 1) and got["by_cq"] == {"E01": {"right": 1, "judged": 1}}
    db_session.query(SystemSetting).filter(SystemSetting.setting_key == TAGS_KEY).delete()
    _tags({str(a): ["E01"], str(b): ["ZZZ"], "x": ["E01"], str(c): ["E01", "E02", "E03"]}, confirmed=False)
    assert read_tags(db_session) == {}  # 확인 표시 없는 번호는 세지 않는다
    db_session.query(SystemSetting).filter(SystemSetting.setting_key == TAGS_KEY).delete()
    _tags({str(a): ["E01"], str(b): ["ZZZ"], "x": ["E01"], str(c): ["E01", "E02", "E03"]})
    assert read_tags(db_session) == {a: ("E01",)}  # 모르는 번호 · 꼴 틀림 · 셋 이상은 뺀다
    assert cq_exam(db_session)["untagged"] == 2


# ── 관리자 스크립트 ───────────────────────────────────────────────────────
@pytest.fixture
def script(monkeypatch):
    spec = importlib.util.spec_from_file_location("eval_cq_tags_ut", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "resolve_environment", lambda: "local")
    return module


@pytest.fixture
def owner(app):
    user = User(username="cq_owner", password=generate_password_hash("pw"), role="ADMIN", name="합성", is_active=True)
    db_session.add(user)
    db_session.commit()
    return int(user.id)  # 스크립트가 세션을 닫는다 — 번호만 들고 간다


def _file(tmp_path, items) -> str:
    path = tmp_path / "tags.json"
    path.write_text(json.dumps({"items": items}), encoding="utf-8")
    return str(path)


def _out(capsys) -> dict:
    return json.loads(capsys.readouterr().out)


def test_tag_tool_dry_run_writes_nothing_counts_only(script, owner, tmp_path, capsys):
    a, b = _turn(1), _turn(2)
    db_session.commit()
    path = _file(tmp_path, [{"turn_id": a, "cq": ["S05", "P03"]}, {"turn_id": b, "cq": []}])
    assert script.run(["--tags", path]) == 0
    out = _out(capsys)
    assert out["ok"] and not out["applied"]
    assert (out["items"], out["with_cq"], out["no_cq"], out["cqs_touched"], out["new"]) == (2, 1, 1, 2, 2)
    assert db_session.get(SystemSetting, TAGS_KEY) is None  # 쓰기 0
    assert script.run(["--tags", path, "--apply"]) == 1 and _out(capsys)["error"] == "CONFIRMED_BY"  # 확인한 사람 꼭
    assert script.run(["--tags", path, "--apply", "--confirmed-by", str(owner)]) == 0
    assert _out(capsys)["applied"] is True
    db_session.expire_all()
    row = db_session.get(SystemSetting, TAGS_KEY)
    assert row.setting_value["tags"] == {str(a): ["S05", "P03"], str(b): []}
    assert row.setting_value["confirmed_by"] == owner and row.setting_value["confirmed_at"]
    log = db_session.scalars(select(SecurityLog).where(SecurityLog.action == "AI_STAFF_EVAL_CQ_TAGS")).one()
    assert log.detail["items"] == 2 and "S05" not in json.dumps(log.detail)  # 감사 줄은 수만


def test_tag_tool_refuses_unknown_cq_or_three_or_non_held_out(script, owner, tmp_path, capsys):
    a, lent = _turn(1), _turn(2, held_out=False)
    db_session.commit()
    cases = {"TAGS_UNKNOWN_CQ": [{"turn_id": a, "cq": ["Q99"]}],
             "TAGS_TOO_MANY": [{"turn_id": a, "cq": ["E01", "E02", "E03"]}],
             "TAGS_NOT_HELD_OUT": [{"turn_id": lent, "cq": ["E01"]}],
             "TAGS_TWICE": [{"turn_id": a, "cq": []}, {"turn_id": a, "cq": ["E01"]}],
             "TAGS_SHAPE": [{"turn_id": "a", "cq": ["E01"]}]}
    for code, items in cases.items():
        assert script.run(["--tags", _file(tmp_path, items), "--apply", "--confirmed-by", str(owner)]) == 1, code
        assert _out(capsys)["error"] == code
    db_session.expire_all()
    assert db_session.get(SystemSetting, TAGS_KEY) is None
    assert db_session.scalar(select(func.count(SecurityLog.id)).where(SecurityLog.action == "AI_STAFF_EVAL_CQ_TAGS")) == 0


def test_tag_tool_blocks_production_without_flag(script, owner, tmp_path, capsys, monkeypatch):
    a = _turn(1)
    db_session.commit()
    monkeypatch.setattr(script, "resolve_environment", lambda: "production")
    monkeypatch.setattr(script.TOOL, "target_environment", lambda *a, **k: "production")
    path = _file(tmp_path, [{"turn_id": a, "cq": ["E01"]}])
    assert script.run(["--tags", path, "--apply", "--confirmed-by", str(owner)]) == 1
    assert _out(capsys)["error"] == "OWNER_APPROVAL_REQUIRED"
    assert script.run(["--tags", path]) == 0 and _out(capsys)["applied"] is False  # 미리 돌려 보기는 막지 않는다
    db_session.expire_all()
    assert db_session.get(SystemSetting, TAGS_KEY) is None
