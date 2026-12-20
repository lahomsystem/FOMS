"""셸 명령 앞뒤 훅 빠르게(12-20 넷째 — 1 · 2 · 3번)가 예전과 같은 답을 내는지 지킨다. 시간은 재지 않는다.

- `tasks/` 사진은 닫힌 카드 폴더로 내려가지 않는다. 닫힌 카드 파일을 고쳐도 결과가 안 바뀌고, 열린 카드는 그대로 잡는다.
- 명령 도는 사이 카드가 닫혀 사진에서 빠진 것은 장부가 없어진 것이 아니다. 파일 자리에 폴더가 들어선 것은 여전히 잡는다.
- 커밋 옮기기는 새 커밋이 없으면 장부 사슬 검사(`ol.read`)를 건너뛰고, 있으면 예전 길을 탄다.
- 커밋 · 합치기류가 아닌 명령은 `pre_command_head` 를 불러오지 않는다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "tools" / "harness", ROOT / ".claude" / "hooks"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import guard_shell  # noqa: E402
import order_commits as oc  # noqa: E402
import record_git_commit_ledger as rgcl  # noqa: E402
from orderkeep import edits_bash, tasks_walk  # noqa: E402
from test_orderkeep_edits import env  # noqa: E402,F401 — 임시 장부 자리(pytest 장치)


def _events(card_dir: Path, *rows: dict) -> None:
    card_dir.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows)
    (card_dir / "events.jsonl").write_text(text, encoding="utf-8")


def _card(tasks: Path, name: str, *kinds: str) -> Path:
    card = tasks / name
    _events(card, *({"k": "opened"}, *({"k": k} for k in kinds)))
    (card / "compare").mkdir()
    (card / "compare" / "r.md").write_text("x", encoding="utf-8")
    return card


# ---------------------------------------------------------------- 닫힌 카드 건너뛰기

def test_card_closed_follows_last_state_line(tmp_path):
    def closed(*rows: dict) -> bool:
        _events(tmp_path / "c", *rows)
        return tasks_walk.card_closed(str(tmp_path / "c"))

    assert closed({"k": "opened"}, {"k": "closed"}) is True
    assert closed({"k": "closed"}, {"k": "staged"}, {"k": "force"}) is True  # 닫힌 뒤 다른 줄이 붙어도 닫힘
    assert closed({"k": "closed"}, {"k": "reopened"}) is False
    assert closed({"k": "closed"}, {"k": "reopened"}, {"k": "closed"}) is True
    assert closed({"k": "opened"}, {"k": "moved"}) is False
    assert closed({"k": "opened"}, {"k": "staged"}) is False  # 상태 줄이 없다
    assert tasks_walk.card_closed(str(tmp_path / "없는카드")) is False


def test_card_closed_widens_window_for_long_ledger(tmp_path):
    rows = [{"k": "closed"}] + [{"k": "staged", "pad": "p" * 200} for _ in range(300)]  # 상태 줄이 끝 16KB 밖
    _events(tmp_path / "c", *rows)
    assert (tmp_path / "c" / "events.jsonl").stat().st_size > tasks_walk._TAIL_START
    assert tasks_walk.card_closed(str(tmp_path / "c")) is True
    _events(tmp_path / "d", {"k": "closed"}, {"k": "reopened"}, *rows[1:])
    assert tasks_walk.card_closed(str(tmp_path / "d")) is False


def test_snapshot_skips_only_closed_cards(env):
    tasks = env["tasks"]
    _card(tasks, "w-1220-closed", "closed")
    _card(tasks, "w-1220-open")
    _card(tasks, "w-1220-again", "closed", "reopened")
    (tasks / "_sessions" / "OTHER").mkdir(parents=True)
    (tasks / "_sessions" / "OTHER" / "owner.jsonl").write_text("{}\n", encoding="utf-8")
    full = edits_bash.tasks_snapshot()
    narrow = edits_bash.tasks_snapshot(True)
    assert any(k.startswith("w-1220-closed/") for k in full)
    assert not any(k.startswith("w-1220-closed/") for k in narrow)
    assert {k: v for k, v in full.items() if not k.startswith("w-1220-closed/")} == narrow
    assert "w-1220-open/events.jsonl" in narrow and "w-1220-again/events.jsonl" in narrow
    assert "_sessions/OTHER/owner.jsonl" in narrow  # 다른 창 장부는 그대로 본다


def test_closed_card_edit_is_invisible_but_open_card_is_caught(env):
    tasks = env["tasks"]
    closed, open_ = _card(tasks, "w-1220-closed", "closed"), _card(tasks, "w-1220-open")
    before = edits_bash.tasks_snapshot(True)
    closed_ev = closed / "events.jsonl"
    closed_ev.write_bytes(closed_ev.read_bytes()[:-5])  # 닫힌 카드 장부를 자른다
    (closed / "compare" / "r.md").unlink()
    assert edits_bash._findings(before, edits_bash.tasks_snapshot(True)) == {}
    open_ev = open_ / "events.jsonl"  # 음성 대조군 — 열린 카드는 그대로 잡는다
    open_ev.write_bytes(open_ev.read_bytes()[:-5])
    assert edits_bash._findings(before, edits_bash.tasks_snapshot(True))
    open_ev.unlink()
    assert any("w-1220-open/events.jsonl" in k for k in edits_bash._findings(before, edits_bash.tasks_snapshot(True)))


def test_card_closed_during_command_is_not_a_false_alarm(env):
    tasks = env["tasks"]
    card = _card(tasks, "w-1220-run")
    before = edits_bash.tasks_snapshot(True)
    assert "w-1220-run/events.jsonl" in before
    _events(card, {"k": "opened"}, {"k": "closed"})  # 명령이 도는 사이 닫힘 → 뒤 사진에서 빠진다
    after = edits_bash.tasks_snapshot(True)
    assert "w-1220-run/events.jsonl" not in after
    assert edits_bash._findings(before, after) == {}


def test_file_replaced_by_directory_is_still_caught(env):
    tasks = env["tasks"]
    card = _card(tasks, "w-1220-run")
    before = edits_bash.tasks_snapshot(True)
    (card / "events.jsonl").unlink()
    (card / "events.jsonl").mkdir()  # 장부 자리에 폴더 — 닫힌 것이 아니라 바꿔치기
    assert edits_bash._findings(before, edits_bash.tasks_snapshot(True))


# ---------------------------------------------------------------- 커밋 옮기기 지름길

@pytest.fixture()
def sync(env, monkeypatch):
    edits = env["tasks"] / "_sessions" / "S1" / "edits.jsonl"
    edits.parent.mkdir(parents=True)
    monkeypatch.setattr(oc, "edits_path", lambda s: edits)
    monkeypatch.setattr(oc, "ledger_roots", lambda r: ["R1", "R2"])
    shas: dict[str, list[str]] = {"R1": [], "R2": []}
    monkeypatch.setattr(oc.scl, "session_shas", lambda root, s: list(shas[root]))
    reads: list[Path] = []
    real = oc.ol.read
    monkeypatch.setattr(oc.ol, "read", lambda p, *a, **kw: reads.append(p) or real(p, *a, **kw))
    return {"edits": edits, "shas": shas, "reads": reads}


def test_sync_commits_shortcut_without_new_commits(sync):
    assert oc.sync_commits("R1", "S1") == []  # 세션 커밋이 하나도 없다
    assert sync["reads"] == []
    sha = "a" * 40
    sync["shas"]["R1"] = [sha]
    sync["edits"].write_text(json.dumps({"k": "shell-commit", "commit": sha}) + "\n", encoding="utf-8")
    assert oc.sync_commits("R1", "S1") == []  # 다 옮겨져 있다
    assert sync["reads"] == []
    sync["edits"].write_text(json.dumps({"k": "commit-skip", "commit": sha}) + "\n", encoding="utf-8")
    assert oc.sync_commits("R1", "S1") == []  # 건너뛴 것도 옮긴 것으로 친다
    assert sync["reads"] == []


def test_sync_commits_takes_old_road_with_new_commit(sync, monkeypatch):
    old, new = "a" * 40, "b" * 40
    sync["shas"]["R1"], sync["shas"]["R2"] = [old], [new]  # 새 커밋은 둘째 뿌리에만 있어도 센다
    oc.ol.append(sync["edits"], "shell-commit", "test", commit=old)
    monkeypatch.setattr(oc, "session_start", lambda s, e: None)
    monkeypatch.setattr(oc.scl, "made_in", lambda root, s: {})
    oc.sync_commits("R1", "S1")
    assert sync["reads"] == [sync["edits"]]  # 지금 길(사슬 검사)로 갔다


def test_sync_commits_without_edits_file_takes_old_road(sync, monkeypatch):
    sync["shas"]["R1"] = ["c" * 40]  # 장부 파일이 아직 없는 창의 첫 커밋
    monkeypatch.setattr(oc, "session_start", lambda s, e: None)
    monkeypatch.setattr(oc.scl, "made_in", lambda root, s: {})
    called: list[int] = []
    real = oc._nothing_new
    monkeypatch.setattr(oc, "_nothing_new", lambda *a: called.append(1) or real(*a))
    oc.sync_commits("R1", "S1")
    assert called == [1] and oc._nothing_new(sync["edits"], ["R1"], "S1") is False


def test_moved_unchecked_ignores_broken_lines(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_bytes(b'{"k":"shell-commit","commit":"' + b"d" * 40 + b'"}\n{"k":"shell-commit" broken\n\n')
    assert "d" * 40 in oc._moved_unchecked(p)
    assert "d" * 40 not in oc._moved_unchecked(tmp_path / "none.jsonl")  # 장부가 없으면 아무것도 안 옮긴 것


# ---------------------------------------------------------------- 늦은 불러오기

_ACTION_SAMPLES = ("git commit -m x", "git cherry-pick abc", "git revert abc", "git merge side", "git -C d commit")


def test_recorded_action_words_match_ledger_actions():
    for words in (guard_shell._RECORDED_ACTION_WORDS, edits_bash.RECORDED_ACTION_WORDS):
        assert set(words) == {"commit", "cherry-pick", "revert", "merge"}
    for cmd in _ACTION_SAMPLES:
        assert rgcl.recorded_git_actions(cmd), cmd
        assert any(w in cmd for w in edits_bash.RECORDED_ACTION_WORDS), cmd


def test_plain_commands_do_not_import_pre_command_head(env, monkeypatch):
    repo = env["repo"].as_posix()
    monkeypatch.delitem(sys.modules, "pre_command_head", raising=False)  # 끝나면 monkeypatch 가 되돌린다
    got = edits_bash.repo_for("SPLAIN", "git status", repo, repo)
    assert got and "pre_command_head" not in sys.modules
    edits_bash.repo_for("SCOMMIT", "git commit -m x", repo, repo)  # 음성 대조군 — 커밋은 예전 길
    assert "pre_command_head" in sys.modules


def test_plain_and_commit_roads_find_same_repo(env):
    repo = env["repo"].as_posix()
    wt = env["wt"].as_posix()
    from effective_repo import plain_shell_repo
    from pre_command_head import shell_repo

    for cmd, cwd in (("git status", wt), ("git status", repo), (f"cd {wt} && git status", repo)):
        assert plain_shell_repo(cmd, cwd, repo) == shell_repo(cmd, cwd, repo), (cmd, cwd)
