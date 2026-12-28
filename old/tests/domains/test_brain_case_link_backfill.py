"""지난 상담 사례 한 번 잇기 스크립트(``scripts/maintenance/brain_case_link_backfill.py``) — ``--apply`` 없이는 사례 칸 · 벡터에 한 줄도
안 적힌다 · 벡터 없는 사례는 미리 보기에서 판정하지 않는다 · ``--max-usd`` 에서 멈추고 이어 돌려도 다시 안 묻는다 · ``--eval`` 은 적지 않고
맞음 · 틀림 · 없음을 센다 · ``--undo-version`` · ``--embed`` · 운영 승인 표시 · 출력에 손님 글 · 지식 키가 없다.

합성 지식 · 합성 사례 · 가짜 학습 모델 · 가짜 벡터만(네트워크 0).
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
from decimal import Decimal

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain import case_link as link
from foms.services.brain.chat_settings import EMBED_FIELD
from foms.services.brain.embeddings import embedder_source
from models import CsAgentTurn
from tests.domains.test_brain_case_link import CASES, DOOR, MEANING, SHELF, Judge, world  # noqa: F401 — world 는 fixture
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import on
from tests.support.brain_chat_support import chat_on, fake_embedder
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "brain_case_link_backfill.py"


def load_script():
    spec = importlib.util.spec_from_file_location("brain_case_link_backfill_ut", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def script(world, monkeypatch):  # noqa: F811
    module = load_script()
    monkeypatch.setattr(module, "resolve_environment", lambda: "local")
    on()  # 하루 걸음 스위치(case_link_enabled)는 꺼둔 채 — 스크립트는 그 스위치를 보지 않는다
    return module


def go(script, capsys, *argv, client=None):
    with embedder_source(fake_embedder(MEANING)):
        code = script.run(list(argv), client=client)
    printed = capsys.readouterr().out
    assert all(word not in printed for word in CASES) and "합성" not in printed  # 손님 글 · 지식 글은 내지 않는다
    assert DOOR not in printed and SHELF not in printed  # 지식 키도 내지 않는다
    return code, json.loads(printed)


def turns():
    db_session.expire_all()
    return {t.masked_question: t for t in db_session.scalars(select(CsAgentTurn))}


def written():
    return {q: t.knowledge_link for q, t in turns().items()}


def vector_count():
    return len(link.case_vectors(db_session, [t.id for t in turns().values()]))


def test_preview_writes_nothing_and_skips_cases_without_a_vector(script, capsys):
    client = Judge({})
    code, out = go(script, capsys, client=client)
    assert code == 0 and out["applied"] is False and out["mode"] == "link" and out["environment"] == "local"
    assert (out["seen"], out["judged"], out["skipped"], out["no_vector"]) == (5, 0, 1, 4)
    assert client.params == [] and out["spent_usd"] == "0"  # 벡터가 없으면 모델도 안 부른다
    assert all(value is None for value in written().values()) and vector_count() == 0


def test_preview_still_judges_but_never_writes_and_apply_then_writes_what_the_preview_counted(script, capsys):
    assert go(script, capsys, "--embed", "--apply")[1]["embedded"] == 4
    client = Judge({})
    code, preview = go(script, capsys, client=client)
    assert code == 0 and (preview["judged"], preview["keyed"], preview["skipped"], preview["no_vector"]) == (4, 1, 1, 0)  # mid 는 키는 남되 안 센다
    assert preview["by_conf"] == {"high": 1, "mid": 1, "low": 1, "none": 1} and len(client.params) == 4
    assert Decimal(preview["spent_usd"]) > 0 and preview["remaining"] == 5 and preview["halted"] is None
    assert all(value is None for value in written().values())  # 미리 보기는 한 줄도 안 적는다
    assert link.read_summary(db_session) is None
    code, real = go(script, capsys, "--apply", client=client)
    assert code == 0 and real["applied"] is True
    assert {k: real[k] for k in ("judged", "keyed", "by_conf", "skipped")} == {k: preview[k] for k in ("judged", "keyed", "by_conf", "skipped")}
    found = written()
    assert found["문짝 높음"]["key"] == DOOR and found["선반 중간"]["key"] == SHELF
    assert found["문짝 낮음"]["key"] is None and found["문짝 낮음"]["conf"] == "low" and found["배송 없음"]["topic"] == "배송 일정"
    assert found[""]["conf"] == "skip" and real["remaining"] == 0
    assert link.read_summary(db_session)["total"] == 1  # 적은 뒤 요약도 새로 센다


def test_max_usd_stops_the_run_and_a_rerun_resumes_without_asking_again(script, capsys):
    go(script, capsys, "--embed", "--apply")
    _code, preview = go(script, capsys, client=Judge({}))
    one_call = Decimal(preview["spent_usd"]) / preview["judged"]
    client = Judge({})
    code, first = go(script, capsys, "--apply", "--max-usd", str(one_call * Decimal("1.5")), client=client)
    assert code == 0 and first["halted"] == "max_usd" and first["judged"] == 2 and len(client.params) == 2
    assert first["remaining"] == 2 and Decimal(first["spent_usd"]) == one_call * 2
    code, rest = go(script, capsys, "--apply", client=client)
    assert code == 0 and rest["halted"] is None and rest["judged"] == 2 and len(client.params) == 4  # 적힌 사례는 다시 안 묻는다
    assert all(value is not None for value in written().values())


def test_limit_caps_how_many_cases_are_taken(script, capsys):
    go(script, capsys, "--embed", "--apply")
    client = Judge({})
    _code, out = go(script, capsys, "--limit", "3", "--apply", client=client)
    assert out["seen"] == 3 and len(client.params) == 2 and out["remaining"] == 2  # 첫 사례는 쓸 수 없어 적고 넘어간다


def test_eval_counts_right_wrong_and_none_without_writing(script, capsys):
    go(script, capsys, "--embed", "--apply")
    ids = {q: t.id for q, t in turns().items()}
    for question in ("문짝 높음", "선반 중간", "문짝 낮음", "배송 없음"):  # 정답은 모두 문 안내 — 선반 · 없음은 틀리거나 없음이 된다
        db_session.add(BrainChange(op="update", item_key=DOOR, evidence=[f"case:{ids[question]}", "staff:synth"], grade="A",
                                   status="applied", proposed_by="synth"))
    db_session.add(BrainChange(op="update", item_key=DOOR, evidence=[f"case:{ids['문짝 높음']}"], grade="A", status="open",
                               proposed_by="synth"))  # 안 반영된 제안은 정답이 아니다
    db_session.commit()
    before = vector_count()
    client = Judge({})
    code, out = go(script, capsys, "--eval", "10", client=client)
    assert code == 0 and out["mode"] == "eval" and (out["known_cases"], out["usable"], out["evaluated"]) == (4, 4, 4)
    assert (out["right"], out["wrong"], out["none"]) == (2, 1, 1) and out["answer_in_candidates"] == 4
    assert out["by_conf"]["high"] == {"right": 1, "wrong": 0, "none": 0, "right_rate": 1.0}
    assert out["by_conf"]["mid"] == {"right": 0, "wrong": 1, "none": 0, "right_rate": 0.0}
    assert out["by_conf"]["low"]["right"] == 1 and out["by_conf"]["none"]["none"] == 1 and out["keyed_right_rate"] == 1.0  # 받침에 세는 high 만
    assert len(client.params) == 4 and Decimal(out["spent_usd"]) > 0
    assert all(value is None for value in written().values()) and vector_count() == before  # 적지 않았다
    code, out = go(script, capsys, "--eval", "2", client=Judge({}))
    assert out["evaluated"] == 2
    code, out = go(script, capsys, "--eval", "2", "--apply")
    assert (code, out["error"]) == (1, "EVAL_NEVER_WRITES")


def test_eval_leaves_out_cases_without_a_vector(script, capsys):
    ids = {q: t.id for q, t in turns().items()}
    db_session.add(BrainChange(op="update", item_key=DOOR, evidence=[f"case:{ids['문짝 높음']}"], grade="A", status="applied",
                               proposed_by="synth"))
    db_session.commit()
    client = Judge({})
    _code, out = go(script, capsys, "--eval", "5", client=client)
    assert (out["usable"], out["no_vector"], out["evaluated"]) == (1, 1, 0) and client.params == []


def test_undo_version_needs_apply_and_can_drop_one_confidence_only(script, capsys):
    go(script, capsys, "--embed", "--apply")
    go(script, capsys, "--apply", client=Judge({}))
    code, out = go(script, capsys, "--undo-version", "1", "--drop-conf", "low")
    assert (code, out["cleared"], out["applied"]) == (0, 1, False) and written()["문짝 낮음"] is not None  # 미리 보기는 수만
    code, out = go(script, capsys, "--undo-version", "1", "--drop-conf", "low", "--apply")
    assert (code, out["cleared"]) == (0, 1) and written()["문짝 낮음"] is None and written()["문짝 높음"] is not None
    assert go(script, capsys, "--undo-version", "2", "--apply")[1]["cleared"] == 0  # 다른 판은 그대로
    assert go(script, capsys, "--undo-version", "1", "--apply")[1]["cleared"] == 4
    assert all(value is None for value in written().values())
    code, out = go(script, capsys, "--drop-conf", "low")
    assert (code, out["error"]) == (1, "DROP_CONF_NEEDS_UNDO")


def test_embed_counts_first_then_fills_only_the_missing_vectors(script, capsys):
    code, out = go(script, capsys, "--embed")
    assert (code, out["mode"], out["missing"], out["embedded"]) == (0, "embed", 4, 0) and vector_count() == 0
    assert Decimal(out["estimate_usd"]) >= 0
    code, out = go(script, capsys, "--embed", "--apply")
    assert (code, out["embedded"], out["halted"]) == (0, 4, None) and vector_count() == 4
    assert go(script, capsys, "--embed", "--apply")[1]["missing"] == 0  # 있는 것은 다시 안 만든다


def test_not_ready_stops_without_writing(script, capsys):
    chat_on(db_session, **{EMBED_FIELD: False})
    client = Judge({})
    code, out = go(script, capsys, "--apply", client=client)
    assert code == 3 and out["halted"].startswith("embed_off") and client.params == []
    assert all(value is None for value in written().values())


def test_a_spend_cap_reached_mid_run_is_a_stop_not_a_crash(script, capsys, monkeypatch):
    go(script, capsys, "--embed", "--apply")
    from foms.services.cs_agent.brain_spend import SpendCapReached  # 이 일을 부르는 쪽(두뇌 구역)이 옛 모듈을 쓴다

    def refuse(*_a, **_k):
        raise SpendCapReached("learning_cap")

    monkeypatch.setattr("foms.services.brain.case_link_judge.call_learning", refuse)
    code, out = go(script, capsys, "--apply", client=Judge({}))
    assert code == 3 and out["halted"].startswith("brain_") and out["judged"] == 0
    assert all(value is None or value["conf"] == "skip" for value in written().values())


@pytest.mark.parametrize("environment", ["production", "unknown-remote"])
def test_remote_apply_needs_the_owner_approval_flag(script, capsys, monkeypatch, environment):
    monkeypatch.setattr(script, "resolve_environment", lambda: environment)
    monkeypatch.setattr(script.TOOL, "target_environment", lambda env, *_a: env)
    go(script, capsys, "--embed")
    code, out = go(script, capsys, "--apply", client=Judge({}))
    assert (code, out["error"], out["environment"]) == (1, "OWNER_APPROVAL_REQUIRED", environment)
    assert vector_count() == 0 and all(value is None for value in written().values())
    for flags in (("--embed", "--apply"), ("--undo-version", "1", "--apply")):
        assert go(script, capsys, *flags)[1]["error"] == "OWNER_APPROVAL_REQUIRED"
    code, out = go(script, capsys, "--embed")  # 미리 보기는 막지 않는다
    assert code == 0 and out["missing"] == 4
    code, out = go(script, capsys, "--embed", "--apply", "--i-have-owner-approval")
    assert code == 0 and out["embedded"] == 4


def test_bad_numbers_and_since_are_refused_or_filter(script, capsys):
    assert go(script, capsys, "--limit", "0")[1]["error"] == "BAD_NUMBER"
    assert go(script, capsys, "--max-usd", "-1")[1]["error"] == "BAD_NUMBER"
    go(script, capsys, "--embed", "--apply")
    _code, out = go(script, capsys, "--since", "2099-01-01", client=Judge({}))
    assert (out["pending_before"], out["seen"], out["judged"]) == (0, 0, 0)
