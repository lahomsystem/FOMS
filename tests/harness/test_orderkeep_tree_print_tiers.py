"""작업 폴더 지문 — 한 예산 · 일하는 곳 가르기 차례 · 뿌리 하나 실패 · 버린 까닭 글 원문(설계서 [E1]).

`test_orderkeep_tree_print.py` 의 장치(`tree_env` · `wt_env`)와 앞 · 뒤 훅 부르기를 그대로 빌린다. 12-13 Fable
5차 검토가 남긴 지적(뿌리 찾기와 지문 뜨기가 20초를 함께 쓰는지 · 메인 창의 작업 폴더만 바뀐 글 · 카드 장부
`shell` 줄 뿌리 · `edit` → `shell` → cwd 차례 · `_work_root` 의 뜻밖의 예외 · 글 원문 · 자동 항목 예외와 빈 보고)을
하나씩 막는다.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
import test_orderkeep_tree_print as base
import test_orderkeep_tree_print_more as more
from order_replay_support import (  # noqa: F401 — env · repo_template 은 pytest 장치
    SID,
    as_window,
    card,
    env,
    error_rows,
    order_hook,
    repo_template,
    report_text,
    state_rows,
)

from orderkeep import edits, judge, tree_print

ol = edits.ol

tree_env = base.tree_env
wt_env = base.wt_env
_pre, _post, _context, _dropped_root, _written = base._pre, base._post, base._context, base._dropped_root, base._written
OTHER = "다른 창에서 고쳤을 수도 있으니"


def _call() -> dict:
    return state_rows("judge_call")[-1]


# ---------------------------------------------------------------- 뿌리 찾기와 지문 뜨기는 한 예산(20초)

class _Clock:
    """`tree_print.time` 자리 — git 이 준 시간을 다 쓴 것처럼 시계를 민다."""

    def __init__(self) -> None:
        self.now = 1000.0

    def monotonic(self) -> float:
        return self.now


def _slow_git(monkeypatch, fail: bool) -> list[float]:
    """git 마다 받은 시간을 다 쓰고(가짜 시계), `fail` 이면 그 뒤 실패한다. 받은 시간 목록을 돌려준다."""
    clock, real, given = _Clock(), tree_print._git, []
    monkeypatch.setattr(tree_print, "time", clock)

    def _slow(root, args, env=None, timeout=tree_print.GIT_TIMEOUT):
        if timeout <= 0:
            raise tree_print.TreePrintError("남은 시간 없음")
        given.append(timeout)
        clock.now += timeout
        if fail:
            raise tree_print.TreePrintError(f"git {args[0]}: 시간 넘김")
        return real(root, args, env, timeout=tree_print.GIT_TIMEOUT)

    monkeypatch.setattr(tree_print, "_git", _slow)
    return given


@pytest.mark.parametrize("fail", [True, False], ids=["git-fails", "git-ok"])
def test_call_lookup_and_fingerprint_share_one_budget(wt_env, monkeypatch, fail):
    """부를 때 cwd 뿌리 찾기(8초)와 지문 뜨기가 같은 20초를 쓴다 — git 에 준 시간의 합이 예산을 넘지 않는다."""
    wt_env.allow_errors = True
    given = _slow_git(monkeypatch, fail)
    _pre(wt_env)
    assert len(given) >= 2 and sum(given) <= tree_print.BUDGET_SEC + 1e-6
    assert state_rows("judge_call")  # 예산을 다 써도 줄은 적힌다


def test_record_compare_stays_within_budget(wt_env, monkeypatch):
    """적을 때 지문 다시 뜨기 · 바뀐 경로 따지기도 git 에 준 시간의 합이 20초를 넘지 않는다."""
    wt_env.allow_errors = True
    pre = _pre(wt_env)
    (wt_env.repo / "tools" / "calc.py").write_text("X = 5\n", encoding="utf-8")
    (wt_env.wt / "tools" / "calc.py").write_text("X = 6\n", encoding="utf-8")
    given = _slow_git(monkeypatch, False)
    _post(wt_env, pre)
    assert given and sum(given) <= tree_print.BUDGET_SEC + 1e-6


def test_record_overlap_gets_remaining_budget(wt_env, monkeypatch):
    """적을 때 메인 겹침 따지기(diff-tree)도 같은 20초 예산의 남은 시간만 받는다 — git 마다 3.5초씩 쓰는 시계로
    지문 뜨기가 예산을 다 쓰지 않게 해, 겹침 따지기까지 실제로 가서 받은 시간이 남은 예산인지 본다(12-18 지문 git 이
    저장소마다 둘로 줄어 3.5초씩 — 두 저장소 넷이 14초를 쓰고 겹침 따지기는 남은 6초를 받는다)."""
    pre = _pre(wt_env)
    (wt_env.repo / "tools" / "calc.py").write_text("X = 5\n", encoding="utf-8")  # 메인만 바뀜 → 겹침을 따진다
    clock, real, given, deadlines = _Clock(), tree_print._git, [], []
    start = clock.now
    monkeypatch.setattr(tree_print, "time", clock)

    def _git(root, args, env=None, timeout=tree_print.GIT_TIMEOUT):
        given.append((args[0], timeout, clock.now))
        clock.now += 3.5
        return real(root, args, env, timeout=tree_print.GIT_TIMEOUT)

    real_overlap = tree_print.overlap

    def _spy(*a, **k):
        deadlines.append(a[6] if len(a) > 6 else k.get("deadline"))
        return real_overlap(*a, **k)

    monkeypatch.setattr(tree_print, "_git", _git)
    monkeypatch.setattr(tree_print, "overlap", _spy)
    _post(wt_env, pre)
    assert deadlines == [start + tree_print.BUDGET_SEC]
    diff = [(t, at) for name, t, at in given if name == "diff-tree"]
    assert len(diff) == 1 and diff[0][0] < tree_print.GIT_TIMEOUT  # 남은 예산이 8초보다 적을 때 부른다
    assert diff[0][0] == pytest.approx(start + tree_print.BUDGET_SEC - diff[0][1])
    assert _written()


# ---------------------------------------------------------------- 메인 창인데 작업 폴더만 바뀜

def test_solo_window_worktree_only_drop_has_no_other_window_note(wt_env):
    """메인에 `edit` 줄이 있어 메인 창(solo)이어도, 바뀐 곳이 작업 폴더뿐이면 '다른 창' 글 없이 작업 폴더라고 한다."""
    more._row("edit", wt_env.repo, "docs/once.md", "toolu_m1")
    pre = _pre(wt_env)
    assert more._mode() == "solo"
    (wt_env.wt / "tools" / "calc.py").write_text("X = 3\n", encoding="utf-8")
    out = _post(wt_env, pre)
    assert _dropped_root(out) == wt_env.wt.resolve() and not _written()
    assert "판정하는 동안 작업 폴더의 파일이 바뀌었습니다" in _context(out) and OTHER not in _context(out)


# ---------------------------------------------------------------- 카드 장부 `shell` 줄의 뿌리도 잰다

def test_card_shell_row_root_is_measured(wt_env):
    """카드 범위 안 `shell` 줄의 뿌리(따로 둔 저장소)도 부를 때 지문을 뜬다."""
    side = wt_env.tmp / "side"
    side.mkdir()
    (side / "x.md").write_text("처음\n", encoding="utf-8")
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "init"]):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=side, check=True,
                       capture_output=True)
    more._row("shell", side, "x.md", "toolu_s9")
    _pre(wt_env)
    assert side.resolve() in base._keys(_call()["tree"])


# ---------------------------------------------------------------- 일하는 곳: 부른 창 `edit` → `shell` 줄 → (자기 줄 없으면) cwd → 다른 창 메인 `edit` 줄

SID2 = "bbbb2222-0000"


@pytest.mark.parametrize(("rows", "work", "want"), [
    # 부른 창(A) 자기 줄 — edit 줄이 있으면 edit 줄만, 없으면 shell 줄. 그 줄에 메인이 있으면 solo
    ([("A", "edit", "W"), ("A", "shell", "M")], "M", "overlap"),
    ([("A", "edit", "M"), ("A", "shell", "W")], "W", "solo"),
    ([("A", "shell", "M"), ("A", "shell", "W")], "W", "solo"),
    ([("A", "shell", "W")], "M", "overlap"),
    ([("A", "shell", "W"), ("B", "edit", "W")], "M", "overlap"),  # 자기 줄이 있으면 cwd 는 보지 않는다
    # 부른 창 자기 줄이 하나도 없으면 다른 창 줄보다 cwd 가 먼저다(검토 7차 — 메인에서 셸로만 고친 창)
    ([("B", "edit", "W")], "M", "solo"),
    ([("B", "shell", "M")], "M", "solo"),
    ([("B", "edit", "W")], "W", "overlap"),
    ([("B", "shell", "M")], "W", "overlap"),  # 다른 창 shell 줄은 일하는 곳을 가르지 않는다
    ([("B", "edit", "W")], None, "overlap"),
    # 다른 창(B)의 메인 edit 줄은 solo, 나머지 줄은 overlap
    ([("A", "shell", "M"), ("B", "edit", "W")], "W", "solo"),  # 검토 rv15 H1 — B 의 edit 줄이 A 를 가리지 않는다
    ([("A", "edit", "W"), ("B", "edit", "M")], "W", "solo"),
    ([("B", "edit", "M")], "W", "solo"),
    ([("A", "edit", "W"), ("B", "shell", "M")], "M", "overlap"),
    # 줄이 하나도 없으면 cwd
    ([], "M", "solo"),
    ([], "W", "overlap"),
    ([], None, "overlap"),
])
def test_main_mode_tiers(tmp_path, rows, work, want):
    roots = {"M": str(tmp_path / "main"), "W": str(tmp_path / "wt"), None: None}
    sids = {"A": SID, "B": SID2}
    got = tree_print.main_mode([(sids[w], k, roots[r]) for w, k, r in rows], roots[work], roots["M"], SID)
    assert got == want


def test_shell_rows_in_main_make_solo_without_cwd(tree_env, monkeypatch):
    """`edit` 줄 없이 `shell` 줄만 메인에 있으면 cwd 가 git 밖이어도 메인 창 — 메인의 상관없는 고침에도 버린다."""
    monkeypatch.setattr(tree_print, "_card_roots", lambda *_a: [(SID, "shell", str(tree_env.repo))])
    scratch = tree_env.tmp / "scratch"
    scratch.mkdir()
    tree_env.cwd = scratch
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tree_env.repo))  # cwd 가 git 밖이라 메인은 이것으로 찾는다
    pre = _pre(tree_env)
    assert more._mode() == "solo"
    more._calc_main(tree_env)
    out = _post(tree_env, pre)
    assert _dropped_root(out) == tree_env.repo.resolve() and OTHER in _context(out)


def test_shell_rows_in_worktree_beat_main_cwd(wt_env, monkeypatch):
    """`shell` 줄이 모두 작업 폴더에 있으면 메인 자리(cwd)에서 불러도 작업 폴더 창이다."""
    monkeypatch.setattr(tree_print, "_card_roots", lambda *_a: [(SID, "shell", str(wt_env.wt))])
    wt_env.cwd = wt_env.repo
    _pre(wt_env)
    assert more._mode() == "overlap"


def _two_windows(env):
    """창 B 가 작업 폴더에서 Edit 로 고쳐 카드를 세우고, 창 A 가 고친 줄 없이 붙는다. (메인, 작업 폴더)를 낸다."""
    base._repo_files(env)
    for i in range(4):
        (env.repo / "static" / f"big{i}.css").parent.mkdir(exist_ok=True)
        (env.repo / "static" / f"big{i}.css").write_text("x\n", encoding="utf-8")
    base._commit(env.repo)
    wt, main = env.tmp / "wt", env.repo
    base._git(main, "worktree", "add", "-q", "-b", "wt", str(wt))
    as_window(env, SID2)  # 창 B 가 작업 폴더에서 고쳐 카드를 세운다
    base.say(env, "버튼은 오른쪽에 두세요.", sid=SID2)
    env.repo = wt
    try:
        base.make_big(env, sid=SID2)
    finally:
        env.repo = main
    assert base.cli(env, "card", "order", "--pick", f"{SID2[:8]}:1")[0] == 0
    as_window(env, SID)  # 창 A 가 그 카드에 붙는다(고친 줄 없이)
    base.say(env, "같이 볼게요.")
    assert base.cli(env, "card", "attach", card(SID2))[0] == 0
    return main, wt


def test_caller_main_shell_beats_other_window_worktree_edit(env):
    """부른 창 A 는 메인에서 셸로만 고쳤고(`shell` 줄) 붙은 창 B 는 작업 폴더에서 Edit 로 고친 카드 — A 가 메인 창이라
    작업 폴더 자리에서 불러도 메인의 상관없는 고침에 버린다(검토 rv15 H1: B 의 `edit` 줄이 A 의 `shell` 줄을 가리던 구멍)."""
    _main, wt = _two_windows(env)
    more._row("shell", env.repo, "static/big0.css", "toolu_shA")
    kinds = sorted((who == SID, k, tree_print._key(r) == tree_print._key(env.repo))
                   for who, k, r in tree_print._card_roots(card(), "brief", SID))
    assert set(kinds) == {(False, "edit", False), (True, "shell", True)}  # A 는 메인 shell 줄만, B 는 작업 폴더 edit 줄만
    env.cwd = wt
    pre = _pre(env)
    assert more._mode() == "solo"
    more._calc_main(env)
    out = _post(env, pre)
    assert _dropped_root(out) == env.repo.resolve() and not _written() and OTHER in _context(out)


def test_caller_without_rows_in_main_beats_other_window_worktree_edit(env):
    """부른 창 A 는 자기 줄이 하나도 없고(셸 감시가 못 보는 방법으로 메인을 고침) 메인 자리에서 부른다. 붙은 창 B 는
    작업 폴더에서 Edit 로 고친 카드 — A 를 메인 창으로 봐서 판정 중 메인 `.py` 고침에 버린다(검토 7차 재현 A1:
    B 의 작업 폴더 줄 때문에 overlap 이 되어 놓치던 구멍)."""
    main, _wt = _two_windows(env)
    kinds = {(who == SID, k) for who, k, _r in tree_print._card_roots(card(), "brief", SID)}
    assert kinds == {(False, "edit")}  # A 자기 줄은 없다
    env.cwd = main
    pre = _pre(env)
    assert more._mode() == "solo"
    more._calc_main(env)
    out = _post(env, pre)
    assert _dropped_root(out) == main.resolve() and not _written() and OTHER in _context(out)


# ---------------------------------------------------------------- cwd 뿌리 찾다 뜻밖의 예외 — 나머지로 잰다

@pytest.mark.parametrize("where", ["git", "inside"])
def test_work_root_unexpected_error_keeps_other_roots(tree_env, monkeypatch, where):
    """cwd 뿌리를 찾다 `TreePrintError` 가 아닌 예외가 나도 고장 줄 한 줄만 남기고 메인 지문은 뜬다."""
    tree_env.allow_errors = True
    real = tree_print._git

    def _broken(root, args, *a, **k):
        if args == ["rev-parse", "--show-toplevel"]:
            if where == "git":
                raise PermissionError(13, "액세스가 거부되었습니다")
            raise tree_print.TreePrintError("git rev-parse 실패")
        return real(root, args, *a, **k)

    monkeypatch.setattr(tree_print, "_git", _broken)
    if where == "inside":
        monkeypatch.setattr(tree_print, "_inside_git", base._boom)
    tree_env.cwd = tree_env.repo / "tools"
    _pre(tree_env)
    assert tree_env.repo.resolve() in base._keys(_call()["tree"])
    stopped = [r for r in error_rows() if "부른 자리의 작업 폴더를 찾다 멈춤" in r.get("err", "")]
    assert len(stopped) == 1 and "PermissionError" in stopped[0]["err"]


# ---------------------------------------------------------------- 버린 까닭 글 원문

TAIL_MAIN = "다른 창에서 고쳤을 수도 있으니, 그 창의 일이 끝난 뒤에 판정 일꾼을 다시 불러 주세요"


M, W = os.path.normpath("C:/m"), os.path.normpath("C:/w")  # 글에는 이 기계의 경로 모양으로 나간다


@pytest.mark.parametrize(("drop", "mode", "want"), [
    ({"C:/m": ["a.py"]}, "solo",
     f"판정하는 동안 메인 폴더의 파일이 바뀌었습니다(바뀐 폴더: {M}). 바뀐 파일: a.py. {TAIL_MAIN}"),
    ({"C:/m": ["a.py"], "C:/w": ["b.py"]}, "solo",
     f"판정하는 동안 메인 폴더와 작업 폴더의 파일이 바뀌었습니다(메인 폴더: {M} · 작업 폴더: {W}). "
     f"바뀐 파일: 메인 폴더에서 a.py · 작업 폴더에서 b.py. 메인 폴더는 {TAIL_MAIN}"),
    ({"C:/w": ["b.py"]}, "solo",
     f"판정하는 동안 작업 폴더의 파일이 바뀌었습니다(바뀐 폴더: {W}). 바뀐 파일: b.py. 판정 일꾼을 다시 불러 주세요"),
    ({"C:/m": ["a.py"]}, "overlap",
     f"판정하는 동안 메인 폴더의 파일이 바뀌었습니다(바뀐 폴더: {M}). 바뀐 파일: a.py. 판정 일꾼을 다시 불러 주세요"),
    ({"C:/w": ["b1.py", "b2.py", "b3.py", "b4.py"], "C:/m": ["a.py"]}, "overlap",
     f"판정하는 동안 메인 폴더와 작업 폴더의 파일이 바뀌었습니다(메인 폴더: {M} · 작업 폴더: {W}). "
     "바뀐 파일: 메인 폴더에서 a.py · 작업 폴더에서 b1.py, b2.py, b3.py 외 1개. 판정 일꾼을 다시 불러 주세요"),
])
def test_drop_message_text(monkeypatch, drop, mode, want):
    """버린 까닭 글 원문 — 경로 모양은 하나로, 메인과 작업 폴더가 함께 바뀌면 바뀐 파일을 폴더별로 보인다."""
    monkeypatch.setattr(tree_print, "compare", lambda *_a: (drop, [], []))
    with pytest.raises(judge.TreeSkip) as caught:
        judge._check_tree({"tree": {"x": "y"}, "tree_main": "C:/m", "tree_main_mode": mode}, [], None)
    assert str(caught.value) == want


def test_drop_without_main_says_work_folder(monkeypatch):
    """메인을 못 적어 둔 호출(`tree_main` 없음)의 버림은 '작업 폴더'라고 쓴다 — 빈 칸을 메인으로 치지 않는다."""
    monkeypatch.setattr(tree_print, "compare", lambda *_a: ({"None": ["a.py"]}, [], []))
    with pytest.raises(judge.TreeSkip) as caught:
        judge._check_tree({"tree": {"x": "y"}, "tree_main_mode": "solo"}, [], None)
    assert str(caught.value).startswith("판정하는 동안 작업 폴더의 파일이 바뀌었습니다")
    assert str(caught.value).endswith("판정 일꾼을 다시 불러 주세요")


def test_tree_skip_text_has_no_tag_tail(env):
    """지문 버림 글은 다시 부르라는 말로 끝난다 — 표지 · judge-json 꼬리는 다른 버림에만 붙인다."""
    tree = judge.log_skip(SID, "w-1", "판정하는 동안 작업 폴더의 파일이 바뀌었습니다", tail=False)
    other = judge.log_skip(SID, "w-1", "보고 끝에 judge-json 이 없습니다")
    assert tree == "판정 보고를 카드 w-1 에 옮겨 적지 않았습니다 — 판정하는 동안 작업 폴더의 파일이 바뀌었습니다."
    assert "judge-json" not in tree and "표지 한 줄" not in tree
    assert other.endswith("보고 끝에는 judge-json 덩어리가 있어야 합니다.")


def test_skip_text_says_call_again_only_once(tree_env):
    """까닭이 이미 '다시 불러 주세요'로 끝나는 버림(표지 · 호출 기록 · 빈 보고 글)은 불러 달라는 말이 한 번만 나온다."""
    for why in (judge.MSG_UNTAGGED, judge.MSG_NO_CALL, "판정하는 동안 파일이 고쳐졌으니 판정 일꾼을 다시 불러 주세요"):
        text = judge.log_skip(SID, "w-1", why)
        assert text == f"판정 보고를 카드 w-1 에 옮겨 적지 않았습니다 — {why}."
        assert text.count("불러 주세요") == 1 and "judge-json" not in text


@pytest.mark.parametrize(("plan", "counts"), [
    ([("verdict", {"result": "pass"}), ("verdict", {"result": "fail"})], "합격 1 · 불합격 1"),
    ([("goal_check", {})], "잣대 확인 1줄"),
    ([("new_area", {}), ("new_area", {})], "새 영역 2줄"),
    ([("verdict", {"result": "pass"}), ("goal_check", {}), ("new_area", {})], "합격 1 · 불합격 0 · 잣대 확인 1줄 · 새 영역 1줄"),
])
def test_done_text_counts_by_row_kind(plan, counts):
    """적은 줄이 잣대 확인 · 새 영역뿐이어도 '합격 0 · 불합격 0' 으로 쓰지 않고 줄 종류별로 센다."""
    assert judge.done_text("w-1", plan) == (
        f"판정 보고를 카드 w-1 에 옮겨 적었습니다 — {counts}. 남은 항목은 카드 요약으로 확인하세요.")


# ---------------------------------------------------------------- 자동 항목 예외 · 빈 보고

def test_auto_items_root_failure_still_writes_judge_call(tree_env, monkeypatch):
    """자동 항목을 적으려 메인 뿌리를 찾다 예외가 나도 고장 줄만 남기고 `judge_call` 줄(지문 포함)은 적는다."""
    tree_env.allow_errors = True
    real = edits.project_root

    def _fails_in_judge_call(payload):
        if sys._getframe(1).f_code.co_name == "_judge_call":
            raise RuntimeError("자동 항목 자리에서 실패")
        return real(payload)

    monkeypatch.setattr(edits, "project_root", _fails_in_judge_call)
    _pre(tree_env)
    assert _call()["tagged"] and _call()["tree"]
    assert [r for r in error_rows() if "판정 전 자동 항목을 적지 못함: RuntimeError" in r.get("err", "")]


def test_empty_report_says_nothing_to_write(wt_env):
    """판정 보고에 매긴 항목이 없으면 '합격 0 · 불합격 0' 대신 적을 것이 없었다고 알린다."""
    assert judge.done_text("w-1", []) == judge.MSG_EMPTY.format(card="w-1")
    pre = _pre(wt_env)
    post = {**pre, "hook_event_name": "PostToolUse", "tool_response": {
        "status": "completed", "agentId": base.AGENT, "agentType": "mockup-judge",
        "content": [{"type": "text", "text": report_text(card(), [])}]}}
    text = _context(order_hook.run("judge", post))
    assert "적을 것이 없었습니다" in text and "합격 0" not in text
