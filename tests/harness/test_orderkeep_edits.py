"""[A3] 고친 파일 장부 · 카드 자동 열기(U7a) 시험 — 임시 폴더의 작은 git 저장소에서 돈다."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = Path(__file__).resolve().parent / "fixtures" / "orderkeep"
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
import task_card_state as tcs  # noqa: E402
from orderkeep import edits  # noqa: E402
from orderkeep import edits_bash  # noqa: E402

SID = "63b61339-aaaa-bbbb-cccc-000000000001"
OTHER = "77777777-aaaa-bbbb-cccc-000000000002"
_REAL_RUN = subprocess.run


def _git(cwd: Path, *args: str) -> None:
    _REAL_RUN(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd,
              check=True, capture_output=True)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "static").mkdir(parents=True)
    (repo / "templates").mkdir()
    (repo / "static" / "base.css").write_text("a{}\n", encoding="utf-8")
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    _git(repo, "remote", "add", "origin", "https://example.invalid/foms.git")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    (tmp_path / "scratch").mkdir()
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(tmp_path / "order_gate.json"))
    monkeypatch.setenv("FOMS_ORDER_GATE", "log")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    return {"repo": repo, "wt": wt, "scratch": tmp_path / "scratch", "tasks": tmp_path / "tasks"}


def fixture(name: str, env: dict, **over) -> dict:
    text = (FIX / name).read_text(encoding="utf-8")
    text = (text.replace("{REPO}", env["repo"].as_posix()).replace("{SID}", SID)
            .replace("{SCRATCH}", env["scratch"].as_posix()))
    payload = json.loads(text)
    payload.update(over)
    return payload


def write_payload(env: dict, rel: str, tid: str = "toolu_w1", root: Path | None = None) -> dict:
    p = fixture("edit_write.json", env, tool_use_id=tid)
    p["tool_input"] = {"file_path": ((root or env["repo"]) / rel).as_posix(), "content": "x"}
    return p


def do_write(env: dict, rel: str, tid: str = "toolu_w1", root: Path | None = None) -> dict:
    """gate.edit_pre 가 할 두 일 → 실제 쓰기 → edit_post."""
    p = write_payload(env, rel, tid, root)
    edits.open_card(p)
    edits.note_pre(p)
    target = (root or env["repo"]) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"x\n")
    return edits.edit_post(p)


def sess(name: str, sid: str = SID) -> Path:
    return edits.session_dir(sid) / name


def card_name(sid: str = SID) -> str:
    return sess("card", sid).read_text(encoding="utf-8").strip()


def events(card: str) -> list[dict]:
    return ol.read(ol.tasks_root() / card / "events.jsonl")


def rows(path: Path) -> list[dict]:
    return ol.read(path) if path.is_file() else []


def close(sid: str = SID) -> str:
    name = card_name(sid)
    ends = {f: len(rows(sess(f + ".jsonl", sid))) for f in ("owner", "edits", "state")}
    ol.append(ol.tasks_root() / name / "events.jsonl", "closed", "test", ends=ends)
    sess("card", sid).write_text("", encoding="utf-8")
    return name


def owner_says(text: str, sid: str = SID) -> None:
    ol.append(sess("owner.jsonl", sid), "prompt", "test", prompt_id="p", text=text)


def make_big(env: dict) -> str:
    """시안 파일 Write 로 `mockup` 사유를 세운다(센 줄)."""
    do_write(env, "docs/design/mockups/m.html", tid="toolu_mock")
    assert "mockup" in tcs.big_reasons(card_name())
    return card_name()


def bash(env: dict, command: str, tid: str, name: str = "edit_bash_pre.json", **over) -> dict:
    p = fixture(name, env, tool_use_id=tid, **over)
    p["tool_input"] = {**p["tool_input"], "command": command}
    return p


@pytest.fixture()
def calls(monkeypatch):
    seen: list[list[str]] = []

    def spy(args, *a, **kw):
        seen.append([str(x) for x in args])
        return _REAL_RUN(args, *a, **kw)

    monkeypatch.setattr(subprocess, "run", spy)
    from orderkeep import status  # git status 는 미리 띄우려고 Popen 으로 부른다(12-14) — 띄울 때를 같이 센다
    real_spawn = status._spawn_status

    def spawn_spy(repo):
        seen.append(list(status._STATUS_CMD))
        return real_spawn(repo)

    monkeypatch.setattr(status, "_spawn_status", spawn_spy)
    return seen


# ---------------------------------------------------------------- 카드 열기 · edit 줄

def test_first_repo_write_opens_light_card_and_marks_new_file(env):
    row = do_write(env, "ok_a.txt")
    name = card_name()
    assert name.startswith("w-") and name.endswith(SID[:8])
    kinds = [r["k"] for r in events(name)]
    assert kinds == ["open", "attached"]
    assert events(name)[0]["base_commit"] == edits.read_head(env["repo"])
    assert len(events(name)[0]["base_commit"]) == 40
    assert row["k"] == "edit" and row["path"] == "ok_a.txt" and row["existed"] is False
    assert row["sha"] == hashlib.sha256(b"x\n").hexdigest()
    assert rows(sess("state.jsonl"))[-1]["k"] == "pre"


def test_scratchpad_file_does_not_open_card(env):
    p = fixture("edit_write.json", env)
    p["tool_input"] = {"file_path": (env["scratch"] / "a.txt").as_posix(), "content": "x"}
    assert edits.open_card(p) is None
    assert edits.note_pre(p) is None
    assert edits.edit_post(p) is None
    assert not sess("card").exists()


def test_runtime_folder_is_not_repo_file(env):
    p = write_payload(env, "docs/harness/runtime/tasks/x/events.jsonl")
    assert edits.open_card(p) is None


def test_notebook_edit_uses_notebook_path_and_existing_file(env):
    (env["repo"] / "nb.ipynb").write_text("{}", encoding="utf-8")
    p = fixture("edit_notebook.json", env)
    edits.open_card(p)
    edits.note_pre(p)
    row = edits.edit_post(p)
    assert row["tool"] == "NotebookEdit" and row["path"] == "nb.ipynb" and row["existed"] is True


def test_mockup_write_is_counted_line(env):
    do_write(env, "docs/design/mockups/m.html", tid="toolu_mock")
    row = rows(sess("edits.jsonl"))[-1]
    assert row["k"] == "edit" and row["path"] == "docs/design/mockups/m.html"
    assert "mockup" in tcs.big_reasons(card_name())


def test_close_then_owner_prompt_opens_dash_two_card(env):
    do_write(env, "a.txt")
    first = close()
    owner_says("다음 일 해 주세요")
    do_write(env, "b.txt", tid="toolu_w2")
    assert card_name() == first + "-2"
    attached = events(card_name())[1]
    assert attached["starts"]["edits"] == 2  # 닫은 카드의 끝 줄 다음부터


def test_close_then_edit_same_turn_reopens_card(env):
    do_write(env, "a.txt")
    first = close()
    owner_says("<task-notification>\n<task-id>x</task-id>")  # 기계 글은 사장님 글이 아니다
    do_write(env, "b.txt", tid="toolu_w2")
    assert card_name() == first
    assert events(first)[-1]["k"] == "reopened"


# ---------------------------------------------------------------- Bash 앞뒤

def test_light_card_bash_pre_calls_no_git(env, calls):
    do_write(env, "a.txt")
    calls.clear()
    assert edits.bash_pre(bash(env, "sed -i s/a/b/ static/base.css", "toolu_b1")) is None
    assert calls == []
    assert not edits_bash.pre_path(SID, "toolu_b1").exists()


def test_cut_edits_tail_big_card_still_records_bash_pre(env):
    """edits.jsonl 끝 줄을 잘라 사유가 꺼져도 큰 일 카드라 Bash 앞 기록을 남긴다."""
    name = make_big(env)
    path = sess("edits.jsonl")
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8")
    assert tcs.big_reasons(name) == [] and tcs.card_state(name)["big"] is True
    assert edits.bash_pre(bash(env, "echo 1", "toolu_b1")) is not None
    assert edits_bash.pre_path(SID, "toolu_b1").is_file()


def test_two_bash_calls_keep_separate_pre_records(env):
    make_big(env)
    edits.bash_pre(bash(env, "echo 1", "toolu_b1"))
    edits.bash_pre(bash(env, "echo 2", "toolu_b2"))
    assert edits_bash.pre_path(SID, "toolu_b1").is_file()
    assert edits_bash.pre_path(SID, "toolu_b2").is_file()


def test_big_card_shell_new_file_is_shell_line(env):
    make_big(env)
    pre = bash(env, "echo x > static/new.css", "toolu_b1")
    edits.bash_pre(pre)
    (env["repo"] / "static" / "new.css").write_text("x\n", encoding="utf-8")
    out = edits.bash_post(bash(env, pre["tool_input"]["command"], "toolu_b1",
                               name="edit_bash_post.json"))
    shell = [r for r in out if r["k"] == "shell"]
    assert [r["path"] for r in shell] == ["static/new.css"]
    assert not edits_bash.pre_path(SID, "toolu_b1").exists()


def test_cd_other_worktree_records_that_root(env):
    make_big(env)
    cmd = f"cd {env['wt'].as_posix()} && echo x > static/a.css"
    edits.bash_pre(bash(env, cmd, "toolu_b1"))
    (env["wt"] / "static" / "a.css").write_text("x\n", encoding="utf-8")
    out = edits.bash_post(bash(env, cmd, "toolu_b1", name="edit_bash_post.json"))
    shell = [r for r in out if r["k"] == "shell"]
    assert len(shell) == 1 and shell[0]["path"] == "static/a.css"
    assert Path(shell[0]["root"]).resolve() == env["wt"].resolve()


def test_second_bash_same_folder_skips_rev_parse(env, calls):
    make_big(env)
    edits.bash_pre(bash(env, "echo 1", "toolu_b1"))
    assert any("rev-parse" in c for c in calls)
    calls.clear()
    edits.bash_pre(bash(env, "echo 2", "toolu_b2"))
    assert not any("rev-parse" in c for c in calls)
    assert sum(1 for c in calls if "status" in c) == 1
    assert len(calls) == 1


def test_failed_bash_records_shell_line_and_calls_commit_hook(env):
    make_big(env)
    fail = fixture("edit_bash_fail.json", env)
    fail["tool_input"]["command"] = "echo hi > static/made.css; exit 3"
    edits.bash_pre(fail)
    (env["repo"] / "static" / "made.css").write_text("hi\n", encoding="utf-8")
    seen = []
    out = edits.bash_fail(fail, commits=lambda: seen.append(1) or [])
    assert seen == [1] and "tool_response" not in fail and fail["error"].startswith("Exit code 3")
    assert [r["path"] for r in out if r["k"] == "shell"] == ["static/made.css"]


def test_background_bash_keeps_record_until_settle(env):
    make_big(env)
    bg = fixture("edit_bash_bg.json", env)
    bg["tool_input"]["command"] = "sleep 6; echo bg > static/b2.css"
    edits.bash_pre(bg)
    (env["repo"] / "static" / "b1.css").write_text("1\n", encoding="utf-8")
    out = edits.bash_post(bg)
    assert [r["path"] for r in out if r["k"] == "shell"] == ["static/b1.css"]
    rec = json.loads(edits_bash.pre_path(SID, bg["tool_use_id"]).read_text(encoding="utf-8"))
    assert rec["bg"] is True
    (env["repo"] / "static" / "b2.css").write_text("2\n", encoding="utf-8")
    note = fixture("edit_bash_post.json", env, hook_event_name="UserPromptSubmit",
                   prompt=f"<task-notification>\n<task-id>b0gcng4ya</task-id>\n"
                          f"<tool-use-id>{bg['tool_use_id']}</tool-use-id>\n</task-notification>")
    assert edits.notified_tool_use_ids(note["prompt"]) == [bg["tool_use_id"]]
    edits.handle(note)
    shell = [r for r in rows(sess("edits.jsonl")) if r["k"] == "shell"]
    assert [r["path"] for r in shell] == ["static/b1.css", "static/b2.css"]
    assert not edits_bash.pre_path(SID, bg["tool_use_id"]).exists()


def test_no_card_window_opens_card_only_when_commits_synced(env):
    post = fixture("edit_bash_post.json", env)
    assert edits.bash_post(post) == []
    assert not sess("card").exists()
    edits.bash_post(post, synced=[{"k": "shell-commit", "root": env["repo"].as_posix()}])
    assert card_name().startswith("w-")


# ---------------------------------------------------------------- 장부 감시

def _tampers(card: str) -> list[dict]:
    log = ol.tasks_root() / "_log" / "gate_log.jsonl"
    try:
        ev = [r for r in events(card) if r["k"] == "tamper"]
    except ol.LedgerError:
        ev = []
    return ev + [r for r in rows(log) if r["k"] == "tamper"]


def test_deleting_middle_events_line_is_tamper(env):
    card = make_big(env)
    path = ol.tasks_root() / card / "events.jsonl"
    ol.append(path, "check", "test", item=1, kind="x", auto=False)
    edits.bash_pre(bash(env, "python - <<EOF", "toolu_b1"))
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text(lines[0] + lines[2], encoding="utf-8")
    edits.bash_post(bash(env, "python -", "toolu_b1", name="edit_bash_post.json"))
    found = _tampers(card)
    assert found and found[0]["file"] == f"{card}/events.jsonl"


def test_other_window_append_is_not_tamper(env):
    card = make_big(env)
    owner_says("다른 창 글", sid=OTHER)
    edits.bash_pre(bash(env, "echo 1", "toolu_b1"))
    owner_says("다른 창 글 둘", sid=OTHER)
    ol.append(ol.tasks_root() / card / "events.jsonl", "check", "other", item=1, kind="x",
              auto=False)
    edits.bash_post(bash(env, "echo 1", "toolu_b1", name="edit_bash_post.json"))
    assert _tampers(card) == []


def test_truncated_last_line_is_tamper(env):
    card = make_big(env)
    do_write(env, "b.txt", tid="toolu_w2")
    edits.bash_pre(bash(env, "echo 1", "toolu_b1"))
    path = sess("edits.jsonl")
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8")
    edits.bash_post(bash(env, "echo 1", "toolu_b1", name="edit_bash_post.json"))
    found = _tampers(card)
    assert found and found[0]["file"] == f"_sessions/{SID}/edits.jsonl"
    assert found[0]["k"] == "tamper"


def test_off_mode_does_nothing(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    p = copy.deepcopy(write_payload(env, "a.txt"))
    assert edits.open_card(p) is None
    assert edits.edit_post(p) is None
    assert not sess("card").exists()


def test_handle_swallows_errors(env, monkeypatch):
    def boom(_payload):
        raise RuntimeError("일부러")

    monkeypatch.setattr(edits, "edit_post", boom)
    assert edits.handle(fixture("edit_write.json", env)) is None
    errs = rows(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errs and "일부러" in errs[-1]["err"]


def test_compare_report_matched_by_card_relative_path_not_file_name(env):
    card = make_big(env)
    base = ol.tasks_root() / card
    shas = {}
    for stamp, body in (("20261211-0900-1", "첫째"), ("20261211-0910-1", "둘째")):
        rep = base / "compare" / stamp / "report.json"
        rep.parent.mkdir(parents=True)
        rep.write_text(body, encoding="utf-8")
        shas[stamp] = hashlib.sha256(body.encode("utf-8")).hexdigest()
        ol.append(base / "events.jsonl", "compare", "test", report=f"compare/{stamp}/report.json",
                  sha=shas[stamp], cover=1, code=0)
    first = f"{card}/compare/20261211-0900-1/report.json"
    second = f"{card}/compare/20261211-0910-1/report.json"
    assert edits_bash._compare_problem(first) is None  # 이름만 맞추면 마지막 줄(둘째)과 견줘 어긋난다
    assert edits_bash._compare_problem(second) is None
    (base / "compare" / "20261211-0900-1" / "report.json").write_text("바뀜", encoding="utf-8")
    assert edits_bash._compare_problem(first)
    assert edits_bash._compare_problem(second) is None


# ---------------------------------------------------------------- 자동 항목을 줄로 적기(9.1 표 36)

def _auto_checks(name: str) -> list[str]:
    return [r["auto"] for r in events(name) if r["k"] == "check" and r.get("auto")]


def test_edit_post_writes_auto_items_once(env):
    """시안 말 뒤에 화면 파일을 고치면 자동 항목(order · cover · goal)을 장부에 한 번만 적는다."""
    do_write(env, "static/base.css", tid="toolu_a")
    owner_says("이 화면은 시안 그대로 만들어 주세요")
    do_write(env, "templates/old.html", tid="toolu_b")
    name = card_name()
    assert _auto_checks(name) == ["order", "cover", "goal"]
    do_write(env, "templates/old.html", tid="toolu_c")
    assert _auto_checks(name) == ["order", "cover", "goal"]
    assert tcs.due_auto_items(name) == ["words"]  # 가르지 않은 말씀은 장부에 적지 않는 가상 항목


def _judge_payloads(env: dict, name: str, cover: int, goal: int) -> tuple[dict, dict]:
    """[C] 가 받는 판정 일꾼 호출과, 그 보고가 돌아온 [E1] 입력."""
    tid = "toolu_judge_036"
    pre = fixture("agent_pre_judge.json", {**env}, session_id=SID, cwd=env["repo"].as_posix(),
                  tool_use_id=tid)
    pre["tool_input"] = {**pre["tool_input"], "prompt": f"[판정 {name} #{goal} #{cover}]"}
    body = {"card": name,
            "verdicts": [{"item": cover, "result": "pass", "evidence": "templates/old.html:1",
                          "quote": "시안 없는 일"},
                         {"item": goal, "result": "pass", "evidence": "pytest → 0", "quote": "목표"}],
            "goal_checks": [{"item": goal, "clause": 1, "target": "시험 통과", "measures": "pytest",
                             "counterexample": "", "result": "pass"}],
            "new_areas": [], "outside_cover": [], "unclear_words": [], "notes": []}
    text = "## 판정 보고\n\n```judge-json\n" + json.dumps(body, ensure_ascii=False) + "\n```\n"
    post = {"session_id": SID, "transcript_path": (env["scratch"] / "t.jsonl").as_posix(),
            "cwd": env["repo"].as_posix(), "hook_event_name": "PostToolUse", "tool_name": "Agent",
            "tool_input": pre["tool_input"], "tool_use_id": tid,
            "tool_response": {"status": "completed", "agentId": "a036b036c036d036e",
                              "agentType": "mockup-judge", "content": [{"type": "text", "text": text}]}}
    return pre, post


def test_row36_no_mockup_waived_by_judge_then_close(env, monkeypatch, capsys):
    """시안 사유 카드 → no-mockup → 판정 합격 → 풀어 준 줄이 거둬지고 enforce 에서도 닫힌다."""
    from orderkeep import brief, judge
    import task_card_read as trc
    from datetime import datetime, timedelta
    import itertools

    base, tick = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST), itertools.count()
    monkeypatch.setattr(ol, "now_kst",  # 판정은 no-mockup 줄보다 뒤 시각이어야 센다
                        lambda: (base + timedelta(seconds=next(tick))).isoformat(timespec="seconds"))
    do_write(env, "static/base.css", tid="toolu_a")
    owner_says("이 화면은 시안 그대로 만들어 주세요")
    name = card_name()
    ev = ol.tasks_root() / name / "events.jsonl"
    ol.append(ev, "order", "test", pick=f"{SID[:8]}:1", text="이 화면은 시안 그대로 만들어 주세요", part=None)
    ol.append(ev, "goal", "test", criterion="시험 통과", cmd="pytest", **{"for": [], "watch": []})
    ol.append(ev, "no-mockup", "test", reason="시안 없는 일입니다")
    do_write(env, "templates/old.html", tid="toolu_b")
    st = tcs.card_state(name, env["repo"])
    cover = next(it["no"] for it in st["items"] if it["auto"] == "cover")
    assert [r["kind"] for r in st["released"]] == ["no-mockup"]
    pre, post = _judge_payloads(env, name, cover, goal=1)
    assert brief.agent_pre(pre) is None
    out = judge.handle(post)
    assert "합격 2" in out["hookSpecificOutput"]["additionalContext"]
    st = tcs.card_state(name, env["repo"])
    assert st["released"] == [] and st["remaining"] == []
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    monkeypatch.setattr(trc, "PROJECT_ROOT", env["repo"])
    monkeypatch.setattr(trc.oc, "sync_commits", lambda r, s, **_: [])
    assert trc.main(["close"]) == 0, capsys.readouterr().out


def test_bash_settle_writes_due_auto_items(env):
    """셸 커밋 줄로 화면 파일이 들어온 뒤의 Bash 에서도 자동 항목을 줄로 적는다."""
    name = make_big(env)
    assert _auto_checks(name) == ["order"]
    ol.append(sess("edits.jsonl"), "shell-commit", "test", path="templates/new.html",
              root=env["repo"].as_posix(), sha="s1", existed=True, commit="c0ffee", tool_use_id="tu")
    edits.bash_pre(bash(env, "echo 1", "toolu_b1"))
    edits.bash_post(bash(env, "echo 1", "toolu_b1", name="edit_bash_post.json"))
    assert _auto_checks(name) == ["order", "cover", "goal"]
