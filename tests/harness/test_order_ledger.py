"""장부 공통(order_ledger) 시험 — 설계서 §3.1 · §3.3 · [A] 원문 대조 규칙."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "harness" / "order_ledger.py"
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import order_ledger_checks as chk  # noqa: E402


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 뿌리와 임시 켜는 방식 파일."""
    root = tmp_path / "tasks"
    gate = tmp_path / "order_gate.json"
    gate.write_text((REPO / "docs/harness/policy/order_gate.json").read_text(encoding="utf-8"),
                    encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    return root


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True,
                          encoding="utf-8", env=os.environ.copy())


def fill(path: Path, count: int) -> None:
    for i in range(count):
        ol.append(path, "prompt", "test", prompt_id=str(i), text=f"글 {i}")


def test_gitignore_covers_tasks():
    r = subprocess.run(["git", "check-ignore", "-q", "docs/harness/runtime/tasks/x"], cwd=REPO)
    assert r.returncode == 0


def test_gate_file_initial_values():
    gate = json.loads((REPO / "docs/harness/policy/order_gate.json").read_text(encoding="utf-8"))
    assert gate["mode"] == "log" and gate["mockup_window"] == 3 and gate["brief"] == "start"


def test_two_processes_append_without_gap(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import order_ledger as ol\n"
            "for i in range(25): ol.append(sys.argv[2], 'prompt', 'p', prompt_id=str(i), text='x')\n")
    procs = [subprocess.Popen([sys.executable, "-c", code, str(TOOL.parent), str(path)],
                              env=os.environ.copy()) for _ in range(2)]
    assert [p.wait() for p in procs] == [0, 0]
    rows = ol.read(path)
    assert [r["n"] for r in rows] == list(range(1, 51))


def test_head_matches_last_line_every_append(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    for i in range(3):
        row = ol.append(path, "prompt", "t", prompt_id=str(i), text="a")
        head = json.loads(ol.head_path(path).read_text(encoding="utf-8"))
        assert head["n"] == row["n"] == i + 1


def test_deleting_middle_line_fails_verify(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 4)
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:1] + lines[2:]) + "\n", encoding="utf-8")
    r = run_cli("verify")
    assert r.returncode == 1, r.stdout


def test_truncating_last_line_fails_verify(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 4)
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    assert run_cli("verify").returncode == 1


def test_deleting_ledger_file_fails_verify(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 2)
    path.unlink()
    assert run_cli("verify").returncode == 1


def test_deleting_only_head_fails_verify(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 2)
    ol.head_path(path).unlink()
    assert run_cli("verify").returncode == 1


def test_intact_ledger_verify_zero(env):
    fill(env / "_sessions" / "s1" / "owner.jsonl", 3)
    assert run_cli("verify").returncode == 0


def test_unknown_kind_rejected(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    with pytest.raises(ol.LedgerError):
        ol.append(path, "no-such-kind", "t")
    with pytest.raises(ol.LedgerError):
        ol.append(path, "edit", "t")  # edits.jsonl 의 종류는 owner.jsonl 에 못 쓴다
    assert not path.exists()


def test_span_head_is_not_machine_head():
    assert not ol.is_machine_text('<span class="demo-amt">1</span> 이거 고쳐줘')
    assert ol.is_machine_text("<task-notification>done</task-notification>")
    assert ol.is_machine_text("  <agent-message from=x>")


def _ask_and_answer(env: Path, ask_q: str, picked: str) -> None:
    path = env / "_sessions" / "abcd1234-zz" / "owner.jsonl"
    ol.append(path, "ask", "t", tool_use_id="tu1", qs=[{"q": ask_q, "options": ["a", "b"]}],
              tag=ask_q)
    ol.append(path, "answer", "t", tool_use_id="tu1", q=ask_q, picked=picked)


def test_approval_with_tag_passes(env):
    _ask_and_answer(env, "다르게 해도 되나요? [카드 w-1211 #3 #5]", "다르게 하기")
    r = run_cli("check-approval", "--pick", "abcd1234:2", "--card", "w-1211", "--items", "3,5")
    assert r.returncode == 0, r.stdout


def test_approval_without_tag_exit_3(env):
    _ask_and_answer(env, "다음으로 무엇을 할까요?", "다르게 하기")
    r = run_cli("check-approval", "--pick", "abcd1234:2", "--card", "w-1211", "--items", "3")
    assert r.returncode == 3


def test_approval_answer_containing_geudaero_exit_3(env):
    _ask_and_answer(env, "다르게 해도 되나요? [카드 w-1211 #3]", "시안 그대로")
    r = run_cli("check-approval", "--pick", "abcd1234:2", "--card", "w-1211", "--items", "3")
    assert r.returncode == 3


def test_approval_wrong_card_or_item_exit_3(env):
    _ask_and_answer(env, "다르게 해도 되나요? [카드 w-1211 #3]", "다르게 하기")
    for card, items in (("w-other", "3"), ("w-1211", "4")):
        r = run_cli("check-approval", "--pick", "abcd1234:2", "--card", card, "--items", items)
        assert r.returncode == 3


def test_part_matches_whole_sentences_only():
    text = "버튼을 키워 주세요. 색은 파랑으로 하세요! 계속"
    assert chk.part_matches(text, "버튼을  키워 주세요.")
    assert chk.part_matches(text, "계속")
    assert chk.part_matches(text, "버튼을 키워 주세요. 색은 파랑으로 하세요!")
    assert not chk.part_matches(text, "버튼을 키워")


def test_set_mode_enforce_logs(env):
    assert run_cli("mode").stdout.strip() == "log"
    r = run_cli("set", "mode", "enforce")
    assert r.returncode == 0, r.stderr
    assert run_cli("mode").stdout.strip() == "enforce"
    rows = ol.read(env / "_log" / "gate_log.jsonl")
    assert rows[-1]["k"] == "gate-set" and rows[-1]["new"] == "enforce"
    assert run_cli("set", "mode", "bogus").returncode == 2


def test_device_downgrade_and_env_override(env, monkeypatch):
    ol.set_field("mode", "enforce")
    ol.set_field("devices.judge", "log")
    assert ol.mode("judge") == "log" and ol.mode("turn_end") == "enforce"
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    assert ol.mode() == "off"


def test_main_root_follows_worktree_gitfile(tmp_path):
    main = tmp_path / "main"
    (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
    (main / ".git" / "worktrees" / "w1" / "commondir").write_text("../..", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    (work / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'w1'}\n", encoding="utf-8")
    assert ol.main_root(work) == main.resolve()
