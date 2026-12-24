"""말씀 장부 공통(order_ledger) 시험 — 줄 번호와 지문의 사슬, 끝 표시, 묶음 덧붙이기."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "harness" / "order_ledger_keep.py"
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 뿌리."""
    root = tmp_path / "tasks"
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    return root


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True,
                          encoding="utf-8", env=os.environ.copy())


def fill(path: Path, count: int) -> None:
    for i in range(count):
        ol.append(path, "prompt", "test", prompt_id=str(i), text=f"글 {i}")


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
        ol.append(path, "error", "t")  # hook_errors.jsonl 의 종류는 owner.jsonl 에 못 쓴다
    with pytest.raises(ol.LedgerError):
        ol.append(path.with_name("edits.jsonl"), "edit", "t")  # 표에 없는 장부 이름
    assert not path.exists()


def test_main_root_follows_worktree_gitfile(tmp_path):
    main = tmp_path / "main"
    (main / ".git" / "worktrees" / "w1").mkdir(parents=True)
    (main / ".git" / "worktrees" / "w1" / "commondir").write_text("../..", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    (work / ".git").write_text(f"gitdir: {main / '.git' / 'worktrees' / 'w1'}\n", encoding="utf-8")
    assert ol.main_root(work) == main.resolve()


# ---------------------------------------------------------------- 뒤처진 끝 표시(2026-12-13 검토 지적)

def _head(path: Path) -> dict:
    return json.loads(ol.head_path(path).read_text(encoding="utf-8"))


def _lag_head(path: Path, behind_at: int, total: int) -> None:
    """`behind_at` 줄에서 끝 표시를 떠 두고 `total` 줄까지 적은 뒤 옛 끝 표시를 되돌려 둔다."""
    fill(path, behind_at)
    old = ol.head_path(path).read_text(encoding="utf-8")
    for i in range(behind_at, total):
        ol.append(path, "prompt", "test", prompt_id=str(i), text=f"글 {i}")
    ol.head_path(path).write_text(old, encoding="utf-8")


def test_failed_head_write_does_not_lock_ledger(env, monkeypatch):
    """줄은 적고 끝 표시 바꿔 넣기만 실패해도, 다음 줄은 적히고 verify 도 온전하다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 2)
    real = ol._atomic_write

    def boom(p, t):
        raise PermissionError(13, "바꿔 넣기 실패 흉내")

    monkeypatch.setattr(ol, "_atomic_write", boom)
    with pytest.raises(PermissionError):
        ol.append(path, "prompt", "test", prompt_id="x", text="끝 표시 못 고친 줄")
    monkeypatch.setattr(ol, "_atomic_write", real)
    assert _head(path)["n"] == 2 and len(path.read_text(encoding="utf-8").splitlines()) == 3
    row = ol.append(path, "prompt", "test", prompt_id="y", text="다음 줄")
    assert row["n"] == 4 and _head(path)["n"] == 4
    assert [r["n"] for r in ol.read(path)] == [1, 2, 3, 4]
    assert run_cli("verify").returncode == 0


def test_lagging_head_catches_up_on_read(env):
    path = env / "_sessions" / "s1" / "owner.jsonl"
    _lag_head(path, 2, 5)
    assert _head(path)["n"] == 2
    assert len(ol.read(path)) == 5
    assert _head(path)["n"] == 5
    assert run_cli("verify").returncode == 0


def test_lagging_head_from_empty_catches_up(env):
    """끝 표시가 0번(빈 장부)을 가리킬 때도 사슬이 맞으면 따라잡는다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 2)
    ol.head_path(path).write_text(json.dumps({"n": 0, "h": "0"}) + "\n", encoding="utf-8")
    assert run_cli("verify").returncode == 0 and _head(path)["n"] == 2


def test_lagging_head_with_broken_tail_still_fails(env):
    """음성 대조: 끝 표시가 뒤처졌어도 그 뒤 줄이 바뀌거나 사라졌으면 막는다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    _lag_head(path, 2, 5)
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:3] + lines[4:]) + "\n", encoding="utf-8")  # 4번째 줄 지움
    assert run_cli("verify").returncode == 1
    with pytest.raises(ol.LedgerError):
        ol.append(path, "prompt", "test", prompt_id="z", text="x")
    assert _head(path)["n"] == 2


def test_lagging_head_with_changed_line_still_fails(env):
    """음성 대조: 끝 표시가 가리키는 줄이 바뀌었거나(지문 다름) 줄이 끝 표시보다 적으면 막는다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    _lag_head(path, 2, 4)
    ol.head_path(path).write_text(json.dumps({"n": 2, "h": "ffffffffffffffff"}) + "\n", encoding="utf-8")
    assert run_cli("verify").returncode == 1
    ol.head_path(path).write_text(json.dumps({"n": 6, "h": _head(path)["h"]}) + "\n", encoding="utf-8")
    assert run_cli("verify").returncode == 1


# ---------------------------------------------------------------- 묶음 덧붙이기 · 첫 끝 표시(2026-12-13 Fable 검토 지적)

def _three(_rows):
    return [("prompt", {"prompt_id": f"b{i}", "text": f"묶음 {i}"}) for i in range(3)]


def _fail_when(monkeypatch, pick):
    """`pick(쓸 글)` 이 참인 끝 표시 쓰기만 실패시킨다."""
    real = ol._atomic_write

    def maybe(p, t):
        if p.name.endswith(".head") and pick(t):
            raise PermissionError(13, "바꿔 넣기 실패 흉내")
        return real(p, t)

    monkeypatch.setattr(ol, "_atomic_write", maybe)
    return real


def test_batch_dying_midway_leaves_whole_or_nothing(env, monkeypatch):
    """여러 줄 묶음에서 끝 표시 쓰기가 중간에 실패해도 다음 읽기에서 묶음이 통째로 남거나 통째로 빠진다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 2)
    calls = []
    _fail_when(monkeypatch, lambda t: calls.append(t) or len(calls) == 2)
    with pytest.raises(PermissionError):
        ol.append_planned(path, "test", _three)
    monkeypatch.setattr(ol, "_atomic_write", ol.atomic_write)
    assert len(ol.read(path)) - 2 in (0, 3)
    assert [r["n"] for r in ol.read(path)] == [1, 2, 3, 4, 5]  # 다 붙었으니 끝 표시만 마저 고친다
    assert "to_n" not in _head(path) and run_cli("verify").returncode == 0


def test_torn_batch_is_rolled_back_and_can_be_redone(env, monkeypatch):
    """묶음이 반쯤 붙다 죽으면(마지막 줄 잘림) 그 묶음을 걷어내고, 다시 붙이면 통째로 들어간다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 2)

    def torn(p, texts):
        with open(p, "a", encoding="utf-8", newline="") as fh:
            fh.write(texts[0] + "\n" + texts[1][:10])
        raise OSError("붙이다 죽음 흉내")

    real = ol._append_lines
    monkeypatch.setattr(ol, "_append_lines", torn)
    with pytest.raises(OSError):
        ol.append_planned(path, "test", _three)
    monkeypatch.setattr(ol, "_append_lines", real)
    assert [r["n"] for r in ol.read(path)] == [1, 2]
    assert _head(path) == {"n": 2, "h": ol.fingerprint(path.read_text(encoding="utf-8").splitlines()[-1])}
    log = [r for r in ol.read(env / "_log" / "gate_log.jsonl") if r["k"] == "rolled-back"]
    assert [(r["file"], r["kept"], r["dropped"]) for r in log] == [("_sessions/s1/owner.jsonl", 2, 2)]
    assert [r["prompt_id"] for r in ol.append_planned(path, "test", _three)] == ["b0", "b1", "b2"]
    assert run_cli("verify").returncode == 0


def test_first_append_head_write_fail_does_not_trap(env, monkeypatch):
    """재현: 새 장부 첫 줄을 적고 끝 표시만 못 쓰면 `.head` 가 아예 없어 창이 갇혔다. 이제 다음 읽기가 세운다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    _fail_when(monkeypatch, lambda t: "to_n" not in t)
    with pytest.raises(PermissionError):
        ol.append(path, "prompt", "test", prompt_id="0", text="첫 줄")
    monkeypatch.setattr(ol, "_atomic_write", ol.atomic_write)
    assert [r["n"] for r in ol.read(path)] == [1] and _head(path)["n"] == 1
    assert ol.append(path, "prompt", "test", prompt_id="1", text="둘째 줄")["n"] == 2
    assert run_cli("verify").returncode == 0


def test_first_append_cannot_mark_end_writes_nothing(env, monkeypatch):
    """끝 표시를 처음부터 못 쓰면 줄도 안 붙는다 — 끝 표시 없는 장부가 생기지 않는다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    _fail_when(monkeypatch, lambda t: True)
    with pytest.raises(PermissionError):
        ol.append(path, "prompt", "test", prompt_id="0", text="첫 줄")
    monkeypatch.setattr(ol, "_atomic_write", ol.atomic_write)
    assert ol.read(path) == [] and ol.append(path, "prompt", "test", prompt_id="1", text="x")["n"] == 1


def test_pending_batch_tamper_still_fails(env):
    """음성 대조: 붙일 참 표시가 남아 있어도 앞 줄이 바뀌었거나 · 묶음보다 줄이 많거나 · 끝 줄이 바뀌면 막는다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 5)
    lines = path.read_text(encoding="utf-8").splitlines()
    fp = [ol.fingerprint(x) for x in lines]
    hp = ol.head_path(path)
    for head in ({"n": 2, "h": "ffffffffffffffff", "to_n": 5, "to_h": fp[4]},   # 앞 줄 지문이 다름
                 {"n": 2, "h": fp[1], "to_n": 4, "to_h": fp[3]},                # 묶음보다 줄이 많음
                 {"n": 2, "h": fp[1], "to_n": 5, "to_h": "ffffffffffffffff"}):  # 끝 줄이 바뀜
        hp.write_text(json.dumps(head) + "\n", encoding="utf-8")
        assert run_cli("verify").returncode == 1, head
        assert len(path.read_text(encoding="utf-8").splitlines()) == 5  # 걷어내지 않는다


def test_first_line_dying_before_append_does_not_trap(env, monkeypatch):
    """재현: 새 장부에 붙일 끝(0번)만 적고 줄을 붙이기 전에 죽으면 '통째로 없어졌습니다'로 영영 갇혔다. 이제 빈 장부다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"

    def die(_p, _texts):
        raise OSError("붙이기 전에 죽음 흉내")

    real = ol._append_lines
    monkeypatch.setattr(ol, "_append_lines", die)
    with pytest.raises(OSError):
        ol.append(path, "prompt", "test", prompt_id="0", text="첫 줄")
    monkeypatch.setattr(ol, "_append_lines", real)
    assert not path.exists() and _head(path)["to_n"] == 1
    assert ol.read(path) == [] and run_cli("verify").returncode == 0
    assert ol.append(path, "prompt", "test", prompt_id="1", text="다시")["n"] == 1
    other = env / "_sessions" / "s2" / "owner.jsonl"  # 옛 길이 이미 가둬 둔 장부(0번 끝 표시만 남음)도 풀린다
    ol.head_path(other).parent.mkdir(parents=True, exist_ok=True)
    ol.head_path(other).write_text('{"n": 0, "h": "0"}\n', encoding="utf-8")
    assert ol.append(other, "prompt", "test", prompt_id="2", text="x")["n"] == 1
    assert run_cli("verify").returncode == 0


def test_forged_pending_head_cannot_wipe_ledger(env):
    """재현: 셸이 `.head` 에 붙일 참 표시만 꾸며 넣으면 읽기가 장부를 통째로(또는 끝 몇 줄을) 걷어냈다. 이제 깨짐으로 낸다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 5)
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    hp = ol.head_path(path)
    for head in ({"n": 0, "h": "0", "to_n": 999999, "to_h": "x"},
                 {"n": 3, "h": ol.fingerprint(lines[2]), "to_n": 10, "to_h": "x"},
                 {"n": 3, "h": ol.fingerprint(lines[2]), "to_n": 6, "to_h": "x", "to_hs": ["a", "b", "x"]}):
        hp.write_text(json.dumps(head) + "\n", encoding="utf-8")
        rows, problems = ol.read_checked(path)
        assert problems and path.read_text(encoding="utf-8") == raw, head
        with pytest.raises(ol.LedgerError):
            ol.append(path, "prompt", "test", prompt_id="9", text="x")
        assert run_cli("verify").returncode == 1 and path.read_text(encoding="utf-8") == raw


def test_old_pending_head_with_torn_line_reports_end_once(env):
    """재현(12-13 검토 N7): 지문 목록(`to_hs`) 없는 옛 붙일 참 표시에 줄 하나가 잘린 채 붙고 죽으면,
    "끝이 어긋납니다" 가 묶음 정리와 끝 견주기에서 한 번씩, 두 번 겹쳐 나왔다."""
    path = env / "_sessions" / "s1" / "owner.jsonl"
    fill(path, 2)
    lines = path.read_text(encoding="utf-8").splitlines()
    ol.head_path(path).write_text(json.dumps({"n": 2, "h": ol.fingerprint(lines[1]), "to_n": 3, "to_h": "x"}) + "\n",
                                  encoding="utf-8")
    with open(path, "a", encoding="utf-8", newline="") as fh:
        fh.write('{"n": 3, "p": "잘')
    _, problems = ol.read_checked(path)
    assert problems and sum("끝이 어긋납니다" in x for x in problems) == 1, problems
    assert run_cli("verify").returncode == 1
