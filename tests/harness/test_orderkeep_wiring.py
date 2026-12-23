"""일 지키기 훅 등록 시험 — 설계서 docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md [W] 표, §7 U20.

- [W] 표의 줄마다 `.claude/settings.json` 에 등록이 있는지(PostToolUseFailure(Bash) 포함).
- 이미 있는 훅 넷(`ctx_gate.py` · `session_start.py` · `guard_shell.py` · `post_bash.py`)이 장치를 부르되,
  기존 출력 · 막음이 그대로이고 장치가 깨져도(불러오기 실패 포함) 기존 훅이 죽지 않는지.
- 카드 없는 창 · 큰 일 카드 창에서 훅 하나가 실제 python 프로세스로 0.3초 안에 끝나는지(가운데값).
"""

from __future__ import annotations

import importlib.util
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

import pytest
from order_replay_support import (  # noqa: F401  (repo_template 은 env 가 쓰는 도구)
    SID, big_card, env, fx, order_hook, repo_template,
)

REPO = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO / ".claude" / "hooks"
SETTINGS = REPO / ".claude" / "settings.json"
LIMIT_S = 0.3
# order_hook 줄은 끝에 ` || true` — 파일이 없는 옛 checkout 에서 python 끝 코드 2 가 편집을 막거나 Stop 을 되풀이시키지 않게(U20 검토 4)
CMD_RE = re.compile(r'^python "\$\{CLAUDE_PROJECT_DIR\}/(\.claude/hooks/[a-z_]+\.py)"(?: ([a-z_]+))?( \|\| true)?$')

# [W] 표: (훅, matcher, 훅 파일, order_hook 이름 — 이미 있는 훅 안에서 부르면 None)
W_TABLE = [
    ("UserPromptSubmit", "", ".claude/hooks/ctx_gate.py", None),
    ("SessionStart", "startup|resume|compact|clear|fork", ".claude/hooks/session_start.py", None),
    ("PreCompact", "manual|auto", ".claude/hooks/order_hook.py", "pre_compact"),
    ("PreToolUse", "Bash", ".claude/hooks/guard_shell.py", None),
    ("PostToolUse", "Bash", ".claude/hooks/post_bash.py", None),
    ("PostToolUseFailure", "Bash", ".claude/hooks/order_hook.py", "bash_fail"),
    ("PreToolUse", "Edit|Write|NotebookEdit", ".claude/hooks/order_hook.py", "edit_pre"),
    ("PostToolUse", "Edit|Write|NotebookEdit", ".claude/hooks/order_hook.py", "edit_post"),
    ("SubagentStart", "", ".claude/hooks/order_hook.py", "sub_start"),
    ("SubagentStop", "", ".claude/hooks/order_hook.py", "judge_stop"),
    ("PreToolUse", "Agent|Task|SendMessage|Workflow", ".claude/hooks/order_hook.py", "brief"),
    ("PostToolUse", "Agent|Task", ".claude/hooks/order_hook.py", "judge"),
    ("PreToolUse", "AskUserQuestion", ".claude/hooks/order_hook.py", "ask_pre"),
    ("PostToolUse", "AskUserQuestion", ".claude/hooks/order_hook.py", "ask_post"),
    ("Stop", "", ".claude/hooks/order_hook.py", "turn_end"),
]
# 이미 있는 훅이 안에서 부르는 order_hook 이름
INNER = {"ctx_gate.py": "prompt", "session_start.py": "session_start", "guard_shell.py": "bash_pre",
         "post_bash.py": "bash_post"}


def registered() -> list[tuple[str, str, str, str | None]]:
    """settings.json 의 훅 등록을 (훅, matcher, 파일, 인자) 줄로 편다."""
    data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    rows = []
    for event, entries in data["hooks"].items():
        for entry in entries:
            for hook in entry["hooks"]:
                m = CMD_RE.match(hook["command"])
                assert m, f"기존 훅 명령 꼴과 다르다: {hook['command']}"
                is_order = m.group(1).endswith("order_hook.py")
                assert bool(m.group(3)) == is_order, f"order_hook 줄에만 ' || true' 를 붙인다: {hook['command']}"
                rows.append((event, entry.get("matcher", ""), m.group(1), m.group(2)))
    return rows


def load_hook(name: str):
    """훅 파일을 시험마다 새 모듈로 불러온다."""
    spec = importlib.util.spec_from_file_location(f"wiring_{name}_{time.perf_counter_ns()}", HOOKS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ctx(text: str, event: str = "PreToolUse") -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def decision(kind: str, reason: str = "기존 판정", event: str = "PreToolUse") -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


# ---------------------------------------------------------------- 등록

@pytest.mark.parametrize("row", W_TABLE, ids=lambda r: f"{r[0]}:{r[1] or '*'}:{r[3] or Path(r[2]).name}")
def test_every_w_row_is_registered(row):
    assert row in registered()


def test_registered_order_hook_names_exist_and_inner_hooks_call_them():
    for _event, _matcher, script, arg in registered():
        if script.endswith("order_hook.py"):
            assert arg in order_hook.HOOKS, arg
    for name, inner in INNER.items():
        assert inner in order_hook.HOOKS
        assert f'"{inner}"' in (HOOKS_DIR / name).read_text(encoding="utf-8"), name


def test_session_start_installs_git_hook_on_startup_resume_only(monkeypatch):
    """matcher 를 넓혀도 git 훅 설치는 startup · resume 에서만 한다(배포 누락 알림은 session_start_drift.py)."""
    hook = load_hook("session_start")
    called = []
    monkeypatch.setattr(hook, "_ensure_ledger_rewrite_hook", lambda root: called.append("rewrite"))
    monkeypatch.setattr(hook, "_with_orderkeep", lambda payload, existing: None)
    for source in ("compact", "clear", "fork"):
        monkeypatch.setattr(hook, "read_stdin_json", lambda source=source: {"source": source})
        with pytest.raises(SystemExit):
            hook.main()
    assert called == []
    monkeypatch.setattr(hook, "read_stdin_json", lambda: {"source": "startup"})
    with pytest.raises(SystemExit):
        hook.main()
    assert called == ["rewrite"]


def test_order_gate_mode_is_log():
    gate = json.loads((REPO / "docs" / "harness" / "policy" / "order_gate.json").read_text(encoding="utf-8"))
    assert gate["mode"] == "log"


# ---------------------------------------------------------------- post_bash 차례 · 출력 합치기

def test_post_bash_sync_runs_right_after_process_commit(monkeypatch):
    hook = load_hook("post_bash")
    funcs = [h for _tag, h in hook._HANDLERS]
    assert funcs.index(hook.process_orderkeep) == funcs.index(hook.process_commit) + 1
    assert funcs[-1] is hook.process_push
    names = []
    monkeypatch.setattr(order_hook, "run", lambda name, payload: names.append(name))
    hook.process_orderkeep({"tool_input": {"command": "git commit -m x"}})
    assert names == ["bash_post"]
    # bash_post 안에서는 커밋 옮기기(sync_commits) → 고친 파일 장부 → 운영 올리기 감시
    assert [d for d, _ in order_hook.HOOKS["bash_post"]] == ["edits", "promote_guard"]
    assert order_hook.HOOKS["bash_post"][0][1] is order_hook._bash_post
    src = Path(order_hook.__file__).read_text(encoding="utf-8")
    body = src[src.index("def _bash_post"):src.index("def _bash_fail")]
    assert body.index("_sync(payload)") < body.index('bash_post(payload, synced)')


def _post_bash_run(monkeypatch, capsys, order_out, push_out):
    hook = load_hook("post_bash")
    monkeypatch.setattr(hook, "read_stdin_json", lambda: {"tool_input": {"command": "git push"}})
    monkeypatch.setattr(order_hook, "run", lambda name, payload: order_out)

    def push(payload):
        if push_out is not None:
            hook_utils = sys.modules["shared_utils"]
            hook_utils.write_stdout_json(push_out)

    monkeypatch.setattr(hook, "_HANDLERS", (("commit_ledger", lambda p: None),
                                            ("orderkeep", hook.process_orderkeep), ("post_push_watch", push)))
    with pytest.raises(SystemExit) as ex:
        hook.main()
    assert ex.value.code == 0
    return capsys.readouterr().out


def test_post_bash_ci_gate_output_unchanged_without_order_output(monkeypatch, capsys):
    gate = ctx("[CI-GATE] 지켜봐라", "PostToolUse")
    out = _post_bash_run(monkeypatch, capsys, None, gate)
    assert out == json.dumps(gate, ensure_ascii=False)


def test_post_bash_merges_order_output_into_one_json(monkeypatch, capsys):
    out = _post_bash_run(monkeypatch, capsys, ctx("장부 알림", "PostToolUse"), ctx("[CI-GATE] 지켜봐라", "PostToolUse"))
    merged = json.loads(out)
    assert merged["hookSpecificOutput"]["additionalContext"] == "[CI-GATE] 지켜봐라\n장부 알림"


def test_post_bash_survives_order_hook_import_failure(monkeypatch, capsys):
    gate = ctx("[CI-GATE] 지켜봐라", "PostToolUse")
    hook = load_hook("post_bash")
    monkeypatch.setitem(sys.modules, "order_hook", None)  # import order_hook → ImportError
    monkeypatch.setattr(hook, "read_stdin_json", lambda: {"tool_input": {"command": "git push"}})
    monkeypatch.setattr(hook, "_HANDLERS", (("orderkeep", hook.process_orderkeep),
                                            ("post_push_watch", lambda p: sys.modules["shared_utils"].write_stdout_json(gate))))
    with pytest.raises(SystemExit) as ex:
        hook.main()
    assert ex.value.code == 0
    assert capsys.readouterr().out == json.dumps(gate, ensure_ascii=False)


# ---------------------------------------------------------------- ctx_gate → bg_settle

@pytest.mark.parametrize("env", ["log"], indirect=True)
def test_ctx_gate_task_notification_calls_bg_settle_and_commit_ledger(env, monkeypatch):
    import record_commit_ledger

    from orderkeep import edits
    settled, ledger = [], []

    def fake_settle(tid, sid, commits):
        settled.append((tid, sid))
        commits()
        return []

    monkeypatch.setattr(edits, "bg_settle", fake_settle)
    monkeypatch.setattr(record_commit_ledger, "process", lambda payload: ledger.append(payload))
    hook = load_hook("ctx_gate")
    prompt = ("<task-notification>\n<task-id>b1</task-id>\n<tool-use-id>toolu_bg1</tool-use-id>\n"
              "<status>completed</status>\n</task-notification>")
    monkeypatch.setattr(hook, "read_stdin_json", lambda: fx(env, "prompt", prompt=prompt))
    with pytest.raises(SystemExit) as ex:
        hook.main()
    assert ex.value.code == 0
    assert settled == [("toolu_bg1", SID)]
    assert len(ledger) == 1


@pytest.mark.parametrize("env", ["log"], indirect=True)
def test_bash_fail_calls_commit_ledger_once(env, monkeypatch):
    import record_commit_ledger

    from orderkeep import edits
    ledger = []
    monkeypatch.setattr(edits, "bash_fail", lambda payload, commits: commits() and None)
    monkeypatch.setattr(record_commit_ledger, "process", lambda payload: ledger.append(payload))
    order_hook.run("bash_fail", fx(env, "bash", hook_event_name="PostToolUseFailure", error="Exit code 3"))
    assert len(ledger) == 1


def test_ctx_gate_existing_reminder_kept_when_order_silent_or_broken(monkeypatch, capsys):
    reminder = ctx("[CTX-GATE] 정리", "UserPromptSubmit")
    for broken in (False, True):
        hook = load_hook("ctx_gate")
        monkeypatch.setattr(hook, "read_stdin_json", lambda: {"session_id": "s", "prompt": "x"})
        monkeypatch.setattr(hook, "_process", lambda payload, emit=None: emit(reminder))
        if broken:
            monkeypatch.setitem(sys.modules, "order_hook", None)
        else:
            monkeypatch.setattr(order_hook, "run", lambda name, payload: None)
        with pytest.raises(SystemExit):
            hook.main()
        assert capsys.readouterr().out == json.dumps(reminder, ensure_ascii=False)


# ---------------------------------------------------------------- guard_shell: 기존 판정이 먼저

def _guard(monkeypatch, capsys, existing, order_out=None, broken=False):
    # 부르기마다 따로 바꿔 끼운다 — monkeypatch.undo() 는 conftest 가 넣은 임시 장부 경로까지 풀어 버린다.
    with pytest.MonkeyPatch.context() as mp:
        hook = load_hook("guard_shell")
        mp.setattr(hook, "read_stdin_json", lambda: {"session_id": "s", "tool_input": {"command": "rm -rf x"}})
        mp.setattr(hook, "_decide", lambda payload, command: existing)
        if broken:
            mp.setitem(sys.modules, "order_hook", None)
        else:
            mp.setattr(order_hook, "run", lambda name, payload: order_out)
        hook.main()
    out = capsys.readouterr().out
    return json.loads(out) if out else None


def test_guard_shell_existing_deny_stays_and_output_unchanged(monkeypatch, capsys):
    deny = decision("deny")
    assert _guard(monkeypatch, capsys, deny) == deny
    assert _guard(monkeypatch, capsys, deny, broken=True) == deny
    merged = _guard(monkeypatch, capsys, deny, ctx("장부 알림"))
    assert merged["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert merged["hookSpecificOutput"]["additionalContext"] == "장부 알림"


def test_guard_shell_existing_ask_not_loosened_but_order_deny_wins(monkeypatch, capsys):
    ask = decision("ask")
    kept = _guard(monkeypatch, capsys, ask, decision("allow", "장치"))
    assert kept["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert _guard(monkeypatch, capsys, ask, decision("deny", "장치 막음"))["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert _guard(monkeypatch, capsys, None, None) is None  # 통과는 무출력 그대로


def test_guard_shell_classifier_crash_still_asks_and_runs_order(monkeypatch, capsys):
    def boom(payload, command):
        raise RuntimeError("판정 고장")
    hook = load_hook("guard_shell")
    monkeypatch.setattr(hook, "read_stdin_json", lambda: {"session_id": "s", "tool_input": {"command": "ls"}})
    monkeypatch.setattr(hook, "_decide", boom)
    names = []
    monkeypatch.setattr(order_hook, "run", lambda name, payload: names.append(name))
    hook.main()
    out = json.loads(capsys.readouterr().out)
    assert out["hookSpecificOutput"]["permissionDecision"] == "ask"
    assert names == ["bash_pre"]


def test_session_start_merges_and_survives_import_failure(monkeypatch, capsys):
    for broken in (False, True):
        with pytest.MonkeyPatch.context() as mp:  # undo() 는 conftest 의 임시 장부 경로까지 푼다
            hook = load_hook("session_start")
            mp.setattr(hook, "read_stdin_json", lambda: {"session_id": "s", "source": "compact"})
            if broken:
                mp.setitem(sys.modules, "order_hook", None)
            else:
                mp.setattr(order_hook, "run", lambda name, payload: ctx("원문 다시", "SessionStart"))
            with pytest.raises(SystemExit) as ex:
                hook.main()
        assert ex.value.code == 0
        out = capsys.readouterr().out
        assert out == ("" if broken else json.dumps(ctx("원문 다시", "SessionStart"), ensure_ascii=False))


# ---------------------------------------------------------------- 실제 프로세스로 잰 시간

def _payload_for(env, script: str, arg: str | None) -> dict:
    post = {"hook_event_name": "PostToolUse"}
    name = arg or INNER.get(Path(script).name, "session_start")  # session_start_drift.py 도 compact 로 잰다(기다리지 않는 훅)
    table = {
        "prompt": ("prompt", {}),
        "session_start": ("session_start", {"source": "compact"}),  # startup 의 배포 누락 확인(네트워크)은 session_start_drift.py(기다리지 않는 훅)
        "pre_compact": ("compact", {}),
        "bash_pre": ("bash", {}),
        "bash_post": ("bash", {**post, "tool_response": {"stdout": "hi", "stderr": "", "interrupted": False}}),
        "bash_fail": ("bash", {"hook_event_name": "PostToolUseFailure", "error": "Exit code 3"}),
        "edit_pre": ("edit", {}),
        "edit_post": ("edit", {**post, "tool_response": {"success": True}}),
        "sub_start": ("agent_start", {}),
        "brief": ("agent", {}),
        "judge": ("agent", {**post, "tool_response": {"status": "completed", "content": []}}),
        "judge_stop": ("agent_start", {"hook_event_name": "SubagentStop", "agent_type": "mockup-judge",
                                       "last_assistant_message": "판정 보고", "stop_hook_active": False}),
        "ask_pre": ("ask", {}),
        "ask_post": ("ask", {**post, "tool_response": {"answers": {}}}),
        "turn_end": ("stop", {}),
    }
    fixture, over = table[name]
    return fx(env, fixture, **over)


def _median_run(env, script: str, arg: str | None, times: int) -> float:
    argv = [sys.executable, str(REPO / script), *([arg] if arg else [])]
    data = json.dumps(_payload_for(env, script, arg), ensure_ascii=False).encode("utf-8")
    spent = []
    for _ in range(times):
        start = time.perf_counter()
        done = subprocess.run(argv, input=data, cwd=env.repo, capture_output=True, timeout=30)
        spent.append(time.perf_counter() - start)
        assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return statistics.median(spent)


def _limit() -> float:
    """한도(초). PC 가 바쁘면 빈 python 을 켜는 데만도 오래 걸리므로 그 시간의 네 배까지 봐준다. 한가하면 LIMIT_S 그대로다."""
    spent = []
    for _ in range(9):
        start = time.perf_counter()
        subprocess.run([sys.executable, "-c", "import json"], capture_output=True, timeout=30, check=True)
        spent.append(time.perf_counter() - start)
    print(f"\n빈 python 가운데값(초): {statistics.median(spent):.3f}")
    return max(LIMIT_S, 4 * statistics.median(spent))


@pytest.mark.parametrize("env", ["log"], indirect=True)
def test_each_hook_median_under_limit_without_card(env):
    seen = set()
    medians = {}
    for _event, _matcher, script, arg in registered():
        if (script, arg) in seen:
            continue
        seen.add((script, arg))
        medians[f"{Path(script).name} {arg or ''}".strip()] = _median_run(env, script, arg, 5)
    print("\n카드 없는 창 가운데값(초):", {k: round(v, 3) for k, v in medians.items()})
    limit = _limit()
    assert all(v < limit for v in medians.values()), (limit, medians)


@pytest.mark.parametrize("env", ["log"], indirect=True)
def test_bash_pre_and_edit_pre_median_under_limit_with_big_card(env):
    big_card(env)
    bash = _median_run(env, ".claude/hooks/guard_shell.py", None, 20)
    edit = _median_run(env, ".claude/hooks/order_hook.py", "edit_pre", 20)
    print(f"\n큰 일 카드 창 가운데값(초): guard_shell {bash:.3f} · edit_pre {edit:.3f}")
    limit = _limit()
    assert bash < limit and edit < limit, (limit, bash, edit)


# ---------------------------------------------------------------- U20 검토 결함 1~3

def _guard_steps(monkeypatch, capsys, existing, step):
    # monkeypatch.undo() 를 쓰면 conftest 의 FOMS_ORDER_TASKS_ROOT 까지 풀려 실제 장부 폴더에 쓴다.
    with pytest.MonkeyPatch.context() as mp:
        hook = load_hook("guard_shell")
        mp.setattr(hook, "read_stdin_json", lambda: {"session_id": "s", "tool_input": {"command": "git reset --hard HEAD~1"}})
        mp.setattr(hook, "_decide", lambda payload, command: existing)
        mp.setitem(order_hook.HOOKS, "bash_pre", (("edits", step),))
        hook.main()
    return capsys.readouterr().out


def test_internal_record_keys_never_leak_into_hook_output(monkeypatch, capsys):
    """장치가 돌려준 앞 기록 · 장부 줄은 훅 출력에 섞이지 않는다(결함 1)."""
    record = {"t": "2026-12-12", "card": "w-1", "command": "git reset", "cwd": ".", "files": [], "n": 3, "p": "ab"}
    ask = decision("ask")
    out = _guard_steps(monkeypatch, capsys, ask, lambda payload: record)
    assert out.strip() == json.dumps(ask, ensure_ascii=False)
    assert _guard_steps(monkeypatch, capsys, None, lambda payload: record) == ""
    assert order_hook.merge([record]) is None
    assert set(order_hook.merge([{"n": 1, **ctx("알림")}])) == {"hookSpecificOutput"}


@pytest.mark.parametrize("exc", [SystemExit(3), KeyboardInterrupt()])
def test_device_system_exit_does_not_drop_existing_deny(monkeypatch, capsys, exc):
    """장치가 SystemExit · KeyboardInterrupt 를 내도 기존 막음은 그대로 나간다(결함 2)."""
    def boom(payload):
        raise exc
    deny = decision("deny")
    out = _guard_steps(monkeypatch, capsys, deny, boom)
    assert out.strip() == json.dumps(deny, ensure_ascii=False)


def test_ledger_lock_wait_is_bounded(monkeypatch, tmp_path):
    """장부 잠금을 남이 쥐고 있으면 끝없이 기다리지 않고 TimeoutError 로 끝난다(결함 3)."""
    import order_ledger as ol
    monkeypatch.setattr(ol, "LOCK_WAIT_SEC", 0.3)
    target = tmp_path / "x.jsonl"
    with ol._Lock(target):
        start = time.monotonic()
        with pytest.raises(TimeoutError):
            with ol._Lock(target):
                pass
        assert time.monotonic() - start < 2
    with ol._Lock(target):  # 놓은 뒤에는 다시 잡힌다
        pass


def test_missing_order_hook_file_exits_zero_through_registered_command(tmp_path):
    """옛 checkout 처럼 order_hook.py 가 없어도 등록된 명령은 끝 코드 0 — Edit 를 막거나 Stop 을 되풀이시키지 않는다."""
    data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    cmd = next(h["command"] for e in data["hooks"]["Stop"] for h in e["hooks"] if "order_hook.py" in h["command"])
    bash = "bash"
    r = subprocess.run([bash, "-c", cmd], input="{}", capture_output=True, text=True,
                       env={**__import__("os").environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}, timeout=30)
    assert r.returncode == 0, r.stderr
    bare = cmd.removesuffix(" || true")
    r2 = subprocess.run([bash, "-c", bare], input="{}", capture_output=True, text=True,
                        env={**__import__("os").environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}, timeout=30)
    assert r2.returncode == 2  # 음성 대조: 붙이지 않으면 끝 코드 2
