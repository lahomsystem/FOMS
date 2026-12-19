"""셸 뒤 기록 미루기(`orderkeep/edits_defer.py`)의 빈틈 막기 시험(12-17 검토 A~G).

- A: 캐시를 잰 뒤 Edit · Write(이 창이든 다른 창이든)로 고친 파일을 셸로 지우거나 되돌려도 `shell` 줄이 남는다.
- B: 운영 · 스테이징 올리기 명령이면 셸 앞뒤 훅이 남김없이 합류한 뒤 올리기 문이 본다.
- C: 하루 넘은 뒤 기록은 지우기 전에 합류하고, 못 하면 기록을 남긴다. 창을 열 때도 합류한다.
- D · E: 되찾아 다시 합류해도, 적다가 고장 나도 같은 줄을 겹쳐 적지 않고 빠뜨리지 않는다.
- 잣대: 뒤 훅 뒤에 바뀐 새 파일은 남의 것 · 합류 못 한 기록이 있으면 캐시를 안 쓴다 · 둘이 함께 쥐어도 한쪽만 적는다.

시험마다 일부러 망가뜨리면(해당 줄을 빼면) 깨지는 것을 확인했다.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_orderkeep_edits import (  # noqa: F401 — env 는 pytest 장치
    OTHER,
    REPO,
    SID,
    bash,
    do_write,
    edits,
    edits_bash,
    env,
    make_big,
    rows,
    sess,
    write_payload,
)

sys.path.insert(0, str(REPO / ".claude" / "hooks" / "orderkeep"))
import status_bg  # noqa: E402
from orderkeep import edits_defer, edits_shell, status  # noqa: E402


@pytest.fixture(autouse=True)
def _iso(tmp_path, monkeypatch):
    monkeypatch.setenv("FOMS_HARNESS_LOG_DIR", str(tmp_path / "_logs"))


@pytest.fixture()
def notes(monkeypatch) -> list[str]:
    got: list[str] = []
    monkeypatch.setattr(edits_defer, "_note", got.append)
    return got


@pytest.fixture()
def defer(env, monkeypatch):
    """미루기를 켜고, 떨어진 git 대신 그 자리에서 재는 가짜를 끼운다."""
    monkeypatch.setenv(status.DEFER_ENV, "1")
    monkeypatch.setattr(edits_defer, "spawn",
                        lambda repo, out: status_bg.write_result(out, status_bg.measure(repo)) or True)


@pytest.fixture()
def git_calls(monkeypatch) -> list[str]:
    calls: list[str] = []
    real = edits_bash.git_status
    monkeypatch.setattr(edits_bash, "git_status", lambda repo, watch: calls.append(repo) or real(repo, watch))
    return calls


def _pre(env, cmd: str, tid: str) -> None:
    edits.bash_pre(bash(env, cmd, tid))


def _post(env, cmd: str, tid: str) -> None:
    edits.bash_post(bash(env, cmd, tid, name="edit_bash_post.json"))


def _cycle(env, cmd: str, tid: str, act=lambda: None) -> None:
    _pre(env, cmd, tid)
    act()
    _post(env, cmd, tid)
    edits_defer.join([SID])


def _shell(tid: str | None = None) -> list[str]:
    return sorted(r["path"] for r in rows(sess("edits.jsonl"))
                  if r["k"] == "shell" and (tid is None or r["tool_use_id"] == tid))


def _pending() -> list[str]:
    folder = edits_defer.post_dir(SID)
    return sorted(os.listdir(folder)) if folder.is_dir() else []


def _hand_off_not_ready(env, cmd: str, tid: str, monkeypatch, act=lambda: None) -> Path:
    """떨어진 git 이 아직 결과를 안 낸 뒤 기록 하나를 남긴다. 뒤 기록 경로를 낸다."""
    monkeypatch.setattr(edits_defer, "spawn", lambda repo, out: True)
    _pre(env, cmd, tid)
    act()
    _post(env, cmd, tid)
    return edits_defer.post_dir(SID) / status.pre_name(tid)


def _errors() -> list[dict]:
    path = edits.ol.tasks_root() / "_log" / "hook_errors.jsonl"
    return [r for r in rows(path) if r.get("device") == "edits_defer"] if path.is_file() else []


# ---------------------------------------------------------------- A. 캐시 뒤 Edit 를 셸로 지우거나 되돌림

def _rm(env) -> None:
    (env["repo"] / "templates" / "new.html").unlink()


def _checkout(env) -> None:
    subprocess.run(["git", "checkout", "--", "static/base.css"], cwd=env["repo"], check=True)


def _restore(env) -> None:
    subprocess.run(["git", "restore", "static/base.css"], cwd=env["repo"], check=True)


@pytest.mark.parametrize(("rel", "act"), [("templates/new.html", _rm), ("static/base.css", _checkout),
                                          ("static/base.css", _restore)], ids=["rm", "checkout", "restore"])
def test_edit_after_cache_then_shell_revert_is_recorded(env, defer, git_calls, rel, act):
    """캐시를 잰 뒤 Edit 로 고친 파일을 셸로 지우거나 되돌리면 그 명령의 `shell` 줄로 남는다 — 앞 훅은 git 을 부른다."""
    make_big(env)
    _cycle(env, "echo 0", "toolu_a0")
    n = len(git_calls)
    _cycle(env, "echo 1", "toolu_a1")
    assert len(git_calls) == n  # 아무도 안 고쳤으면 캐시를 쓴다(대조군)
    time.sleep(0.01)
    do_write(env, rel, tid="toolu_ae")
    _cycle(env, "revert", "toolu_a2", lambda: act(env))
    assert len(git_calls) == n + 1  # Edit 뒤 첫 앞 훅은 캐시를 버리고 git 을 부른다
    assert _shell("toolu_a2") == [rel]


def test_other_window_edit_also_drops_cache(env, defer, git_calls, monkeypatch):
    """다른 창의 Edit 도 같은 저장소 표시를 남긴다 — 이 창 캐시를 쓰지 않는다."""
    make_big(env)
    _cycle(env, "echo 0", "toolu_o0")
    time.sleep(0.01)
    p = write_payload(env, "static/base.css", "toolu_oe")
    p["session_id"] = OTHER
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", OTHER)
    edits.open_card(p)
    (env["repo"] / "static" / "base.css").write_bytes(b"b{}\n")
    edits.edit_post(p)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    n = len(git_calls)
    _cycle(env, "git checkout -- static/base.css", "toolu_o1", lambda: _checkout(env))
    assert len(git_calls) == n + 1
    assert _shell("toolu_o1") == ["static/base.css"]


def test_other_window_shell_change_drops_cache(env, defer, git_calls, monkeypatch):
    """다른 창 셸 명령이 고친 파일을 이 창 명령이 되돌려도 `shell` 줄이 남는다 — 다른 창 뒤 훅이 저장소 표시를 남긴다."""
    make_big(env)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", OTHER)  # 다른 창도 큰 일 카드 — 셸 뒤 기록을 미룬다
    p = write_payload(env, "docs/design/mockups/o.html", "toolu_om")
    p["session_id"] = OTHER
    edits.open_card(p)
    edits.note_pre(p)
    (env["repo"] / "docs" / "design" / "mockups" / "o.html").write_text("o", encoding="utf-8")
    edits.edit_post(p)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    _cycle(env, "echo 0", "toolu_q0")  # 이 창 캐시 — base.css 는 아직 깨끗하다
    time.sleep(0.01)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", OTHER)
    edits.bash_pre(bash(env, "python gen.py", "toolu_q1", session_id=OTHER))
    (env["repo"] / "static" / "base.css").write_bytes(b"q{}\n")
    edits.bash_post(bash(env, "python gen.py", "toolu_q1", name="edit_bash_post.json", session_id=OTHER))
    assert os.listdir(edits_defer.post_dir(OTHER))  # 다른 창도 미뤘다(대조군)
    edits_defer.join([OTHER])
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    n = len(git_calls)
    _cycle(env, "git checkout -- static/base.css", "toolu_q2", lambda: _checkout(env))
    assert len(git_calls) == n + 1
    assert _shell("toolu_q2") == ["static/base.css"]


# ---------------------------------------------------------------- 잣대 둘

def test_new_file_after_post_hook_is_someone_elses(env, defer, monkeypatch):
    """뒤 훅 뒤에(떨어진 git 이 재기 전) 생긴 새 파일은 남의 것으로 뺀다 — `post_ns` 잣대."""
    make_big(env)
    monkeypatch.setattr(edits_defer, "CHILD_WAIT_NS", 0)  # 결과가 없으니 합류하는 훅이 git 을 부른다(늦게 잰 뒤 상태)

    def made() -> None:
        (env["repo"] / "made.txt").write_text("x", encoding="utf-8")
        time.sleep(0.05)  # 시계 한 칸(1ms, Windows 기본 15.6ms)을 넘겨 뒤 훅 시각과 가른다

    _hand_off_not_ready(env, "python gen.py", "toolu_p1", monkeypatch, made)
    time.sleep(0.05)
    (env["repo"] / "late.txt").write_text("다른 창", encoding="utf-8")
    edits_defer.join([SID])
    assert _shell("toolu_p1") == ["made.txt"]


def test_cache_not_used_while_post_record_pending(env, defer, monkeypatch):
    """합류 못 한 뒤 기록이 남았으면 캐시를 앞 상태로 쓰지 않는다(표시 파일이 없어도)."""
    make_big(env)
    _cycle(env, "echo 0", "toolu_h0")
    monkeypatch.setattr(edits_defer, "touch_repo", lambda *a, **k: None)  # 표시를 못 남긴 경우
    _hand_off_not_ready(env, "echo 1", "toolu_h1", monkeypatch)
    (repo,) = json.loads(sess("status_cache.json").read_text(encoding="utf-8"))  # 열쇠는 앞 기록의 repo 글자
    assert status.cache_entry(edits.session_dir(SID), repo) is not None  # 캐시 자체는 살아 있다(대조군)
    assert edits_defer.cached_baseline(SID, repo, time.time_ns()) is None


# ---------------------------------------------------------------- 둘이 함께 쥐기 · 되찾기 · 고장

_RACE = """
import os, sys, time
from pathlib import Path
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from orderkeep import edits_defer
calls = []
real = edits_defer._settle_one
edits_defer._settle_one = lambda sid, claim: calls.append(1) or real(sid, claim)
go = Path(sys.argv[4])
while not go.exists():
    time.sleep(0.001)
rows = edits_defer.join([sys.argv[3]])
print(len(calls), len(rows))
"""


def test_two_processes_join_same_record_once(env, defer, monkeypatch):
    """두 프로세스가 같은 뒤 기록을 함께 합류해도 한쪽만 쥐고 적는다."""
    make_big(env)
    _pre(env, "python a.py", "toolu_r1")
    (env["repo"] / "a.txt").write_text("x", encoding="utf-8")
    _post(env, "python a.py", "toolu_r1")
    go = env["scratch"] / "go"
    args = [sys.executable, "-c", _RACE, str(REPO / ".claude" / "hooks"), str(REPO / "tools" / "harness"), SID, str(go)]
    procs = [subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    time.sleep(1.0)
    go.write_text("", encoding="utf-8")
    outs = [p.communicate(timeout=60) for p in procs]
    assert all(p.returncode == 0 for p in procs), [o[1] for o in outs]
    settled = [tuple(int(x) for x in o[0].split()) for o in outs]
    assert (sum(s[0] for s in settled), sum(s[1] for s in settled), _errors()) == (1, 1, []), [o[1] for o in outs]
    assert _shell("toolu_r1") == ["a.txt"] and _pending() == []


_RENAME_RACE = """
import sys, time
from pathlib import Path
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from orderkeep import status
folder = Path(sys.argv[3])
while not (folder / "go").exists():
    pass
won = [n for n in range(int(sys.argv[4])) if status.claim_rename(folder / f"r{n}.json", folder / f"r{n}.claim")]
print(" ".join(map(str, won)))
"""


def test_claim_rename_has_one_winner_per_file(tmp_path):
    """Windows 는 `os.replace` 를 둘이 같은 순간 부르면 둘 다 성공할 때가 있다 — 쥐기 표시로 파일마다 하나만 이긴다."""
    n = 40
    for i in range(n):
        (tmp_path / f"r{i}.json").write_text("{}", encoding="utf-8")
    args = [sys.executable, "-c", _RENAME_RACE, str(REPO / ".claude" / "hooks"), str(REPO / "tools" / "harness"),
            str(tmp_path), str(n)]
    procs = [subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(4)]
    time.sleep(1.0)
    (tmp_path / "go").write_text("", encoding="utf-8")
    outs = [p.communicate(timeout=60) for p in procs]
    assert all(p.returncode == 0 for p in procs), [o[1] for o in outs]
    wins = sorted(int(x) for o in outs for x in o[0].split())
    assert wins == list(range(n))  # 파일마다 꼭 한 번 — 둘이 이기면 겹치고, 아무도 못 이기면 빠진다
    assert sorted(p.name for p in tmp_path.glob("*.lock")) == []


def test_stale_claim_after_writing_is_not_written_twice(env, defer):
    """쥔 훅이 줄을 적고 지우기 전에 죽으면, 오래된 쥠을 되찾아 다시 합류해도 같은 줄을 또 적지 않는다."""
    make_big(env)
    _pre(env, "python a.py", "toolu_s1")
    (env["repo"] / "a.txt").write_text("x", encoding="utf-8")
    _post(env, "python a.py", "toolu_s1")
    claim = edits_defer._claim(edits_defer.post_dir(SID) / status.pre_name("toolu_s1"))
    rec = json.loads(claim.read_text(encoding="utf-8"))
    edits_defer._write(SID, claim, rec, claim.with_suffix(".out"))  # 적고 나서 죽음(지우지 못함)
    assert _shell("toolu_s1") == ["a.txt"]
    old = time.time() - edits_defer.CLAIM_STALE_SECONDS - 5
    os.utime(claim, (old, old))
    edits_defer.join([SID])
    assert _shell("toolu_s1") == ["a.txt"] and _pending() == []


def test_failure_before_writing_puts_record_back(env, defer, monkeypatch, notes):
    """적다가 고장 나면 기록을 되돌려 다음 합류가 이어 적는다 — 고장은 기록으로 남는다."""
    make_big(env)
    _pre(env, "python a.py", "toolu_e1")
    (env["repo"] / "a.txt").write_text("x", encoding="utf-8")
    _post(env, "python a.py", "toolu_e1")
    real = edits_shell._append_once
    boom = {"n": 1}

    def flaky(*args, **kw):
        if boom["n"]:
            boom["n"] -= 1
            raise OSError("디스크 잠김")
        return real(*args, **kw)

    monkeypatch.setattr(edits_shell, "_append_once", flaky)
    edits_defer.join([SID], force=False)  # 뒤 훅처럼 한 번만 — 고장 나 되돌아간다
    assert _shell("toolu_e1") == [] and _pending()[0].endswith(".json")
    assert len(_errors()) == 1
    edits_defer.join([SID])
    assert _shell("toolu_e1") == ["a.txt"] and _pending() == []


def test_failing_record_is_dropped_after_max_tries_with_note(env, defer, monkeypatch, notes):
    make_big(env)
    _pre(env, "python a.py", "toolu_e2")
    (env["repo"] / "a.txt").write_text("x", encoding="utf-8")
    _post(env, "python a.py", "toolu_e2")
    monkeypatch.setattr(edits_shell, "_append_once", lambda *a, **k: (_ for _ in ()).throw(OSError("늘 고장")))
    edits_defer.join([SID])
    assert _pending() == [] and len(_errors()) == edits_defer.MAX_TRIES
    assert any("버렸습니다" in n for n in notes)


def test_broken_post_record_is_noted_then_removed(env, defer, notes):
    make_big(env)
    folder = edits_defer.post_dir(SID)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "toolu_bad.json").write_text("{깨짐", encoding="utf-8")
    edits_defer.join([SID])
    assert _pending() == [] and any("toolu_bad" in n for n in notes)


# ---------------------------------------------------------------- C. 하루 치우기 · 창 열 때

def test_daily_prune_joins_stale_post_record_with_result(env, defer, monkeypatch, git_calls, notes):
    """하루 넘은 뒤 기록은 결과가 있으면 합류해 적고, 없으면 git 을 부르지 않고 기록을 남기고 지운다."""
    make_big(env)
    _pre(env, "python a.py", "toolu_d1")
    (env["repo"] / "a.txt").write_text("x", encoding="utf-8")
    _post(env, "python a.py", "toolu_d1")  # 결과 있음
    _hand_off_not_ready(env, "python b.py", "toolu_d2", monkeypatch,
                        lambda: (env["repo"] / "b.txt").write_text("x", encoding="utf-8"))  # 결과 없음
    folder = edits_defer.post_dir(SID)
    (folder / "orphan.out").write_text("{}", encoding="utf-8")  # 짝 없는 결과
    old = time.time() - edits_bash.PRE_STALE_SECONDS - 60
    for f in folder.iterdir():
        os.utime(f, (old, old))
    n = len(git_calls)
    edits_bash.prune_stale_pre()
    assert _shell("toolu_d1") == ["a.txt"] and _shell("toolu_d2") == []
    assert len(git_calls) == n and _pending() == []
    assert any("toolu_d2" in m for m in notes)


def test_session_start_joins_pending_records(env, defer, monkeypatch):
    import order_hook

    make_big(env)
    monkeypatch.setattr(edits_defer, "CHILD_WAIT_NS", 0)
    _hand_off_not_ready(env, "python a.py", "toolu_ss", monkeypatch,
                        lambda: (env["repo"] / "a.txt").write_text("x", encoding="utf-8"))
    monkeypatch.setitem(order_hook.HOOKS, "session_start", (("probe", lambda p: None),))
    order_hook.run("session_start", {"session_id": SID, "hook_event_name": "SessionStart", "source": "resume"})
    assert _shell("toolu_ss") == ["a.txt"] and _pending() == []


# ---------------------------------------------------------------- B. 올리기 명령 앞뒤

@pytest.mark.parametrize(("command", "joined"), [("git push origin deploy", True),
                                                 ("python tools/harness/deploy_push.py", True),
                                                 ("echo push", False)])
def test_promote_command_pre_hook_joins_everything(env, defer, monkeypatch, command, joined):
    """올리기 명령의 앞 훅은 결과를 기다려서라도 다 합류한 뒤 올리기 문이 본다. 다른 명령은 준비된 것만(대조군)."""
    import order_hook

    make_big(env)
    monkeypatch.setattr(edits_defer, "CHILD_WAIT_NS", 0)
    _hand_off_not_ready(env, "python a.py", "toolu_b1", monkeypatch,
                        lambda: (env["repo"] / "a.txt").write_text("x", encoding="utf-8"))
    order_hook._join("bash_pre", bash(env, command, "toolu_b2"))
    assert (_shell("toolu_b1") == ["a.txt"]) is joined


def test_promote_command_post_hook_joins_its_own_record(env, defer, monkeypatch):
    """스테이징 올리기 명령의 뒤 훅은 이번 명령 몫까지 합류한 뒤 올리기 문(남은 항목 적기)이 본다."""
    import order_hook

    make_big(env)
    monkeypatch.setattr(edits_defer, "CHILD_WAIT_NS", 0)
    monkeypatch.setattr(edits_defer, "spawn", lambda repo, out: True)
    cmd = "python tools/harness/deploy_push.py"
    _pre(env, cmd, "toolu_b3")
    (env["repo"] / "a.txt").write_text("x", encoding="utf-8")
    order_hook._bash_post(bash(env, cmd, "toolu_b3", name="edit_bash_post.json"))
    assert _shell("toolu_b3") == ["a.txt"] and _pending() == []
