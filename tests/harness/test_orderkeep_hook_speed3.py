"""셸 명령 앞뒤 훅을 더 빠르게 고친 것(12-16 셋째)이 예전과 같은 답을 내는지 지킨다. 시간은 재지 않는다.

- `tasks/` 사진은 `_findings` 가 보는 파일만 담는다 — 나머지 파일이 바뀌거나 없어져도 찾는 것이 예전과 같다.
- 앞 훅의 "큰 일 카드인가 · 지켜볼 파일" 은 입력 파일 지문이 같을 때만 지난 답을 쓴다(`pre_fp`).
  가벼운 카드 · 깨진 장부 · 없는 카드는 남기지 않는다.
- `current_card` 는 한 프로세스 안에서 카드 장부가 그대로일 때만 다시 읽지 않는다.
- 커밋 명령 앞 HEAD 적기는 git 을 한꺼번에 띄워도 예전(`command_repo` → `head_of`)과 같은 답을 낸다.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "tools" / "harness", ROOT / ".claude" / "hooks"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import pre_command_head as pch  # noqa: E402
from orderkeep import edits_bash, pre_fp  # noqa: E402
from record_git_commit_ledger import recorded_git_actions  # noqa: E402
from test_orderkeep_edits import env  # noqa: E402,F401 — 임시 git 저장소 · 장부(pytest 장치)


# ---------------------------------------------------------------- tasks 사진

def _full_snapshot() -> dict[str, list[int]]:
    """12-16 전 `tasks_snapshot` — 비교 사진 · 앞 기록 폴더만 빼고 모든 파일."""
    root = edits_bash.ol.tasks_root()
    snap: dict[str, list[int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "bash_pre"]
        in_compare = os.path.basename(dirpath) == "compare"
        for name in filenames:
            if in_compare and name.lower().endswith(edits_bash.IMAGE_EXT):
                continue
            p = os.path.join(dirpath, name)
            st = os.stat(p)
            snap[Path(os.path.relpath(p, root)).as_posix()] = [st.st_size, st.st_mtime_ns]
    return snap


def test_tasks_snapshot_keeps_only_watched_files_and_same_findings(env):
    from test_orderkeep_edits import card_name, make_big

    make_big(env)
    card = card_name()
    tasks = env["tasks"]
    (tasks / card / "compare").mkdir(exist_ok=True)
    (tasks / card / "compare" / "r.md").write_text("x", encoding="utf-8")
    full, new = _full_snapshot(), edits_bash.tasks_snapshot()
    assert new == {k: v for k, v in full.items() if edits_bash.watched_rel(k)}
    assert any(not edits_bash.watched_rel(k) for k in full)  # 줄인 파일이 실제로 있다(잠금 · ORDER.md 등)
    # 감시 밖 파일을 바꾸고 지워도 찾는 것이 없다 — 예전 사진으로도 없었다
    for rel in [k for k in full if not edits_bash.watched_rel(k)]:
        p = tasks / rel
        if rel.endswith(".lock"):
            p.unlink()
        else:
            p.write_bytes(p.read_bytes() + b"\n")
    assert edits_bash._findings(full, _full_snapshot()) == edits_bash._findings(new, edits_bash.tasks_snapshot()) == {}
    # 장부 하나를 자르면 두 사진이 같은 것을 찾는다
    events = tasks / card / "events.jsonl"
    full, new = _full_snapshot(), edits_bash.tasks_snapshot()
    events.write_bytes(events.read_bytes()[:-5])
    (tasks / card / "compare" / "r.md").unlink()
    found = edits_bash._findings(new, edits_bash.tasks_snapshot())
    assert found and found == edits_bash._findings(full, _full_snapshot())


# ---------------------------------------------------------------- 앞 훅 큰 카드 지문

@pytest.fixture()
def loads(monkeypatch):
    seen: list[str] = []
    real = pre_fp.tcsl.load_card

    def spy(name, *a, **kw):
        seen.append(name)
        return real(name, *a, **kw)

    monkeypatch.setattr(pre_fp.tcsl, "load_card", spy)
    return seen


def _expected(card: str, project) -> list[str] | None:
    import task_card_state as tcs

    data = pre_fp.tcsl.load_card(card, project)
    return edits_bash.watch_files(data) if tcs.is_big(data) else None


def _warm(card: str, project) -> list[str] | None:
    got = None
    for _ in range(3):
        got = pre_fp.big_watch(card, project, edits_bash.watch_files)
    return got


def test_big_card_answer_is_reused_until_an_input_changes(env, loads, monkeypatch):
    from test_orderkeep_edits import SID, card_name, do_write, make_big

    make_big(env)
    card, project = card_name(), env["repo"]
    want = _expected(card, project)
    assert want is not None
    assert _warm(card, project) == want
    loads.clear()
    assert pre_fp.big_watch(card, project, edits_bash.watch_files) == want
    assert loads == []  # 지문이 같으면 장부를 읽지 않는다
    assert pre_fp.big_watch(card, Path(str(project) + "x"), edits_bash.watch_files) == want
    assert loads == [card]  # 저장소가 다르면 다시 읽는다

    def changed(step) -> None:
        _warm(card, project)
        loads.clear()
        step()
        assert pre_fp.big_watch(card, project, edits_bash.watch_files) == _expected(card, project)
        assert loads[:1] == [card]

    changed(lambda: do_write(env, "static/x.css", tid="toolu_x"))  # 창 장부에 줄이 붙음
    changed(lambda: Path(os.environ["FOMS_ORDER_GATE_FILE"]).write_text('{"mockup_window": 3}', encoding="utf-8"))
    sess = env["tasks"] / "_sessions" / SID
    changed(lambda: (sess / pre_fp.tcsl.PENDING_NAME).write_text("[]", encoding="utf-8"))
    head = env["tasks"] / "_heads" / card / "events.jsonl.head"
    changed(lambda: os.utime(head, ns=(head.stat().st_atime_ns, head.stat().st_mtime_ns + 10**9)))
    assert not edits_bash.watched_rel(f"{card}/{pre_fp.PRE_FP_NAME}")  # 지문 칸은 장부 감시 밖


def test_light_missing_and_broken_cards_are_not_reused(env, loads):
    from test_orderkeep_edits import SID, card_name, do_write, make_big

    do_write(env, "a.txt")  # 가벼운 카드
    card, project = card_name(), env["repo"]
    assert _warm(card, project) is None
    loads.clear()
    assert pre_fp.big_watch(card, project, edits_bash.watch_files) is None
    assert loads == [card]  # 가벼운 카드라는 답은 남기지 않는다
    assert pre_fp.big_watch("w-none", project, edits_bash.watch_files) is None  # 없는 카드
    make_big(env)
    _warm(card, project)
    edits_jsonl = env["tasks"] / "_sessions" / SID / "edits.jsonl"
    edits_jsonl.write_bytes(edits_jsonl.read_bytes() + b"{broken\n")
    want = _expected(card, project)
    assert want is not None  # 깨진 장부도 큰 일
    for _ in range(3):
        assert pre_fp.big_watch(card, project, edits_bash.watch_files) == want
    loads.clear()
    pre_fp.big_watch(card, project, edits_bash.watch_files)
    assert loads == [card]  # 깨진 장부는 지문을 남기지 않는다
    assert json.loads((env["tasks"] / card / pre_fp.PRE_FP_NAME).read_text(encoding="utf-8"))["inputs"] is None


def test_bash_pre_record_is_the_same_with_reused_answer(env):
    from test_orderkeep_edits import SID, bash, edits, make_big

    make_big(env)
    recs = []
    for i in range(3):
        assert edits.bash_pre(bash(env, "echo 1", f"toolu_s{i}")) is not None
        recs.append(json.loads(edits_bash.pre_path(SID, f"toolu_s{i}").read_text(encoding="utf-8")))
    assert recs[0]["watch"] == recs[2]["watch"] and recs[0]["card"] == recs[2]["card"]


# ---------------------------------------------------------------- current_card 한 프로세스 기억

def test_current_card_rereads_only_when_ledger_changes(env, monkeypatch):
    from test_orderkeep_edits import SID, card_name, edits, make_big

    make_big(env)
    card = card_name()
    reads: list = []
    real = edits.ol.read
    monkeypatch.setattr(edits.ol, "read", lambda p: (reads.append(p), real(p))[1])
    edits._RANGES_MEMO.clear()
    assert edits.current_card(SID) == card and edits.current_card(SID) == card
    assert len(reads) == 1
    events = env["tasks"] / card / "events.jsonl"
    os.utime(events, ns=(events.stat().st_atime_ns, events.stat().st_mtime_ns + 10**9))
    assert edits.current_card(SID) == card and len(reads) == 2
    edits.ol.atomic_write(events, events.read_text(encoding="utf-8"))  # 바꿔 넣기(파일 번호가 바뀐다)
    assert edits.current_card(SID) == card and len(reads) == 3
    events.write_bytes(events.read_bytes()[:-5])  # 깨짐 — 예전처럼 이름을 돌려준다
    assert edits.current_card(SID) == card and len(reads) == 4
    assert edits.current_card("77777777-aaaa-bbbb-cccc-000000000002") is None


# ---------------------------------------------------------------- 커밋 명령 앞 HEAD(한꺼번에 띄우기)

def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                   cwd=cwd, check=True, capture_output=True)


def _repo(path: Path, origin: str | None, commit: bool = True) -> Path:
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    if origin:
        _git(path, "remote", "add", "origin", origin)
    if commit:
        (path / "a.txt").write_text("a", encoding="utf-8")
        _git(path, "add", "-A")
        _git(path, "commit", "-q", "-m", "init")
    return path


def test_parallel_repo_and_head_matches_old_sequential_path(tmp_path):
    main = _repo(tmp_path / "main", "https://example.invalid/foms.git")
    (main / "sub").mkdir()
    _git(main, "worktree", "add", "-q", "-b", "wt", str(tmp_path / "wt"))
    _git(main, "worktree", "add", "-q", "-b", "inner", str(main / "inner"))  # 메인 안 워크트리
    other = _repo(tmp_path / "other", "https://example.invalid/other.git")
    unborn = _repo(tmp_path / "unborn", "https://example.invalid/foms.git", commit=False)
    noorigin = _repo(tmp_path / "noorigin", None)
    plain = tmp_path / "plain"
    plain.mkdir()
    cases = [
        ("git commit -F f", str(main)), ("git commit -F f", str(main / "sub")),
        (f"cd {(tmp_path / 'wt').as_posix()} && git commit -m x", str(main)),
        (f"cd {(main / 'inner').as_posix()} && git commit -m x", str(main)),
        (f"git -C {other.as_posix()} commit -m x", str(main)),
        ("git commit -m x", str(unborn)), ("git commit -m x", str(noorigin)), ("git commit -m x", str(plain)),
        ("cd $HOME && git commit -m x", str(main)), ("git cherry-pick abc", str(tmp_path / "wt")),
    ]
    seen = set()
    for command, cwd in cases:
        actions = recorded_git_actions(command)
        assert actions, command
        old_repo = pch.command_repo(command, actions, cwd, str(main))
        old = (old_repo, pch.head_of(old_repo) if old_repo else None)
        new = pch._repo_and_head(command, actions, cwd, str(main))
        assert (new if new[0] else (None, None)) == (old if old[0] else (None, None)), command
        seen.add((old[0] is not None, old[1] == ""))
    assert seen == {(True, False), (True, True), (False, False)}  # 찾음 · 커밋 없는 저장소 · 못 찾음 모두 거쳤다


def test_git_many_matches_single_git_shape(tmp_path):
    repo = _repo(tmp_path / "r", None)
    got = pch._git_many([(str(repo), ("rev-parse", "--show-toplevel")), (str(repo), ("config", "--get", "nope.x")),
                         (str(tmp_path / "missing"), ("status",))])
    assert got == [pch._git(str(repo), "rev-parse", "--show-toplevel"), None, None]
