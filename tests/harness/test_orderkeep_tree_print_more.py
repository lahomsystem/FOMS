"""작업 폴더 지문 — 겹침을 가르는 칸 하나하나와 잴 저장소 · 못 따진 경우 · 버린 까닭 글(설계서 [E1], `tree_print.py`).

`test_orderkeep_tree_print.py` 의 장치(`tree_env` · `wt_env`)와 앞 · 뒤 훅 부르기를 그대로 빌린다. 시험마다
겹침 규칙의 칸 하나(줄 종류 · 카드 범위 · 뿌리 · 경로 글자 모양 · 남은 시간)를 빼면 깨지도록 짠다.
"""

from __future__ import annotations

import os
import time

import test_orderkeep_tree_print as base
from order_replay_support import (  # noqa: F401 — env · repo_template 은 pytest 장치
    SID,
    card,
    env,
    error_rows,
    fx,
    ol,
    order_hook,
    repo_template,
    state_rows,
)

from orderkeep import edits, judge, tree_print, tree_wait

tree_env = base.tree_env
wt_env = base.wt_env
_git, _commit, _pre, _post = base._git, base._commit, base._pre, base._post
_context, _dropped_root, _written, _keys, _main_moved, _measured = (
    base._context, base._dropped_root, base._written, base._keys, base._main_moved, base._measured)


def _row(kind: str, root, path: str, tid: str) -> None:
    """이 창의 고친 파일 장부에 줄 하나를 덧붙인다(카드 범위 안)."""
    ol.append(edits.session_dir(SID) / "edits.jsonl", kind, "t", path=path, root=root.as_posix(),
              tool="Edit", sha="s", existed=True, tool_use_id=tid)


def _card_rows() -> list[dict]:
    return ol.read(ol.tasks_root() / card() / "events.jsonl")


# ---------------------------------------------------------------- 겹침에 드는 줄

def test_main_shell_row_does_not_make_main_window(wt_env):
    """작업 폴더 `edit` 줄이 있는 창에 메인 뿌리 `shell` 줄이 더해져도 일하는 곳은 작업 폴더 그대로 — 상관없는
    메인 고침은 적는다.

    셸 감시 줄은 메인 cwd 에서 셸을 도는 사이 다른 창이 고친 것을 본 것일 수도 있어, 부른 창에 `edit` 줄이 있으면
    `shell` 줄은 일하는 곳을 가르지 않는다(겹침에는 그대로 든다 — `test_orderkeep_tree_print_roots.py`).
    """
    _row("shell", wt_env.repo, "docs/x.md", "toolu_sh1")
    pre = _pre(wt_env)
    assert _mode() == "overlap"
    (wt_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_worktree_edit_row_is_not_main_overlap(wt_env):
    """워크트리에서 고친 `tools/calc.py`(뿌리가 워크트리인 줄)는 메인의 같은 상대 경로와 겹침이 아니다."""
    _row("edit", wt_env.wt, "tools/calc.py", "toolu_wt1")
    base._watch((wt_env.repo / "static" / "big3.css").as_posix())  # 메인도 재게 한다(겹침을 실제로 따지게)
    pre = _pre(wt_env)
    (wt_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")  # 다른 창이 메인에서 고침
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_rows_outside_card_range_are_not_mine(tree_env):
    """카드 범위(붙은 때의 시작 줄 · 닫힌 때의 끝 줄) 밖의 고친 줄은 겹침에 넣지 않는다."""
    rows = _card_rows()
    assert "static/big0.css" in tree_print.mine_paths(rows, str(tree_env.repo))  # 범위 안이면 든다
    late = [{**r, "starts": {**(r.get("starts") or {}), "edits": 10**6}} if r.get("k") == "attached" else r
            for r in rows]
    assert not any(p.startswith("static/") for p in tree_print.mine_paths(late, str(tree_env.repo)))
    closed = [*rows, {"k": "closed", "ends": {"edits": 0}}]
    assert not any(p.startswith("static/") for p in tree_print.mine_paths(closed, str(tree_env.repo)))


def test_overlap_matches_path_case(tree_env):
    """diff-tree 가 낸 경로와 장부 경로의 글자 모양을 맞춰 견준다(Windows 는 대소문자를 가리지 않는다)."""
    (tree_env.repo / "static" / "Big.CSS").write_text("a\n", encoding="utf-8")
    _commit(tree_env.repo)
    _row("edit", tree_env.repo, "static/big.css" if tree_print._pkey("A") == "a" else "static/Big.CSS", "toolu_c1")
    old = tree_print.fingerprint(str(tree_env.repo))
    (tree_env.repo / "static" / "Big.CSS").write_text("b\n", encoding="utf-8")
    new = tree_print.fingerprint(str(tree_env.repo))
    assert tree_print.overlap(str(tree_env.repo), old, new, _card_rows(), "judge") == ["static/Big.CSS"]


# ---------------------------------------------------------------- 시간 상한

def test_measure_hands_deadline_to_fingerprint(tree_env, monkeypatch):
    seen: list = []
    monkeypatch.setattr(tree_print, "fingerprint", lambda root, deadline=None: seen.append(deadline) or "t")
    end = time.monotonic() + 5
    assert tree_print.measure([str(tree_env.repo)], "brief", deadline=end) == {str(tree_env.repo): "t"}
    assert seen == [end]


def test_overlap_with_spent_budget_is_unsure(tree_env):
    """남은 시간이 없으면 diff-tree 를 부르지 않고 '못 따짐'(None)을 낸다 — 안 겹침([])과 다르다."""
    tree_env.allow_errors = True
    old = tree_print.fingerprint(str(tree_env.repo))
    (tree_env.repo / "static" / "big0.css").write_text("y\n", encoding="utf-8")
    new = tree_print.fingerprint(str(tree_env.repo))
    assert tree_print.overlap(str(tree_env.repo), old, new, _card_rows(), "judge") == ["static/big0.css"]
    assert tree_print.overlap(str(tree_env.repo), old, new, _card_rows(), "judge", deadline=time.monotonic() - 1) is None
    assert any("시간 상한" in r.get("err", "") for r in error_rows())


# ---------------------------------------------------------------- 임시 index

def test_index_lock_leftover_is_cleared(tree_env, tmp_path, monkeypatch):
    """git 이 임시 index 옆에 `.lock` 을 남겨도 함께 지운다."""
    scratch = tmp_path / "tmpdir"
    scratch.mkdir()
    monkeypatch.setattr(tree_print.tempfile, "tempdir", str(scratch))
    real = tree_print._git

    def leave_lock(root, args, env=None, timeout=tree_print.GIT_TIMEOUT):
        out = real(root, args, env, timeout)
        if args[0] == "write-tree":
            open(env["GIT_INDEX_FILE"] + ".lock", "w").close()
        return out

    monkeypatch.setattr(tree_print, "_git", leave_lock)
    assert len(tree_print.fingerprint(str(tree_env.repo))) == 40
    assert list(scratch.iterdir()) == []


def test_repo_without_index_is_measured(tree_env):
    """index 가 아직 없는 저장소(`git init` 뒤 아무것도 안 올림)도 잰다 — 빈 임시 파일은 깨진 index 로 읽힌다."""
    fresh = tree_env.tmp / "fresh"
    fresh.mkdir()
    _git(fresh, "init", "-q", "-b", "main")
    (fresh / "a.py").write_text("A = 1\n", encoding="utf-8")
    assert len(tree_print.fingerprint(str(fresh))) == 40
    assert not (fresh / ".git" / "index").exists()


# ---------------------------------------------------------------- 잴 저장소

def test_untagged_call_measures_nothing(tree_env):
    """표지가 틀린 판정 호출은 어차피 버려지므로 지문을 뜨지 않는다."""
    pre = fx(tree_env, "agent", tool_use_id="toolu_untag", cwd=str(tree_env.cwd),
             tool_input={"subagent_type": "mockup-judge", "prompt": "판정해 주세요"})
    order_hook.run("brief", pre)
    row = state_rows("judge_call")[-1]
    assert row["tagged"] is False and "tree" not in row and "tree_main" not in row


def test_card_ledger_root_is_measured(tree_env):
    """메인 창이라도 카드 장부의 `edit` 줄이 가리키는 다른 작업 폴더를 재고, 거기서 고치면 버린다."""
    other = tree_env.tmp / "other"
    _git(tree_env.repo, "worktree", "add", "-q", "-b", "other", str(other))
    _row("edit", other, "tools/calc.py", "toolu_o1")
    _row("shell", other, "tools/calc.py", "toolu_o2")  # 같은 뿌리는 한 번만 잰다
    pre = _pre(tree_env)
    assert _measured() == {tree_env.repo.resolve(), other.resolve()}
    (other / "tools" / "calc.py").write_text("X = 4\n", encoding="utf-8")
    assert _dropped_root(_post(tree_env, pre)) == other.resolve() and not _written()


def test_card_ledger_missing_root_is_skipped_quietly(tree_env):
    _row("edit", tree_env.tmp / "gone", "tools/calc.py", "toolu_g1")
    _pre(tree_env)
    assert _measured() == {tree_env.repo.resolve()}
    assert error_rows() == []


def test_broken_roots_json_is_not_read(tree_env):
    """부를 때는 `roots.json` 을 읽지 않는다(5번) — 깨져 있어도 고장 줄 없이 고친 저장소만 잰다."""
    sdir = edits.session_dir(SID)
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "roots.json").write_text("{깨짐", encoding="utf-8")
    _pre(tree_env)
    assert _measured() == {tree_env.repo.resolve()}
    assert error_rows() == []


# ---------------------------------------------------------------- 못 따진 경우 · 버린 까닭 글

def _prune(repo) -> None:
    """판정을 부를 때 뜬 옛 트리를 치운다(아무 데서도 가리키지 않는 객체)."""
    _git(repo, "prune", "--expire=now")


def test_main_overlap_unknown_is_written_and_logged_apart(wt_env, monkeypatch):
    """메인이 바뀌었는데 겹침을 못 따지면 — 적고, gate_log 에 '겹침을 못 따짐'으로 남긴다."""
    wt_env.allow_errors = True
    base._watch((wt_env.repo / "static" / "big3.css").as_posix())  # 메인도 재게 한다
    pre = _pre(wt_env)
    monkeypatch.setattr(tree_print, "mine_paths", base._boom)
    (wt_env.repo / "static" / "big0.css").write_text("y\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written()
    (row,) = _main_moved()
    assert row["reasons"] == [judge.MSG_MAIN_UNSURE.format(roots=os.path.normpath(state_rows("judge_call")[-1]["tree_main"]))]
    assert row["card"] == card()
    assert any("메인 겹침을 따지지 못함" in r.get("err", "") for r in error_rows())


def test_dropped_message_names_changed_paths(wt_env):
    """버린 까닭 글에 바뀐 파일을 세 개까지 적고, 넘치면 '외 N개'를 붙인다."""
    (wt_env.wt / "docs").mkdir()
    pre = _pre(wt_env)
    for name in ("a", "b", "c"):
        (wt_env.wt / "docs" / f"{name}.md").write_text("새 글\n", encoding="utf-8")
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    text = _context(_post(wt_env, pre))
    assert "바뀐 파일: docs/a.md, docs/b.md, docs/c.md 외 1개." in text and not _written()


def test_main_dropped_message_names_overlap(wt_env):
    """작업 폴더 창이 메인 겹침으로 버릴 때는 겹친 파일(잣대 파일)만 적는다."""
    base._watch((wt_env.repo / "static" / "big2.css").as_posix())  # 절대 경로로 메인 안을 가리킨 잣대
    pre = _pre(wt_env)
    (wt_env.repo / "static" / "big2.css").write_text("y\n", encoding="utf-8")
    (wt_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")  # 겹치지 않는 고침은 안 적는다
    text = _context(_post(wt_env, pre))
    assert "바뀐 파일: static/big2.css." in text and "calc.py" not in text


def test_solo_drop_without_paths_still_drops(wt_env, monkeypatch):
    """옛 `tree` 칸 — 혼자 쓰는 작업 폴더에서 바뀐 경로를 못 뽑아도(옛 트리가 치워짐) 버린다 — 경로만 빠진다."""
    monkeypatch.setattr(tree_wait, "call_fields", tree_print.call_fields)  # 앞 훅이 옛 `tree` 칸을 적게 한다
    (wt_env.wt / "wip.txt").write_text("커밋 안 한 글\n", encoding="utf-8")
    pre = _pre(wt_env)
    _prune(wt_env.repo)
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    out = _post(wt_env, pre)
    assert _dropped_root(out) == wt_env.wt.resolve() and "바뀐 파일" not in _context(out) and not _written()


def test_shell_commit_row_root_is_not_measured(tree_env):
    """`shell-commit` 줄(커밋으로 옮겼을 뿐)의 뿌리는 재지 않는다 — `edit` · `shell` 줄만 본다."""
    other = tree_env.tmp / "other2"
    _git(tree_env.repo, "worktree", "add", "-q", "-b", "other2", str(other))
    ol.append(edits.session_dir(SID) / "edits.jsonl", "shell-commit", "t", path="tools/calc.py", root=other.as_posix(),
              sha="s", commit="c", existed=True, tool_use_id="toolu_k1")
    _pre(tree_env)
    assert _measured() == {tree_env.repo.resolve()}


def test_switch_off_after_call_writes_without_comparing(wt_env, monkeypatch):
    """부를 때 지문을 떴어도 적을 때 스위치가 꺼져 있으면 견주지 않고 그대로 적는다(끄면 바로 멈추게)."""
    pre = _pre(wt_env)
    monkeypatch.setenv(tree_print.SWITCH_ENV, "off")
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written()

    def _boom(*_a, **_k):
        raise AssertionError("꺼졌는데 지문을 뜸")

    monkeypatch.setattr(tree_wait, "changed_since", _boom)  # 꺼졌으면 다시 재러 가지도 않는다
    monkeypatch.setattr(tree_wait, "_result", _boom)
    call = state_rows("judge_call")[-1]
    assert call["tree_wait"] and tree_wait.compare(call, [], "judge", SID) == ({}, [], [], [])
    assert error_rows() == []  # 재러 갔다가 막혀 고장 줄을 남기지도 않는다


def test_card_ledger_read_failure_is_logged(tree_env, monkeypatch):
    """카드 장부 뿌리를 읽다 어떤 예외가 나도 새지 않고 고장 줄을 남긴 채 나머지 저장소는 잰다."""
    tree_env.allow_errors = True

    def _boom(*_a, **_k):
        raise KeyError("edits")

    monkeypatch.setattr(tree_print, "_card_rows", _boom)
    roots = tree_print.roots_of(*tree_print._lookup({"cwd": str(tree_env.repo)}, SID, "brief", card()), SID, "brief")
    assert {tree_print._key(r) for r in roots} == {tree_print._key(tree_env.repo.resolve())}
    assert any("카드 장부의 고친 뿌리를 읽지 못함" in r.get("err", "") for r in error_rows())


# ---------------------------------------------------------------- 메인 폴더는 일하는 곳 따라

def _mode() -> str | None:
    return state_rows("judge_call")[-1].get("tree_main_mode")


def test_main_window_unrelated_shell_edit_is_dropped(tree_env):
    """메인에서 일하는 창이 판정 중에 메인의 상관없는 파일을 셸로 고치면(장부 줄 없음) 겹침 없이 바로 버린다."""
    pre = _pre(tree_env)
    assert _mode() == "solo"
    (tree_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    out = _post(tree_env, pre)
    assert _dropped_root(out) == tree_env.repo.resolve() and not _written() and _main_moved() == []
    assert "바뀐 파일: tools/calc.py." in _context(out)


def test_worktree_window_same_main_edit_is_written(wt_env):
    """작업 폴더에서 일하는 창이면 같은 고침(메인의 상관없는 파일)은 겹치지 않으니 적는다 — 메인은 재지도 않는다."""
    pre = _pre(wt_env)
    assert _mode() == "overlap" and _measured() == {wt_env.wt.resolve()}
    (wt_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written() and _main_moved() == []


def test_old_judge_call_without_mode_uses_overlap(tree_env, monkeypatch):
    """`tree_main_mode` 칸이 없는 옛 `judge_call` 은 메인에서 불렀어도 지금처럼 겹칠 때만 버린다."""
    real = tree_print.call_fields  # 옛 `tree` 칸 길(그 앞의 옛 줄에는 이 칸도 없다)

    def _old(*a, **k):
        out = real(*a, **k)
        out.pop("tree_main_mode", None)
        return out

    monkeypatch.setattr(tree_wait, "call_fields", _old)
    pre = _pre(tree_env)
    assert "tree_main" in state_rows("judge_call")[-1] and _mode() is None
    (tree_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(tree_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_write_uses_mode_from_call_not_current_cwd(tree_env):
    """적을 때 cwd 가 달라도 부를 때 적은 값을 쓴다 — 메인에서 불렀으면 작업 폴더 자리로 적어도 버린다."""
    other = tree_env.tmp / "wt_late"
    _git(tree_env.repo, "worktree", "add", "-q", "-b", "wt_late", str(other))
    pre = _pre(tree_env)
    (tree_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    assert _dropped_root(_post(tree_env, {**pre, "cwd": str(other)})) == tree_env.repo.resolve()


def test_write_in_main_after_worktree_call_keeps_overlap(wt_env):
    """작업 폴더에서 불렀으면 메인 자리로 적어도 겹침 규칙 그대로 — 상관없는 메인 고침은 적는다."""
    base._watch((wt_env.repo / "static" / "big3.css").as_posix())  # 메인도 재게 한다(겹침을 실제로 따지게)
    pre = _pre(wt_env)
    (wt_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(wt_env, {**pre, "cwd": str(wt_env.repo)})
    assert _written() and len(_main_moved()) == 1


# ---------------------------------------------------------------- 일하는 곳은 장부 줄 뿌리로 가른다

def _calc_main(env) -> None:
    (env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")  # 다른 창이 메인의 상관없는 파일을 고침


def test_worktree_rows_with_main_cwd_stay_overlap(wt_env):
    """작업 폴더에서만 고친 창이 메인 자리(cwd)에서 불러도 작업 폴더 창 — 상관없는 메인 고침은 적는다."""
    wt_env.cwd = wt_env.repo
    base._watch((wt_env.repo / "static" / "big3.css").as_posix())  # 메인도 재게 한다(겹침을 실제로 따지게)
    pre = _pre(wt_env)
    assert _mode() == "overlap"
    _calc_main(wt_env)
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_main_rows_with_outside_cwd_stay_solo(tree_env):
    """메인에서 고친 창이 git 이 아닌 자리(cwd)에서 불러도 메인 창 — 메인의 상관없는 고침에도 버린다."""
    scratch = tree_env.tmp / "scratch"
    scratch.mkdir()
    tree_env.mp.setenv("CLAUDE_PROJECT_DIR", str(tree_env.repo))
    tree_env.cwd = scratch
    pre = _pre(tree_env)
    assert _mode() == "solo"
    _calc_main(tree_env)
    assert _dropped_root(_post(tree_env, pre)) == tree_env.repo.resolve() and not _written()


def test_main_shell_commit_row_does_not_make_main_window(wt_env):
    """메인의 `shell-commit` 줄(커밋으로 옮겼을 뿐)은 일하는 곳을 가를 때도 들지 않는다."""
    ol.append(edits.session_dir(SID) / "edits.jsonl", "shell-commit", "t", path="docs/y.md",
              root=wt_env.repo.as_posix(), sha="s", commit="c", existed=True, tool_use_id="toolu_k2")
    wt_env.cwd = wt_env.repo
    pre = _pre(wt_env)
    assert _mode() == "overlap"
    _calc_main(wt_env)
    _post(wt_env, pre)
    assert _written()


def test_no_rows_main_subfolder_cwd_is_solo(tree_env, monkeypatch):
    """고친 줄이 하나도 없으면 cwd 로 가른다 — 메인의 하위 폴더도 그 뿌리로 올려 메인 창으로 본다."""
    monkeypatch.setattr(tree_print, "_card_roots", lambda *_a, **_k: [])
    tree_env.cwd = tree_env.repo / "tools"
    _pre(tree_env)
    assert _mode() == "solo"


def test_no_rows_outside_or_unknown_cwd_is_overlap(tree_env, monkeypatch):
    """고친 줄이 없고 cwd 가 git 이 아니거나 모르면 작업 폴더 창(겹칠 때만 버림)으로 본다."""
    monkeypatch.setattr(tree_print, "_card_roots", lambda *_a, **_k: [])
    scratch = tree_env.tmp / "scratch"
    scratch.mkdir()
    tree_env.mp.setenv("CLAUDE_PROJECT_DIR", str(tree_env.repo))
    tree_env.cwd = scratch
    _pre(tree_env)
    assert _mode() == "overlap"
    assert tree_print.main_mode([], None, str(tree_env.repo), SID) == "overlap"
    assert tree_print.main_mode([], str(tree_env.repo), str(tree_env.repo), SID) == "solo"


def test_main_lookup_error_is_logged_and_contained(tree_env, monkeypatch):
    """메인 뿌리를 찾다 어떤 예외가 나도 새지 않고 고장 줄을 남긴 채 지문만 적는다(메인 칸은 없이)."""
    tree_env.allow_errors = True
    real, calls = edits.project_root, []

    def _once(payload):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("메인을 못 찾음")
        return real(payload)

    monkeypatch.setattr(edits, "project_root", _once)
    out = tree_wait.call_fields({"cwd": str(tree_env.repo)}, SID, "brief", card())
    assert out["tree_wait"]["roots"] and "tree_main" not in out and "tree_main_mode" not in out
    assert any("메인 뿌리를 찾지 못함: RuntimeError" in r.get("err", "") for r in error_rows())


def test_main_missing_writes_tree_only(tree_env, monkeypatch):
    """메인 뿌리를 못 찾으면(None) 지문만 적고 메인 칸 · 일하는 곳 칸은 적지 않는다."""
    monkeypatch.setattr(edits, "project_root", lambda _p: None)
    out = tree_wait.call_fields({"cwd": str(tree_env.repo)}, SID, "brief", card())
    assert set(out) == {"tree_wait"} and _keys(out["tree_wait"]["roots"]) == {tree_env.repo.resolve()}


def test_work_root_git_failure_is_logged_only_inside_git(tree_env, monkeypatch):
    """cwd 가 git 안인데 git 이 실패하면 고장 줄, git 이 아닌 폴더는 조용히 None."""
    tree_env.allow_errors = True
    scratch = tree_env.tmp / "scratch"
    scratch.mkdir()
    assert tree_print._work_root(str(scratch), "brief", SID) is None and error_rows() == []
    assert tree_print._work_root(None, "brief", SID) is None and error_rows() == []
    real = tree_print._git

    def _broken(root, args, *a, **k):
        if args[:1] == ["rev-parse"]:
            raise tree_print.TreePrintError("git 이 멈춤")
        return real(root, args, *a, **k)

    monkeypatch.setattr(tree_print, "_git", _broken)
    assert tree_print._work_root(str(tree_env.repo / "tools"), "brief", SID) is None
    assert any("부른 자리의 작업 폴더를 찾지 못함" in r.get("err", "") for r in error_rows())


def test_main_moved_note_only_after_written(wt_env):
    """판정 글(judge-json)이 없어 안 적히면 '판정을 적었습니다' gate_log 줄도 남기지 않는다."""
    pre = _pre(wt_env)
    _calc_main(wt_env)
    post = {**pre, "hook_event_name": "PostToolUse", "tool_response": {
        "status": "completed", "agentId": base.AGENT, "agentType": "mockup-judge",
        "content": [{"type": "text", "text": "판정을 마쳤습니다."}]}}
    order_hook.run("judge", post)
    assert not _written() and _main_moved() == []


# ---------------------------------------------------------------- 내 파일 고르기: 창마다 edit → shell 차례 · 상대 경로 잣대

def _mine(monkeypatch, tree_env, seen, extra=()):
    """`seen` = (창 번호, 줄 종류, 뿌리 이름 `M`/`W`, 경로) 줄로 `mine_paths` 를 돌린다 — 카드 범위 읽기는 바꿔 끼운다."""
    roots = {"M": str(tree_env.repo), "W": str(tree_env.tmp / "wt")}
    fake = [(w, {"k": k, "root": roots[r], "path": p}) for w, k, r, p in seen]
    monkeypatch.setattr(tree_print, "_card_rows", lambda rows: iter(fake))
    return tree_print.mine_paths([{"k": "goal", "watch": ["rel/watch.py"]}, *extra], str(tree_env.repo))


def test_edit_window_main_shell_row_is_not_mine(tree_env, monkeypatch):
    """창에 `edit` 줄이 있으면 그 창의 메인 `shell` 줄(남의 고침이 섞인다)은 내 파일이 아니다."""
    got = _mine(monkeypatch, tree_env, [("A", "edit", "W", "a.py"), ("A", "shell", "M", "other.py")])
    assert "other.py" not in got and "a.py" not in got


def test_other_window_main_edit_is_still_mine(tree_env, monkeypatch):
    """대조군: 다른 창의 메인 `edit` 줄은 내 파일이다(그 창에 `edit` 줄이 있으니 `shell` 줄은 안 본다)."""
    got = _mine(monkeypatch, tree_env, [("A", "edit", "W", "a.py"), ("A", "shell", "M", "other.py"),
                                        ("B", "edit", "M", "b.py"), ("B", "shell", "M", "b_shell.py")])
    assert "b.py" in got and "other.py" not in got and "b_shell.py" not in got


def test_shell_only_window_main_shell_row_is_still_mine(tree_env, monkeypatch):
    """대조군: `edit` 줄이 없는 창의 메인 `shell` 줄은 내 파일이다(셸로만 고치는 창)."""
    assert "s.py" in _mine(monkeypatch, tree_env, [("A", "shell", "M", "s.py")])


def test_absolute_main_watch_is_still_mine(tree_env, monkeypatch):
    """대조군: 절대 경로로 메인 안을 가리킨 잣대 · 시안은 카드가 작업 폴더에서 일해도 내 파일이다."""
    mock = (tree_env.repo / "mock" / "a.html").as_posix()
    got = _mine(monkeypatch, tree_env, [("A", "edit", "W", "a.py")], [{"k": "cover", "mockup": mock}])
    assert "mock/a.html" in got and "rel/watch.py" not in got


def test_relative_watch_is_main_only_when_card_works_in_main_or_has_no_rows(tree_env, monkeypatch):
    """4-2: 상대 경로 잣대는 메인 줄이 있거나 줄이 하나도 없을 때만 메인 파일이다. 작업 폴더 줄뿐이면 아니다."""
    assert "rel/watch.py" in _mine(monkeypatch, tree_env, [("A", "edit", "M", "a.py")])
    assert "rel/watch.py" in _mine(monkeypatch, tree_env, [])
    assert "rel/watch.py" in _mine(monkeypatch, tree_env, [("A", "shell", "M", "a.py")])
    assert "rel/watch.py" not in _mine(monkeypatch, tree_env, [("A", "edit", "W", "a.py")])
    # 메인 줄이 `edit` 줄에 가려져 하나도 안 고르면(작업 폴더 `edit` + 메인 `shell`) 상대 경로도 메인 파일이 아니다
    assert "rel/watch.py" not in _mine(monkeypatch, tree_env, [("A", "edit", "W", "a.py"), ("A", "shell", "M", "x.py")])
