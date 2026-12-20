"""[A3] 셸 명령 뒤 훅의 git status 를 훅 밖으로 옮긴 길(12-17 훅 빠르게 넷째, `orderkeep/edits_defer.py`) 시험.

뒤 훅은 떨어진 `status_bg.py` 를 띄우고 끝나고, 다음 훅이 결과를 합류해 `shell` 줄을 적는다. 시험은 떨어진 프로세스
대신 같은 일(`status_bg.measure` → `write_result`)을 그 자리에서 하는 가짜를 끼운다 — 진짜로 띄우는 것은 맨 끝 시험 하나.
장부는 `env` 가 tmp 로 돌린다(`FOMS_ORDER_TASKS_ROOT`).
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
    REPO,
    SID,
    bash,
    card_name,
    close,
    do_write,
    edits,
    edits_bash,
    env,
    make_big,
    owner_says,
    rows,
    sess,
)

sys.path.insert(0, str(REPO / ".claude" / "hooks" / "orderkeep"))
import status_bg  # noqa: E402
from orderkeep import edits_defer, status  # noqa: E402


@pytest.fixture()
def defer(env, monkeypatch):
    """미루기를 켜고, 떨어진 git 대신 그 자리에서 재는 가짜를 끼운다. 띄운 결과 파일 목록을 돌려준다."""
    monkeypatch.setenv(status.DEFER_ENV, "1")
    spawned: list[Path] = []

    def fake_spawn(repo: str, out: Path) -> bool:
        spawned.append(out)
        status_bg.write_result(out, status_bg.measure(repo))
        return True

    monkeypatch.setattr(edits_defer, "spawn", fake_spawn)
    return spawned


def _pre(env, cmd: str, tid: str) -> None:
    edits.bash_pre(bash(env, cmd, tid))


def _post(env, cmd: str, tid: str) -> None:
    edits.bash_post(bash(env, cmd, tid, name="edit_bash_post.json"))


def _shell(tid: str | None = None) -> list[str]:
    return sorted(r["path"] for r in rows(sess("edits.jsonl"))
                  if r["k"] == "shell" and (tid is None or r["tool_use_id"] == tid))


def _post_rec(tid: str) -> dict:
    return json.loads((edits_defer.post_dir(SID) / status.pre_name(tid)).read_text(encoding="utf-8"))


def _write(env, rel: str, text: str = "x\n") -> None:
    path = env["repo"] / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- 뒤 훅은 넘기고, 다음 훅이 한 번만 적는다

def test_post_hands_off_and_join_writes_once_at_post_time(env, defer):
    make_big(env)
    _pre(env, "python gen.py", "toolu_d1")
    _write(env, "made.txt")
    _post(env, "python gen.py", "toolu_d1")
    assert _shell() == []  # 뒤 훅은 git 도 shell 줄도 없이 끝난다
    assert len(defer) == 1 and defer[0].is_file()
    assert not edits_bash.pre_path(SID, "toolu_d1").exists()  # 앞 기록은 뒤 기록으로 옮겼다
    post_t = _post_rec("toolu_d1")["post_t"]
    time.sleep(1.1)  # 줄 시각(초 단위)이 합류 때가 아니라 뒤 훅 때인지 가를 수 있게
    got = edits_defer.join([SID])
    assert [r["path"] for r in got] == ["made.txt"]
    shell = [r for r in rows(sess("edits.jsonl")) if r["k"] == "shell"]
    assert [r["t"] for r in shell] == [post_t]
    assert edits_defer.join([SID]) == [] and _shell() == ["made.txt"]  # 두 번 합류해도 한 줄
    assert os.listdir(edits_defer.post_dir(SID)) == []


def test_post_hook_joins_only_ready_results(env, defer, monkeypatch):
    """뒤 훅은 결과가 나온 것만 합류하고 기다리지 않는다 — 결과가 없는 것은 남김없이 합류하는 훅이 맡는다."""
    make_big(env)
    monkeypatch.setattr(edits_defer, "spawn", lambda repo, out: True)  # 띄웠는데 아직 안 끝남
    _pre(env, "python a.py", "toolu_r1")
    _write(env, "a.txt")
    _post(env, "python a.py", "toolu_r1")
    assert edits_defer.join([SID], force=False) == []
    assert status.has_pending(edits.session_dir(SID))


def test_missing_or_failed_result_falls_back_to_git(env, defer, monkeypatch):
    """결과 파일이 없거나(못 띄움 · 늦음) 실패면 합류하는 훅이 예전처럼 git 을 직접 부른다."""
    make_big(env)
    calls: list[str] = []
    real = edits_bash.git_status
    monkeypatch.setattr(edits_bash, "git_status", lambda repo, watch: calls.append(repo) or real(repo, watch))
    monkeypatch.setattr(edits_defer, "CHILD_WAIT_NS", 0)

    monkeypatch.setattr(edits_defer, "spawn", lambda repo, out: False)  # 못 띄움
    _pre(env, "python a.py", "toolu_f1")
    _write(env, "a.txt")
    _post(env, "python a.py", "toolu_f1")
    n = len(calls)
    assert [r["path"] for r in edits_defer.join([SID])] == ["a.txt"]
    assert len(calls) == n + 1

    def failed(repo, out):  # 떨어진 git 이 실패를 남김
        status_bg.write_result(out, {"ok": False, "t_ns": time.time_ns(), "files": {}})
        return True

    monkeypatch.setattr(edits_defer, "spawn", failed)
    _pre(env, "python b.py", "toolu_f2")
    _write(env, "b.txt")
    _post(env, "python b.py", "toolu_f2")
    assert [r["path"] for r in edits_defer.join([SID])] == ["b.txt"]
    assert _shell("toolu_f2") == ["b.txt"]


def test_defer_off_keeps_old_path(env, monkeypatch):
    """스위치가 꺼져 있으면(시험이 장치를 바로 부를 때 등) 뒤 훅이 예전처럼 바로 적는다."""
    monkeypatch.delenv(status.DEFER_ENV, raising=False)
    make_big(env)
    _pre(env, "python a.py", "toolu_o1")
    _write(env, "a.txt")
    _post(env, "python a.py", "toolu_o1")
    assert _shell("toolu_o1") == ["a.txt"]
    assert not status.has_pending(edits.session_dir(SID))


@pytest.mark.parametrize("on", [False, True])
def test_parallel_bash_same_rows_as_before(env, monkeypatch, on):
    """병렬 Bash 둘(앞 둘 → 고침 둘 → 뒤 둘)은 미뤄도 예전과 같은 줄을 적는다(둘 다 두 파일을 적는다 — 안전 쪽)."""
    if on:
        monkeypatch.setenv(status.DEFER_ENV, "1")
        monkeypatch.setattr(edits_defer, "spawn",
                            lambda repo, out: status_bg.write_result(out, status_bg.measure(repo)) or True)
    make_big(env)
    _pre(env, "python a.py", "toolu_pa")
    _pre(env, "python b.py", "toolu_pb")
    _write(env, "a.txt")
    _write(env, "b.txt")
    _post(env, "python a.py", "toolu_pa")
    _post(env, "python b.py", "toolu_pb")
    edits_defer.join([SID])
    assert _shell("toolu_pa") == ["a.txt", "b.txt"]
    assert _shell("toolu_pb") == ["a.txt", "b.txt"]


def test_judge_hooks_join_before_reading(env, defer, monkeypatch):
    """장부를 읽어 판단하는 훅(판정 · 턴 끝)은 장치보다 먼저 합류한다."""
    import order_hook

    make_big(env)
    _pre(env, "python a.py", "toolu_j1")
    _write(env, "a.txt")
    _post(env, "python a.py", "toolu_j1")
    seen: list[list[str]] = []
    monkeypatch.setitem(order_hook.HOOKS, "judge", (("probe", lambda p: seen.append(_shell())),))
    order_hook.run("judge", {"session_id": SID, "hook_event_name": "PostToolUse", "tool_name": "Agent"})
    assert seen == [["a.txt"]]


def test_join_waits_for_row_another_hook_is_writing(env, defer, monkeypatch):
    """남김없이 합류할 때 다른 훅이 쥐고 적는 중인 것은 끝나기를 기다린다 — 빠진 줄을 보고 판정하지 않게."""
    make_big(env)
    _pre(env, "python a.py", "toolu_w1")
    _write(env, "a.txt")
    _post(env, "python a.py", "toolu_w1")
    src = edits_defer.post_dir(SID) / status.pre_name("toolu_w1")
    claim = edits_defer._claim(src)
    assert claim is not None
    monkeypatch.setattr(edits_defer, "CLAIM_WAIT", 0.3)
    started = time.monotonic()
    assert edits_defer.join([SID]) == []
    assert time.monotonic() - started >= 0.25  # 기다렸다가(쥔 훅이 죽었으면) 넘어간다
    edits_defer._settle_one(SID, claim)
    assert _shell("toolu_w1") == ["a.txt"]


# ---------------------------------------------------------------- 카드가 바뀌는 때

def test_card_close_joins_pending_rows_into_the_old_card(env, defer, monkeypatch):
    """카드 닫기(`task_card_read close`)는 닫기 전에 합류한다 — 남은 줄이 닫힌 카드 안에 든다."""
    import task_card_read as trc

    monkeypatch.setattr(trc.oc, "sync_commits", lambda r, s: [])
    name = make_big(env)
    _pre(env, "python a.py", "toolu_c1")
    _write(env, "a.txt")
    _post(env, "python a.py", "toolu_c1")
    assert trc.main(["close"]) in (0, 1)
    closed = [r for r in rows(edits.ol.tasks_root() / name / "events.jsonl") if r["k"] == "closed"]
    assert closed
    shell = [r for r in rows(sess("edits.jsonl")) if r["k"] == "shell"]
    assert [r["path"] for r in shell] == ["a.txt"]
    ends = closed[-1]["ends"]
    assert shell[0]["n"] <= (ends.get("edits") if "edits" in ends else ends[SID]["edits"])


@pytest.mark.parametrize("owner_spoke", [False, True])
def test_rows_of_closed_card_do_not_slip_into_next_card(env, defer, owner_spoke):
    """닫힌 뒤에 남은 뒤 기록은 다음 카드 범위로 넘기지 않는다 — 다음 고치기가 카드를 다시 열거나 새로 붙이기 전에
    합류하고, 닫힌 카드 몫이라 적지 않는다(같은 턴이면 다시 열기, 사장님 글이 왔으면 새 카드)."""
    old = make_big(env)
    _pre(env, "python a.py", "toolu_k1")
    _write(env, "a.txt")
    _post(env, "python a.py", "toolu_k1")
    close()
    if owner_spoke:
        owner_says("다음 일")
    do_write(env, "b.txt", tid="toolu_k2")
    assert (card_name() != old) is owner_spoke
    assert not status.has_pending(edits.session_dir(SID))
    assert _shell() == []


# ---------------------------------------------------------------- 진짜로 띄우기

def test_real_spawn_leaves_result_after_parent_exits(tmp_path):
    """떨어진 `status_bg.py` 는 띄운 프로세스가 먼저 끝나도 살아남아 결과 파일을 남긴다."""
    repo = tmp_path / "r"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "u.txt").write_text("x", encoding="utf-8")
    out = tmp_path / "res.out"
    code = ("import sys; sys.path[:0] = [sys.argv[1], sys.argv[2]]\n"
            "from orderkeep import edits_defer\n"
            "from pathlib import Path\n"
            "print(edits_defer.spawn(sys.argv[3], Path(sys.argv[4])))\n")
    started = time.monotonic()
    done = subprocess.run([sys.executable, "-c", code, str(REPO / ".claude" / "hooks"), str(REPO / "tools" / "harness"),
                           str(repo), str(out)], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0 and done.stdout.strip() == "True", done.stderr
    assert time.monotonic() - started < 20  # 부모는 자식을 기다리지 않는다(출력 통로를 물려주지 않는다)
    deadline = time.monotonic() + 15
    while not out.is_file() and time.monotonic() < deadline:
        time.sleep(0.05)
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["ok"] is True and list(got["files"]) == ["u.txt"]


# ---------------------------------------------------------------- 뒤로 보낸 명령의 끝 알림(12-17)

def test_bg_notification_hands_off_without_waiting_for_git(env, defer, monkeypatch):
    """뒤로 보낸 명령의 끝 알림(`ctx_gate` → `bg_settle`)도 셸 뒤 훅처럼 git 을 기다리지 않고 넘긴다.
    다음 훅이 합류해 `shell` 줄을 알림 때 시각으로 한 번만 적는다(빠뜨리지 않는다)."""
    make_big(env)
    bg = bash(env, "python gen.py", "toolu_n1", name="edit_bash_bg.json")
    edits.bash_pre(bg)
    edits.bash_post(bg)  # 뒤로 넘어감 — 앞 기록이 남는다
    assert edits_bash.pre_path(SID, "toolu_n1").exists()
    _write(env, "made.txt")
    calls: list[str] = []
    real = edits_bash.git_status
    monkeypatch.setattr(edits_bash, "git_status", lambda repo, watch: calls.append(repo) or real(repo, watch))
    edits_bash.bg_settle("toolu_n1", SID, commits=lambda p: [])
    assert calls == [] and _shell() == []  # 알림 훅은 git 도 shell 줄도 없이 끝난다
    assert len(defer) == 1 and not edits_bash.pre_path(SID, "toolu_n1").exists()
    post_t = _post_rec("toolu_n1")["post_t"]
    assert [r["path"] for r in edits_defer.join([SID])] == ["made.txt"]
    shell = [r for r in rows(sess("edits.jsonl")) if r["k"] == "shell"]
    assert [r["t"] for r in shell] == [post_t]
    assert edits_defer.join([SID]) == [] and _shell() == ["made.txt"]


@pytest.mark.parametrize("script", ["ctx_gate.py", "guard_shell.py", "post_bash.py", "order_hook.py"])
def test_hook_entry_points_turn_defer_on(script):
    """훅으로 도는 네 입구는 모두 미루기를 켠다 — `ctx_gate` 가 빠져 끝 알림이 git 을 기다렸다(12-17)."""
    text = (REPO / ".claude" / "hooks" / script).read_text(encoding="utf-8")
    assert f'os.environ.setdefault("{status.DEFER_ENV}", "1")' in text
