"""[A3] 뒤에서 도는 Bash 를 알림 글로 마저 맞추는 길(`bg_settle`) 시험 — 앞 기록의 명령 글 · cwd 를 쓴다.

장치 · 도우미는 `test_orderkeep_edits.py` 의 것을 그대로 쓴다(파일이 500줄을 넘지 않게 나눈 쪽이다).
"""

from __future__ import annotations

import json
from pathlib import Path

from test_orderkeep_edits import (  # noqa: F401 — env 는 pytest 장치
    SID,
    bash,
    edits,
    edits_bash,
    env,
    fixture,
    make_big,
    rows,
    sess,
)


def _notification(env: dict, tid: str) -> dict:
    return fixture("edit_bash_post.json", env, hook_event_name="UserPromptSubmit",
                   prompt=f"<task-notification>\n<task-id>b0gcng4ya</task-id>\n"
                          f"<tool-use-id>{tid}</tool-use-id>\n</task-notification>")


def test_bg_settle_uses_command_and_cwd_kept_in_pre_record(env):
    """알림 글에는 명령 글 · cwd 가 없다. 앞 기록에 적어 둔 것으로 원장 기록 · 커밋 옮기기를 부른다."""
    make_big(env)
    cmd = f"cd {env['wt'].as_posix()} && sleep 6; echo bg > static/bg.css"
    bg = bash(env, cmd, "toolu_bg1", name="edit_bash_bg.json", cwd=env["repo"].as_posix())
    edits.bash_pre(bg)
    rec = json.loads(edits_bash.pre_path(SID, "toolu_bg1").read_text(encoding="utf-8"))
    assert rec["command"] == cmd and rec["cwd"] == env["repo"].as_posix()
    assert Path(rec["repo"]).resolve() == env["wt"].resolve()
    edits.bash_post(bg)
    (env["wt"] / "static" / "bg.css").write_text("bg\n", encoding="utf-8")
    seen: list[dict] = []
    out = edits_bash.bg_settle("toolu_bg1", SID, commits=lambda p: seen.append(p) or [])
    shell = [r for r in out if r["k"] == "shell"]
    assert [r["path"] for r in shell] == ["static/bg.css"]
    assert Path(shell[0]["root"]).resolve() == env["wt"].resolve()
    assert len(seen) == 1
    assert seen[0]["tool_input"]["command"] == cmd and seen[0]["cwd"] == env["repo"].as_posix()
    assert seen[0]["session_id"] == SID and seen[0]["tool_use_id"] == "toolu_bg1"
    assert not edits_bash.pre_path(SID, "toolu_bg1").exists()


def test_bg_settle_zero_arg_commits_still_called_and_missing_record_is_silent(env):
    make_big(env)
    seen: list[int] = []
    assert edits_bash.bg_settle("toolu_none", SID, commits=lambda: seen.append(1) or []) == []
    assert seen == [1]
    before = rows(sess("edits.jsonl"))
    edits.handle(_notification(env, "toolu_none"))
    assert rows(sess("edits.jsonl")) == before


def test_bash_pre_prunes_stale_pre_records_but_keeps_running_ones(env):
    """뒤에서 돈 명령의 알림이 안 와 하루 넘게 남은 앞 기록은 다음 앞 기록 때 치운다. 하루 안 것은 둔다."""
    import os
    import time

    make_big(env)
    old, fresh = edits_bash.pre_path(SID, "toolu_old"), edits_bash.pre_path("other-win", "toolu_fresh")
    stale_other = edits_bash.pre_path("other-win", "toolu_old2")
    for p in (old, fresh, stale_other):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{}", encoding="utf-8")
    past = time.time() - 25 * 3600
    os.utime(old, (past, past))
    os.utime(stale_other, (past, past))
    edits.bash_pre(bash(env, "echo 1", "toolu_new"))
    assert not old.exists() and not stale_other.exists()
    assert fresh.exists() and edits_bash.pre_path(SID, "toolu_new").exists()


def test_bash_pre_prunes_once_a_day_by_stamp_and_clears_stale_claims(env):
    """모든 창 폴더를 훑는 치우기는 하루 한 번만 한다. 쥔 채 남은 `.claim` 도 하루 지나면 치운다."""
    import os
    import time

    make_big(env)
    edits.bash_pre(bash(env, "echo 1", "toolu_a"))
    stamp = edits_bash.ol.tasks_root() / "_log" / edits_bash.PRUNE_STAMP
    assert stamp.is_file()
    old = edits_bash.pre_path("other-win", "toolu_old")
    claim = edits_bash.pre_path("other-win", "toolu_held").with_suffix(".claim")
    past = time.time() - 25 * 3600
    for p in (old, claim):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{}", encoding="utf-8")
        os.utime(p, (past, past))
    edits.bash_pre(bash(env, "echo 2", "toolu_b"))
    assert old.exists() and claim.exists()  # 오늘 이미 훑었다
    os.utime(stamp, (past, past))
    edits.bash_pre(bash(env, "echo 3", "toolu_c"))
    assert not old.exists() and not claim.exists()


def test_bg_settle_claims_record_and_restores_it_on_failure(env, monkeypatch):
    """알림 맞추기는 앞 기록을 먼저 쥔다. 맞추다 깨지면 기록을 되돌려 다시 맞출 수 있게 둔다."""
    import pytest

    make_big(env)
    bg = bash(env, "sleep 6", "toolu_cl1", name="edit_bash_bg.json")
    edits.bash_pre(bg)
    edits.bash_post(bg)
    path = edits_bash.pre_path(SID, "toolu_cl1")
    real = edits_bash.settle

    def boom(*a, **kw):
        assert not path.exists() and path.with_suffix(".claim").exists()  # 맞추는 동안은 쥔 이름이다
        raise TimeoutError("잠금 시간 초과")

    monkeypatch.setattr(edits_bash, "settle", boom)
    with pytest.raises(TimeoutError):
        edits_bash.bg_settle("toolu_cl1", SID)
    assert path.exists() and not path.with_suffix(".claim").exists()
    monkeypatch.setattr(edits_bash, "settle", real)  # undo() 는 장부 위치 환경 변수까지 되돌리니 쓰지 않는다
    edits_bash.bg_settle("toolu_cl1", SID)
    assert not path.exists() and not path.with_suffix(".claim").exists()


def _bg_two_files(env, tid: str) -> None:
    bg = bash(env, "sleep 6", tid, name="edit_bash_bg.json")
    edits.bash_pre(bg)
    edits.bash_post(bg)
    for name in ("a.css", "b.css"):
        (env["repo"] / "static" / name).write_text(name + "\n", encoding="utf-8")


def _shell_counts(tid: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows(sess("edits.jsonl")):
        if r["k"] == "shell" and r["tool_use_id"] == tid:
            out[r["path"]] = out.get(r["path"], 0) + 1
    return out


def test_retry_after_failure_mid_shell_rows_does_not_repeat_lines(env, monkeypatch):
    """shell 줄을 적다 가운데서 깨져 되돌린 뒤 다시 맞춰도 이미 적은 파일 줄은 겹치지 않는다."""
    import pytest

    make_big(env)
    _bg_two_files(env, "toolu_d0001")
    core = edits_bash.core
    real = core.sha256_file
    hit: list[int] = []

    def flaky(path):
        if Path(path).name == "b.css" and not hit:
            hit.append(1)
            raise TimeoutError("잠금 시간 초과")
        return real(path)

    monkeypatch.setattr(core, "sha256_file", flaky)
    with pytest.raises(TimeoutError):
        edits_bash.bg_settle("toolu_d0001", SID)
    edits_bash.bg_settle("toolu_d0001", SID)
    assert _shell_counts("toolu_d0001") == {"static/a.css": 1, "static/b.css": 1}


def test_retry_after_failure_past_shell_rows_does_not_repeat_lines(env, monkeypatch):
    """shell 줄을 다 적은 뒤(자동 항목 적기)에 깨져 되돌려도 다시 맞출 때 줄을 겹쳐 적지 않는다."""
    import pytest

    make_big(env)
    _bg_two_files(env, "toolu_d0002")
    tcsi = edits_bash.core.tcsi
    real = tcsi.write_auto_items

    def boom(*a, **kw):
        raise TimeoutError("잠금 시간 초과")

    monkeypatch.setattr(tcsi, "write_auto_items", boom)
    with pytest.raises(TimeoutError):
        edits_bash.bg_settle("toolu_d0002", SID)
    monkeypatch.setattr(tcsi, "write_auto_items", real)
    edits_bash.bg_settle("toolu_d0002", SID)
    assert _shell_counts("toolu_d0002") == {"static/a.css": 1, "static/b.css": 1}
