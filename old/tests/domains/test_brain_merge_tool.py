"""합치기 카드 관리자 스크립트(``scripts/maintenance/brain_merge_cards.py`` — 설계 글 2026-11-29 5절).

- 미리 돌려 보기는 쓰기 0 이고 수만 낸다(만들 수 · 막힌 까닭 코드 · 옮김 / 뺌 / 그대로 연결 수 — 글 · 이름 없음).
- local · staging 밖은 승인 표시 없이 넣지 않는다(미리 돌려 보기는 막지 않는다).
- 하루 상한 · 다시 돌려도 열린 같은 카드는 또 만들지 않는다.
합성 계정 · 합성 지식만(손님 글 · 직원 이름 · 금액 · 회사 지식 글 없음 · 네트워크 0).
"""

from __future__ import annotations

import importlib.util
import io
import json
import pathlib
import types

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.constants import MERGE_ACTION
from tests.support.brain_merge_support import KEEP, RETIRE, WHY, lahom, merge_world
from tests.support.brain_support import create

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "brain_merge_cards.py"
GROUP = {"keep": KEEP, "retire": RETIRE, "text": "합성 문 높이는 600 이고 시공은 2일", "why": WHY}
SMALL = {"keep": "lahom/mg-small-keep", "retire": ["lahom/mg-small-copy"], "why": WHY}
OTHER = "lahom/mg-small-other"
HAUD = {"keep": OTHER, "retire": ["haud/mg-small"], "why": WHY}


@pytest.fixture
def world(app):
    made = merge_world(db_session)
    admin = made["admin"]
    lahom(db_session, admin, "lahom/mg-small-keep", item_type="term", name="합성 작은 낱말")
    lahom(db_session, admin, "lahom/mg-small-copy", item_type="term", name="합성 작은 낱말 두 벌")
    lahom(db_session, admin, OTHER, item_type="term", name="합성 다른 낱말")
    create(db_session, admin, "haud/mg-small", item_type="term", brand="HAUD", name="합성 하우드 낱말")
    db_session.commit()
    return made


def load_script():
    spec = importlib.util.spec_from_file_location("brain_merge_cards_ut", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def script(monkeypatch):
    module = load_script()
    monkeypatch.setattr(module, "resolve_environment", lambda: "local")
    return module


def cards():
    db_session.expire_all()
    return db_session.scalar(select(func.count(BrainChange.id)).where(BrainChange.action == MERGE_ACTION))


def run(script, capsys, *argv):
    code = script.run(list(argv))
    printed = capsys.readouterr().out
    assert "합성" not in printed and KEEP not in printed  # 글 · 이름 · 키는 내지 않는다
    return code, json.loads(printed)


def write(tmp_path, *groups):
    path = tmp_path / "synth_groups.json"
    path.write_text(json.dumps({"groups": list(groups)}, ensure_ascii=False), encoding="utf-8")
    return str(path)


def test_dry_run_writes_nothing_and_prints_counts_only(world, script, capsys, tmp_path):
    path = write(tmp_path, GROUP, SMALL, HAUD, {"keep": OTHER}, "not a group",
                 {"keep": "lahom/mg-q", "retire": [OTHER], "text": "합성 높이는 700", "why": WHY}, GROUP)
    code, out = run(script, capsys, "--groups", path)
    assert code == 0 and out["applied"] is False and cards() == 0
    assert (out["groups"], out["made"], out["left"]) == (7, 2, 0)
    assert out["links"] == {"move": 2, "drop": 2, "stay": 5}
    assert out["blocked"] == {"already_open": 1, "brand": 1, "gate_numbers": 1, "group_shape": 1, "shape": 1}
    code, out = run(script, capsys, "--groups", str(tmp_path / "none.json"))
    assert (code, out["error"]) == (1, "GROUPS_UNREADABLE")


def test_apply_files_cards_once_and_a_rerun_does_not_repeat(world, script, capsys, tmp_path):
    path = write(tmp_path, GROUP, SMALL)
    code, out = run(script, capsys, "--groups", path, "--apply")
    assert code == 0 and out["applied"] is True and out["made"] == 2 and cards() == 2
    code, out = run(script, capsys, "--groups", path, "--apply")
    assert (out["made"], out["blocked"]) == (0, {"already_open": 2}) and cards() == 2


def test_the_daily_cap_leaves_the_rest_for_another_day(world, script, capsys, tmp_path):
    path = write(tmp_path, GROUP, SMALL)
    code, out = run(script, capsys, "--groups", path, "--apply", "--max-per-day", "1")
    assert (code, out["made"], out["left"], out["room"]) == (0, 1, 1, 1) and cards() == 1
    code, out = run(script, capsys, "--groups", path, "--apply", "--max-per-day", "1")
    assert (out["made"], out["left"], out["room"], out["blocked"]) == (0, 1, 0, {"already_open": 1}) and cards() == 1


def test_the_groups_file_can_come_from_stdin(world, script, capsys, monkeypatch):
    raw = json.dumps({"groups": [SMALL]}, ensure_ascii=False).encode("utf-8-sig")
    monkeypatch.setattr(script.sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(raw)))
    code, out = run(script, capsys, "--groups", "-")
    assert code == 0 and out["made"] == 1 and cards() == 0


@pytest.mark.parametrize("environment", ["production", "unknown-remote"])
def test_remote_apply_needs_the_owner_approval_flag(world, capsys, monkeypatch, tmp_path, environment):
    module = load_script()
    monkeypatch.setattr(module, "resolve_environment", lambda: environment)
    path = write(tmp_path, SMALL)
    code, out = run(module, capsys, "--groups", path, "--apply")
    assert (code, out["error"], out["environment"]) == (1, "OWNER_APPROVAL_REQUIRED", environment) and cards() == 0
    code, out = run(module, capsys, "--groups", path)  # 미리 돌려 보기는 막지 않는다(쓰기 0)
    assert code == 0 and out["made"] == 1 and cards() == 0
    code, out = run(module, capsys, "--groups", path, "--apply", "--i-have-owner-approval")
    assert code == 0 and out["applied"] is True and cards() == 1
