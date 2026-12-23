"""커밋하는 순간 원장에 적는 git `post-commit` 훅과 훅 깔기(설계서 2026-12-22 2.2절 (나)).

예전에는 Claude 의 명령 뒤 훅만 원장에 적었다. 그 훅은 명령 줄이 다 끝나야 불려서
`git commit … && 푸시 검사` 처럼 묶으면 검사할 때 내 커밋이 아직 안 적혀 있었다.

모두 임시 저장소에서 진짜 git 으로 돈다. 하네스 스크립트도 임시 메인 폴더에 베껴 두고 그쪽 것을 부르므로
진짜 저장소의 훅 · 원장 · 로그는 건드리지 않는다. 명령 뒤 훅의 몫은 `test_command_hook_backstop.py`,
원장 파일의 잠금과 읽기는 `test_session_commit_ledger.py` 가 본다.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest
from post_commit_support import (  # noqa: F401 — repo · empty · no_wait · _plain_env 는 pytest 장치
    _brought,
    _command_hook,
    empty,
    _everything,
    _git,
    HARNESS,
    _head,
    _log,
    _made,
    no_wait,
    OTHER,
    _other_branch_commit,
    _plain_env,
    prh,
    repo,
    RUNTIME,
    scl,
    SESSION_ENV,
    SID,
    _start_topic,
    _top_line,
    _write_commit,
)


# --------------------------------------------------------------------------- #
# 설계서 표 여섯 줄
# --------------------------------------------------------------------------- #
def test_row1_plain_commit_is_made(repo) -> None:
    sha = _write_commit(repo, "a.txt")
    assert _top_line(repo).startswith("commit: ")
    assert (_made(repo), _brought(repo)) == ([sha], [])


def test_row1_first_commit_is_made(empty) -> None:
    sha = _write_commit(empty, "a.txt")
    assert _top_line(empty).startswith("commit (initial): ")
    assert (_made(empty), _brought(empty)) == ([sha], [])


def test_row1_finishing_a_conflicted_merge_is_made(repo) -> None:
    theirs = _other_branch_commit(repo, "a.txt", "남의 글")
    mine = _write_commit(repo, "a.txt", "내 글")
    assert _git(repo, "merge", "side", check=False).returncode != 0
    (repo / "a.txt").write_text("합친 글", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "commit", "-q", "--no-edit")
    assert _top_line(repo).startswith("commit (merge): ")
    assert _made(repo) == [mine, _head(repo)]
    assert _made(repo, OTHER) == [theirs]


def test_row2_revert_is_made(repo) -> None:
    first = _write_commit(repo, "a.txt")
    _git(repo, "revert", "--no-edit", "HEAD")
    assert _top_line(repo).startswith("revert: ")
    assert (_made(repo), _brought(repo)) == ([first, _head(repo)], [])


def test_row3_cherry_pick_is_brought_in_never_made(repo) -> None:
    theirs = _other_branch_commit(repo, "a.txt", "남의 글")
    _write_commit(repo, "mine.txt", sid=None)
    _git(repo, "cherry-pick", theirs)
    assert _top_line(repo).startswith("cherry-pick: ")
    assert (_made(repo), _brought(repo)) == ([], [_head(repo)])


@pytest.mark.parametrize("finish", [["cherry-pick", "--continue"], ["commit", "-q", "--no-edit"]])
def test_row3_conflicted_cherry_pick_is_brought_in_never_made(repo, finish) -> None:
    """부딪힌 cherry-pick 은 `git commit` 으로 끝내도 들여온 것이다."""
    theirs = _other_branch_commit(repo, "a.txt", "남의 글")
    mine = _write_commit(repo, "a.txt", "내 글")
    assert _git(repo, "cherry-pick", theirs, check=False).returncode != 0
    (repo / "a.txt").write_text("합친 글", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, *finish)
    assert _top_line(repo).startswith("commit (cherry-pick): ")
    assert (_made(repo), _brought(repo)) == ([mine], [_head(repo)])


def test_row4_amend_is_left_to_post_rewrite(repo) -> None:
    """내 커밋을 고치면 `post-rewrite` 가 한 번만 잇는다."""
    old = _write_commit(repo, "a.txt")
    _git(repo, "commit", "-q", "--amend", "-m", "고친 글")
    assert _top_line(repo).startswith("commit (amend): ")
    assert (_made(repo), _brought(repo)) == ([old, _head(repo)], [])


def test_row4_amending_someone_elses_commit_is_not_mine(repo) -> None:
    _write_commit(repo, "a.txt", sid=OTHER)
    _git(repo, "commit", "-q", "--amend", "-m", "남의 커밋을 고침")
    assert _head(repo) not in _everything(repo)


def test_row4_post_commit_alone_does_not_record_an_amend(repo) -> None:
    _write_commit(repo, "a.txt")
    prh.hook_path(repo).unlink()
    _git(repo, "commit", "-q", "--amend", "-m", "고친 글")
    assert _head(repo) not in _everything(repo)


def test_row5_rebase_is_left_to_post_rewrite_and_does_not_start_python(repo) -> None:
    """남의 커밋을 내가 rebase 해도 내 것이 되지 않는다. 훅은 파이썬을 띄우지 않고 끝난다."""
    olds = _start_topic(repo, OTHER)
    _write_commit(repo, "d.txt", sid=None)
    marker = repo / "python-was-started"
    script = repo / "tools" / "harness" / "record_post_commit.py"
    script.write_text(f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
    _git(repo, "checkout", "-q", "topic")
    _git(repo, "rebase", "-q", "deploy")
    lines = _git(repo, "reflog", "-4", "--format=%gs").stdout
    assert "rebase (pick): " in lines
    news = _git(repo, "rev-list", "--reverse", "deploy..HEAD").stdout.split()
    assert not marker.exists()
    assert _made(repo) == [] and _brought(repo) == []
    assert _made(repo, OTHER) == [*olds, *news]
    _write_commit(repo, "after.txt")  # 음성 대조: rebase 가 아니면 파이썬이 뜬다
    assert marker.exists()


@pytest.mark.parametrize("owner", [SID, OTHER])
def test_row5_commit_made_by_hand_during_a_rebase_follows_post_rewrite(repo, owner) -> None:
    """rebase 가 멈췄을 때 `git commit` 으로 풀면 HEAD 기록에는 `commit:` 으로 남는다. 그래도 여기서 적지 않는다.

    내 커밋이었으면 `post-rewrite` 가 나에게 잇고, 남의 커밋이었으면 내용이 달라졌으니 아무에게도 적지 않는다.
    """
    olds = _start_topic(repo, owner)
    _write_commit(repo, "a.txt", "본가지 글", sid=None)
    _git(repo, "checkout", "-q", "topic")
    assert _git(repo, "rebase", "deploy", check=False).returncode != 0
    (repo / "a.txt").write_text("합친 글", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "commit", "-q", "--no-edit")
    assert _top_line(repo).startswith("commit: ")
    assert _head(repo) not in _everything(repo)
    _git(repo, "rebase", "--continue")
    same, changed = _git(repo, "rev-list", "--reverse", "deploy..HEAD").stdout.split()
    if owner == SID:
        assert _made(repo) == [*olds, same, changed]
    else:
        assert _made(repo) == [] and _made(repo, OTHER) == [*olds, same]
        assert changed not in _everything(repo)


# --------------------------------------------------------------------------- #
# 두 창이 거의 동시에 커밋했을 때 — 헷갈리면 적지 않고 명령 뒤 훅에 맡긴다
# --------------------------------------------------------------------------- #
def test_post_commit_leaves_it_alone_when_the_line_below_is_fresh_and_unowned(repo, no_wait) -> None:
    """바로 아래 줄이 방금 생겼는데 주인이 없으면 어느 쪽이 내 것인지 모른다. 둘 다 적지 않고 로그만 남긴다."""
    before, now = _head(repo), int(time.time())
    theirs = _write_commit(repo, "theirs.txt", sid=None, at=now - 2)  # 3초 안이면 이웃이다
    mine = _write_commit(repo, "mine.txt", at=now)
    assert _everything(repo) == set()
    assert mine[:10] in _log(repo).splitlines()[-1] and theirs[:10] in _log(repo).splitlines()[-1]
    scl.append_commit(str(repo), OTHER, theirs)  # 저쪽 창이 자기 것을 적은 뒤에는 명령 뒤 훅이 바르게 가른다
    assert _command_hook(repo, repo, "git commit -m mine", before)
    assert (_made(repo), _made(repo, OTHER)) == ([mine], [theirs])


def test_post_commit_does_not_take_a_top_line_owned_by_someone_else(repo) -> None:
    """내 훅이 뜨는 사이 남이 커밋하고 먼저 적었다. 맨 윗줄은 남의 것이니 적지 않는다."""
    _write_commit(repo, "mine.txt", sid=None, age=60)
    theirs = _write_commit(repo, "theirs.txt", sid=OTHER)
    env = {**os.environ, SESSION_ENV: SID}
    script = repo / "tools" / "harness" / "record_post_commit.py"
    subprocess.run([sys.executable, str(script)], cwd=repo, env=env, check=True)
    assert (_made(repo), _made(repo, OTHER)) == ([], [theirs])


def test_post_commit_records_quick_commits_in_a_row(repo) -> None:
    """한 창이 잇달아 커밋하면 앞 커밋이 이미 내 것으로 적혀 있어 그대로 적힌다."""
    shas = [_write_commit(repo, f"{n}.txt") for n in range(4)]
    assert _made(repo) == shas


@pytest.mark.parametrize("below", ["old-commit", "fast-forward-pick", "clean-merge"])
def test_post_commit_records_when_the_line_below_is_not_confusing(repo, below) -> None:
    """아래 줄이 오래됐거나, git 이 `post-commit` 을 부르지 않는 동작이면 헷갈릴 까닭이 없다."""
    if below == "old-commit":
        _write_commit(repo, "x.txt", sid=None, age=30)
    else:
        _other_branch_commit(repo, "side.txt", "남의 글")
        scl.save_ledger(str(repo), {"sessions": {}})
        if below == "clean-merge":
            _write_commit(repo, "x.txt", sid=None, age=30)
            _git(repo, "merge", "-q", "--no-edit", "side")
        else:
            _git(repo, "cherry-pick", "--ff", "side")
    sha = _write_commit(repo, "a.txt")
    assert _made(repo) == [sha]


# --------------------------------------------------------------------------- #
# 커밋하는 순간 적힌다 · 창마다 따로 적힌다 · 두 원장에 적힌다
# --------------------------------------------------------------------------- #
def test_commit_is_already_recorded_when_a_chained_check_runs(repo) -> None:
    """`git commit … && 검사` 를 한 명령으로 묶어도 검사할 때 이미 적혀 있다."""
    (repo / "a.txt").write_text("a", encoding="utf-8")
    check = repo.parent / "check.py"
    check.write_text(
        "import json, subprocess\n"
        f"ledger = json.load(open({str(repo / RUNTIME / scl.LEDGER_FILENAME)!r}, encoding='utf-8'))\n"
        "head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()\n"
        f"print('적혀 있음' if head in ledger['sessions'][{SID!r}]['shas'] else '없음')\n",
        encoding="utf-8",
    )
    env = {**os.environ, SESSION_ENV: SID, "PYTHONIOENCODING": "utf-8"}
    # Windows 의 cmd 와 리눅스의 sh 모두 `&&` 를 안다.
    line = f'git add a.txt && git commit -q -m a && "{sys.executable}" "{check}"'
    proc = subprocess.run(line, shell=True, cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8")
    assert (proc.returncode, proc.stdout.strip()) == (0, "적혀 있음"), proc.stderr


def test_two_sessions_taking_turns_get_only_their_own(repo) -> None:
    turns = [(SID, "1"), (OTHER, "2"), (SID, "3"), (OTHER, "4")]
    shas = [(sid, _write_commit(repo, f"{name}.txt", sid=sid)) for sid, name in turns]
    assert _made(repo) == [sha for sid, sha in shas if sid == SID]
    assert _made(repo, OTHER) == [sha for sid, sha in shas if sid == OTHER]


def test_worktree_commit_goes_to_both_ledgers(repo, tmp_path) -> None:
    """작업 폴더에서 커밋하면 그 폴더와 메인에 모두 적고, 메인에는 어느 폴더였는지도 적는다."""
    wt = tmp_path / "작업 폴더"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    (wt / "sub").mkdir()
    (wt / "sub" / "a.txt").write_text("a", encoding="utf-8")
    _git(wt, "add", ".")
    _git(wt / "sub", "commit", "-q", "-m", "아래 폴더에서 커밋")
    sha = _head(wt)
    assert _made(wt) == [sha] and _made(repo) == [sha]
    assert scl._same_dir(scl.made_in(str(repo), SID)[sha], str(wt))
    assert scl.made_in(str(wt), SID) == {}


# --------------------------------------------------------------------------- #
# 무슨 일이 있어도 커밋은 된다
# --------------------------------------------------------------------------- #
def test_commit_without_session_id_succeeds_and_only_logs(repo) -> None:
    """창 번호가 없으면 커밋은 되고 로그만 남는다. 빠진 커밋은 명령 뒤 훅이 내 것으로 적는다."""
    before = _head(repo)
    sha = _write_commit(repo, "a.txt", sid=None)
    assert _everything(repo) == set()
    assert sha[:10] in _log(repo) and SESSION_ENV in _log(repo)
    assert _command_hook(repo, repo, "env -u CLAUDE_CODE_SESSION_ID git commit -m a", before)
    assert (_made(repo), _brought(repo)) == ([sha], [])


@pytest.mark.parametrize("script", [None, "raise SystemExit(3)\n", "이건 파이썬이 아니다(\n"])
def test_commit_succeeds_when_the_script_is_missing_or_broken(repo, script) -> None:
    path = repo / "tools" / "harness" / "record_post_commit.py"
    path.unlink()
    if script is not None:
        path.write_text(script, encoding="utf-8")
    before = _head(repo)
    assert _write_commit(repo, "a.txt") != before
    assert "record_post_commit" in _log(repo)


def test_script_always_exits_zero_and_logs_the_reason(repo) -> None:
    """원장을 적지 못해도(원장 자리에 폴더가 있음) 종료 코드 0이고 까닭을 로그에 남긴다."""
    (repo / RUNTIME / scl.LEDGER_FILENAME).mkdir(parents=True)
    env = {**os.environ, SESSION_ENV: SID}
    script = repo / "tools" / "harness" / "record_post_commit.py"
    proc = subprocess.run([sys.executable, str(script)], cwd=repo, env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "적지 못했습니다" in _log(repo)


# --------------------------------------------------------------------------- #
# 훅 깔기
# --------------------------------------------------------------------------- #
def test_ensure_from_a_worktree_pins_both_hooks_to_the_main_folder(repo, tmp_path) -> None:
    """세션 폴더에서 깔아도 훅에는 메인 폴더 경로가 적힌다. 두 번 불러도 그대로다."""
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    hooks = repo / ".git" / "hooks"
    for name in ("post-rewrite", "post-commit"):
        (hooks / name).unlink()
    prh.ensure(wt)
    first = {name: (hooks / name).read_text(encoding="utf-8") for name in ("post-rewrite", "post-commit")}
    main_dir = (repo / "tools" / "harness").as_posix()
    assert f'"{main_dir}/record_rewrite_ledger.py"' in first["post-rewrite"]
    assert f'"{main_dir}/record_post_commit.py"' in first["post-commit"]
    for text in first.values():
        assert HARNESS.as_posix() not in text and wt.as_posix() not in text
    prh.ensure(wt)
    assert first == {name: (hooks / name).read_text(encoding="utf-8") for name in first}


def test_ensure_does_not_touch_someone_elses_post_commit(repo, capsys) -> None:
    hook = prh.hook_path(repo, "post-commit")
    hook.write_text("#!/bin/sh\necho 남의 훅\n", encoding="utf-8", newline="\n")
    prh.ensure(repo)
    assert hook.read_text(encoding="utf-8") == "#!/bin/sh\necho 남의 훅\n"
    assert "post-commit" in capsys.readouterr().err
    assert not prh.post_commit_installed(repo)


def test_ensure_repairs_our_own_old_post_commit(repo) -> None:
    hook = prh.hook_path(repo, "post-commit")
    good = hook.read_text(encoding="utf-8")
    hook.write_text(f"#!/bin/sh\n{prh.POST_COMMIT_SENTINEL}\necho 옛 내용\n", encoding="utf-8", newline="\n")
    prh.ensure(repo)
    assert hook.read_text(encoding="utf-8") == good


OLD_POST_COMMIT = (
    "#!/bin/sh\n# foms-session-worktree post-commit v1\n"
    'g="${GIT_DIR:-.git}"\n'
    'if [ -d "$g/rebase-merge" ] || [ -d "$g/rebase-apply" ]; then exit 0; fi\n'
    'line="$(tail -n 1 "$g/logs/HEAD" 2>/dev/null)"\n'
    "case \"${line#*\t}\" in rebase*|'commit (amend)'*) exit 0 ;; esac\n"
    'new="${line#* }"\n'
)


def test_ensure_upgrades_the_first_version_of_our_post_commit(repo) -> None:
    """표시 번호가 v1 인 옛 훅도 우리 것으로 알아보고 새 글로 바꾼다. 바꾸기 전에도 커밋은 제대로 적힌다."""
    hook = prh.hook_path(repo, "post-commit")
    new_text = hook.read_text(encoding="utf-8")
    script = (repo / "tools" / "harness" / "record_post_commit.py").as_posix()
    hook.write_text(OLD_POST_COMMIT + f'python "{script}" "${{new%% *}}" || exit 0\n', encoding="utf-8", newline="\n")
    assert prh.post_commit_installed(repo)
    sha = _write_commit(repo, "a.txt")
    assert _made(repo) == [sha]
    prh.ensure(repo)
    assert hook.read_text(encoding="utf-8") == new_text
    assert "post-commit v2\n" in new_text


def test_post_commit_shell_starts_nothing_but_python(repo) -> None:
    """커밋마다 도는 훅이라 셸에서 다른 프로그램을 띄우지 않는다. rebase 폴더만 보고 바로 파이썬을 부른다."""
    lines = prh.hook_path(repo, "post-commit").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 5
    assert lines[3].startswith("if [ -d ") and lines[4].startswith("python ")
    assert "tail" not in "".join(lines) and "$(" not in "".join(lines[:4])


def test_ensure_skips_post_commit_when_main_has_no_script(repo) -> None:
    """메인 폴더에 스크립트가 없으면 `post-commit` 은 깔지 않는다. `post-rewrite` 는 예전처럼 깐다."""
    prh.hook_path(repo, "post-commit").unlink()
    prh.hook_path(repo).unlink()
    (repo / "tools" / "harness" / "record_post_commit.py").unlink()
    prh.ensure(repo)
    assert not prh.hook_path(repo, "post-commit").exists()
    assert prh.hook_path(repo).exists()
    assert not prh.post_commit_installed(repo)
