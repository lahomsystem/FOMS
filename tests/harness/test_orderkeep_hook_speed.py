"""시안 지키기 훅을 빠르게 고친 것(12-14)이 되돌아가지 않게 지킨다. 시간은 재지 않고 하는 일의 모양만 본다.

- git status 는 미리 띄운 것을 받아 한 번만 띄우고, 쓰지 않은 것은 남기지 않는다.
- 미리 띄우는 git 은 index.lock 을 잡지 않는다(쓰지 않게 되면 죽이기 때문).
- 주 작업 폴더에서는 커밋 옮기기가 `git worktree list` 를 부르지 않는다.
- 커밋 번호 견주기는 예전 `sha_in_list` 와 같은 답을 낸다.
- 셸 명령 앞 훅이 쓰지 않은 미리 띄운 git 은 죽이고 짧게만 기다려 거둔다. `roots.json` 꼴이 틀리면 미리 띄우지 않는다.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "tools" / "harness", ROOT / ".claude" / "hooks"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import order_commits  # noqa: E402
import session_commit_ledger as scl  # noqa: E402
from orderkeep import edits_bash, status  # noqa: E402
from test_orderkeep_edits import env  # noqa: E402,F401 — 임시 git 저장소 · 장부(pytest 장치)


class _FakeProc:
    def __init__(self) -> None:
        self.returncode = 0
        self.killed = False

    def communicate(self, timeout=None):
        return b"", b""

    def kill(self) -> None:
        self.killed = True


def test_git_status_takes_prefetched_process_once(monkeypatch):
    spawned: list[_FakeProc] = []

    def fake_spawn(repo):
        proc = _FakeProc()
        spawned.append(proc)
        return proc, time.monotonic()

    monkeypatch.setattr(status, "_spawn_status", fake_spawn)
    status._PREFETCH.clear()
    status.prefetch_status("C:/repo")
    status.prefetch_status("C:/repo")  # 이미 띄웠으면 다시 띄우지 않는다
    assert status.git_status("C:/repo", []) == []
    assert len(spawned) == 1 and not status._PREFETCH
    status.prefetch_status("C:/other")
    status.drop_prefetch()
    assert spawned[-1].killed and not status._PREFETCH


def test_edits_bash_reexports_status_helpers():
    # 여러 시험이 `edits_bash.git_status` · `StatusFailed` 를 바꿔 끼운다 — 옮긴 뒤에도 같은 이름으로 있어야 한다
    assert edits_bash.StatusFailed is status.StatusFailed
    assert edits_bash.GIT_TIMEOUT == status.GIT_TIMEOUT
    assert edits_bash.drop_prefetch is status.drop_prefetch


def test_spawned_status_does_not_take_index_lock(monkeypatch):
    seen: dict = {}

    def fake_popen(cmd, **kw):
        seen.update(kw, cmd=cmd)
        return _FakeProc()

    monkeypatch.setattr(status.subprocess, "Popen", fake_popen)
    status._spawn_status("C:/repo")
    assert seen["env"]["GIT_OPTIONAL_LOCKS"] == "0"
    assert seen["cmd"][:2] == ["git", "status"] and seen["cwd"] == "C:/repo"


def test_main_checkout_ledger_roots_skip_git_worktree_list(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()

    def boom(*a, **kw):
        raise AssertionError("주 작업 폴더에서 git 을 띄우면 안 된다")

    monkeypatch.setattr(scl, "ledger_roots", boom)
    monkeypatch.setattr(order_commits.subprocess if hasattr(order_commits, "subprocess") else scl.subprocess,
                        "run", boom)
    assert order_commits.ledger_roots(str(tmp_path)) == [str(tmp_path)]


def test_sha_set_matches_sha_in_list():
    known = ["0c6c944b2aa1f00d", "8322AB8FA", "a39a3c1", "082797b97e5d4c3b2a1f", "abc12"]
    probes = ["0c6c944b2aa1f00d", "0c6c944", "0c6c944b2aa1f00d99", "8322ab8", "8322ab8fa0011",
              "a39a3c1", "a39a3c", "a39a3c1ff", "082797b97e5d", "082797b97e5d4c3b2a1f",
              "abc12", "abc1", "abc123456", "ffffff0", "0C6C944B2"]
    done = order_commits._ShaSet(known)
    for sha in probes:
        assert (sha in done) == scl.sha_in_list(sha, known), sha


# ---------------------------------------------------------------- 셸 명령 앞 훅에서 미리 띄운 git 거두기 · roots.json 꼴

class _HangingProc(_FakeProc):
    """죽여도 바로 끝나지 않는 프로세스 — 거두기를 시간 제한 없이 기다리면 훅이 멈춘다."""

    def __init__(self) -> None:
        super().__init__()
        self.waits: list = []

    def communicate(self, timeout=None):
        import subprocess
        self.waits.append(timeout)
        if timeout is None:
            raise AssertionError("죽인 git 을 시간 제한 없이 기다리면 안 된다")
        raise subprocess.TimeoutExpired("git", timeout)


def _roots_file(env, payload: dict, value) -> None:
    import json
    from test_orderkeep_edits import SID, edits
    path = edits.session_dir(SID) / "roots.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if value == "known":
        key = edits_bash.folder_key(payload["tool_input"]["command"], payload.get("cwd"),
                                    str(edits.project_root(payload)))
        value = {key: str(env["repo"])}
    path.write_text(json.dumps(value), encoding="utf-8")


def test_bash_pre_kills_and_reaps_unused_prefetch_without_waiting(env, monkeypatch):
    """가벼운 카드라 미리 띄운 git 을 쓰지 않게 되면, 죽이고 짧게만 기다려 거둔다(안 끝나도 넘어간다)."""
    from test_orderkeep_edits import bash, do_write, edits

    do_write(env, "a.txt")  # 가벼운 카드
    payload = bash(env, "echo 1", "toolu_b1")
    _roots_file(env, payload, "known")
    procs: list[_HangingProc] = []

    def fake_popen(cmd, **kw):
        procs.append(_HangingProc())
        return procs[-1]

    monkeypatch.setattr(status.subprocess, "Popen", fake_popen)
    status._PREFETCH.clear()
    assert edits.bash_pre(payload) is None
    assert len(procs) == 1 and procs[0].killed  # 미리 띄웠고 반드시 죽였다
    assert procs[0].waits == [status.DROP_WAIT] and status.DROP_WAIT <= 0.2
    assert not status._PREFETCH


def test_bash_pre_list_roots_file_skips_prefetch_and_takes_old_path(env, monkeypatch):
    """`roots.json` 이 사전이 아니면(목록 꼴) 미리 띄우지 않고 예전처럼 카드를 본 뒤 뿌리를 찾는다."""
    from test_orderkeep_edits import SID, bash, edits, make_big

    make_big(env)
    payload = bash(env, "echo 1", "toolu_b1")
    _roots_file(env, payload, ["C:/elsewhere"])
    seen: list = []
    real = edits_bash.prefetch_status
    monkeypatch.setattr(edits_bash, "prefetch_status", lambda repo: (seen.append(repo), real(repo))[1])
    assert edits.bash_pre(payload) is not None
    assert seen[0] is None and seen[1]  # 처음엔 띄우지 않고, 카드를 본 뒤 찾은 뿌리로 띄운다
    assert edits_bash.pre_path(SID, "toolu_b1").is_file()
    assert isinstance(edits_bash._load_json(edits.session_dir(SID) / "roots.json"), dict)


def test_git_status_timeout_kills_and_reaps_without_waiting(monkeypatch):
    """git status 가 시간 제한(10초)을 넘기면 죽이고 짧게만 기다려 거둔 뒤 '못 부름'으로 넘어간다 — 매달리지 않는다."""
    procs: list[_HangingProc] = []

    def fake_popen(cmd, **kw):
        procs.append(_HangingProc())
        return procs[-1]

    monkeypatch.setattr(status.subprocess, "Popen", fake_popen)
    status._PREFETCH.clear()
    got = status.git_status("C:/repo", [])
    assert isinstance(got, status.StatusFailed) and got == []
    assert len(procs) == 1 and procs[0].killed
    assert len(procs[0].waits) == 2 and procs[0].waits[1] == status.DROP_WAIT


# ---------------------------------------------------------------- 늦게 부르기 · 훅 시작에 미리 띄우기(12-14 둘째)

# dataclasses(inspect · ast · dis 를 끌고 옴, ~10ms) · _hashlib(OpenSSL, 6~8ms) 도 막는다(12-17 —
# 카드 값은 손으로 쓴 클래스, 지문은 `sha_builtin` 의 내장 _sha1 · _sha2)
_LAZY = ("tempfile", "argparse", "task_card_read_summary", "dataclasses", "_hashlib")


def test_hook_path_does_not_import_heavy_modules_up_front():
    """셸 명령 앞뒤 훅 길의 모듈을 불러도 무거운 모듈이
    따라 들어오지 않는다(tempfile · argparse · 요약 읽기 · dataclasses · _hashlib) — 늦게 부르기를 맨 위 import 로 되돌리면 떨어진다."""
    import subprocess

    code = (
        "import sys\n"
        f"sys.path[:0] = [{str(ROOT / '.claude' / 'hooks')!r}, {str(ROOT / 'tools' / 'harness')!r}]\n"
        "import order_hook, order_ledger, order_root, order_ledger_checks, task_card_state, task_card_state_load\n"
        "import task_card_state_items\n"
        "from orderkeep import edits, edits_bash, edits_defer, edits_shell, edits_tamper, promote_guard, status\n"
        f"print(','.join(m for m in {_LAZY!r} if m in sys.modules))\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""


def _count_popen(monkeypatch) -> list:
    calls: list = []
    real = status.subprocess.Popen

    def counting(cmd, **kw):
        calls.append(kw.get("cwd"))
        return real(cmd, **kw)

    monkeypatch.setattr(status.subprocess, "Popen", counting)
    return calls


def test_hook_start_prefetch_is_taken_by_bash_pre_and_post(env, monkeypatch):
    """훅 시작에 띄운 git status 를 앞 · 뒤 기록이 그대로 받아 쓴다(한 번씩만 띄운다). 앞 기록의 `t0_ns` 는
    띄우기 바로 앞 시각이다."""
    import json

    import order_hook
    from test_orderkeep_edits import SID, bash, edits, make_big

    make_big(env)
    payload = bash(env, "echo 1", "toolu_e1")
    _roots_file(env, payload, "known")
    status._PREFETCH.clear()
    calls = _count_popen(monkeypatch)
    order_hook.prefetch("bash_pre", payload)
    assert calls == [str(env["repo"])]
    t0 = status.prefetch_t0(str(env["repo"]))
    assert isinstance(t0, int)
    assert edits.bash_pre(payload) is not None
    assert len(calls) == 1 and not status._PREFETCH
    assert json.loads(edits_bash.pre_path(SID, "toolu_e1").read_text(encoding="utf-8"))["t0_ns"] == t0

    post = dict(payload, hook_event_name="PostToolUse", tool_response={"stdout": "1", "stderr": ""})
    order_hook.prefetch("bash_post", post)
    assert len(calls) == 2
    edits.bash_post(post)
    assert len(calls) == 2 and not status._PREFETCH


def test_unused_hook_start_prefetch_is_dropped_by_run(env, monkeypatch):
    """훅 시작에 띄웠는데 카드가 가벼워 아무도 안 받으면 `order_hook.run` 끝에서 거둔다."""
    import order_hook
    from test_orderkeep_edits import bash, do_write

    do_write(env, "a.txt")  # 가벼운 카드
    payload = bash(env, "echo 1", "toolu_e2")
    _roots_file(env, payload, "known")
    status._PREFETCH.clear()
    calls = _count_popen(monkeypatch)
    order_hook.prefetch("bash_pre", payload)
    assert len(calls) == 1 and status._PREFETCH
    order_hook.run("bash_pre", payload)
    assert not status._PREFETCH and not status._T0


def test_defer_pre_spawns_no_git_and_post_only_spawns_child(env, monkeypatch):
    """미루기가 켜진 큰 카드 창: 캐시가 있으면 앞 훅은 git 을 하나도 안 띄우고, 뒤 훅은 떨어진 `status_bg.py` 만 띄운다."""
    import order_hook
    from orderkeep import edits_defer
    from test_orderkeep_edits import SID, bash, make_big

    monkeypatch.setenv(status.DEFER_ENV, "1")
    make_big(env)
    first = bash(env, "echo 0", "toolu_g0")
    _roots_file(env, first, "known")
    order_hook.run("bash_pre", first)
    order_hook.run("bash_post", dict(first, hook_event_name="PostToolUse", tool_response={"stdout": "", "stderr": ""}))
    deadline = time.monotonic() + 15
    while status.has_pending(edits_defer.core.session_dir(SID)) and time.monotonic() < deadline:
        edits_defer.join([SID], force=False)  # 진짜로 띄운 자식이 결과를 남기면 합류된다
        time.sleep(0.05)
    assert status.cache_entry(edits_defer.core.session_dir(SID), str(env["repo"])) is not None

    seen: list = []
    real = status.subprocess.Popen

    def counting(cmd, **kw):
        seen.append([str(c) for c in cmd])
        return real(cmd, **kw)

    monkeypatch.setattr(status.subprocess, "Popen", counting)
    payload = bash(env, "echo 1", "toolu_g1")
    order_hook.prefetch("bash_pre", payload)
    order_hook.run("bash_pre", payload)
    assert seen == []  # 앞: git 0번
    post = dict(payload, hook_event_name="PostToolUse", tool_response={"stdout": "1", "stderr": ""})
    order_hook.prefetch("bash_post", post)
    order_hook.run("bash_post", post)
    assert len(seen) == 1 and seen[0][1].endswith("status_bg.py")  # 뒤: 떨어진 자식 하나만, git 은 그 안에서
    assert not status._PREFETCH
