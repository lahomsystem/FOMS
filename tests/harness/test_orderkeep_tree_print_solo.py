"""메인 폴더에서 일하는 창의 판정 — 이 일의 파일이 바뀌었을 때만 버린다(2026-12-22 사장님 승인).

메인은 여러 창이 함께 쓰는 곳이라, 예전처럼 무엇이 바뀌든 버리면 남의 고침 때문에 판정이 자꾸 사라졌다.
"""

from __future__ import annotations

import test_orderkeep_tree_print as base
import test_orderkeep_tree_print_more as more
from order_replay_support import env, repo_template  # noqa: F401 — pytest 장치
from orderkeep import tree_print

tree_env = base.tree_env
_pre, _post, _context, _dropped_root = base._pre, base._post, base._context, base._dropped_root
_written, _main_moved = base._written, base._main_moved
_mode, _calc_main, _mine_main = more._mode, more._calc_main, more._mine_main


def test_main_window_unrelated_edit_is_written(tree_env):
    """메인에서 일하는 창이라도 판정 중에 이 일과 상관없는 메인 파일만 바뀌면 판정을 적는다(12-22 사장님 승인)."""
    pre = _pre(tree_env)
    assert _mode() == "solo"
    _calc_main(tree_env)
    _post(tree_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_main_window_own_file_edit_is_dropped(tree_env):
    """메인에서 일하는 창의 이 일 파일이 판정 중에 바뀌면 예전처럼 버리고, 까닭에는 이 일 파일만 적는다."""
    pre = _pre(tree_env)
    _calc_main(tree_env)
    _mine_main(tree_env)
    out = _post(tree_env, pre)
    assert _dropped_root(out) == tree_env.repo.resolve() and not _written() and _main_moved() == []
    assert "바뀐 파일: static/big0.css." in _context(out)


def test_main_window_unknown_own_files_is_dropped(tree_env, monkeypatch):
    """메인에서 일하는데 이 일의 파일을 하나도 모르면 가릴 수 없어, 무엇이 바뀌든 버린다."""
    monkeypatch.setattr(tree_print, "edited_paths", lambda *_a: (set(), False))
    pre = _pre(tree_env)
    assert _mode() == "solo"
    _calc_main(tree_env)
    out = _post(tree_env, pre)
    assert _dropped_root(out) == tree_env.repo.resolve() and not _written()
    assert "바뀐 파일: tools/calc.py." in _context(out)


def test_main_window_overlap_failure_is_dropped(tree_env, monkeypatch):
    """메인에서 일하는데 겹침을 못 따지면 통과로 치지 않고 버린다."""
    tree_env.allow_errors = True
    pre = _pre(tree_env)
    _calc_main(tree_env)

    def _boom(*_a):
        raise KeyError("edits")

    monkeypatch.setattr(tree_print, "mine_paths", _boom)
    _post(tree_env, pre)
    assert not _written()


def _wide(monkeypatch, tree_env, seen, extra=()):
    """(창, 줄 종류, 경로) 줄이 모두 메인 줄인 카드의 `mine_paths(wide)` · `edited_paths(wide)`."""
    fake = [(w, {"k": k, "root": str(tree_env.repo), "path": p}) for w, k, p in seen]
    monkeypatch.setattr(tree_print, "_card_rows", lambda rows, kinds=("edit", "shell"): (
        (w, r) for w, r in fake if r["k"] in kinds))
    main = str(tree_env.repo)
    return tree_print.mine_paths(list(extra), main, True), tree_print.edited_paths(list(extra), main, True)[0]


def test_main_window_counts_shell_and_commit_rows(tree_env, monkeypatch):
    """메인에서 일하는 창은 `edit` 줄이 있어도 셸로 고친 파일과 커밋한 파일까지 이 일의 파일로 본다."""
    seen = [("A", "edit", "a.css"), ("A", "shell", "b.css"), ("A", "shell-commit", "c.py")]
    mine, edited = _wide(monkeypatch, tree_env, seen)
    assert mine == edited == {"a.css", "b.css", "c.py"}
    assert tree_print.mine_paths([], str(tree_env.repo)) == {"a.css"}  # 대조군: 겹침 방식은 예전 그대로


def test_watch_only_card_is_unknown(tree_env, monkeypatch):
    """잣대 파일만 알고 고친 파일을 모르면 '이 일의 파일을 안다' 로 치지 않는다."""
    mine, edited = _wide(monkeypatch, tree_env, [], [{"k": "goal", "watch": ["rel/watch.py"]}])
    assert mine == {"rel/watch.py"} and edited == set()


def test_main_window_own_shell_edit_is_dropped(tree_env):
    """`edit` 줄이 있는 창이 셸로 고쳐 둔 메인 파일이 판정 중에 바뀌어도 버린다."""
    more._row("shell", tree_env.repo, "tools/calc.py", "toolu_sh1")
    pre = _pre(tree_env)
    assert _mode() == "solo"
    _calc_main(tree_env)
    out = _post(tree_env, pre)
    assert not _written() and "바뀐 파일: tools/calc.py." in _context(out)


def _compare(monkeypatch, hits, mode, known=("a.css",)):
    """메인 지문이 바뀐 판정을 견준 결과와 겹침에 넘긴 `wide` 값."""
    got = []
    monkeypatch.setattr(tree_print, "measure", lambda roots, *_a: {r: "new" for r in roots})
    monkeypatch.setattr(tree_print, "edited_paths", lambda *_a: (set(known), True))
    monkeypatch.setattr(tree_print, "_diff", lambda *_a: ["b.css"])
    monkeypatch.setattr(tree_print, "overlap", lambda *a: got.append(a[-1]) or hits)
    return tree_print.compare({"C:/main": "old"}, "C:/main", [], "test", None, mode), got


def test_compare_drops_unknown_overlap_only_for_main_window(monkeypatch):
    """이 일의 파일을 알아도 겹침을 못 따지면 메인에서 일하던 창은 버리고, 다른 창은 '못 따짐' 으로 남긴다."""
    monkeypatch.setattr(tree_print, "enabled", lambda: True)
    assert _compare(monkeypatch, None, "solo") == (({"C:/main": []}, [], []), [True])
    assert _compare(monkeypatch, None, "overlap") == (({}, [], ["C:/main"]), [False])
    assert _compare(monkeypatch, [], "solo") == (({}, ["C:/main"], []), [True])
    assert _compare(monkeypatch, [], "solo", ()) == (({"C:/main": ["b.css"]}, [], []), [True])  # 이 일의 파일을 모른다
    assert _compare(monkeypatch, [], "overlap", ()) == (({}, ["C:/main"], []), [False])
