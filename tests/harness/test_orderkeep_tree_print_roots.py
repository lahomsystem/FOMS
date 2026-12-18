"""작업 폴더 지문 — 일하는 곳 가르기(부른 창 `edit` → `shell` 줄 · 다른 창 메인 `edit` 줄) · 붙은 창 범위 · 뿌리를 한 번만 찾기 · 버린 까닭 글(설계서 [E1]).

`test_orderkeep_tree_print.py` 의 장치(`tree_env` · `wt_env`)와 앞 · 뒤 훅 부르기를 그대로 빌린다. 12-13 Fable
4차 검토가 남긴 지적(셸 감시 줄이 이 창을 메인 창으로 몰기 · 둘째 창 줄 · 뿌리 찾기 두 번과 예산 밖 git · 메인을
계속 못 찾으면 지문까지 사라짐 · 적은 줄이 없는데 '적었습니다' 줄 · 메인 버림 글)을 하나씩 막는다.
"""

from __future__ import annotations

import test_orderkeep_tree_print as base
import test_orderkeep_tree_print_more as more
from order_replay_support import (  # noqa: F401 — env · repo_template 은 pytest 장치
    SID,
    bash_in,
    card,
    env,
    error_rows,
    ol,
    order_hook,
    repo_template,
    report_text,
    state_rows,
)

from orderkeep import edits, tree_print

tree_env = base.tree_env
wt_env = base.wt_env
_pre, _post, _context, _dropped_root, _written, _main_moved = (
    base._pre, base._post, base._context, base._dropped_root, base._written, base._main_moved)
_mode, _calc_main = more._mode, more._calc_main
SID2 = "bbbb2222-0000"
OTHER = "다른 창에서 고쳤을 수도 있으니"


# ---------------------------------------------------------------- 부른 창에 `edit` 줄이 있으면 `shell` 줄은 일하는 곳을 가르지 않는다

def _shell_in_main(env) -> None:
    """이 창이 메인 자리(cwd)에서 셸을 도는 사이 다른 창이 메인 static 을 고친다 — 셸 감시가 `shell` 줄로 잡는다."""
    bash_in(env, "bash_pre", "git log -1", "toolu_b1", cwd=str(env.repo))
    (env.repo / "static" / "other_window.css").write_text("다른 창이 고침\n", encoding="utf-8")
    bash_in(env, "bash_post", "git log -1", "toolu_b1", cwd=str(env.repo))
    rows = ol.read(edits.session_dir(SID) / "edits.jsonl")
    assert any(r["k"] == "shell" and r["path"] == "static/other_window.css" for r in rows)


def test_shell_watch_row_in_main_keeps_worktree_window(wt_env):
    """작업 폴더 `edit` 줄이 있는 창은 메인 cwd 셸 감시가 다른 창 고침을 이 창 `shell` 줄로 적어도 작업 폴더 창
    그대로 — `edit` 줄이 있으면 `shell` 줄은 보지 않으므로 상관없는 메인 고침은 적는다."""
    _shell_in_main(wt_env)
    pre = _pre(wt_env)
    assert _mode() == "overlap"
    (wt_env.repo / "third.md").write_text("또 다른 창\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


def test_main_shell_row_of_edit_window_is_not_mine(wt_env):
    """`edit` 줄이 있는 창의 메인 `shell` 줄은 남의 고침일 수 있어 내 파일이 아니다 — 그 경로를 메인에서 다시
    고쳐도 겹침이 아니라 적는다(설계서 4-1). `edit` 줄이 없는 창의 메인 `shell` 줄은 `test_orderkeep_tree_print_more.py`."""
    _shell_in_main(wt_env)
    pre = _pre(wt_env)
    (wt_env.repo / "static" / "other_window.css").write_text("또 고침\n", encoding="utf-8")
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


# ---------------------------------------------------------------- 다른 창의 메인 `edit` 줄(카드 범위 안만)

def _second_window_main_edit(env, inside: bool) -> None:
    """카드에 붙은 둘째 창이 메인 파일을 Edit 로 고친 줄 하나 — `inside` 가 아니면 그 줄은 붙기 전(범위 밖)이다."""
    ol.append(ol.tasks_root() / "_sessions" / SID2 / "edits.jsonl", "edit", "t", path="templates/a.html",
              root=env.repo.as_posix(), tool="Edit", sha="s1", existed=True, tool_use_id="toolu_s2")
    ol.append(ol.tasks_root() / card() / "events.jsonl", "attached", "t", session=SID2,
              starts={"owner": 1, "edits": 1 if inside else 2, "state": 1})


def test_second_window_main_edit_makes_card_solo(wt_env):
    """둘째 창이 메인에서 고친 카드면 부른 창이 작업 폴더에 있어도 메인 창 — 메인의 상관없는 고침에도 버린다."""
    _second_window_main_edit(wt_env, inside=True)
    pre = _pre(wt_env)
    assert _mode() == "solo"
    _calc_main(wt_env)
    out = _post(wt_env, pre)
    assert _dropped_root(out) == wt_env.repo.resolve() and not _written() and OTHER in _context(out)
    assert _context(out).endswith("판정 일꾼을 다시 불러 주세요.") and "judge-json" not in _context(out)  # 지문 버림엔 꼬리가 없다


def test_second_window_edit_outside_range_is_not_counted(wt_env):
    """둘째 창의 메인 `edit` 줄이라도 카드 범위 밖(붙기 전)이면 섞지 않는다 — 작업 폴더 창 그대로 적는다."""
    _second_window_main_edit(wt_env, inside=False)
    pre = _pre(wt_env)
    assert _mode() == "overlap"
    _calc_main(wt_env)
    _post(wt_env, pre)
    assert _written() and len(_main_moved()) == 1


# ---------------------------------------------------------------- 뿌리는 한 번만 · 한 예산 안에서 찾는다

def test_work_root_failure_looked_up_once_within_budget(tree_env, monkeypatch):
    """cwd 의 작업 폴더를 못 찾으면 git 은 한 번만 부르고 고장 줄도 한 줄, 그 git 도 부를 때 예산 안에서 돈다."""
    tree_env.allow_errors = True
    monkeypatch.setattr(tree_print, "BUDGET_SEC", 3.0)
    real, seen = tree_print._git, []

    def _broken(root, args, *a, **k):
        if args == ["rev-parse", "--show-toplevel"]:
            seen.append(k.get("timeout", a[1] if len(a) > 1 else tree_print.GIT_TIMEOUT))
            raise tree_print.TreePrintError("git rev-parse: 시간 넘김")
        return real(root, args, *a, **k)

    monkeypatch.setattr(tree_print, "_git", _broken)
    tree_env.cwd = tree_env.repo / "tools"
    _pre(tree_env)
    assert len(seen) == 1 and 0 < seen[0] <= 3.0
    assert len([r for r in error_rows() if "부른 자리의 작업 폴더를 찾지 못함" in r.get("err", "")]) == 1
    assert state_rows("judge_call")[-1]["tree"]  # 메인은 그대로 잰다


def test_main_lookup_keeps_failing_still_records_tree(tree_env, monkeypatch):
    """메인 뿌리 찾기가 계속 실패해도 작업 폴더 지문은 남긴다(메인 칸 · 일하는 곳 칸만 없이), 고장 줄은 한 줄."""
    tree_env.allow_errors = True

    def _always(_payload):
        raise RuntimeError("메인을 못 찾음")

    monkeypatch.setattr(edits, "project_root", _always)
    out = tree_print.call_fields({"cwd": str(tree_env.repo)}, SID, "brief", card())
    assert set(out) == {"tree"} and base._keys(out["tree"]) == {tree_env.repo.resolve()}
    assert len([r for r in error_rows() if "메인 뿌리를 찾지 못함: RuntimeError" in r.get("err", "")]) == 1


# ---------------------------------------------------------------- 버린 까닭 · 적은 까닭 글

def test_no_verdict_rows_leave_no_main_moved_note(wt_env):
    """판정 글은 있지만 적을 판정 줄이 0개면 '판정을 적었습니다' gate_log 줄을 남기지 않는다."""
    pre = _pre(wt_env)
    _calc_main(wt_env)
    post = {**pre, "hook_event_name": "PostToolUse", "tool_response": {
        "status": "completed", "agentId": base.AGENT, "agentType": "mockup-judge",
        "content": [{"type": "text", "text": report_text(card(), [])}]}}
    order_hook.run("judge", post)
    assert not _written() and _main_moved() == []


def test_solo_main_drop_says_other_window_may_have_edited(tree_env):
    """메인 창의 메인이 바뀌어 버릴 때는 다른 창이 고쳤을 수도 있다고 덧붙인다."""
    pre = _pre(tree_env)
    _calc_main(tree_env)
    out = _post(tree_env, pre)
    assert _dropped_root(out) == tree_env.repo.resolve() and OTHER in _context(out)


def test_worktree_drop_has_no_other_window_note(wt_env):
    """작업 폴더(워크트리)가 바뀌어 버릴 때는 그 글을 붙이지 않는다."""
    pre = _pre(wt_env)
    (wt_env.wt / "tools" / "calc.py").write_text("X = 3\n", encoding="utf-8")
    out = _post(wt_env, pre)
    assert _dropped_root(out) == wt_env.wt.resolve() and OTHER not in _context(out)
