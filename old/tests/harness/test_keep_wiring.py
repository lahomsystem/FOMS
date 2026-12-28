"""'지시 지키기' 장치가 훅에 제대로 걸려 있는지 본다(설계서 docs/specs/2026-12-22-keep-rebuild_SPEC.md).

- `.claude/settings.json` 의 훅 여덟 개, 배분기(`order_hook.py`)의 이름표가 서로 맞는지.
- 장치가 깨져도 훅은 끝 코드 0 으로 끝나고, 기존 훅의 출력과 막음이 그대로 남는지.
- 등록된 명령을 실제 프로세스로 돌려 말씀이 적히고, 압축 뒤에 다시 들어오고, 판정 결과가 남는지.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from keep_support import (  # noqa: F401 — env 는 시험 준비물
    AGENT, REPO, SID, env, given, judge_run, keep, merge_note, ol, rows, words,
)

import hook_timing
import order_hook

SETTINGS = REPO / ".claude" / "settings.json"
HOOKS_DIR = ".claude/hooks/"
LIMIT_S = 0.3
_CMD = re.compile(r'^python "\$\{CLAUDE_PROJECT_DIR\}/(\.claude/hooks/[a-z_]+\.py)"(?: ([a-z_]+))?( \|\| true)?$')
# (사건, matcher, 파일, 배분기에 넘기는 이름)
TABLE = [
    ("SessionStart", "startup|resume|compact|clear|fork", "session_start.py", None),
    ("SessionStart", "startup|resume", "session_start_drift.py", None),
    ("UserPromptSubmit", "", "ctx_gate.py", None),
    ("PreToolUse", "Bash", "guard_shell.py", None),
    ("PostToolUse", "Bash", "post_bash.py", None),
    ("PostToolUse", "AskUserQuestion", "order_hook.py", "ask_post"),
    ("SubagentStart", "fixer|mockup-judge", "order_hook.py", "sub_start"),
    ("SubagentStop", "mockup-judge", "order_hook.py", "judge_stop"),
]
INNER = {"ctx_gate.py": "prompt", "session_start.py": "session_start", "post_bash.py": "bash_post"}  # 안에서 배분기를 부르는 훅
GONE = ("pre_compact", "bash_pre", "bash_fail", "edit_pre", "edit_post", "brief", "judge", "ask_pre", "turn_end")


def registered() -> list[tuple[str, str, str, str | None]]:
    found = []
    for event, entries in json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"].items():
        for entry in entries:
            for hook in entry["hooks"]:
                m = _CMD.match(hook["command"])
                assert m, hook["command"]
                assert bool(m.group(3)) == m.group(1).endswith("order_hook.py"), hook["command"]
                found.append((event, entry.get("matcher", ""), m.group(1).removeprefix(HOOKS_DIR), m.group(2)))
    return found


def load(name: str):
    """훅 파일을 새 모듈로 불러온다."""
    spec = importlib.util.spec_from_file_location(f"wiring_{name}_{time.perf_counter_ns()}", REPO / HOOKS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def note(text: str, event: str = "PreToolUse", message: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
    return {**out, "systemMessage": message} if message else out


def decided(kind: str, reason: str = "기존 판정", context: str = "") -> dict[str, Any]:
    spec = {"hookEventName": "PreToolUse", "permissionDecision": kind, "permissionDecisionReason": reason}
    return {"hookSpecificOutput": {**spec, "additionalContext": context} if context else spec}


def error_rows() -> list[dict[str, Any]]:
    path = ol.tasks_root() / "_log" / "hook_errors.jsonl"
    return ol.read(path) if path.is_file() else []


def boom(exc: BaseException):
    def step(payload: Any) -> None:
        raise exc
    return step


def run_script(script: str, arg: str | None, payload: Any, cwd: Path) -> str:
    """등록된 훅을 실제 프로세스로 돌린다. 끝 코드 0 을 확인하고 찍은 글을 낸다."""
    data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    argv = [sys.executable, str(REPO / HOOKS_DIR / script), *([arg] if arg else [])]
    done = subprocess.run(argv, input=data, cwd=cwd, capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return done.stdout.decode("utf-8").strip()


# ---------------------------------------------------------------- 걸이

def test_the_hooks_are_the_eight_of_the_design():
    assert sorted(registered(), key=str) == sorted(TABLE, key=str)


def test_every_name_of_the_dispatcher_is_called_from_somewhere():
    named = {arg for *_, arg in TABLE if arg} | set(INNER.values())
    assert named == set(order_hook.HOOKS)
    for script, name in INNER.items():
        text = (REPO / HOOKS_DIR / script).read_text(encoding="utf-8")
        assert f'order_hook.attach("{name}"' in text or f'order_hook.run("{name}"' in text
    for name, steps in order_hook.HOOKS.items():
        assert steps, name


def test_each_name_calls_its_functions_in_order(env, monkeypatch):
    want = {"prompt": ["record_prompt"], "session_start": ["inject", "start_context"], "bash_post": ["note"],
            "ask_post": ["record_answer"], "sub_start": ["inject", "start_context"], "judge_stop": ["finish"]}
    assert set(want) == set(order_hook.HOOKS)
    called: list[str] = []
    for module, names in ((words, ("record_prompt", "record_answer", "inject")), (judge_run, ("start_context", "finish")),
                          (merge_note, ("note",))):
        for name in names:
            monkeypatch.setattr(module, name, lambda payload, _name=name: called.append(_name))
    for name, functions in want.items():
        called.clear()
        order_hook.run(name, {"session_id": SID, "tool_input": {"command": "gh pr merge 12"}})
        assert called == functions, name


def test_a_command_that_is_no_merge_does_not_reach_the_merge_note(env, monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(merge_note, "note", lambda payload: seen.append(payload["tool_input"]["command"]))
    for command, out in (("git push", "ok"), ("git merge x", "ok"), ("gh pr view 3", "OPEN"), ("gh pr view 3", "MERGED"),
                         ("cat out.txt", "MERGED"), ("gh pr merge 3", "")):
        order_hook.run("bash_post", {"session_id": SID, "tool_input": {"command": command}, "tool_response": {"stdout": out}})
    assert seen == ["gh pr view 3", "cat out.txt", "gh pr merge 3"]


def test_a_missing_dispatcher_does_not_stop_the_work(tmp_path):
    """옛 폴더처럼 `order_hook.py` 가 없어도 등록된 명령은 끝 코드 0 이다. 2 로 끝나면 일이 막힌다."""
    data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    cmd = next(h["command"] for e in data["hooks"]["SubagentStop"] for h in e["hooks"])
    codes = [subprocess.run(["bash", "-c", text], input=b"{}", capture_output=True, timeout=30,
                            env={**os.environ, "CLAUDE_PROJECT_DIR": tmp_path.as_posix()}).returncode
             for text in (cmd, cmd.removesuffix(" || true"))]
    assert codes == [0, 2]  # 둘째는 음성 대조


def test_the_dispatcher_loads_nothing_heavy():
    heavy = ("tempfile", "argparse", "dataclasses", "_hashlib", "subprocess", "keep", "order_ledger_keep")
    code = (f"import sys\nsys.path.insert(0, {str(REPO / '.claude' / 'hooks')!r})\nimport order_hook\n"
            f"print(','.join(name for name in {heavy!r} if name in sys.modules))\n")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, encoding="utf-8", timeout=60)
    assert (done.returncode, done.stdout.strip(), done.stderr) == (0, "", "")


# ---------------------------------------------------------------- 고장

@pytest.mark.parametrize("exc", [RuntimeError("장치가 깨졌다"), SystemExit(3), KeyboardInterrupt()], ids=lambda e: type(e).__name__)
def test_a_broken_device_is_logged_and_the_next_one_runs(env, monkeypatch, exc):
    monkeypatch.setitem(order_hook.HOOKS, "sub_start", (("words", boom(exc)), ("judge", lambda p: note("둘째 장치"))))
    assert order_hook.run("sub_start", {"session_id": SID}) == note("둘째 장치")
    logged = error_rows()
    assert [(r["device"], r["session"]) for r in logged] == [("words", SID)]
    assert type(exc).__name__ in logged[0]["err"]


def test_even_the_error_log_may_fail(env, monkeypatch):
    monkeypatch.setattr(ol, "log_error", lambda *a, **k: (_ for _ in ()).throw(OSError("디스크")))
    monkeypatch.setitem(order_hook.HOOKS, "judge_stop", (("judge", boom(RuntimeError("x"))),))
    assert order_hook.run("judge_stop", {"session_id": SID}) is None


def test_main_ends_with_zero_when_a_device_breaks(env, monkeypatch, capsysbinary):
    monkeypatch.setitem(order_hook.HOOKS, "judge_stop", (("judge", boom(ValueError("고장"))),))
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps({"session_id": SID}).encode()), encoding="utf-8"))
    assert order_hook.main(["judge_stop"]) == 0
    assert capsysbinary.readouterr().out == b""
    assert len(error_rows()) == 1


@pytest.mark.parametrize("name", GONE)
def test_a_name_that_is_gone_ends_quietly(env, name, monkeypatch, capsysbinary):
    """옛 설정으로 열려 있는 창은 없어진 이름을 계속 부른다."""
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b'{"session_id": "x"}'), encoding="utf-8"))
    assert order_hook.main([name]) == 0
    assert capsysbinary.readouterr().out == b""
    assert not env.root.exists()


def test_odd_input_ends_with_zero(env):
    for name, data in (("turn_end", b"{}"), ("nope", b"{}"), ("judge_stop", b"not json"), ("judge_stop", b""), ("sub_start", b"[1]")):
        assert run_script("order_hook.py", name, data, env.main) == ""
    assert run_script("order_hook.py", None, b"", env.main) == ""


# ---------------------------------------------------------------- 합치기

def test_a_deny_wins_and_texts_are_joined():
    out = order_hook.merge([note("첫 알림", message="화면 글 하나"), decided("deny", "막습니다", "까닭"),
                            decided("deny", "막습니다"), decided("deny", "둘째 까닭"), note("셋째 알림", message="화면 글 둘")])
    assert out == {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                          "permissionDecisionReason": "막습니다\n둘째 까닭",
                                          "additionalContext": "첫 알림\n까닭\n셋째 알림"},
                   "systemMessage": "화면 글 하나\n화면 글 둘"}


def test_an_ask_is_not_loosened():
    assert order_hook.merge([decided("ask"), decided("allow")]) == decided("ask")
    assert "permissionDecision" not in order_hook.merge([note("알림")])["hookSpecificOutput"]


def test_nothing_and_plain_text():
    assert order_hook.merge([None, {}, ""]) is None
    assert order_hook.merge(["앞 글", None, "뒷 글"]) == "앞 글\n뒷 글"


def test_what_is_no_hook_output_stays_inside():
    inner = {"n": 3, "command": "git reset", "files": []}
    assert order_hook.merge([inner]) is None
    assert order_hook.merge([{**inner, **note("알림")}]) == note("알림")


def test_emit_writes_utf8(capsysbinary):
    order_hook.emit(note("한글 알림"))
    order_hook.emit(None)
    assert json.loads(capsysbinary.readouterr().out.decode("utf-8")) == note("한글 알림")


# ---------------------------------------------------------------- 이미 있던 훅

def call(monkeypatch, capsys, name: str, payload: dict[str, Any], broken: bool, changes: dict[str, Any], step=None) -> str:
    """훅 `name` 의 main 을 부른다. `broken` 이면 배분기를 불러오지 못한다."""
    with pytest.MonkeyPatch.context() as mp:  # undo() 는 임시 장부 경로까지 풀어 버린다
        hook = load(name)
        mp.setattr(hook, "read_stdin_json", lambda: payload)
        for key, value in changes.items():
            mp.setattr(hook, key, value(hook) if key == "_HANDLERS" else value)
        if broken:
            mp.setitem(sys.modules, "order_hook", None)
        else:
            mp.setattr(order_hook, "run", step or (lambda name, payload: None))
        try:
            hook.main()
        except SystemExit as ex:
            assert ex.code == 0
    return capsys.readouterr().out


@pytest.mark.parametrize("broken", [False, True])
def test_the_context_reminder_stays(env, monkeypatch, capsys, broken):
    reminder = note("[CTX-GATE] 정리", "UserPromptSubmit")
    out = call(monkeypatch, capsys, "ctx_gate", {"session_id": "s", "prompt": "x"}, broken,
               {"_process": lambda payload, emit=None: emit(reminder)})
    assert out == json.dumps(reminder, ensure_ascii=False)


@pytest.mark.parametrize("broken", [False, True])
def test_the_ci_gate_stays(env, monkeypatch, capsys, broken):
    gate = note("[CI-GATE] 지켜봐라", "PostToolUse")

    def handlers(hook):
        return (("orderkeep", hook.process_orderkeep), ("post_push_watch", lambda p: sys.modules["shared_utils"].write_stdout_json(gate)))
    payload = {"session_id": "s", "tool_input": {"command": "git push"}}
    assert call(monkeypatch, capsys, "post_bash", payload, broken, {"_HANDLERS": handlers}) == json.dumps(gate, ensure_ascii=False)
    if not broken:
        both = call(monkeypatch, capsys, "post_bash", payload, False, {"_HANDLERS": handlers}, lambda name, payload: note("병합 글", "PostToolUse"))
        assert json.loads(both) == note("[CI-GATE] 지켜봐라\n병합 글", "PostToolUse")


@pytest.mark.parametrize("broken", [False, True])
def test_a_session_opens_without_the_device(env, monkeypatch, capsys, broken):
    words_back = note("말씀", "SessionStart")
    out = call(monkeypatch, capsys, "session_start", {"session_id": "s", "source": "compact"}, broken, {}, lambda name, payload: words_back)
    assert out == ("" if broken else json.dumps(words_back, ensure_ascii=False))


@pytest.mark.parametrize("kind", ["deny", "ask", None])
def test_the_shell_guard_does_not_need_the_device(env, monkeypatch, capsys, kind):
    """명령 앞 훅은 배분기를 부르지 않는다. 판정이 깨지면 물어본다."""
    want = decided(kind) if kind else None
    payload = {"session_id": SID, "tool_input": {"command": "rm -rf x"}}
    out = call(monkeypatch, capsys, "guard_shell", payload, True, {"_decide": lambda payload, command: want})
    assert (json.loads(out) if out else None) == want
    assert [r["hook"] for r in hook_timing.read(env.root / "_log")] == ["bash_pre"]


def test_the_shell_guard_asks_when_it_cannot_judge(env, monkeypatch, capsys):
    def broken(payload, command):
        raise RuntimeError("판정 고장")
    out = call(monkeypatch, capsys, "guard_shell", {"session_id": SID, "tool_input": {"command": "ls"}}, False, {"_decide": broken})
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "ask"


# ---------------------------------------------------------------- 하루 한 번 정리 · 걸린 시간

def test_old_ledgers_are_cleared_once_a_day_at_startup(env, monkeypatch):
    import order_ledger_keep
    pruned: list[int] = []
    monkeypatch.setattr(order_ledger_keep, "prune", lambda days: pruned.append(days))
    for source in ("resume", "compact", "startup", "startup"):
        order_hook.run("session_start", {"session_id": SID, "source": source, "hook_event_name": "SessionStart"})
    assert pruned == [order_hook.PRUNE_DAYS]
    assert error_rows() == []


def test_time_is_noted_for_each_event(env, monkeypatch):
    monkeypatch.setitem(order_hook.HOOKS, "bash_post", (("merge", lambda p: None),))
    for command in ("git commit -F m.txt && git push", "ls"):
        order_hook.run("bash_post", {"session_id": SID, "tool_input": {"command": command}})
    order_hook.run("judge_stop", {"session_id": SID, "agent_type": "fixer"})
    got = hook_timing.read(env.root / "_log")
    assert [(r["hook"], r.get("git"), r.get("verbs"), r["session"]) for r in got] == [
        ("bash_post", True, ["commit", "push"], SID), ("bash_post", False, None, SID), ("judge_stop", None, None, SID)]
    assert all(r["ms"] >= r["run_ms"] >= 0 for r in got)


def test_a_time_that_cannot_be_written_breaks_nothing(env, monkeypatch):
    env.root.mkdir()
    (env.root / "_log").write_text("폴더 자리에 파일", encoding="utf-8")
    monkeypatch.setitem(order_hook.HOOKS, "sub_start", (("words", lambda p: note("알림")),))
    assert order_hook.run("sub_start", {"session_id": SID}) == note("알림")


# ---------------------------------------------------------------- 실제 프로세스

@pytest.fixture
def repo_env(env):
    """실제 프로세스는 지금 폴더의 저장소에서 커밋을 찾는다. 메인 폴더를 빈 저장소로 만든다."""
    subprocess.run(["git", "init", "-q", str(env.main)], check=True, capture_output=True, timeout=30)
    return env


def payload_for(script: str, arg: str | None) -> dict[str, Any]:
    if script.startswith("session_start"):  # 새로 열 때의 배포 확인(네트워크)은 돌리지 않는다
        return given("compact_main")
    return {"ctx_gate.py": lambda: given("prompt_owner", prompt="단추를 남색으로 바꿔 주세요"),
            "guard_shell.py": lambda: given("edit_bash_post", hook_event_name="PreToolUse", tool_input={"command": "python -c pass"}),
            "post_bash.py": lambda: given("edit_bash_post", tool_input={"command": "python -c pass"}),
            "ask_post": lambda: given("prompt_ask_post_picked"),
            "sub_start": lambda: given("agent_start", agent_type="mockup-judge"),
            "judge_stop": lambda: given("judge_stop_items")}[arg or script]()


def test_words_go_through_the_real_hooks(repo_env):
    """말씀을 적고 → 압축 뒤에 다시 넣고 → 일꾼에게 넣고 → 판정 결과를 남기는 길을 등록된 명령 그대로 돈다."""
    order = ("ctx_gate.py", None), ("order_hook.py", "ask_post"), ("session_start.py", None), ("order_hook.py", "sub_start"), \
        ("order_hook.py", "judge_stop")
    out = {arg or script: run_script(script, arg, payload_for(script, arg), repo_env.main) for script, arg in order}
    assert out["ctx_gate.py"] == "" and out["judge_stop"] == ""
    assert [r["k"] for r in rows()] == ["prompt", "answer"]
    for name, event in (("session_start.py", "SessionStart"), ("sub_start", "SubagentStart")):
        spec = json.loads(out[name])["hookSpecificOutput"]
        assert spec["hookEventName"] == event
        assert "단추를 남색으로 바꿔 주세요" in spec["additionalContext"] and "줄여서 하기" in spec["additionalContext"]
    fixer = run_script("order_hook.py", "sub_start", given("agent_start"), repo_env.main)
    assert "단추를 남색으로 바꿔 주세요" in json.loads(fixer)["hookSpecificOutput"]["additionalContext"]
    assert [(r["k"], r["agent"]) for r in keep.read_lines(judge_run.judge_file(SID))] == [("start", AGENT), ("end", AGENT)]
    assert error_rows() == []


def test_switched_off_only_the_words_are_kept(repo_env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    for script, arg in (("ctx_gate.py", None), ("session_start.py", None), ("order_hook.py", "sub_start"), ("order_hook.py", "judge_stop")):
        assert run_script(script, arg, payload_for(script, arg), repo_env.main) == ""
    assert [r["k"] for r in rows()] == ["prompt"]
    assert not judge_run.judge_file(SID).exists()


def test_each_hook_ends_within_the_limit(repo_env):
    """훅마다 가장 빠른 값이 0.3초 안. 느린 컴퓨터에서는 빈 파이썬이 뜨는 시간의 네 배까지 봐준다.

    다른 일로 바쁜 순간은 훅 탓이 아니므로, 넘은 훅만 여덟 번까지 다시 재서 가장 빠른 값으로 본다."""
    def spent(run) -> float:
        began = time.perf_counter()
        run()
        return time.perf_counter() - began

    empty, took = float("inf"), {(script, arg): float("inf") for *_, script, arg in TABLE}
    for _ in range(8):
        empty = min(empty, spent(lambda: subprocess.run([sys.executable, "-c", "import json"], check=True, timeout=30)))
        limit = max(LIMIT_S, 4 * empty)
        for script, arg in [key for key, value in took.items() if value >= limit]:
            took[script, arg] = min(took[script, arg], spent(lambda: run_script(script, arg, payload_for(script, arg), repo_env.main)))
        if all(value < limit for value in took.values()):
            break
    print({arg or script: round(value, 3) for (script, arg), value in took.items()}, round(limit, 3))
    assert all(value < limit for value in took.values()), (limit, took)
