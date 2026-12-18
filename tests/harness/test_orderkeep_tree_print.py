"""판정하는 동안 셸로 고친 파일을 작업 폴더 지문으로 잡는지 — 설계서 [E1], `tree_print.py`.

고친 파일 장부(`edit` · `shell` 줄)는 Edit · Write 와 화면 · 잣대 파일만 본다. 그 밖의 `.py` · `.md` 를 셸로
고치면 놓치던 빈틈을, 판정을 부를 때와 적을 때의 지문(`git add -A` → `git write-tree`, 임시 index)으로 막는다.
임시 git 저장소(`order_replay_support.env`)에서 앞 훅(brief) → 고침 → 뒤 훅(judge)을 그대로 돌린다.

버리는 규칙: 이 창이 혼자 쓰는 작업 폴더(워크트리 · `roots.json` 저장소)는 지문이 다르면 버린다. 메인
checkout 은 일하는 곳을 따른다 — 이 카드의 고친 줄이 메인에 있으면(`tree_env`) 메인도 지문이 다르면 버리고,
고친 줄이 모두 워크트리에 있으면(`wt_env`) 바뀐 경로가 잣대 · 시안 파일과 겹칠 때만 버린다.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest
from order_replay_support import (  # noqa: F401 — env · repo_template 은 pytest 장치
    SID,
    card,
    clause_no,
    cli,
    env,
    error_rows,
    ev,
    fx,
    gate_rows,
    kinds,
    make_big,
    ol,
    order_hook,
    repo_template,
    report_text,
    say,
    state_rows,
    verdict,
)

from orderkeep import edits, judge, tree_print

AGENT = "a1b2c3d4e5f6a7b8c"
TID = "toolu_tree1"


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo, check=True,
                          capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def _commit(repo: Path, msg: str = "준비") -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)


def _repo_files(env) -> None:
    """지문을 켜고 커밋할 `tools/calc.py` 와 `*.log` 무시 규칙을 둔다."""
    env.mp.delenv(tree_print.SWITCH_ENV, raising=False)
    env.mp.setenv("GIT_CEILING_DIRECTORIES", str(env.tmp))  # git 이 아닌 폴더가 바깥 저장소로 잡히지 않게
    (env.repo / "tools").mkdir()
    (env.repo / "tools" / "calc.py").write_text("X = 1\n", encoding="utf-8")
    (env.repo / ".gitignore").write_text("*.log\n", encoding="utf-8")


@pytest.fixture()
def tree_env(env):
    """지문을 켠 임시 저장소(메인) · 큰 일 카드 — 이 창이 메인에서 일한다(고친 줄의 뿌리가 메인)."""
    _repo_files(env)
    say(env, "버튼은 오른쪽에 두세요.")
    make_big(env)  # 메인의 static/big0~3.css 를 이 카드가 고친 것으로 남긴다(`edit` 줄)
    assert cli(env, "card", "order", "--pick", f"{SID[:8]}:1")[0] == 0
    _commit(env.repo)
    env.cwd = env.repo
    return env


@pytest.fixture()
def wt_env(env):
    """이 창이 세션 작업 폴더(워크트리 `wt`)에서 일한다 — 카드의 고친 줄(static/big0~3.css)이 모두 워크트리에 있다.

    메인에도 같은 파일이 커밋돼 있어, 다른 창이 메인의 그 파일을 고쳐도 이 카드 고침과 겹치지 않는다.
    """
    _repo_files(env)
    for i in range(4):
        (env.repo / "static" / f"big{i}.css").parent.mkdir(exist_ok=True)
        (env.repo / "static" / f"big{i}.css").write_text("x\n", encoding="utf-8")
    _commit(env.repo)
    wt = env.tmp / "wt"
    _git(env.repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    say(env, "버튼은 오른쪽에 두세요.")
    main, env.repo = env.repo, wt
    try:
        make_big(env)  # 고친 줄의 뿌리가 워크트리가 된다
    finally:
        env.repo = main
    assert cli(env, "card", "order", "--pick", f"{SID[:8]}:1")[0] == 0
    env.wt = env.cwd = wt
    return env


def _watch(*paths: str) -> None:
    """이 카드에 잣대 파일(`goal.watch`)을 둔다 — 작업 폴더 창의 메인 겹침은 이것과 시안 파일로 따진다."""
    ev("goal", criterion="잣대", cmd="python x.py", **{"for": [1], "watch": list(paths)})


def _pre(env) -> dict:
    pre = fx(env, "agent", tool_use_id=TID, cwd=str(env.cwd),
             tool_input={"subagent_type": "mockup-judge", "prompt": f"[판정 {card()} #{clause_no()}]"})
    assert order_hook.run("brief", pre) is None
    return pre


def _post(env, pre: dict):
    rep = report_text(card(), [verdict(clause_no())])
    post = {**pre, "hook_event_name": "PostToolUse", "tool_response": {
        "status": "completed", "agentId": AGENT, "agentType": "mockup-judge",
        "content": [{"type": "text", "text": rep}]}}
    return order_hook.run("judge", post)


def _context(out) -> str:
    return out["hookSpecificOutput"]["additionalContext"]


def _dropped_root(out) -> Path:
    text = _context(out)
    head = text.split("판정하는 동안 ")[1].split("의 파일이 바뀌었습니다")[0]
    assert head in ("메인 폴더", "작업 폴더", "메인 폴더와 작업 폴더") and "다시 불러 주세요" in text
    return Path(text.split("바뀐 폴더: ")[1].split(")")[0]).resolve()


def _written() -> bool:
    return bool(kinds("verdict"))


def _keys(tree: dict) -> set[Path]:
    return {Path(r).resolve() for r in tree}


def _main_moved() -> list[dict]:
    return [r for r in gate_rows() if r.get("rule") == "judge-tree-main"]


def _boom(*_a, **_k):
    raise PermissionError(13, "액세스가 거부되었습니다")


# ---------------------------------------------------------------- 부를 때 적는 지문

def test_judge_call_records_tree_of_repo(tree_env):
    _pre(tree_env)
    row = state_rows("judge_call")[-1]
    assert len(row["tree"]) == 1  # cwd 의 작업 폴더와 메인 checkout 이 같은 곳이면 한 번만 잰다
    (root, sha), = row["tree"].items()
    assert Path(root).resolve() == tree_env.repo.resolve() and len(sha) == 40
    assert Path(row["tree_main"]).resolve() == tree_env.repo.resolve()


def test_worktree_call_measures_worktree_and_main(wt_env):
    """워크트리에서 부르면 그 워크트리와 메인을 함께 재고, 메인 자리를 `tree_main` 에 적는다."""
    _pre(wt_env)
    row = state_rows("judge_call")[-1]
    assert _keys(row["tree"]) == {wt_env.wt.resolve(), wt_env.repo.resolve()}
    assert Path(row["tree_main"]).resolve() == wt_env.repo.resolve()


# ---------------------------------------------------------------- 혼자 쓰는 작업 폴더 — 바뀌면 버림

def test_shell_edit_in_worktree_is_dropped(wt_env):
    """셸(python · sed)로 워크트리의 `.py` 를 고치면 장부에 줄이 안 생겨도 지문이 달라져 버린다."""
    pre = _pre(wt_env)
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")  # 훅을 거치지 않은 고침
    out = _post(wt_env, pre)
    assert not _written() and _dropped_root(out) == wt_env.wt.resolve()


def test_negative_control_without_tree_check_shell_edit_slips_through(wt_env, monkeypatch):
    """음성 대조: 지문 비교를 빼면 같은 셸 고침이 그대로 적힌다(장부 검사만으로는 못 잡는다)."""
    monkeypatch.setattr(judge, "_check_tree", lambda *a, **k: [])
    pre = _pre(wt_env)
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written()


def test_commit_only_during_judging_is_written(wt_env):
    """판정 전에 고쳐 둔 것을 판정 중에 커밋만 하면 작업 폴더 내용이 같아 적는다."""
    (wt_env.wt / "tools" / "calc.py").write_text("X = 3\n", encoding="utf-8")
    pre = _pre(wt_env)
    _commit(wt_env.wt, "판정 중 커밋")
    _post(wt_env, pre)
    assert _written()


def test_new_unignored_file_during_judging_is_dropped(wt_env):
    pre = _pre(wt_env)
    (wt_env.wt / "docs").mkdir()
    (wt_env.wt / "docs" / "note.md").write_text("새 글\n", encoding="utf-8")
    assert _dropped_root(_post(wt_env, pre)) == wt_env.wt.resolve() and not _written()


def test_new_ignored_file_during_judging_is_written(wt_env):
    pre = _pre(wt_env)
    (wt_env.wt / "run.log").write_text("판정 일꾼이 남긴 기록\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written()


def test_untouched_repo_is_written(wt_env):
    pre = _pre(wt_env)
    _post(wt_env, pre)
    assert _written() and error_rows() == [] and _main_moved() == []


def test_shell_roots_repo_edit_is_dropped(tree_env):
    """셸 감시가 `roots.json` 에 적어 둔 다른 저장소도 재고, 거기서 고치면 버린다."""
    third = tree_env.tmp / "third"
    third.mkdir()
    _git(third, "init", "-q", "-b", "main")
    (third / "a.py").write_text("A = 1\n", encoding="utf-8")
    _commit(third)
    sdir = edits.session_dir(SID)
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "roots.json").write_text(json.dumps({"cd third": str(third), "없음": None}), encoding="utf-8")
    pre = _pre(tree_env)
    assert third.resolve() in _keys(state_rows("judge_call")[-1]["tree"])
    (third / "a.py").write_text("A = 2\n", encoding="utf-8")
    assert _dropped_root(_post(tree_env, pre)) == third.resolve() and not _written()


# ---------------------------------------------------------------- 메인 checkout — 일하는 곳 따라
# 메인에서 일하는 창은 메인도 혼자 쓰는 곳처럼(지문이 다르면 버림), 따로 만든 작업 폴더에서 일하는 창은 겹칠 때만 버린다.

def test_main_edit_overlapping_card_edit_is_dropped(tree_env):
    """이 카드가 메인에서 고친 파일(`edit` 줄)을 판정 중에 셸로 또 고치면 버린다."""
    pre = _pre(tree_env)
    (tree_env.repo / "static" / "big0.css").write_text("y\n", encoding="utf-8")
    assert _dropped_root(_post(tree_env, pre)) == tree_env.repo.resolve() and not _written()


def test_worktree_window_main_overlap_is_dropped(wt_env):
    """워크트리에서 불러도 메인을 재므로, 이 카드의 잣대 파일(절대 경로로 메인 안을 가리킴)과 겹치면 버린다."""
    _watch((wt_env.repo / "static" / "big1.css").as_posix())
    pre = _pre(wt_env)
    (wt_env.repo / "static" / "big1.css").write_text("y\n", encoding="utf-8")
    assert _dropped_root(_post(wt_env, pre)) == wt_env.repo.resolve() and not _written()


def test_main_edit_not_overlapping_is_written_and_logged(wt_env):
    """작업 폴더에서 일하는 창 — 다른 창이 메인의 상관없는 파일을 고치면 판정을 적고 gate_log 에 한 줄 남긴다."""
    pre = _pre(wt_env)
    (wt_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written()
    (row,) = _main_moved()
    assert row["device"] == "judge" and row["card"] == card() and row["session"] == SID
    assert row["reasons"] == [judge.MSG_MAIN_MOVED.format(roots=os.path.normpath(state_rows("judge_call")[-1]["tree_main"]))]


def test_worktree_window_other_window_main_edit_is_written(wt_env):
    """이 창은 워크트리에서 일하는데 다른 창이 메인에 새 글을 쓰면 — 버리지 않는다(12-12 고친 결함)."""
    pre = _pre(wt_env)
    (wt_env.repo / "other_window_note.md").write_text("다른 창이 메인에 쓴 글\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_shell_commit_row_is_not_overlap(wt_env):
    """`shell-commit` 줄(커밋으로 옮겼을 뿐)만 있는 경로는 겹침에 넣지 않는다."""
    (wt_env.repo / "docs").mkdir()
    (wt_env.repo / "docs" / "shared.md").write_text("함께 쓰는 글\n", encoding="utf-8")
    _commit(wt_env.repo)
    ol.append(edits.session_dir(SID) / "edits.jsonl", "shell-commit", "t", path="docs/shared.md",
              root=wt_env.repo.as_posix(), sha="s", commit="c", existed=True, tool_use_id="toolu_c")
    pre = _pre(wt_env)
    (wt_env.repo / "docs" / "shared.md").write_text("다른 창이 고침\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_mine_paths_reads_watch_cover_and_main_edits(tree_env):
    """잣대 · 시안 파일도 겹침에 들고, 메인 밖 시안은 빠진다. 뿌리 · 경로 글자 모양(대소문자 · 슬래시)을 맞춘다."""
    main = str(tree_env.repo)
    rows = ol.read(tree_env.tasks / card() / "events.jsonl") + [
        {"k": "goal", "watch": ["Tools/Check.py"]},
        {"k": "goal", "watch": "tools/one.py"},
        {"k": "cover", "mockup": (tree_env.repo / "mock" / "a.html").as_posix()},
        {"k": "cover", "mockup": (tree_env.tmp / "elsewhere" / "x.html").as_posix()},
    ]
    odd = main.replace("/", "\\").upper() if os.name == "nt" else main
    mine = tree_print.mine_paths(rows, odd)
    want = {"tools/check.py" if os.name == "nt" else "Tools/Check.py", "tools/one.py", "mock/a.html",
            *(f"static/big{i}.css" for i in range(4))}
    assert mine == {tree_print._pkey(p) for p in want}
    assert tree_print._pkey("static\\big0.css") in mine


def test_overlap_failure_is_logged_not_dropped(tree_env):
    tree_env.allow_errors = True
    assert tree_print.overlap(str(tree_env.repo), "0" * 40, "1" * 40, [], "judge") is None  # 안 겹침([])과 가른다
    assert any("메인 겹침을 따지지 못함" in r.get("err", "") for r in error_rows())


# ---------------------------------------------------------------- 진짜 index · 워크트리 index

def test_real_index_and_status_untouched(tree_env, tmp_path, monkeypatch):
    """지문을 떠도 진짜 index 바이트와 `git status` 가 그대로고, 임시 index 는 남지 않는다."""
    scratch = tmp_path / "tmpdir"
    scratch.mkdir()
    monkeypatch.setattr(tree_print.tempfile, "tempdir", str(scratch))
    (tree_env.repo / "tools" / "calc.py").write_text("X = 9\n", encoding="utf-8")
    (tree_env.repo / "new.py").write_text("Y = 1\n", encoding="utf-8")
    index = tree_env.repo / ".git" / "index"
    status = _git(tree_env.repo, "status", "--porcelain")  # status 는 index 를 새로 적을 수 있어 먼저 부른다
    before = index.read_bytes()
    first = tree_print.fingerprint(str(tree_env.repo))
    assert index.read_bytes() == before
    assert _git(tree_env.repo, "--no-optional-locks", "status", "--porcelain") == status
    assert "?? new.py" in status  # 새 파일이 진짜 index 에 올라가지 않았다
    assert list(scratch.iterdir()) == []
    assert tree_print.fingerprint(str(tree_env.repo)) == first


def test_same_size_edit_in_index_second_is_caught(tree_env):
    """index 가 파일과 같은 시각에 적혔을 때(racy git) 크기가 같은 고침도 지문에 든다.

    임시 index 의 고친 시각을 새것으로 두면(copyfile) git 이 stat 만 보고 '안 바뀜'으로 믿어 놓친다 — copy2 로 지킨다.
    """
    calc, index = tree_env.repo / "tools" / "calc.py", tree_env.repo / ".git" / "index"
    stamp = calc.stat().st_mtime_ns
    calc.write_text("X = 7\n", encoding="utf-8")  # "X = 1\n" 과 크기가 같다
    os.utime(calc, ns=(stamp, stamp))
    os.utime(index, ns=(stamp, stamp))
    assert tree_print.fingerprint(str(tree_env.repo)) != _git(tree_env.repo, "rev-parse", "HEAD^{tree}")


def test_worktree_index_untouched(wt_env):
    """워크트리는 `git rev-parse --git-path index` 로 찾은 그 워크트리의 index 를 복사한다."""
    wt = wt_env.wt
    (wt / "tools" / "calc.py").write_text("X = 5\n", encoding="utf-8")
    wt_index = Path(_git(wt, "rev-parse", "--path-format=absolute", "--git-path", "index"))
    main_index = wt_env.repo / ".git" / "index"
    before = (wt_index.read_bytes(), main_index.read_bytes())
    sha = tree_print.fingerprint(str(wt))
    assert (wt_index.read_bytes(), main_index.read_bytes()) == before
    assert sha != tree_print.fingerprint(str(wt_env.repo))  # 워크트리의 고침이 지문에 들었다


def test_worktree_tracked_ignored_file_edit_is_caught(wt_env):
    """무시 규칙에 걸려도 그 워크트리 index 가 추적하는 파일의 고침은 잡는다(index 자리를 `.git/index` 로 못 박으면 놓친다)."""
    wt = wt_env.wt
    (wt / "keep.log").write_text("1\n", encoding="utf-8")
    _git(wt, "add", "-f", "keep.log")
    _git(wt, "commit", "-q", "-m", "추적하는 기록")
    first = tree_print.fingerprint(str(wt))
    (wt / "keep.log").write_text("22\n", encoding="utf-8")
    assert tree_print.fingerprint(str(wt)) != first


# ---------------------------------------------------------------- 못 뜬 저장소 · 없는 폴더 · 예외

def test_unmeasurable_repo_is_skipped_and_logged_not_dropped(tree_env):
    """git 이 아닌 폴더처럼 지금 못 뜬 저장소는 버리는 까닭이 아니라 고장 줄로 남고, 판정은 적힌다."""
    tree_env.allow_errors = True
    pre = _pre(tree_env)
    call = state_rows("judge_call")[-1]
    plain = tree_env.tmp / "plain"
    plain.mkdir()
    assert tree_print.changed({str(plain): "0" * 40, **call["tree"]}, "judge") == []
    assert any(str(plain) in r.get("err", "") for r in error_rows())
    _post(tree_env, pre)
    assert _written()


def test_missing_folder_is_skipped_quietly(tree_env):
    gone = str(tree_env.tmp / "gone")
    assert list(tree_print.measure([gone, str(tree_env.repo)], "brief")) == [str(tree_env.repo)]
    assert tree_print.changed({gone: "0" * 40}, "judge") == []
    assert error_rows() == []


def test_unexpected_error_at_call_keeps_judge_call(tree_env, monkeypatch):
    """부를 때 지문에서 뜻밖의 예외가 나도 `judge_call` 줄은 적히고(지문만 빠짐) 판정도 적힌다."""
    tree_env.allow_errors = True
    with monkeypatch.context() as m:
        m.setattr(tree_print, "fingerprint", _boom)
        pre = _pre(tree_env)
    assert "tree" not in state_rows("judge_call")[-1]
    assert any("PermissionError" in r.get("err", "") for r in error_rows())
    _post(tree_env, pre)
    assert _written()


def test_unexpected_error_at_write_still_writes(wt_env, monkeypatch):
    """적을 때 지문에서 뜻밖의 예외가 나도 판정이 사라지지 않는다(고장 줄만 남는다)."""
    wt_env.allow_errors = True
    pre = _pre(wt_env)
    monkeypatch.setattr(tree_print, "fingerprint", _boom)
    _post(wt_env, pre)
    assert _written()
    assert any("PermissionError" in r.get("err", "") for r in error_rows())


def test_mkstemp_failure_is_tree_print_error(tree_env, monkeypatch):
    monkeypatch.setattr(tree_print.tempfile, "mkstemp", _boom)
    with pytest.raises(tree_print.TreePrintError):
        tree_print.fingerprint(str(tree_env.repo))


def test_leftover_unlink_failure_is_logged_not_raised(tree_env):
    tree_env.allow_errors = True
    tree_print._unlink_quiet(str(tree_env.tmp))  # 폴더라 지우지 못한다
    tree_print._unlink_quiet(str(tree_env.tmp / "없는 파일"))
    assert len(error_rows()) == 1 and "임시 index" in error_rows()[0]["err"]


def test_git_failure_keeps_stderr_tail(monkeypatch):
    """git 고장 글은 끝쪽을 남긴다(앞쪽은 줄 끝 경고가 채우기 쉽다)."""
    fake = subprocess.CompletedProcess([], 1, b"", ("경고 " * 200 + "진짜 까닭").encode("utf-8"))
    with monkeypatch.context() as m:
        m.setattr(tree_print.subprocess, "run", lambda *a, **k: fake)
        with pytest.raises(tree_print.TreePrintError) as caught:
            tree_print._git(".", ["status"])
    assert str(caught.value).endswith("진짜 까닭")


# ---------------------------------------------------------------- 시간 상한

def test_switch_off_measures_nothing(tree_env, monkeypatch):
    monkeypatch.setenv(tree_print.SWITCH_ENV, "off")
    _pre(tree_env)
    assert "tree" not in state_rows("judge_call")[-1]
    assert tree_print.changed({str(tree_env.repo): "0" * 40}, "judge") == []


def test_budget_exceeded_skips_rest_and_logs(tree_env, monkeypatch):
    tree_env.allow_errors = True
    monkeypatch.setattr(tree_print, "BUDGET_SEC", -1.0)
    assert tree_print.measure([str(tree_env.repo)], "brief") == {}
    assert any("시간 상한" in r.get("err", "") for r in error_rows())


def test_git_gets_only_remaining_budget(tree_env, monkeypatch):
    """git 마다 `GIT_TIMEOUT` 과 남은 예산 가운데 작은 것만 주고, 예산을 다 쓰면 부르지 않는다."""
    given: list[float] = []
    real = subprocess.run

    def spy(*a, **k):
        given.append(k["timeout"])
        return real(*a, **k)

    with monkeypatch.context() as m:
        m.setattr(tree_print.subprocess, "run", spy)
        tree_print.fingerprint(str(tree_env.repo), time.monotonic() + 1.5)
        # git 은 `add -A` · `write-tree` 둘(index 자리는 `.git` 을 읽어 찾는다 — 12-18)
        assert len(given) == 2 and all(0 < t <= 1.5 for t in given)
        with pytest.raises(tree_print.TreePrintError, match="시간 상한"):
            tree_print.fingerprint(str(tree_env.repo), time.monotonic() - 1)
    assert len(given) == 2


def test_git_timeout_is_logged_and_repo_skipped(tree_env, monkeypatch):
    tree_env.allow_errors = True

    def slow(*a, **k):
        raise subprocess.TimeoutExpired(a[0], k.get("timeout"))

    with monkeypatch.context() as m:
        m.setattr(tree_print.subprocess, "run", slow)
        assert tree_print.measure([str(tree_env.repo)], "brief") == {}
    assert any("시간 넘김" in r.get("err", "") for r in error_rows())


def test_git_timeout_is_bounded():
    assert 0 < tree_print.GIT_TIMEOUT <= 10 and tree_print.GIT_TIMEOUT < tree_print.BUDGET_SEC
