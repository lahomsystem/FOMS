"""판정 지문을 뒤로 미룬 길 — 설계서 `2026-12-20-hook-speed-four_SPEC.md` §3 4 · 5번 · §5, `tree_wait.py` · `tree_bg.py`.

부를 때(brief)는 부른 시각과 잴 저장소만 적고 기준은 떨어진 프로세스(`tree_bg`)가 뜬다. 그래서 따질 것이 셋 생긴다.

- 경쟁: 부른 뒤 기준을 뜨기 전에 셸로 고친 파일 — 기준에 빨려 들어가 `git status` 로는 안 보이므로 `late`(부른
  시각 이후 고친 시각)로 잡는다. 음성 대조로 `late` 를 빼면 그대로 적힌다.
- 덜 뜬 기준: 결과가 없거나 · 깨졌거나 · 저장소 하나라도 못 떴으면 '확실치 않음'으로 버린다(통과로 치지 않는다).
- 잴 저장소: 이 카드가 실제로 고친 저장소만(5번). 음성 대조로 메인 안 잣대가 있으면 메인도 잰다.

`test_orderkeep_tree_print.py` 의 장치(`tree_env` · `wt_env`)와 앞 · 뒤 훅 부르기를 그대로 빌린다.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

import test_orderkeep_tree_print as base
from order_replay_support import (  # noqa: F401 — env · repo_template 은 pytest 장치
    SID,
    edits,
    env,
    error_rows,
    ol,
    repo_template,
    state_rows,
)

from orderkeep import judge_tree, tree_bg, tree_print, tree_wait

tree_env = base.tree_env
wt_env = base.wt_env
_pre, _post, _context, _dropped_root, _written = base._pre, base._post, base._context, base._dropped_root, base._written
_main_moved, _measured, _watch, _boom = base._main_moved, base._measured, base._watch, base._boom
UNSURE_HEAD = judge_tree.MSG_TREE_UNSURE.split("({roots})")[0]


def _wait_dir() -> Path:
    return Path(state_rows("judge_call")[-1]["tree_wait"]["dir"])


# ---------------------------------------------------------------- 경쟁: 부른 뒤 · 기준 뜨기 전에 고친 파일

def _late_launch(path: Path):
    """기준을 뜨기 직전에 `path` 를 셸로 고치는 길 — 떨어진 프로세스가 늦게 뜬 것과 같다."""
    def launch(job_dir) -> bool:
        time.sleep(0.05)  # 파일 시각은 시계 틱(약 16ms)으로 내려 찍힌다 — 부른 시각보다 확실히 뒤에 고친다
        path.write_text("X = 2\n", encoding="utf-8")
        tree_bg.run(job_dir)
        return True
    return launch


def test_edit_before_baseline_is_dropped(wt_env):
    """부른 뒤 기준을 뜨기 전에 셸로 고친 파일도 버린다 — 기준 index 에 이미 들어가 status 로는 안 보이는 고침."""
    calc = wt_env.wt / "tools" / "calc.py"
    wt_env.mp.setattr(tree_wait, "launch", _late_launch(calc))
    pre = _pre(wt_env)
    got = json.loads((_wait_dir() / tree_bg.RESULT).read_text(encoding="utf-8"))["roots"]
    assert [r["late"] for r in got.values()] == [["tools/calc.py"]]
    out = _post(wt_env, pre)
    assert _dropped_root(out) == wt_env.wt.resolve() and "바뀐 파일: tools/calc.py." in _context(out)
    assert not _written()


def test_negative_control_without_late_edit_before_baseline_slips_through(wt_env):
    """음성 대조: `late` 기준 시각을 먼 뒤로 밀면 같은 고침이 그대로 적힌다 — 잡는 것은 `late` 다."""
    wt_env.mp.setattr(tree_wait, "launch", _late_launch(wt_env.wt / "tools" / "calc.py"))
    wt_env.mp.setattr(tree_wait, "LATE_MARGIN_NS", -10**15)
    pre = _pre(wt_env)
    _post(wt_env, pre)
    assert _written()


def test_late_paths_reads_real_git_debug_output(wt_env):
    """`late_paths` 는 진짜 `git ls-files --debug -z` 꼴을 읽는다 — 아주 옛 시각이면 모두, 먼 뒤 시각이면 하나도."""
    debug = subprocess.run(["git", "ls-files", "--debug", "-z"], cwd=wt_env.wt, check=True, capture_output=True).stdout
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=wt_env.wt, check=True, capture_output=True).stdout
    every = sorted(p.decode() for p in listed.split(b"\0") if p)
    assert len(every) >= 3 and sorted(tree_bg.late_paths(debug, 0)) == every
    assert tree_bg.late_paths(debug, time.time_ns() + 10**12) == []
    calc_ns = (wt_env.wt / "tools" / "calc.py").stat().st_mtime_ns
    assert "tools/calc.py" in tree_bg.late_paths(debug, calc_ns)


# ---------------------------------------------------------------- 미룬 뒤에도 셸 고침을 잡는다(진짜 떨어진 프로세스)

def test_real_background_process_catches_shell_edit(wt_env):
    """진짜 떨어진 프로세스로 기준을 뜬 뒤 셸로 고친 파일을 잡는다 — 부르는 훅은 결과를 기다리지 않는다."""
    wt_env.mp.setattr(tree_wait, "launch", tree_wait._spawn)
    wt_env.mp.setattr(tree_wait, "WAIT_SEC", 30.0)
    pre = _pre(wt_env)
    result = _wait_dir() / tree_bg.RESULT
    end = time.monotonic() + 30
    while not result.exists() and time.monotonic() < end:
        time.sleep(0.05)
    got = json.loads(result.read_text(encoding="utf-8"))["roots"]
    assert all(r["ok"] for r in got.values()) and _measured() == {wt_env.wt.resolve()}
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    assert _dropped_root(_post(wt_env, pre)) == wt_env.wt.resolve() and not _written()


def test_slow_baseline_is_waited_for(wt_env):
    """기준이 조금 늦게(0.3초) 끝나면 적을 때 기다렸다가 견준다 — 그 사이 고침이 없으면 적는다."""
    def launch(job_dir) -> bool:
        threading.Timer(0.3, tree_bg.run, [job_dir]).start()
        return True

    wt_env.mp.setattr(tree_wait, "launch", launch)
    pre = _pre(wt_env)
    _post(wt_env, pre)
    assert _written() and error_rows() == []


def test_launch_failure_measures_in_place(wt_env):
    """떨어진 프로세스를 못 띄우면 고장 줄을 남기고 그 자리에서 떠 둔다 — 셸 고침은 그대로 잡는다."""
    wt_env.allow_errors = True
    wt_env.mp.setattr(tree_wait, "launch", lambda _d: False)
    pre = _pre(wt_env)
    assert (_wait_dir() / tree_bg.RESULT).is_file()
    assert any("띄우지 못해 이 자리에서 뜸" in r.get("err", "") for r in error_rows())
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    assert _dropped_root(_post(wt_env, pre)) == wt_env.wt.resolve() and not _written()


def test_real_index_untouched_by_baseline_and_status(tree_env):
    """기준 뜨기(index 사본) · 적을 때 status(잠금 없이)가 진짜 index 바이트와 `git status` 를 바꾸지 않는다."""
    (tree_env.repo / "tools" / "calc.py").write_text("X = 9\n", encoding="utf-8")
    (tree_env.repo / "new.py").write_text("Y = 1\n", encoding="utf-8")
    index = tree_env.repo / ".git" / "index"
    status = base._git(tree_env.repo, "status", "--porcelain")
    before = index.read_bytes()
    pre = _pre(tree_env)
    _post(tree_env, pre)
    assert index.read_bytes() == before and _written()
    assert base._git(tree_env.repo, "--no-optional-locks", "status", "--porcelain") == status
    assert "?? new.py" in status


# ---------------------------------------------------------------- 덜 뜬 기준 · 못 뜬 저장소는 '확실치 않음'

def test_missing_baseline_is_unsure_not_passed(wt_env):
    """기준이 끝내 안 떴으면(떨어진 프로세스가 죽음 · 아직 뜨는 중) '확실치 않음'으로 버린다."""
    wt_env.allow_errors = True
    wt_env.mp.setattr(tree_wait, "launch", lambda _d: True)  # 띄웠다고 했지만 아무도 뜨지 않는다
    wt_env.mp.setattr(tree_wait, "WAIT_SEC", 0.2)
    pre = _pre(wt_env)
    text = _context(_post(wt_env, pre))
    want = judge_tree.MSG_TREE_UNSURE.format(roots="지문을 다 뜨지 못한 폴더: " + os.path.normpath(str(wt_env.wt)))
    assert not _written() and want in text
    assert any("판정 지문 기준이 아직 없음" in r.get("err", "") for r in error_rows())


def test_broken_result_is_unsure(wt_env):
    """결과 파일이 깨졌으면 기다리지 않고 '확실치 않음'으로 버린다."""
    wt_env.allow_errors = True
    wt_env.mp.setattr(tree_wait, "launch", lambda d: (Path(d) / tree_bg.RESULT).write_text("{깨짐") > 0)
    pre = _pre(wt_env)
    assert UNSURE_HEAD in _context(_post(wt_env, pre)) and not _written()


def test_unmeasurable_repo_is_unsure_not_passed(tree_env, monkeypatch):
    """기준을 못 뜬 저장소(git 이 아닌 폴더)가 하나라도 있으면 '확실치 않음'으로 버린다 — 그 폴더만 이름을 댄다."""
    tree_env.allow_errors = True
    plain = tree_env.tmp / "plain"
    plain.mkdir()
    monkeypatch.setattr(tree_wait, "pick_roots", lambda *_a: [str(tree_env.repo), str(plain)])
    pre = _pre(tree_env)
    text = _context(_post(tree_env, pre))
    assert not _written() and "확실치 않습니다" in text and os.path.normpath(str(plain)) in text
    assert os.path.normpath(str(tree_env.repo)) not in text.split("못한 폴더: ")[1]
    assert any("판정 지문을 견주지 못함" in r.get("err", "") and str(plain) in r.get("err", "") for r in error_rows())


def test_unexpected_error_at_write_is_unsure(wt_env, monkeypatch):
    """적을 때 견주다 뜻밖의 예외가 나도 훅 밖으로 새지 않고, 판정은 '확실치 않음'으로 버린다(통과로 치지 않는다)."""
    wt_env.allow_errors = True
    pre = _pre(wt_env)
    monkeypatch.setattr(tree_wait, "changed_since", _boom)
    text = _context(_post(wt_env, pre))
    assert not _written() and "확실치 않습니다" in text
    assert any("PermissionError" in r.get("err", "") for r in error_rows())


def test_error_while_making_call_fields_is_unsure_not_passed(wt_env, monkeypatch):
    """부를 때 지문 칸을 만들다 멈추면(예: 깨진 장부) 빈 칸으로 통과시키지 않고 '확실치 않음'으로 버린다."""
    wt_env.allow_errors = True
    monkeypatch.setattr(tree_wait, "pick_roots", _boom)
    pre = _pre(wt_env)
    text = _context(_post(wt_env, pre))
    assert not _written() and "확실치 않습니다" in text
    assert any("지문 칸을 만들다 멈춤" in r.get("err", "") for r in error_rows())


def test_negative_control_call_fields_ok_is_written(wt_env):
    """음성 대조군: 칸을 제대로 만들고 아무것도 안 바뀌었으면 판정이 카드에 적힌다."""
    pre = _pre(wt_env)
    _post(wt_env, pre)
    assert _written()


def test_changed_paths_win_over_unsure(wt_env, monkeypatch):
    """한 저장소는 바뀌었고 다른 저장소는 못 떴으면 '바뀜'으로 버린다(바뀐 파일을 알려 준다)."""
    wt_env.allow_errors = True
    plain = wt_env.tmp / "plain"
    plain.mkdir()
    monkeypatch.setattr(tree_wait, "pick_roots", lambda *_a: [str(wt_env.wt), str(plain)])
    pre = _pre(wt_env)
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    out = _post(wt_env, pre)
    assert _dropped_root(out) == wt_env.wt.resolve() and UNSURE_HEAD not in _context(out)


# ---------------------------------------------------------------- 잴 저장소: 이 카드가 고친 곳만(5번)

def test_worktree_call_with_main_watch_measures_main_too(wt_env):
    """대조군: 이 카드의 잣대가 메인 안을 가리키면(메인에서 버릴 수 있다) 메인도 잰다."""
    _watch((wt_env.repo / "static" / "big3.css").as_posix())
    _pre(wt_env)
    assert _measured() == {wt_env.wt.resolve(), wt_env.repo.resolve()}


def test_worktree_window_other_window_main_edit_with_watch_is_written_and_logged(wt_env):
    """메인을 재더라도(잣대가 메인 안) 다른 창이 메인에 쓴 상관없는 새 글은 겹치지 않아 적고 gate_log 에 남긴다."""
    _watch((wt_env.repo / "static" / "big3.css").as_posix())
    pre = _pre(wt_env)
    (wt_env.repo / "other_window_note.md").write_text("다른 창이 메인에 쓴 글\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_shell_row_repo_edit_is_dropped(tree_env):
    """대조군: 셸 감시 저장소에서 셸로 고친 줄(`shell`)이 카드에 있으면 재고, 판정 중에 거기서 고치면 버린다."""
    third = base._third(tree_env)
    ol.append(edits.session_dir(SID) / "edits.jsonl", "shell", "t", path="a.py", root=third.as_posix(),
              sha="s", existed=True, tool_use_id="toolu_th")
    pre = _pre(tree_env)
    assert third.resolve() in _measured()
    (third / "a.py").write_text("A = 2\n", encoding="utf-8")
    assert _dropped_root(_post(tree_env, pre)) == third.resolve() and not _written()


def test_no_rows_measures_cwd_work_folder(wt_env, monkeypatch):
    """고친 줄도 메인 잣대도 없으면 부른 자리(cwd)의 작업 폴더 하나만 잰다 — 비워 두면 셸 고침을 하나도 못 잡는다."""
    monkeypatch.setattr(tree_print, "_card_roots", lambda *_a, **_k: [])
    other = wt_env.tmp / "solo_wt"
    base._git(wt_env.repo, "worktree", "add", "-q", "-b", "solo_wt", str(other))
    wt_env.cwd = other / "tools"
    _pre(wt_env)
    assert _measured() == {other.resolve()}


# ---------------------------------------------------------------- 옛 `tree` 칸(12-20 앞에 부른 판정)

def test_old_tree_unmeasurable_repo_is_skipped_and_logged_not_dropped(tree_env):
    """옛 `tree` 칸 — 지금 못 뜬 저장소는 버리는 까닭이 아니라 고장 줄로 남는다(그 길은 예전 그대로)."""
    tree_env.allow_errors = True
    plain = tree_env.tmp / "plain"
    plain.mkdir()
    saved = tree_print.measure([str(tree_env.repo)], "brief")
    assert tree_print.changed({str(plain): "0" * 40, **saved}, "judge") == []
    assert any(str(plain) in r.get("err", "") for r in error_rows())


def test_old_tree_call_row_still_compared(wt_env, monkeypatch):
    """옛 `tree` 칸이 적힌 호출도 적을 때 옛 길로 견줘 셸 고침에 버린다."""
    monkeypatch.setattr(tree_wait, "call_fields", tree_print.call_fields)
    pre = _pre(wt_env)
    assert "tree" in state_rows("judge_call")[-1] and "tree_wait" not in state_rows("judge_call")[-1]
    (wt_env.wt / "tools" / "calc.py").write_text("X = 2\n", encoding="utf-8")
    assert _dropped_root(_post(wt_env, pre)) == wt_env.wt.resolve() and not _written()
