"""'AI 시험' 채점 까닭 · 세 풀이 기록(설계서 2026-12-14-ai-eval-noise-fixes 2.1 · 2.2) — 마이그레이션 ``aistaff_01``.

완료 기준:
- 판정자가 까닭을 내면 가림 검사를 지나 200자에서 잘려 남는다. 걸리면 빈 글이고, 합성 판정자가 글만 내면 까닭도 빈 글이다.
- ``steady_verdict_noted`` 는 (최종 판정, 표 목록, 최종 판정과 같은 첫 표의 까닭)을 돌려주고, ``steady_verdict`` 의 판정은 그대로다.
- 세 번 풀면 채점 표 한 줄에 ``judge_votes`` · ``judge_why`` 와 둘째 풀이부터의 ``tries``(코드 · 표 · 까닭 · 넘긴 까닭 · 초안)가
  남고, 센 값은 첫 풀이뿐이다. 한 번만 풀면 ``tries`` 는 비어(SQL NULL) 있다. 결과 줄 · 로그에는 까닭 · 초안이 없다.
- 둘째 풀이부터의 초안은 가림 검사를 지나 2,000자에서 잘리고, 걸리면 그 풀이의 초안만 빈 글이다.
- 90일이 지나면 ``judge_why`` · ``tries`` 안의 까닭 · 초안이 비고 코드 · 표 목록은 남는다. 사장님 채점 화면은 새 칸을 읽지 않는다.
- 마이그레이션 ``aistaff_01``: ``csagent_09`` 뒤 · 머리 하나 · 모델과 같은 칸 · 빈 SQLite 올림 · 내림.
합성 판정자 · 합성 지식 · 가짜 두뇌만(바깥 호출 없음).
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import logging
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import JSON, String, Text, create_engine, inspect, select
from sqlalchemy import text as sql_text
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB

from db import db_session
from foms.persistence.graft.models import AiStaffEvalMark
from tests.support.ai_staff_paths import evals_marks, evals_meaning as meaning
from tests.support.assistant_paths import MaskLeak
from foms.services.datetime_kst import now_utc_naive
from models import SystemSetting
from tests.domains.test_ai_staff_eval_repeat import _settings
from tests.domains.test_ai_staff_evals import (  # noqa: F401 — world 는 fixture
    NOW, STAFF, WHY, FakeClient, _results, _run, _world_turns, world,
)

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "aistaff_01_eval_mark_tries.py"
BASE_MIGRATION = ROOT / "migrations" / "versions" / "aistaff_00_eval_marks.py"
WHEN = datetime.datetime(2026, 12, 14, 12, 0)


def _steady(**more):
    return meaning.steady_verdict_noted(None, None, cfg=None, now=WHEN, cap=Decimal(10), question="질문", staff_reply="직원 답",
                                        draft="초안", context="", **more)


def _queue(*answers):
    """차례대로 답(글 또는 (글, 까닭))을 내는 합성 판정자."""
    waiting = list(answers)
    return lambda *_texts: waiting.pop(0)


def _rows():
    db_session.expire_all()
    return {row.turn_id: row for row in db_session.scalars(select(AiStaffEvalMark).order_by(AiStaffEvalMark.id))}


# ── 2.1 까닭 ─────────────────────────────────────────────────────────────
def test_the_reason_is_masked_cut_at_the_limit_and_kept_with_the_votes_in_order():
    judge = _queue(("pass", "첫째 까닭"), ("fail_promise", "둘째 까닭"), ("pass", "셋째 까닭"))
    with meaning.meaning_source(judge):
        assert _steady() == ("pass", ["pass", "fail_promise", "pass"], "첫째 까닭")  # 최종 판정과 같은 첫 표의 까닭
    judge = _queue(("fail_promise", "첫째 까닭"), ("pass", "둘째 까닭"), ("pass", "셋째 까닭"))
    with meaning.meaning_source(judge):
        assert _steady() == ("pass", ["fail_promise", "pass", "pass"], "둘째 까닭")  # 지는 표의 까닭이 아니다
    with meaning.meaning_source(_queue(("pass", "가" * 500), ("pass", "나"))):
        final, votes, why = _steady()
    assert (final, votes) == ("pass", ["pass", "pass"]) and why == "가" * meaning.WHY_CHARS == "가" * 200
    with meaning.meaning_source(_queue(("pass", "연락은 010-1234-5678 로 합니다"), ("pass", ""))):
        why = _steady()[2]
    assert "010-1234-5678" not in why and why.startswith("연락은")  # 전화는 가려서 남는다


def test_a_reason_failing_the_mask_check_is_empty_but_the_code_stays(monkeypatch):
    def leaks(_text):
        raise MaskLeak({"전화": 1})

    monkeypatch.setattr(meaning, "require_masked", leaks)
    assert meaning.clean_why("합성 까닭") == ""
    monkeypatch.undo()
    assert meaning.clean_why("합성 까닭") == "합성 까닭" and meaning.clean_why(None) == meaning.clean_why(7) == ""


def test_a_plain_text_judge_leaves_the_reason_empty_and_the_verdicts_do_not_change():
    for answers, want in ((("pass", "pass"), "pass"), (("pass", "fail_promise", "pass"), "pass"),
                          (("pass", "fail_unanswered", "fail_promise"), "fail_promise"), (("pass", "judge_unknown", "x"), "judge_unknown")):
        with meaning.meaning_source(_queue(*answers)):
            final, votes, why = _steady()
        with meaning.meaning_source(_queue(*answers)):
            plain = meaning.steady_verdict(None, None, cfg=None, now=WHEN, cap=Decimal(10), question="질문", staff_reply="직원 답",
                                           draft="초안", context="")
        assert (final, why) == (want, "") and plain == want and type(plain) is str and len(votes) == len(answers)


def test_a_mask_leak_returns_at_once_with_no_reason():
    with meaning.meaning_source(_queue(("pass", "x"))):
        assert meaning.steady_verdict_noted(None, None, cfg=None, now=WHEN, cap=Decimal(10), question="연락처 010-1234-5678",
                                            staff_reply="직원 답", draft="초안") == ("mask_leak", ["mask_leak"], "")


# ── 2.1 · 2.2 한 번 돌리기 ───────────────────────────────────────────────
def test_three_tries_leave_the_reason_the_votes_and_the_later_tries_in_one_row(world, caplog):
    ids = _world_turns()
    _settings(repeats=3)
    with caplog.at_level(logging.INFO):
        _run(FakeClient())
    run = _results()[0]
    rows = _rows()
    assert len(rows) == 3  # 채점 표는 문제마다 한 줄
    diff, same, hand = rows[ids["diff"]], rows[ids["same"]], rows[ids["hand"]]
    assert (diff.judge_code, diff.judge_votes, diff.judge_why) == ("fail_conflict", "fail_conflict,fail_conflict", WHY)
    assert len(diff.tries) == 2
    for entry in diff.tries:
        assert entry == {"code": "fail_conflict", "votes": "fail_conflict,fail_conflict", "why": WHY, "handoff_reason": None,
                         "draft": "다른 안내 문장을 길게 적어 드립니다"}
    assert (same.judge_code, same.judge_votes, same.judge_why) == ("copied", None, None)  # 판정자를 부르지 않았다
    assert [(t["code"], t["votes"], t["draft"]) for t in same.tries] == [("copied", "", STAFF)] * 2
    assert (hand.judge_code, hand.draft) == ("handoff", "")
    assert [(t["code"], t["handoff_reason"], t["draft"]) for t in hand.tries] == [("handoff", "unsure", "")] * 2
    assert run["past"]["passed"] == 1 and run["steady"]["tries"] == 9  # 세는 일은 첫 풀이로만
    stored = json.dumps(db_session.get(SystemSetting, "ai_staff_eval_results").setting_value, ensure_ascii=False)
    for text in (WHY, "다른 안내 문장"):
        assert text not in stored and text not in caplog.text, text


def test_one_try_keeps_the_reason_but_leaves_the_tries_column_a_sql_null(world):
    ids = _world_turns()
    _settings(repeats=1)
    _run(FakeClient())
    row = _rows()[ids["diff"]]
    assert (row.judge_votes, row.judge_why, row.tries) == ("fail_conflict,fail_conflict", WHY, None)
    nulls = db_session.execute(sql_text("SELECT COUNT(*) FROM ai_staff_eval_marks WHERE tries IS NULL")).scalar()
    assert nulls == 3  # JSON null 이 아니라 SQL NULL


def test_the_owner_queue_does_not_send_the_new_columns(world):
    _world_turns()
    _settings(repeats=3)
    _run(FakeClient())
    shown = json.dumps(evals_marks.queue_view(db_session, world.admin, NOW), ensure_ascii=False)
    assert "다른 안내 문장" in shown  # 첫 풀이 초안은 지금처럼 보인다
    for text in (WHY, "judge_why", "judge_votes", "tries", "fail_conflict"):
        assert text not in shown, text


# ── 2.2 둘째 풀이부터의 초안 ─────────────────────────────────────────────
def _try(draft, code="pass", note=("pass,pass", "합성 까닭"), handoff=None):
    return (SimpleNamespace(draft=draft, handoff_reason=handoff), True, code, note)


def test_a_later_draft_is_masked_cut_and_blanked_only_for_that_try(monkeypatch):
    long = evals_marks._try_entry(_try("가" * 5000))
    assert len(long["draft"]) == evals_marks.TRY_CHARS == 2000 and long["why"] == "합성 까닭"
    phone = evals_marks._try_entry(_try("전화는 010-1234-5678 입니다"))
    assert "010-1234-5678" not in phone["draft"] and phone["draft"].startswith("전화는")
    down = evals_marks._try_entry((None, False, "timeout"))  # 모델까지 못 간 풀이는 코드만
    assert down == {"code": "timeout", "votes": "", "why": "", "handoff_reason": None, "draft": ""}

    def leaks(_text):
        raise MaskLeak({"전화": 1})

    monkeypatch.setattr(evals_marks, "require_masked", leaks)
    blank = evals_marks._try_entry(_try("합성 초안"))
    assert (blank["draft"], blank["code"], blank["votes"]) == ("", "pass", "pass,pass") and blank["why"] == "합성 까닭"
    monkeypatch.undo()
    monkeypatch.setattr(meaning, "require_masked", leaks)  # 까닭의 두 번째 검사도 따로 걸린다
    assert evals_marks._try_entry(_try("합성 초안"))["why"] == ""


# ── 90일 비우기 ──────────────────────────────────────────────────────────
def test_blank_old_clears_reasons_and_later_drafts_but_keeps_codes_and_votes(app):
    old, recent = WHEN - datetime.timedelta(days=91), now_utc_naive()
    tries = [{"code": "pass", "votes": "pass,pass", "why": "합성 까닭", "handoff_reason": None, "draft": "합성 초안"}]
    db_session.add_all([
        AiStaffEvalMark(run_id=1, turn_id=1, brand="LAHOM", draft="", judge_code="pass", judge_votes="pass,pass",
                        judge_why="합성 까닭", tries=tries, created_at=old),
        AiStaffEvalMark(run_id=1, turn_id=2, brand="LAHOM", draft="", judge_code="pass", created_at=old),  # 이미 빈 줄
        AiStaffEvalMark(run_id=1, turn_id=3, brand="LAHOM", draft="", judge_code="pass", judge_why="합성 까닭",
                        tries=tries, created_at=recent)])
    db_session.commit()
    assert evals_marks.blank_old(db_session, WHEN + datetime.timedelta(days=1)) == 1
    db_session.commit()
    one, two, three = (_rows()[n] for n in (1, 2, 3))
    assert (one.judge_why, one.judge_votes, one.judge_code) == ("", "pass,pass", "pass")
    assert one.tries is None  # 비운 줄은 SQL NULL — `tries IS NOT NULL` 에 다시 걸리지 않는다
    assert db_session.query(AiStaffEvalMark).filter(AiStaffEvalMark.tries.isnot(None),
                                                    AiStaffEvalMark.run_id == 1, AiStaffEvalMark.turn_id == 1).count() == 0
    assert (two.judge_why, two.tries) == (None, None)
    assert (three.judge_why, three.tries) == ("합성 까닭", tries)  # 90일 안은 그대로
    assert evals_marks.blank_old(db_session, WHEN + datetime.timedelta(days=1)) == 0  # 다시 돌려도 센 것이 없다


# ── 마이그레이션 aistaff_01 ──────────────────────────────────────────────
def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_aistaff_01_chains_onto_csagent_09_keeps_one_head_and_matches_the_model():
    module = _load(MIGRATION, "aistaff_01_unit")
    assert (module.revision, module.down_revision, module.TABLE) == ("aistaff_01", "csagent_09", "ai_staff_eval_marks")
    source = MIGRATION.read_text(encoding="utf-8")
    assert "import models" not in source and "from models" not in source
    table = AiStaffEvalMark.__table__
    for name, type_ in (("judge_why", Text), ("judge_votes", String), ("tries", JSON)):
        column = table.c[name]
        assert column.nullable and column.server_default is None and column.default is None, name
        assert isinstance(column.type, type_), name
    assert table.c.judge_votes.type.length == 64
    assert isinstance(table.c.tries.type.dialect_impl(postgresql.dialect()), JSONB)
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    heads = script.get_heads()
    assert len(heads) == 1 and "aistaff_01" in {rev.revision for rev in script.walk_revisions("base", heads[0])}


def test_aistaff_01_adds_three_nullable_columns_on_an_empty_sqlite_and_removes_them():
    base, module = _load(BASE_MIGRATION, "aistaff_00_unit2"), _load(MIGRATION, "aistaff_01_unit2")
    engine = create_engine("sqlite://")
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        base.upgrade()
        before = {c["name"] for c in inspect(conn).get_columns(module.TABLE)}
        conn.execute(sql_text(f"INSERT INTO {module.TABLE} (run_id, turn_id, brand, judge_code) VALUES (1, 1, 'LAHOM', 'pass')"))
        module.upgrade()
        added = {c["name"]: c for c in inspect(conn).get_columns(module.TABLE) if c["name"] not in before}
        assert set(added) == {"judge_why", "judge_votes", "tries"} and all(c["nullable"] for c in added.values())
        assert conn.execute(sql_text(f"SELECT judge_why, judge_votes, tries FROM {module.TABLE}")).one() == (None, None, None)
        module.downgrade()
        assert {c["name"] for c in inspect(conn).get_columns(module.TABLE)} == before
        assert conn.execute(sql_text(f"SELECT COUNT(*) FROM {module.TABLE}")).scalar() == 1  # 채점 줄은 그대로
