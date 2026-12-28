"""커밋 원장 다시 검토(2026-12-22 묶음 다 둘째 판) 지적 넷 — 다2-1 · 다2-2 · 다2-3 · 다2-6.

- 다2-1: 두 창이 한 폴더에서 거의 동시에 커밋해도 남의 커밋을 내 것으로 적지 않는다. 가를 수 없으면 적지 않는다.
- 다2-2: 내용이 깨진 원장은 옆으로 옮겨 두고 새 원장에서 이어 적는다. 커밋 여럿은 원장마다 한 번에 적는다.
- 다2-3: 작업 폴더에서 연 창도 메인 원장을 메운다.
- 다2-6: 원장 하나를 못 써도 다른 원장은 적는다.

모두 `tmp_path` 아래 임시 저장소에서 돈다. 진짜 저장소의 훅 · 원장은 건드리지 않는다.
"""
from __future__ import annotations

import time
from pathlib import Path

import pytest
from post_commit_support import (  # noqa: F401 — repo · empty · no_wait · _plain_env 는 pytest 장치
    _brought,
    _command_hook,
    empty,
    _everything,
    _git,
    _head,
    _log,
    _made,
    no_wait,
    OTHER,
    _other_branch_commit,
    _plain_env,
    repo,
    rgcl,
    RUNTIME,
    scl,
    SID,
    _write_commit,
)

import git_dirs
import record_post_commit as rpc


def _ledger_file(root: Path) -> Path:
    return Path(scl.ledger_path(str(root)))


def _set_aside(root: Path) -> list[Path]:
    """옆으로 옮겨 둔 깨진 원장들(이름순 = 오래된 것부터)."""
    return sorted(_ledger_file(root).parent.glob(f"{scl.LEDGER_FILENAME}.broken-*"))


def _ledger_log(root: Path) -> str:
    path = root / RUNTIME / scl.LEDGER_LOG_FILENAME
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _ownerless(cwd: Path, name: str, at: int | None = None) -> str:
    """창 번호 없이 방금 한 커밋. `post-commit` 이 적지 못해 원장 어디에도 없다."""
    return _write_commit(cwd, name, sid=None, age=0, at=at)


# --------------------------------------------------------------------------- #
# 다2-2 — 깨진 원장은 옮겨 두고 이어 적는다
# --------------------------------------------------------------------------- #
BROKEN = {"cut": b'{"sessions": {"x": ', "empty": b"", "list": b"[]", "bad-shape": b'{"sessions": []}',
          "bad-bytes": b"\xff\xfe\xff"}
WRITERS = {
    "append_commit": lambda root: scl.append_commit(root, SID, "c" * 40),
    "append_imported": lambda root: scl.append_imported(root, SID, "c" * 40),
    "set_session_shas": lambda root: scl.set_session_shas(root, SID, ["c" * 40]),
}


@pytest.mark.parametrize("content", BROKEN)
@pytest.mark.parametrize("writer", WRITERS)
def test_broken_ledger_is_set_aside_and_recording_goes_on(tmp_path, monkeypatch, writer, content) -> None:
    """끝까지 내용이 깨져 있으면 그 파일을 옆에 남기고 빈 원장에서 새로 적는다. 다음 창부터는 기다리지 않는다."""
    waits: list[float] = []
    monkeypatch.setattr(time, "sleep", waits.append)
    scl.append_commit(str(tmp_path), OTHER, "1" * 40)
    _ledger_file(tmp_path).write_bytes(BROKEN[content])
    WRITERS[writer](str(tmp_path))
    assert _everything(tmp_path) == {"c" * 40}
    moved = _set_aside(tmp_path)
    assert len(moved) == 1 and moved[0].read_bytes() == BROKEN[content]
    assert moved[0].name in _ledger_log(tmp_path)
    assert 0 < sum(waits) <= 2
    waits.clear()
    assert scl.append_commit(str(tmp_path), OTHER, "2" * 40)
    assert waits == [] and _everything(tmp_path) == {"c" * 40, "2" * 40}


def test_only_the_newest_few_set_aside_ledgers_are_kept(tmp_path, monkeypatch) -> None:
    """옮겨 둔 파일이 끝없이 쌓이지 않는다. 가장 새 것 다섯만 남는다."""
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    folder = _ledger_file(tmp_path).parent
    folder.mkdir(parents=True)
    old = [folder / f"{scl.LEDGER_FILENAME}.broken-2020010{n}-000000" for n in range(1, 8)]
    for path in old:
        path.write_text("옛 것", encoding="utf-8")
    _ledger_file(tmp_path).write_bytes(b"")
    assert scl.append_commit(str(tmp_path), SID, "c" * 40)
    left = _set_aside(tmp_path)
    assert len(left) == 5
    assert left[:4] == old[3:] and left[4].read_bytes() == b""


def test_ledger_that_cannot_be_opened_is_not_set_aside(tmp_path, monkeypatch) -> None:
    """열지 못하는 것(다른 프로그램이 쥠)은 깨진 것이 아니다. 옮기지도 덮어쓰지도 않는다. 잠금을 못 잡았을 때도 같다."""
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    _ledger_file(tmp_path).mkdir(parents=True)  # 읽으려 하면 OSError 가 난다
    assert not scl.append_commit(str(tmp_path), SID, "c" * 40)
    assert _ledger_file(tmp_path).is_dir() and _set_aside(tmp_path) == []
    assert "적지 않았습니다" in _ledger_log(tmp_path)

    other = tmp_path / "no-lock"
    Path(scl.ledger_path(str(other))).parent.mkdir(parents=True)
    Path(scl.ledger_path(str(other))).write_bytes(b"")
    monkeypatch.setattr(scl, "_lock_windows", lambda *_a: None)
    monkeypatch.setattr(scl, "_lock_posix", lambda *_a: None)
    assert not scl.append_commit(str(other), SID, "c" * 40)
    assert Path(scl.ledger_path(str(other))).read_bytes() == b"" and _set_aside(other) == []


def test_many_commits_are_read_and_saved_once_per_ledger(tmp_path, monkeypatch) -> None:
    """커밋 열둘을 두 원장에 적어도 원장마다 한 번만 저장한다. 적힌 꼴은 하나씩 적을 때와 같다."""
    folder, main = tmp_path / "wt", tmp_path / "main"
    saves: list[str] = []
    save = scl.save_ledger
    monkeypatch.setattr(scl, "save_ledger", lambda root, data: (saves.append(root), save(root, data))[1])
    made, imported = [f"{n:x}" * 40 for n in range(10)], ["a" * 39 + "1", "b" * 39 + "2"]
    assert rgcl.write_ledgers(str(folder), str(main), SID, made, imported)
    assert saves == [str(folder), str(main)]
    for root in (folder, main):
        assert (_made(root), _brought(root)) == (made, imported)
    assert scl.made_in(str(folder), SID) == {}
    assert set(scl.made_in(str(main), SID)) == set(made)


def test_append_many_keeps_the_shape_of_single_appends(tmp_path) -> None:
    """한 번에 적는 함수는 하나씩 적는 두 함수와 같은 원장을 만든다. 번호가 이상하면 파일을 건드리지 않는다."""
    one, many = tmp_path / "one", tmp_path / "many"
    assert scl.append_commit(str(one), SID, "A" * 40) and scl.append_imported(str(one), SID, "b" * 40)
    assert scl.append_imported(str(one), OTHER, "c" * 40)
    assert scl.append_many(str(many), SID, ["A" * 40, "a" * 40], ["b" * 40])
    assert scl.append_many(str(many), OTHER, [], ["c" * 40])

    def shape(root: Path) -> dict:
        sessions = scl.load_ledger(str(root))["sessions"]
        return {sid: {k: v for k, v in entry.items() if k != "updated_at"} for sid, entry in sessions.items()}

    assert shape(one) == shape(many) == {SID: {"shas": ["a" * 40], "imported": ["b" * 40]}, OTHER: {"shas": [], "imported": ["c" * 40]}}
    assert not scl.append_many(str(tmp_path / "none"), SID, ["zz"], [""])
    assert not _ledger_file(tmp_path / "none").exists()


# --------------------------------------------------------------------------- #
# 다2-6 — 원장 하나를 못 써도 다른 원장은 적는다
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("failing", ["folder", "main"])
def test_one_ledger_failing_does_not_stop_the_other(tmp_path, monkeypatch, failing) -> None:
    folder, main = tmp_path / "wt", tmp_path / "main"
    bad, good = (folder, main) if failing == "folder" else (main, folder)
    save = scl.save_ledger

    def save_or_fail(root: str, data: dict) -> None:
        if root == str(bad):
            raise PermissionError("다른 프로그램이 쥐고 있습니다")
        save(root, data)

    monkeypatch.setattr(scl, "save_ledger", save_or_fail)
    assert rgcl.write_ledgers(str(folder), str(main), SID, ["a" * 40], ["b" * 40]) is False
    assert (_made(good), _brought(good)) == (["a" * 40], ["b" * 40])
    assert _everything(bad) == set()
    assert "PermissionError" in _ledger_log(bad)


# --------------------------------------------------------------------------- #
# 다2-3 — 작업 폴더에서 연 창도 메인 원장을 메운다
# --------------------------------------------------------------------------- #
def test_window_opened_in_a_worktree_fills_the_main_ledger_too(repo, tmp_path, no_wait) -> None:
    """작업 폴더에서 연 창은 훅에 자기 폴더를 메인이라고 넘긴다. 그래도 진짜 메인 원장까지 적는다."""
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    before = _head(wt)
    sha = _write_commit(wt, "a.txt", sid=None)
    assert _command_hook(wt, wt, "git commit -m a", before)
    assert _made(wt) == [sha] and _made(repo) == [sha]
    assert scl._same_dir(scl.made_in(str(repo), SID)[sha], str(wt))


def test_ledger_folders_are_the_commit_folder_the_real_main_and_the_callers_main(repo, tmp_path) -> None:
    wt, elsewhere = tmp_path / "wt", tmp_path / "elsewhere"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))

    def roots(folder: Path, main: Path | None) -> list[Path]:
        return [Path(root).resolve() for root in rgcl._ledger_roots(str(folder), str(main) if main else None)]

    assert roots(wt, wt) == [wt.resolve(), repo.resolve()]
    assert roots(wt, repo) == [wt.resolve(), repo.resolve()]
    assert roots(wt, None) == [wt.resolve(), repo.resolve()]
    assert roots(repo, repo) == [repo.resolve()]
    assert roots(wt, elsewhere) == [wt.resolve(), repo.resolve(), elsewhere.resolve()]
    assert roots(elsewhere, repo) == [elsewhere.resolve(), repo.resolve()]  # git 저장소가 아닌 폴더 — 예전 그대로


# --------------------------------------------------------------------------- #
# 다2-1 (커밋 훅) — 헷갈리면 잠깐 다시 읽어 보고, 그래도 모르면 적지 않는다
# --------------------------------------------------------------------------- #
@pytest.fixture()
def hook_log(monkeypatch) -> list[str]:
    """커밋 훅이 남기는 로그를 모은다. 같은 프로세스에서 부르므로 진짜 저장소의 로그 파일에 쓰지 않게 한다."""
    lines: list[str] = []
    monkeypatch.setattr(rpc, "_log", lines.append)
    return lines


def _two_fresh_commits(repo: Path) -> tuple[str, str, list]:
    """2초 사이에 생긴 주인 없는 커밋 둘(아래가 이웃, 위가 내 것)과 그때의 HEAD 기록. 3초 안이면 이웃이다."""
    now = int(time.time())
    theirs, mine = _ownerless(repo, "theirs.txt", now - 2), _ownerless(repo, "mine.txt", now)
    return theirs, mine, git_dirs.head_reflog(str(repo), 20)


def test_post_commit_writes_mine_once_the_neighbour_gets_an_owner(repo, monkeypatch, hook_log) -> None:
    """이웃 커밋이 다른 창 것으로 적히면 남은 맨 윗줄을 내 것으로 적는다."""
    theirs, mine, rows = _two_fresh_commits(repo)
    waits: list[float] = []

    def sleep(seconds: float) -> None:
        waits.append(seconds)
        if len(waits) == 2:
            scl.append_commit(str(repo), OTHER, theirs)

    monkeypatch.setattr(time, "sleep", sleep)
    rpc.record(str(repo), SID, rows)
    assert (_made(repo), _made(repo, OTHER)) == ([mine], [theirs])
    assert len(waits) == 2 and sum(waits) < 1 and hook_log == []


def test_post_commit_gives_up_within_a_second_when_the_neighbour_stays_ownerless(repo, no_wait, hook_log) -> None:
    theirs, mine, rows = _two_fresh_commits(repo)
    rpc.record(str(repo), SID, rows)
    assert _everything(repo) == set()
    assert 0 < sum(no_wait) <= 1
    assert len(hook_log) == 1 and mine[:10] in hook_log[0] and theirs[:10] in hook_log[0]


def test_post_commit_stops_when_the_top_line_turns_out_to_be_someone_elses(repo, monkeypatch, hook_log) -> None:
    """기다리는 사이 맨 윗줄이 다른 창 것으로 적히면 내 것으로 적지 않는다."""
    theirs, mine, rows = _two_fresh_commits(repo)
    monkeypatch.setattr(time, "sleep", lambda _s: scl.append_many(str(repo), OTHER, [theirs, mine]))
    rpc.record(str(repo), SID, rows)
    assert _made(repo) == [] and _made(repo, OTHER) == [theirs, mine]
    assert len(hook_log) == 1 and mine[:10] in hook_log[0]


def test_post_commit_does_not_wait_when_nothing_is_confusing(repo, no_wait, hook_log) -> None:
    """흔한 경우(아래 줄이 이미 적혀 있거나 오래된 것)에는 한 번도 쉬지 않는다."""
    first = _write_commit(repo, "a.txt")
    second = _ownerless(repo, "b.txt")
    rpc.record(str(repo), SID, git_dirs.head_reflog(str(repo), 20))
    assert _made(repo) == [first, second] and no_wait == [] and hook_log == []


# --------------------------------------------------------------------------- #
# 다2-1 (명령 뒤 훅) — 내 커밋 동작이 만들 수 있는 수보다 주인 없는 커밋이 많으면 하나도 적지 않는다
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("command", [
    "git commit -q -m a",
    'git commit -m "git commit 뒤 git merge 가 빠지던 것을 고친다"',
    "git -C . commit -q -F - <<'EOF'\ngit commit 과 git merge 이야기\nEOF",
])
def test_command_hook_writes_nothing_when_ownerless_commits_outnumber_its_actions(repo, no_wait, command) -> None:
    """커밋 동작은 하나인데 주인 없는 커밋이 둘이면 어느 것이 내 것인지 모른다. 메시지 속 글자는 동작으로 세지 않는다."""
    before = _head(repo)
    first, second = _ownerless(repo, "a.txt"), _ownerless(repo, "b.txt")
    assert not _command_hook(repo, repo, command, before)
    assert _everything(repo) == set()
    log = _ledger_log(repo)
    assert first[:10] in log and second[:10] in log and "적지 않았습니다" in log


def test_command_hook_takes_no_ownerless_commit_when_its_own_is_already_written(repo, no_wait) -> None:
    """내 커밋은 `post-commit` 이 이미 적었다. 그 위에 남은 주인 없는 커밋은 내 것이 아니다."""
    before = _head(repo)
    mine = _write_commit(repo, "mine.txt")
    _ownerless(repo, "theirs.txt")
    assert not _command_hook(repo, repo, "git commit -m mine && sleep 60", before)
    assert _everything(repo) == {mine}


def test_command_hook_keeps_the_commit_its_own_output_names(repo, no_wait) -> None:
    """수가 넘쳐도 명령 출력에 `[가지 번호]` 로 찍힌 커밋은 이 명령이 만든 것이 분명하다."""
    before = _head(repo)
    first, second = _ownerless(repo, "a.txt"), _ownerless(repo, "b.txt")
    output = f"[deploy {second[:7]}] b.txt\n 1 file changed, 1 insertion(+)\n create mode 100644 b.txt\n"
    assert _command_hook(repo, repo, "git commit -m b", before, output=output)
    assert _made(repo) == [second] and first not in _everything(repo)


def test_command_hook_counts_a_clean_merge_against_its_merge_action(repo, no_wait) -> None:
    """부딪히지 않은 merge 는 내 merge 동작이 만든 것이다. 그 사이 생긴 주인 없는 커밋까지 가져가지 않는다."""
    _other_branch_commit(repo, "side.txt", "남의 글")
    _write_commit(repo, "mine.txt")
    before = _head(repo)
    stray = _ownerless(repo, "stray.txt")
    _git(repo, "merge", "-q", "--no-edit", "side")
    merged = _head(repo)
    assert _command_hook(repo, repo, "git merge --no-edit side", before)
    assert merged in _made(repo) and stray not in _everything(repo)


def test_command_hook_leaves_an_ownerless_commit_under_someone_elses_alone(repo, no_wait) -> None:
    """주인 없는 커밋 위에 다른 창 것으로 적힌 커밋이 있으면, 그 창의 훅이 내 것을 가져갔을 수도 있다. 적지 않는다."""
    before = _head(repo)
    lower = _ownerless(repo, "lower.txt")
    upper = _ownerless(repo, "upper.txt")
    scl.append_commit(str(repo), OTHER, upper)
    assert not _command_hook(repo, repo, "git commit -m x", before)
    assert _everything(repo) == {upper} and lower[:10] in _ledger_log(repo)
    output = f"[deploy {lower[:7]}] lower.txt\n"
    assert _command_hook(repo, repo, "git commit -m x", before, output=output)  # 출력에 찍혔으면 내 것이다
    assert _made(repo) == [lower]


@pytest.mark.parametrize("command", [
    "for f in a b; do git add $f.txt && git commit -q -m $f; done",
    "git revert --no-edit HEAD~1 HEAD",
    "git commit -m a && git commit -m b",
])
def test_command_hook_still_fills_what_it_cannot_count_or_what_fits(repo, no_wait, command) -> None:
    """반복문 · 여러 개를 되돌리는 revert 는 몇 개를 만들지 셀 수 없어 예전처럼 메운다. 동작 수에 맞으면 그대로 적는다."""
    before = _head(repo)
    first, second = _ownerless(repo, "a.txt"), _ownerless(repo, "b.txt")
    assert _command_hook(repo, repo, command, before)
    assert _made(repo) == [first, second]
