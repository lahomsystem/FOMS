"""일 지키기 훅 배분기(설계서 [W] · §3.1-5 · §3.1-7, U19).

훅 이름 하나를 받아 그 훅에 걸린 장치 함수들(`.claude/hooks/orderkeep/*.py`)을 차례로 부르고,
나온 출력을 하나로 합쳐 낸다.

- `run(이름, payload)` — 장치 함수를 차례로 부르고 합친 출력을 돌려준다. 장치가 예외를 내도 훅은 죽지 않고
  `hook_errors.jsonl` 에 한 줄(창 번호 · 장치 이름 · 오류)을 적고 다음 장치로 간다(§3.1-5).
- `merge(출력들)` — 막는 결정(`deny`)이 하나라도 있으면 막고, `additionalContext` 와 `systemMessage` 는
  줄바꿈으로 이어 붙인다.
- 명령줄 — `python .claude/hooks/order_hook.py <이름>` 은 stdin 의 훅 입력을 읽어 합친 출력을 stdout 에 낸다.
  이미 있는 훅(`ctx_gate.py` · `session_start.py` · `guard_shell.py` · `post_bash.py`)은 안에서 `attach`(= `run` 뒤 기존 출력과 합치기)를 부른다.

켜는 방식이 `off` 이면 아무것도 하지 않고 출력도 없다. 끝 코드는 늘 0 이다.
장치를 돌린 사건은 걸린 시간을 `tasks/_log/hook_ms.log` 에 한 줄 남긴다(`hook_timing.py`, §3.1-6 · §9.2).
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

_HOOKS = Path(__file__).resolve().parent
_HARNESS = _HOOKS.parents[1] / "tools" / "harness"
for _p in (str(_HOOKS), str(_HARNESS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

#: 읽기 명령 빠른 길(`bash_fast.early`)이 읽어 둔 훅 입력. 명령줄 `bash_fail` 로 돌 때만 찬다.
_EARLY: dict[str, Any] | None = None
if __name__ == "__main__" and sys.argv[1:2] == ["bash_fail"]:
    try:
        import bash_fast  # noqa: E402

        _EARLY = bash_fast.early("bash_fail")
        if _EARLY is None:  # 읽기 명령(grep 이 못 찾아 끝 코드 1 등) — 시간만 적고 끝(2026-12-15 사장님 결정)
            sys.exit(0)
    except Exception:  # noqa: BLE001 — 빠른 길이 깨지면 예전 길로
        pass

import hook_timing  # noqa: E402
import order_ledger as ol  # noqa: E402

Step = tuple[str, Callable[[dict[str, Any]], Any]]
PRUNE_DAYS = 60


def _mod(name: str) -> Any:
    return importlib.import_module(f"orderkeep.{name}")


def _log_fail(device: str, exc: BaseException, sid: Any) -> None:
    """장치 고장을 `hook_errors.jsonl` 에 적는다. 적기마저 안 되면 훅 로그에 남기고 넘어간다."""
    try:
        ol.log_error(device, f"{type(exc).__name__}: {exc}"[:300], str(sid) if sid else None)
    except Exception as inner:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다
        try:
            from shared_utils import hook_log  # type: ignore[import-not-found]
            hook_log(f"order_hook {device} 고장 기록 실패: {type(inner).__name__}", tag="order_hook")
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------- 장치 한 줄씩(필요할 때만 불러온다)

def _handle_of(module: str) -> Callable[[dict[str, Any]], Any]:
    def call(payload: dict[str, Any]) -> Any:
        return _mod(module).handle(payload)
    return call


def _call_of(module: str, func: str) -> Callable[[dict[str, Any]], Any]:
    def call(payload: dict[str, Any]) -> Any:
        return getattr(_mod(module), func)(payload)
    return call


def _sync(payload: dict[str, Any]) -> list[dict] | None:
    """명령 글에 `git` 이 들었을 때만 이번 Bash 가 만든 커밋을 옮긴다(`order_commits.sync_commits`)."""
    command = str((payload.get("tool_input") or {}).get("command", "")).lower()
    if "git" not in command:
        return None
    root = _mod("edits").project_root(payload)
    sid = payload.get("session_id")
    if root is None or not sid:
        return None
    import order_commits  # type: ignore[import-not-found]
    return order_commits.sync_commits(root, sid, budget_sec=order_commits.HOOK_BUDGET_SEC)


def _commits(payload: dict[str, Any]) -> list[dict] | None:
    """실패한 Bash · 뒤에서 돈 Bash 가 남긴 커밋을 원장에 올리고 옮긴다([W] 아래 둘째 글)."""
    from record_commit_ledger import process  # type: ignore[import-not-found]
    process(payload)
    return _sync(payload)


def _bash_post(payload: dict[str, Any]) -> Any:
    try:
        synced = _sync(payload)
    except Exception as exc:  # noqa: BLE001 — 커밋 옮기기가 깨져도 고친 파일 장부는 적는다
        _log_fail("order_commits", exc, payload.get("session_id"))
        synced = None
    try:
        return _mod("edits").bash_post(payload, synced)
    finally:
        _join("bash_post", payload, after=True)  # 올리기 명령이면 이번 명령 몫까지 합류한 뒤 올리기 문이 본다


def _bash_fail(payload: dict[str, Any]) -> Any:
    return _mod("edits").bash_fail(payload, lambda: _commits(payload))


def _bg_settle(payload: dict[str, Any]) -> Any:
    """`<task-notification>` 글이면 그 안의 `<tool-use-id>` 마다 남겨 둔 앞 기록과 다시 견준다."""
    edits = _mod("edits")
    sid = payload.get("session_id")
    for tid in edits.notified_tool_use_ids(str(payload.get("prompt") or "")):
        edits.bg_settle(tid, sid, lambda p=None: _commits(p or payload))
    return None


def _bg_sweep(payload: dict[str, Any]) -> Any:
    """일꾼이 뒤로 보낸 명령의 끝 알림은 프롬프트로 오지 않는다. 대화 기록에서 주워 앞 기록과 견준다."""
    tp = payload.get("transcript_path")
    if not tp:
        return None
    _mod("edits_bash").bg_sweep(payload.get("session_id"), tp, lambda p=None: _commits(p or payload))
    return None


def _daily_prune(payload: dict[str, Any]) -> Any:
    """새로 시작할 때 하루에 한 번만 오래된 장부를 정리한다."""
    if payload.get("source") != "startup":
        return None
    stamp = ol.tasks_root() / "_log" / "prune.stamp"
    today = datetime.now().date().isoformat()
    if stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == today:
        return None
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(today, encoding="utf-8")
    hook_timing.prune(stamp.parent, PRUNE_DAYS)
    import order_ledger_checks as chk  # type: ignore[import-not-found]
    chk.prune(PRUNE_DAYS)
    return None


# 훅 이름 → (장치 이름, 부를 함수) 차례. 설계서 [W] 표와 같다.
HOOKS: dict[str, tuple[Step, ...]] = {
    "prompt": (("prompt", _handle_of("prompt")), ("edits", _bg_settle), ("nudge", _handle_of("nudge"))),
    "session_start": (("compact", _call_of("compact", "session_start")), ("prune", _daily_prune)),
    "pre_compact": (("compact", _call_of("compact", "pre_compact")),),
    "bash_pre": (("edits", _call_of("edits", "bash_pre")), ("promote_guard", _handle_of("promote_guard"))),
    "bash_post": (("edits", _bash_post), ("promote_guard", _handle_of("promote_guard"))),
    "bash_fail": (("edits", _bash_fail),),
    "edit_pre": (("gate", _call_of("gate", "edit_pre")),),
    "edit_post": (("edits", _call_of("edits", "edit_post")),),
    "sub_start": (("brief", _call_of("brief", "subagent_start")),),
    "brief": (("brief", _handle_of("brief")),),
    "judge": (("judge", _handle_of("judge")),),
    "judge_stop": (("judge_stop", _handle_of("judge_stop")), ("edits", _bg_sweep)),
    "ask_pre": (("answers", _call_of("answers", "handle")),),
    "ask_post": (("answers", _call_of("answers", "handle")),),
    "turn_end": (("turn_end", _handle_of("turn_end")), ("edits", _bg_sweep)),
}


#: 장치보다 먼저 미뤄 둔 셸 명령 뒤 기록을 합류할 훅 → (남김없이 하나, 카드에 붙은 다른 창까지 하나)(설계서 [A3],
#: `orderkeep/edits_defer.py`). 셸 앞뒤 훅은 결과가 나온 것만 — 기다리지 않는다(앞 훅은 남은 것이 있으면 git 을 직접 부른다).
#: 장부를 읽어 판단하는 훅(턴 끝 · 판정)은 다 합류한 뒤에 읽는다. 창을 열 때는 이 창 것을 남김없이(12-17 검토 C).
#: 운영 · 스테이징 올리기 명령이면 셸 앞뒤 훅도 카드째 남김없이 합류한다 — 올리기 문이 카드 상태(파일마다 마지막
#: 지문은 `shell` 줄도 본다)를 읽기 때문이다. 뒤 훅은 이번 명령의 뒤 기록을 넘긴 뒤에 한 번 더 합류한다(검토 B).
JOIN: dict[str, tuple[bool, bool]] = {"bash_pre": (False, False), "bash_post": (False, False),
                                      "bash_fail": (False, False), "turn_end": (True, True),
                                      "judge": (True, True), "judge_stop": (True, True),
                                      "session_start": (True, False)}
_PROMOTE_WORDS = ("push", "gh ", "promote_own")  # `deploy_push.py` 는 "push" 에 든다


def _promotes(payload: dict[str, Any]) -> bool:
    """운영 · 스테이징 올리기 명령인가. 글자에 낌새가 있을 때만 올리기 문의 분류를 불러온다."""
    command = str((payload.get("tool_input") or {}).get("command") or "")
    if not any(w in command for w in _PROMOTE_WORDS):
        return False
    return any(_mod("promote_guard").classify(command).values())


def _join(name: str, payload: dict[str, Any], after: bool = False) -> None:
    """미뤄 둔 뒤 기록을 합류한다. 남은 것이 없으면 무거운 장치를 불러오지 않는다. 고장은 기록만 남긴다.

    `after` 는 뒤 훅이 이번 명령을 넘긴 뒤의 두 번째 합류 — 올리기 명령일 때만 한다."""
    spec, sid = JOIN.get(name), payload.get("session_id")
    if not spec or not sid:
        return
    try:
        if name in ("bash_pre", "bash_post") and _promotes(payload):
            spec = (True, True)
        elif after:
            return
    except BaseException as exc:  # noqa: BLE001 — 분류가 깨지면 남김없이 합류한다(안전 쪽)
        _log_fail("edits_defer", exc, sid)
        spec = (True, True)
    try:
        from orderkeep import status
        session = ol.tasks_root() / "_sessions" / str(sid)
        if not status.has_pending(session) and not (spec[1] and (session / "card").is_file()):
            return
        from orderkeep import edits_defer
        if spec[1]:
            edits_defer.join_card(str(sid))
        else:
            edits_defer.join([str(sid)], force=spec[0])
    except BaseException as exc:  # noqa: BLE001 — 합류가 깨져도 장치는 돈다(남은 뒤 기록은 다음 훅이 다시 합류)
        _log_fail("edits_defer", exc, sid)


# ---------------------------------------------------------------- 합치기

def _uniq(items: list[str]) -> list[str]:
    seen: set[str] = set()
    return [x for x in items if not (x in seen or seen.add(x))]


def _merge_specs(specs: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for spec in specs:
        for key, value in spec.items():
            out.setdefault(key, value)
    denies = [s for s in specs if s.get("permissionDecision") == "deny"]
    if denies:
        out["permissionDecision"] = "deny"
        reasons = [str(s["permissionDecisionReason"]) for s in denies if s.get("permissionDecisionReason")]
        if reasons:
            out["permissionDecisionReason"] = "\n".join(_uniq(reasons))
    notes = [str(s["additionalContext"]) for s in specs if s.get("additionalContext")]
    if notes:
        out["additionalContext"] = "\n".join(notes)
    return out


# 훅 규격의 겉 칸. 장치가 돌려준 장부 줄 · 앞 기록 같은 내부 값은 출력에 섞지 않는다(U20 검토 1).
TOP_KEYS = frozenset({"decision", "reason", "continue", "stopReason", "suppressOutput"})


def merge(outputs: list[Any]) -> dict[str, Any] | str | None:
    """장치 출력들을 하나로 합친다. 낼 것이 없으면 None.

    글(PreCompact 처럼 stdout 에 그대로 내는 것)만 있으면 글을 줄바꿈으로 이어 돌려준다.
    """
    texts = [o for o in outputs if isinstance(o, str) and o.strip()]
    dicts = [o for o in outputs if isinstance(o, dict) and o.keys() & (TOP_KEYS | {"hookSpecificOutput", "systemMessage"})]
    if not dicts:
        return "\n".join(texts) or None
    out: dict[str, Any] = {}
    for item in dicts:
        for key, value in item.items():
            if key in TOP_KEYS:
                out.setdefault(key, value)
    specs = [d["hookSpecificOutput"] for d in dicts if isinstance(d.get("hookSpecificOutput"), dict)]
    if specs:
        out["hookSpecificOutput"] = _merge_specs(specs)
    notes = [str(d["systemMessage"]) for d in dicts if d.get("systemMessage")]
    if notes:
        out["systemMessage"] = "\n".join(notes)
    return out


# ---------------------------------------------------------------- 돌리기

def run(name: str, payload: dict[str, Any]) -> dict[str, Any] | str | None:
    """훅 이름에 걸린 장치를 차례로 불러 합친 출력을 돌려준다. 어떤 일이 있어도 예외를 내지 않는다."""
    steps = HOOKS.get(name)
    if not steps or not isinstance(payload, dict):
        return None
    # 창 번호를 묶어 두면 장부 뿌리가 그 창이 처음 잡은 저장소로 고정된다(작업 폴더가 옮겨 가도 갈라지지 않는다).
    try:
        with ol.session_scope(payload.get("session_id")):
            return _run_steps(steps, payload, name)
    finally:
        _drop_early()


def prefetch(name: str, payload: dict[str, Any]) -> None:
    """셸 명령 앞뒤 훅이 막 시작했을 때 `git status` 를 먼저 띄운다(12-14 훅 빠르게 — 판정 · 불러오기와 겹쳐 돈다).

    무엇을 막고 무엇을 적는지는 바뀌지 않는다 — 같은 저장소를 같은 명령으로 부르고 결과는 `edits_bash` 가 받는다.
    안 쓰면 `run` 끝에서 거둔다. 고장 나도 훅을 막지 않고 고장 기록만 남긴다."""
    sid = payload.get("session_id") if isinstance(payload, dict) else None
    try:
        if not sid or name not in ("bash_pre", "bash_post") or ol.mode() == "off":
            return
        from orderkeep import status
        with ol.session_scope(sid):
            start = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
            try:
                project: str | None = str(ol.main_root(start))
            except (ol.LedgerError, OSError):
                project = None
            status.early_prefetch(name, payload, ol.tasks_root() / "_sessions" / sid, project)
    except BaseException as exc:  # noqa: BLE001 — 미리 띄우기가 깨져도 훅은 예전 길로 간다
        _log_fail("order_hook", exc, sid)


def _drop_early() -> None:
    """`prefetch` 로 띄웠는데 아무도 받아 가지 않은 `git status` 를 거둔다(카드가 가벼워 일찍 끝난 때 등)."""
    status = sys.modules.get("orderkeep.status")
    if status is not None:
        try:
            status.drop_prefetch()
        except Exception:  # noqa: BLE001 — 거두기가 훅을 깨면 안 된다
            pass


def _note_time(name: str, payload: dict[str, Any], started: float) -> None:
    """이번 사건에 걸린 시간을 남긴다. Bash 사건이면 명령에 `git` 이 들었는지도 함께 적는다."""
    try:
        git, command = None, None
        if name.startswith("bash_"):
            command = str((payload.get("tool_input") or {}).get("command", ""))
            git = "git" in command.lower()
        hook_timing.record(ol.tasks_root() / "_log", name, payload.get("session_id"),
                           (time.perf_counter() - started) * 1000, git, command=command)
    except Exception:  # noqa: BLE001 — 시간 적기가 훅을 깨면 안 된다
        pass


def _run_steps(steps: list[Step], payload: dict[str, Any], name: str = "") -> dict[str, Any] | str | None:
    started = time.perf_counter()
    try:
        if ol.mode() == "off":
            return None
    except Exception as exc:  # noqa: BLE001
        _log_fail("order_hook", exc, payload.get("session_id"))
        return None
    _join(name, payload)
    outputs: list[Any] = []
    for device, step in steps:
        try:
            outputs.append(step(payload))
        except BaseException as exc:  # noqa: BLE001 — 한 장치의 고장(SystemExit 포함)이 다른 장치를 막지 않는다
            _log_fail(device, exc, payload.get("session_id"))
    out = merge(outputs)
    if name:
        _note_time(name, payload, started)
    return out


def attach(name: str, payload: dict[str, Any], existing: dict[str, Any] | None) -> dict[str, Any] | str | None:
    """이미 있는 훅(`guard_shell.py` 등)이 부른다. 장치 출력을 기존 출력 뒤에 합친다.

    기존 출력이 앞에 서므로 기존의 확인(`ask`) · 막음(`deny`) 결정은 그대로 남고, 장치가 막을 때만 막음으로 바뀐다.
    장치가 낼 것이 없으면 기존 출력을 그대로 돌려준다(글자 하나 바뀌지 않는다).
    """
    try:
        out = run(name, payload)
        if not out:
            return existing
        return merge([existing, out]) if existing else out
    except BaseException as exc:  # noqa: BLE001 — 장치 고장(SystemExit 포함)이 기존 훅을 죽이지 않는다
        _log_fail("order_hook", exc, payload.get("session_id") if isinstance(payload, dict) else None)
        return existing


def emit(out: dict[str, Any] | str | None) -> None:
    """합친 출력을 UTF-8 로 stdout 에 낸다."""
    if not out:
        return
    text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
    sys.stdout.buffer.write(text.encode("utf-8") + b"\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        if not args:
            return 0
        payload = _EARLY
        if payload is None:
            from shared_utils import read_stdin_json  # type: ignore[import-not-found]
            payload = read_stdin_json()
        emit(run(args[0], payload))
    except Exception as exc:  # noqa: BLE001 — 끝 코드는 늘 0
        _log_fail("order_hook", exc, None)
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("FOMS_ORDER_DEFER", "1")  # 훅으로 돌 때만 셸 뒤 git 을 미룬다(`orderkeep/status.py`)
    sys.exit(main())
