"""일 지키기 훅 배분기: 훅 이름 하나를 받아 그 훅에 걸린 `keep` 함수를 부르고 출력을 하나로 합쳐 낸다.

설계서 docs/specs/2026-12-22-keep-rebuild_SPEC.md.

- `run(이름, payload)` — 장치 함수를 차례로 부르고 합친 출력을 돌려준다. 장치가 예외를 내도 훅은 죽지 않고
  `hook_errors.jsonl` 에 한 줄(창 번호 · 장치 이름 · 오류)을 적고 다음 장치로 간다.
- `merge(출력들)` — 막는 결정(`deny`)이 하나라도 있으면 막고, `additionalContext` 와 `systemMessage` 는
  줄바꿈으로 이어 붙인다.
- 명령줄 — `python .claude/hooks/order_hook.py <이름>` 은 stdin 의 훅 입력을 읽어 합친 출력을 stdout 에 낸다.
  이미 있는 훅(`ctx_gate.py` · `session_start.py` · `post_bash.py`)은 안에서 `attach` 나 `run` 을 부른다.

켜고 끄는 것은 장치마다 `keep.on` 이 본다. 꺼져 있어도 사장님 말씀은 적는다. 끝 코드는 늘 0 이다.
모르는 이름과 없어진 옛 이름(`turn_end` 등)은 조용히 끝낸다. 옛 설정으로 열린 창이 아직 부를 수 있다.
걸린 시간은 `tasks/_log/hook_ms.log` 에 한 줄 남긴다(`hook_timing.py`).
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

import hook_timing  # noqa: E402
import order_ledger as ol  # noqa: E402

Step = tuple[str, Callable[[dict[str, Any]], Any]]
PRUNE_DAYS = 60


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

def _keep(module: str, func: str) -> Callable[[dict[str, Any]], Any]:
    """`keep/<module>.py` 의 함수. 글을 돌려주면 그 훅의 `additionalContext` 로 감싼다."""
    def call(payload: dict[str, Any]) -> Any:
        out = getattr(importlib.import_module(f"keep.{module}"), func)(payload)
        if not isinstance(out, str):
            return out
        event = payload.get("hook_event_name")
        return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": out}} if out and event else None
    return call


def _merge(payload: dict[str, Any]) -> Any:
    """운영 병합이 끝난 뒤의 글. 병합과 상관없는 명령이 대부분이라 낌새가 있을 때만 모듈을 불러온다."""
    command = str((payload.get("tool_input") or {}).get("command") or "")
    if not ("gh" in command and "merge" in command) and "MERGED" not in str(payload.get("tool_response")):
        return None
    return _keep("merge_note", "note")(payload)


def _daily_prune(payload: dict[str, Any]) -> None:
    """새로 시작할 때 하루에 한 번만 오래된 장부와 기록을 정리한다."""
    if payload.get("source") != "startup":
        return
    stamp = ol.tasks_root() / "_log" / "prune.stamp"
    today = datetime.now().date().isoformat()
    if stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == today:
        return
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(today, encoding="utf-8")
    hook_timing.prune(stamp.parent, PRUNE_DAYS)
    import order_ledger_keep  # type: ignore[import-not-found]
    order_ledger_keep.prune(PRUNE_DAYS)


# 훅 이름 → (장치 이름, 부를 함수) 차례.
HOOKS: dict[str, tuple[Step, ...]] = {
    "prompt": (("words", _keep("words", "record_prompt")),),
    "session_start": (("words", _keep("words", "inject")), ("judge", _keep("judge_run", "start_context")),
                      ("prune", _daily_prune)),
    "bash_post": (("merge", _merge),),
    "ask_post": (("words", _keep("words", "record_answer")),),
    "sub_start": (("words", _keep("words", "inject")), ("judge", _keep("judge_run", "start_context"))),
    "judge_stop": (("judge", _keep("judge_run", "finish")),),
}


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


# 훅 규격의 겉 칸. 장치가 돌려준 내부 값은 출력에 섞지 않는다.
TOP_KEYS = frozenset({"decision", "reason", "continue", "stopReason", "suppressOutput"})


def merge(outputs: list[Any]) -> dict[str, Any] | str | None:
    """장치 출력들을 하나로 합친다. 낼 것이 없으면 None.

    글(stdout 에 그대로 내는 것)만 있으면 글을 줄바꿈으로 이어 돌려준다.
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
    """훅 이름에 걸린 장치를 차례로 불러 합친 출력을 돌려준다. 장치가 깨져도 예외를 내지 않는다."""
    steps = HOOKS.get(name)
    if not steps or not isinstance(payload, dict):
        return None
    started, outputs = time.perf_counter(), []
    # 창 번호를 묶어 두면 장부 뿌리가 그 창이 처음 잡은 저장소로 고정된다(작업 폴더가 옮겨 가도 갈라지지 않는다).
    with ol.session_scope(payload.get("session_id")):
        for device, step in steps:
            try:
                outputs.append(step(payload))
            except BaseException as exc:  # noqa: BLE001 — 한 장치의 고장(SystemExit 포함)이 다른 장치를 막지 않는다
                _log_fail(device, exc, payload.get("session_id"))
        _note_time(name, payload, started)
    return merge(outputs)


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


def attach(name: str, payload: dict[str, Any], existing: dict[str, Any] | None) -> dict[str, Any] | str | None:
    """이미 있는 훅(`ctx_gate.py` 등)이 부른다. 장치 출력을 기존 출력 뒤에 합친다.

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
        if args and args[0] in HOOKS:
            from shared_utils import read_stdin_json  # type: ignore[import-not-found]
            emit(run(args[0], read_stdin_json()))
    except Exception as exc:  # noqa: BLE001 — 끝 코드는 늘 0
        _log_fail("order_hook", exc, None)
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.exit(main())
