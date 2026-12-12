"""작업 폴더 지문 — 겹침을 가르는 칸 하나하나와 잴 저장소 · 못 따진 경우 · 버린 까닭 글(설계서 [E1], `tree_print.py`).

`test_orderkeep_tree_print.py` 의 장치(`tree_env` · `wt_env`)와 앞 · 뒤 훅 부르기를 그대로 빌린다. 시험마다
겹침 규칙의 칸 하나(줄 종류 · 카드 범위 · 뿌리 · 경로 글자 모양 · 남은 시간)를 빼면 깨지도록 짠다.
"""

from __future__ import annotations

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

from orderkeep import edits, judge, tree_print

tree_env = base.tree_env
wt_env = base.wt_env
_git, _commit, _pre, _post = base._git, base._commit, base._pre, base._post
_context, _dropped_root, _written, _keys, _main_moved = (
    base._context, base._dropped_root, base._written, base._keys, base._main_moved)


def _row(kind: str, root, path: str, tid: str) -> None:
    """이 창의 고친 파일 장부에 줄 하나를 덧붙인다(카드 범위 안)."""
    ol.append(edits.session_dir(SID) / "edits.jsonl", kind, "t", path=path, root=root.as_posix(),
              tool="Edit", sha="s", existed=True, tool_use_id=tid)


def _card_rows() -> list[dict]:
    return ol.read(ol.tasks_root() / card() / "events.jsonl")


# ---------------------------------------------------------------- 겹침에 드는 줄

def test_main_shell_row_overlap_is_dropped(tree_env):
    """메인에서 셸 감시가 잡은 고침(`shell` 줄)과 겹쳐도 버린다 — `edit` 줄만 보면 놓친다."""
    (tree_env.repo / "docs").mkdir()
    (tree_env.repo / "docs" / "x.md").write_text("처음\n", encoding="utf-8")
    _commit(tree_env.repo)
    _row("shell", tree_env.repo, "docs/x.md", "toolu_sh1")
    pre = _pre(tree_env)
    (tree_env.repo / "docs" / "x.md").write_text("판정 중에 또 고침\n", encoding="utf-8")
    assert _dropped_root(_post(tree_env, pre)) == tree_env.repo.resolve() and not _written()


def test_worktree_edit_row_is_not_main_overlap(wt_env):
    """워크트리에서 고친 `tools/calc.py`(뿌리가 워크트리인 줄)는 메인의 같은 상대 경로와 겹침이 아니다."""
    _row("edit", wt_env.wt, "tools/calc.py", "toolu_wt1")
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
    assert _keys(state_rows("judge_call")[-1]["tree"]) == {tree_env.repo.resolve(), other.resolve()}
    (other / "tools" / "calc.py").write_text("X = 4\n", encoding="utf-8")
    assert _dropped_root(_post(tree_env, pre)) == other.resolve() and not _written()


def test_card_ledger_missing_root_is_skipped_quietly(tree_env):
    _row("edit", tree_env.tmp / "gone", "tools/calc.py", "toolu_g1")
    _pre(tree_env)
    assert _keys(state_rows("judge_call")[-1]["tree"]) == {tree_env.repo.resolve()}
    assert error_rows() == []


def test_broken_roots_json_is_logged(tree_env):
    """`roots.json` 이 없으면 조용히, 깨졌으면 고장 줄을 남기고 나머지 저장소는 잰다."""
    tree_env.allow_errors = True
    sdir = edits.session_dir(SID)
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "roots.json").write_text("{깨짐", encoding="utf-8")
    _pre(tree_env)
    assert _keys(state_rows("judge_call")[-1]["tree"]) == {tree_env.repo.resolve()}
    assert any("roots.json" in r.get("err", "") for r in error_rows())


# ---------------------------------------------------------------- 못 따진 경우 · 버린 까닭 글

def _prune(repo) -> None:
    """판정을 부를 때 뜬 옛 트리를 치운다(아무 데서도 가리키지 않는 객체)."""
    _git(repo, "prune", "--expire=now")


def test_main_overlap_unknown_is_written_and_logged_apart(tree_env):
    """메인 지문이 바뀌었는데 옛 트리가 치워져 겹침을 못 따지면 — 적고, gate_log 에 '겹침을 못 따짐'으로 남긴다."""
    tree_env.allow_errors = True
    (tree_env.repo / "wip.txt").write_text("커밋 안 한 글\n", encoding="utf-8")  # 지문 트리가 HEAD 와 달라진다
    pre = _pre(tree_env)
    _prune(tree_env.repo)
    (tree_env.repo / "static" / "big0.css").write_text("y\n", encoding="utf-8")
    _post(tree_env, pre)
    assert _written()
    (row,) = _main_moved()
    assert row["reasons"][0].startswith(judge.MSG_MAIN_UNSURE) and row["card"] == card()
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


def test_main_dropped_message_names_overlap(tree_env):
    pre = _pre(tree_env)
    (tree_env.repo / "static" / "big2.css").write_text("y\n", encoding="utf-8")
    (tree_env.repo / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")  # 겹치지 않는 고침은 안 적는다
    text = _context(_post(tree_env, pre))
    assert "바뀐 파일: static/big2.css." in text and "calc.py" not in text


def test_solo_drop_without_paths_still_drops(wt_env):
    """혼자 쓰는 작업 폴더에서 바뀐 경로를 못 뽑아도(옛 트리가 치워짐) 버린다 — 경로만 빠진다."""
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
    assert _keys(state_rows("judge_call")[-1]["tree"]) == {tree_env.repo.resolve()}


def test_switch_off_after_call_writes_without_comparing(wt_env, monkeypatch):
    """부를 때 지문을 떴어도 적을 때 스위치가 꺼져 있으면 견주지 않고 그대로 적는다(끄면 바로 멈추게)."""
    pre = _pre(wt_env)
    monkeypatch.setenv(tree_print.SWITCH_ENV, "off")
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written()

    def _boom(*_a, **_k):
        raise AssertionError("꺼졌는데 지문을 뜸")

    monkeypatch.setattr(tree_print, "measure", _boom)  # 꺼졌으면 다시 재러 가지도 않는다
    assert _pre_tree() and tree_print.compare(_pre_tree(), None, [], "judge", SID) == ({}, [], [])
    assert error_rows() == []  # 재러 갔다가 막혀 고장 줄을 남기지도 않는다


def _pre_tree() -> dict:
    return state_rows("judge_call")[-1]["tree"]


def test_card_ledger_read_failure_is_logged(tree_env, monkeypatch):
    """카드 장부 뿌리를 읽다 어떤 예외가 나도 새지 않고 고장 줄을 남긴 채 나머지 저장소는 잰다."""
    tree_env.allow_errors = True

    def _boom(*_a, **_k):
        raise KeyError("edits")

    monkeypatch.setattr(tree_print, "_card_rows", _boom)
    roots = tree_print.roots_of({"cwd": str(tree_env.repo)}, SID, card(), "brief")
    assert {tree_print._key(r) for r in roots} == {tree_print._key(tree_env.repo.resolve())}
    assert any("카드 장부의 고친 뿌리를 읽지 못함" in r.get("err", "") for r in error_rows())
