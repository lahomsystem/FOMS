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
