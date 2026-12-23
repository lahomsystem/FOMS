"""사장님 지시 장부 공통 도구(설계서 §3.1 · §3.3 · [A] 원문 대조 규칙).

장부는 모두 git 밖 `docs/harness/runtime/tasks/` 에 줄 단위 JSON 으로 덧붙인다.
줄마다 번호 n 과 앞 줄 지문 p 를 넣어 사슬을 만들고, 파일마다 `_heads/<상대 경로>.head`
에 마지막 줄 번호와 지문을 따로 적어 끝 줄 잘라내기 · 통째 삭제를 잡는다.

명령: mode · set <칸> <값> · verify [카드] · prune · check-approval
끝 코드: 0 됨 · 1 장부가 깨짐 · 2 쓰임 오류 · 3 원문 · 승인 대조 실패.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from sha_builtin import sha256  # 같은 폴더 — hashlib(OpenSSL DLL)을 안 올린다

if os.name == "nt":
    import msvcrt
else:
    import fcntl

KST = timezone(timedelta(hours=9))
RUNTIME_REL = "docs/harness/runtime/tasks"
GATE_REL = "docs/harness/policy/order_gate.json"
MODES = ("off", "log", "enforce")
BRIEF_MODES = ("start", "rewrite", "deny")

# 뺄 머리(기계 글)는 이 셋뿐이다(일꾼 결과 · 일꾼 보고 · 다른 창의 에이전트가 보낸 글). 그 밖의 꺾쇠 글은 사장님 글로 적는다([A1]).
MACHINE_HEADS = ("<task-notification", "<agent-message", "<cross-session-message")

# 줄 종류와 칸 이름의 정본. 다른 파일은 이 표의 이름만 쓴다(§3.3).
LINE_KINDS: dict[str, dict[str, tuple[str, ...]]] = {
    "owner.jsonl": {
        "prompt": ("prompt_id", "text"),
        "ask": ("tool_use_id", "qs", "tag"),
        "answer": ("tool_use_id", "q", "picked", "label"),  # label = 번호로 답하셨을 때 그 보기의 글
        "no-answer": ("tool_use_id", "q"),
        # promoted = 운영 병합이 확인됐다(upto = 병합 명령 때의 마지막 말씀 번호) · lost = 깨져서 못 읽은 줄의 자리(`order_ledger_keep`).
        "closed": ("tool_use_id",), "promoted": ("upto", "pr", "bg", "tool_use_id"), "lost": (),
    },
    "edits.jsonl": {
        "edit": ("path", "root", "tool", "agent_type", "sha", "existed", "tool_use_id"),
        "shell": ("path", "root", "sha", "tool_use_id"),
        "shell-commit": ("path", "root", "sha", "commit", "existed", "tool_use_id"),
        # 창이 훅에 잡히기 전에 만들어 옮기지 않은 커밋(order_commits, 2026-12-12). 세는 줄이 아니다.
        "commit-skip": ("commit", "why"),
    },
    "state.jsonl": {
        "pre": ("tool_use_id", "path", "existed"),
        "planner_call": ("tool_use_id",),
        # name 은 Agent 호출에 이름을 붙였을 때만 있다(SendMessage 가 이 이름으로도 보낸다).
        # tree · tree_main · tree_main_mode 는 표지가 맞는 호출에서 지문을 떴을 때만 있다([E1], `tree_print.py`).
        # tree_main_mode 는 메인을 혼자 쓰는 곳으로 볼지(`solo`) 겹칠 때만 버릴지(`overlap`) — 없는 옛 줄은 `overlap`. tamper_no · tamper_upto 는 부를 때 "셸이 장부를 건드림" 번호 · 마지막 tamper 줄, last_no 는 그때의 마지막 장부 항목 번호(`judge_tamper.py`).
        "judge_call": ("tool_use_id", "card", "items", "tagged", "name", "tree", "tree_main", "tree_main_mode", "tamper_no", "tamper_upto", "last_no"),
        # 가벼운 카드 때 부른 판정 호출(brief.py) — 그 사이 큰 일이 돼도 '가벼운 카드'로 버린다(judge_light.py · 8차 검토 4).
        "judge_light": ("tool_use_id", "card"),
        # 판정 일꾼이 시작할 때의 일꾼 번호([C]). Cursor 창의 PreToolUse 에는 transcript_path 가 없어 meta.json 을 못 찾으므로, SendMessage 의 받는 이가 판정 일꾼인지 이 줄로도 가린다.
        # tool_use_id 는 시작할 때 meta.json 을 읽었으면 그 판정 호출 번호, 못 읽었으면 빈 글.
        "judge_agent": ("agent_id", "tool_use_id"),
        # 판정 일꾼 보고를 한 번 맡았다는 표시([E1], 12-12 7판). 같은 일꾼의 두 번째 Stop 부터는 버린다.
        "judge_seen": ("tool_use_id", "agent_id"),
        # 판정 일꾼에게 덧말(SendMessage)이 간 표시([C] · [E1]). 켜는 방식과 상관없이 적고, 이 줄이 있는
        # 일꾼의 보고는 어느 길로 오든 버린다(enforce 에서 거절해 글이 안 갔으면 적지 않는다).
        # tool_use_id 는 SendMessage 의 것, name 은 이름으로 보냈을 때의 이름, call 은 그 판정 호출 번호다. 이름으로 보내 일꾼 번호를 아직 모르면 agent_id 는 빈 글이고, [E1] 은 call 로 잇는다.
        "judge_sent": ("agent_id", "tool_use_id", "name", "call"),
        "compact": ("count",),
        "promoted": (),
        "notified": ("what",),
    },
    "events.jsonl": {
        "open": ("base_commit",),
        "attached": ("session", "starts"),
        "moved": ("to",),
        "reopened": ("session",),  # 다시 연 창(옛 줄에는 없다)
        "closed": ("ends",),
        "order": ("pick", "text", "part"),
        "cover": ("mockup", "lines", "state", "viewport", "data", "sha", "anchor", "url", "scope", "real_state", "login"),
        "clause": ("order", "index", "text"), "not-order": ("pick", "why"), "replace": ("item", "pick", "part"),  # `task_card_words.py`
        "goal": ("criterion", "cmd", "for", "watch"),
        "check": ("item", "kind", "auto"),
        # 판정 줄들의 report 는 판정 일꾼 보고 글(verdicts/<agent>.md)의 sha256 이다([E1]). auto · upto 는 "셸이 장부를 건드림" 판정에만 붙는다(`judge_tamper.py`).
        "verdict": ("item", "result", "evidence", "quote", "agent", "report", "auto", "upto"),
        "goal_check": ("item", "clause", "target", "measures", "counterexample", "result",
                       "agent", "report"),
        "new_area": ("file", "what", "result", "agent", "report"),
        "allow": ("item", "pick"),
        "short": ("item", "pick", "auto", "upto", "seen"),  # auto · upto · seen(답 줄 시각)은 "셸이 장부를 건드림" 승인에만(`task_card_items`)
        "uncover": ("item", "pick"),
        "force": ("items", "pick"),
        "no-mockup": ("reason",),
        "small": ("file", "reason"),
        "already": ("claim", "evidence", "for"),
        "research": ("path", "note"),
        "wording": ("text", "meaning", "basis"),
        "compare": ("report", "sha", "cover", "code", "mode", "total", "covered", "mockup"),
        "staged": ("commit",),
        "tamper": ("file", "why"),
    },
    "gate_log.jsonl": {
        "gate": ("session", "card", "device", "rule", "would", "did", "ms", "reasons", "remaining", "agent", "written", "items"),
        "gate-set": ("field", "old", "new"),
        "pruned": ("what",),
        "unknown-head": ("session", "head"),
        # 덜 붙은 묶음(훅이 붙이다 죽음)을 걷어낸 표시. kept 번까지 남기고 dropped 줄을 뺐다.
        "rolled-back": ("file", "kept", "dropped"),
        # 셸이 장부를 건드렸는데 그 카드의 events 가 깨져 거기 못 적을 때([A3] 장부 감시).
        "tamper": ("session", "card", "file", "why"),
    },
    "hook_errors.jsonl": {"error": ("session", "device", "err", "notified")},
    "labels.jsonl": {"label": ("card", "device", "rule", "label", "report")},
}
COMMON_FIELDS = ("n", "p", "t", "by", "k")


import atomic_replace  # noqa: E402 — 임시 파일 바꿔 넣기 공용 길(Windows 잠금 다시 시도)
from order_root import LedgerError  # noqa: E402,F401 — 뿌리 찾기와 같은 예외 하나


def now_kst() -> str:
    """한국 시간 시각 글자."""
    return datetime.now(KST).isoformat(timespec="seconds")


# ---------------------------------------------------------------- 자리 찾기(order_root 로 나눔)

from order_root import (  # noqa: E402,F401 — 다른 파일이 order_ledger.<이름> 으로 쓴다
    PIN_DIR_ENV, _pin_file, _read_pin, _write_pin, main_root, root_from, session_scope,
)


def tasks_root() -> Path:
    """장부 뿌리. 환경 변수 `FOMS_ORDER_TASKS_ROOT` 가 있으면 그 폴더(시험용)."""
    env = os.environ.get("FOMS_ORDER_TASKS_ROOT")
    return Path(env) if env else main_root() / RUNTIME_REL


def gate_path() -> Path:
    """켜는 방식 파일. 환경 변수 `FOMS_ORDER_GATE_FILE` 가 있으면 그 파일(시험용)."""
    env = os.environ.get("FOMS_ORDER_GATE_FILE")
    return Path(env) if env else main_root() / GATE_REL


def session_id() -> str | None:
    """명령줄 도구가 쓰는 창 번호."""
    return os.environ.get("CLAUDE_CODE_SESSION_ID") or None


def head_path(path: Path) -> Path:
    """장부 파일의 `.head` 자리."""
    root = tasks_root()
    # resolve() 는 아직 없는 폴더가 생기는 중이면 결과 글자가 달라질 수 있어(짧은 이름 · 대소문자)
    # 글자만으로 견준다.
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(root))
    if rel.startswith("..") or os.path.isabs(rel):
        raise LedgerError(f"장부 밖의 파일입니다: {path}")
    return root / "_heads" / (Path(rel).as_posix() + ".head")


# ---------------------------------------------------------------- 잠금 · 지문

LOCK_WAIT_SEC = 3.0


class _Lock:
    """파일 잠금(두 프로세스가 함께 덧붙여도 줄 번호가 이어지게)."""

    def __init__(self, path: Path) -> None:
        self.lock_path = path.with_name(path.name + ".lock")
        self.fd = -1

    def __enter__(self) -> "_Lock":
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        # 잠그기 전에는 아무것도 쓰지 않는다. 빈 파일에 한 글자 쓰다가 먼저 잠근 쪽과 부딪혀 바로 죽었다(Windows 는 빈 파일도 잠긴다).
        self.fd = os.open(str(self.lock_path), os.O_RDWR | os.O_CREAT)
        deadline = time.monotonic() + LOCK_WAIT_SEC
        while True:
            try:
                if os.name == "nt":
                    os.lseek(self.fd, 0, os.SEEK_SET)
                    msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                if time.monotonic() >= deadline:
                    os.close(self.fd)
                    self.fd = -1
                    # 훅이 기존 판정(ask · deny)을 붙잡고 끝없이 기다리지 않게 끝을 둔다(U20 검토 3).
                    raise TimeoutError(f"장부 잠금을 {LOCK_WAIT_SEC}초 안에 못 잡음: {self.lock_path}")
                time.sleep(0.05)

    def __exit__(self, *exc: object) -> None:
        try:
            if os.name == "nt":
                os.lseek(self.fd, 0, os.SEEK_SET)
                msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            os.close(self.fd)


def fingerprint(line_text: str) -> str:
    """줄 글자의 sha256 앞 16자."""
    return sha256(line_text.encode("utf-8")).hexdigest()[:16]


def atomic_write(path: Path, text: str) -> None:
    """임시 파일에 쓰고 바꿔 넣는다(Windows 잠금은 `atomic_replace` 가 짧게 다시 시도, 끝내 실패하면 예외)."""
    atomic_replace.atomic_write_text(path, text)


_atomic_write = atomic_write


# ---------------------------------------------------------------- 읽기 · 지키기

def _raw_lines(path: Path) -> list[str]:
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    return [x for x in text.split("\n") if x != ""]


def _chain_problems(lines: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """줄을 풀면서 사슬(n · p)을 따진다."""
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    prev = "0"
    for i, text in enumerate(lines, 1):
        try:
            row = json.loads(text)
        except json.JSONDecodeError:
            problems.append(f"{i}번째 줄이 JSON 이 아닙니다")
            break
        if row.get("n") != i or row.get("p") != prev:
            problems.append(f"{i}번째 줄에서 사슬이 끊겼습니다")
            break
        rows.append(row)
        prev = fingerprint(text)
    return rows, problems


def _head_problems(path: Path, lines: list[str], chain_ok: bool = False) -> list[str]:
    """`.head` 와 실제 끝을 견준다. 잠금 안에서만 부른다(뒤처진 `.head` 를 따라잡아 쓴다)."""
    hp = head_path(path)
    if not hp.is_file():
        return ["`.head` 가 없습니다"] if lines else []
    try:
        head = json.loads(hp.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return ["`.head` 를 읽지 못했습니다"]
    if not path.is_file():
        # 0번 끝 표시는 붙은 줄이 아직 하나도 없다는 뜻이다 — 새 장부 첫 줄을 붙이기 전에 죽은 자리. 빈 장부로 받는다
        # (파일과 끝 표시를 함께 지운 것과 같아서 새로 뚫리는 곳이 없다).
        return [] if (head.get("n"), head.get("h")) == (0, "0") else ["장부 파일이 통째로 없어졌습니다"]
    n, last = head.get("n"), (fingerprint(lines[-1]) if lines else "0")
    if n == len(lines) and head.get("h") == last:
        return []
    # 줄은 적었는데 끝 표시를 못 고친 채 끝났으면(훅이 그 사이에 죽음 · 바꿔 넣기 실패) 뒤처졌을 뿐이다.
    # 사슬이 끝까지 맞고 `.head` 가 가리키는 줄 지문이 그대로일 때만 따라잡는다 — 줄이 사라지거나 바뀐 건 막는다.
    if chain_ok and type(n) is int and 0 <= n < len(lines) and head.get("h") == (fingerprint(lines[n - 1]) if n else "0"):
        try:
            _write_head(hp, len(lines), last)
        except OSError:
            pass  # 줄은 온전하다. 다음 잠금에서 다시 따라잡는다.
        return []
    return [f"끝이 어긋납니다(.head {n}번 · 실제 {len(lines)}번)"]


def _write_head(hp: Path, n: int, h: str, **pending: Any) -> None:
    _atomic_write(hp, json.dumps({"n": n, "h": h, **pending}) + "\n")


def _settle_batch(path: Path, lines: list[str]) -> tuple[list[str], list[str]]:
    """덜 끝난 묶음(`.head` 의 to_n · to_h · to_hs)을 마무리한다(잠금 안). 다 붙었으면 끝 표시를 마저 고치고, 덜 붙었으면
    (중간에 죽음 · 줄 잘림) 없던 일로 걷어낸다 — 커밋 하나의 줄이 반만 남지 않게. n번까지가 바뀌었거나 줄이 더 많으면 깨짐.
    걷어낼 줄은 미리 적은 줄마다의 지문(to_hs)과 하나하나 맞아야 한다 — 꾸민 끝 표시로 장부를 비우지 못하게(12-13 검토)."""
    hp = head_path(path)
    try:
        head = json.loads(hp.read_text(encoding="utf-8")) if hp.is_file() else None
    except (json.JSONDecodeError, OSError):
        head = None  # 못 읽는 끝 표시는 _head_problems 가 깨짐으로 낸다
    if not isinstance(head, dict) or "to_n" not in head:
        return lines, []
    n, h, to_n, to_h = head.get("n"), head.get("h"), head.get("to_n"), head.get("to_h")
    rows, _ = _chain_problems(lines)
    bad = [f"끝이 어긋납니다(.head {n}번 · 붙일 참 {to_n}번 · 실제 {len(lines)}번)"]
    if not (type(n) is int and type(to_n) is int and 0 <= n < to_n and len(rows) >= n
            and (fingerprint(lines[n - 1]) if n else "0") == h and len(lines) <= to_n):
        return lines, bad
    torn = _torn_tail(path)
    if len(lines) == to_n and len(rows) == to_n and not torn:
        if fingerprint(lines[-1]) != to_h:
            return lines, [f"끝이 어긋납니다(.head {to_n}번 지문이 다릅니다)"]
        return _settle_write(path, lines, to_n, to_h)
    extra = lines[n:]
    if extra and not _batch_matches(head, extra[:-1] if torn else extra):
        return lines, bad
    return _settle_write(path, lines, n, h)


def _torn_tail(path: Path) -> bool:
    """파일 끝이 줄바꿈으로 안 끝났나(마지막 줄을 쓰다 죽음)."""
    data = path.read_bytes() if path.is_file() else b""
    return bool(data) and not data.endswith(b"\n")


def _batch_matches(head: dict[str, Any], whole: list[str]) -> bool:
    """n번 뒤에 붙은 온전한 줄들이 끝 표시에 미리 적은 묶음 지문(to_hs)의 앞부분과 하나하나 같은가."""
    hs, n, to_n = head.get("to_hs"), head["n"], head["to_n"]
    if not (isinstance(hs, list) and len(hs) == to_n - n and hs[-1] == head.get("to_h")):
        return False
    return len(whole) < len(hs) and all(fingerprint(x) == hs[i] for i, x in enumerate(whole))


def _settle_write(path: Path, lines: list[str], keep: int, h: str) -> tuple[list[str], list[str]]:
    """keep 번까지만 남기고 끝 표시를 고친다. 줄을 걷어냈으면 `gate_log` 에 한 줄 남긴다."""
    try:
        if len(lines) > keep:
            _atomic_write(path, "".join(x + "\n" for x in lines[:keep]))
        _write_head(head_path(path), keep, h)
    except OSError:
        return lines, ["덜 붙은 묶음을 아직 정리하지 못했습니다"]
    if len(lines) > keep:
        _log_rollback(path, keep, len(lines) - keep)
    return lines[:keep], []


def _log_rollback(path: Path, kept: int, dropped: int) -> None:
    """덜 붙은 묶음을 걷어낸 일을 남긴다. `gate_log` 자신을 걷어냈으면 `hook_errors` 에 남긴다."""
    rel = Path(os.path.relpath(os.path.abspath(path), os.path.abspath(tasks_root()))).as_posix()
    try:
        if rel != "_log/gate_log.jsonl":
            append(tasks_root() / "_log" / "gate_log.jsonl", "rolled-back", "order_ledger", file=rel, kept=kept,
                   dropped=dropped)
        else:
            log_error("order_ledger", f"덜 붙은 묶음을 걷어냄: {rel} {kept}번 뒤 {dropped}줄")
    except (LedgerError, OSError, TimeoutError) as exc:
        # 줄은 이미 바르게 정리됐다. 남기기만 못 했으니 일을 막지 않고 오류 출력에 알린다.
        print(f"order_ledger: 걷어낸 일을 남기지 못함({rel}): {exc}", file=sys.stderr)


def _load(path: Path) -> tuple[list[str], list[dict[str, Any]], list[str]]:
    """잠금 안에서 덜 끝난 묶음을 정리한 뒤 사슬과 끝을 따진다(뒤처진 끝 표시는 따라잡는다)."""
    lines, problems = _settle_batch(path, _raw_lines(path))
    rows, chain = _chain_problems(lines)
    if problems:
        # 끝 표시가 어긋났다는 말은 묶음 정리가 이미 냈다 — 끝 견주기를 또 해서 같은 말을 두 번 내지 않는다(12-13 검토 N7).
        return lines, rows, problems + chain
    return lines, rows, chain + _head_problems(path, lines, chain_ok=not chain)


def read_checked(path: Path | str) -> tuple[list[dict[str, Any]], list[str]]:
    """줄들과 깨진 곳 목록을 낸다. 깨진 곳이 비어 있어야 믿을 수 있다."""
    path = Path(path)
    with _Lock(path):
        _, rows, problems = _load(path)
    return rows, problems


def read(path: Path | str) -> list[dict[str, Any]]:
    """장부를 읽는다. 깨졌으면 `LedgerError`(읽는 쪽이 '깨짐'으로 다룬다)."""
    rows, problems = read_checked(path)
    if problems:
        raise LedgerError(f"{path}: " + " · ".join(problems))
    return rows


# ---------------------------------------------------------------- 덧붙이기

def kinds_for(path: Path | str) -> dict[str, tuple[str, ...]]:
    """파일 이름으로 줄 종류 표를 찾는다."""
    name = Path(path).name
    if name not in LINE_KINDS:
        raise LedgerError(f"장부 이름을 모릅니다: {name}")
    return LINE_KINDS[name]


def append(path: Path | str, kind: str, by: str, /, **fields: Any) -> dict[str, Any]:
    """장부에 줄 하나를 덧붙이고 `.head` 를 고친다. 줄 종류가 표에 없으면 거절한다."""
    path = Path(path)
    _check_kind(path, kind, fields)
    return append_planned(path, by, lambda _rows: [(kind, fields)])[0]


def _check_kind(path: Path, kind: str, fields: dict[str, Any]) -> None:
    if kind not in kinds_for(path):
        raise LedgerError(f"{path.name} 에 없는 줄 종류입니다: {kind}")
    bad = [k for k in fields if k in COMMON_FIELDS]
    if bad:
        raise LedgerError(f"공통 칸은 직접 줄 수 없습니다: {bad}")


def append_planned(path: Path | str, by: str, plan: Any, /) -> list[dict[str, Any]]:
    """잠금 하나 안에서 장부를 읽고, `plan(줄들)` 이 낸 [(종류, 칸 사전), …] 를 한 묶음으로 덧붙인다.

    읽기와 덧붙이기 사이에 다른 프로세스의 줄이 끼지 않는다(항목 번호를 세어 줄을 만드는 쪽이 쓴다).
    `plan` 안에서 같은 장부를 다시 읽거나 덧붙이면 잠금을 못 잡는다 — 받은 줄만 쓴다. `plan` 이 예외를 내면
    아무것도 안 붙고, 묶음은 다 붙거나 하나도 안 남는다(`_settle_batch`). 덧붙인 줄들을 낸다(빈 목록 = 없음).
    """
    path = Path(path)
    kinds_for(path)
    hp = head_path(path)
    with _Lock(path):
        lines, rows, problems = _load(path)
        if problems:
            raise LedgerError(f"{path}: " + " · ".join(problems))
        planned = list(plan(rows))
        for kind, fields in planned:
            _check_kind(path, kind, fields)
        out: list[dict[str, Any]] = []
        texts: list[str] = []
        base = prev = fingerprint(lines[-1]) if lines else "0"
        for kind, fields in planned:
            row = {"n": len(lines) + len(out) + 1, "p": prev, "t": min(str(fields.pop("_at", None) or now_kst()), now_kst()), "by": by, "k": kind, **fields}  # `_at` = 미뤄 적는 줄의 일어난 때(셸 명령 뒤 훅 시각, `edits_defer`) — 장부 칸으로 남지 않고, 지금보다 늦게는 못 쓴다
            texts.append(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            prev = fingerprint(texts[-1])
            out.append(row)
        if not out:
            return out
        # 여러 줄이거나 끝 표시가 아직 없으면(첫 줄) 붙일 끝과 줄마다의 지문을 먼저 적는다 — 안 되면 아무 줄도 안 붙는다.
        if len(out) > 1 or not hp.is_file():
            _write_head(hp, len(lines), base, to_n=out[-1]["n"], to_h=prev, to_hs=[fingerprint(t) for t in texts])
        _append_lines(path, texts)
        _write_head(hp, out[-1]["n"], prev)
    return out


def _append_lines(path: Path, texts: list[str]) -> None:
    """묶음을 한 번에 덧붙인다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="") as fh:
        fh.write("".join(t + "\n" for t in texts))


def is_machine_text(text: str) -> bool:
    """맨 앞이 `MACHINE_HEADS` 가운데 하나인 글인가. `<span` 같은 꺾쇠 글은 아니다."""
    return text.lstrip().startswith(MACHINE_HEADS)


def log_gate(device: str, rule: str, **fields: Any) -> dict[str, Any]:
    """`gate_log.jsonl` 에 한 줄(막았거나 막았을 일)."""
    return append(tasks_root() / "_log" / "gate_log.jsonl", "gate", device, device=device,
                  rule=rule, session=session_id(), **fields)


def log_error(device: str, err: str, session: str | None = None) -> dict[str, Any]:
    """`hook_errors.jsonl` 에 훅 고장 한 줄."""
    return append(tasks_root() / "_log" / "hook_errors.jsonl", "error", device, device=device,
                  err=err, session=session or session_id(), notified=False)


# ---------------------------------------------------------------- 켜는 방식

def load_gate() -> dict[str, Any]:
    """`order_gate.json` 을 읽는다. 없으면 처음 값."""
    p = gate_path()
    base: dict[str, Any] = {"mode": "log", "devices": {}, "brief": "start", "mockup_window": 3}
    if p.is_file():
        base.update(json.loads(p.read_text(encoding="utf-8")))
    return base


def mode(device: str | None = None) -> str:
    """지금 켜는 방식. 환경 변수 `FOMS_ORDER_GATE` 가 먼저, 장치별 칸은 `log` 로 내리는 데만 쓴다."""
    env = os.environ.get("FOMS_ORDER_GATE")
    gate = load_gate()
    value = env if env in MODES else gate.get("mode", "log")
    if device and value == "enforce" and gate.get("devices", {}).get(device) == "log":
        return "log"
    return value


def set_field(field: str, value: str) -> dict[str, Any]:
    """`order_gate.json` 의 칸 하나를 바꾸고 `gate_log.jsonl` 에 남긴다(본문은 `order_ledger_checks`)."""
    import order_ledger_checks as chk
    return chk.set_field(field, value)


# ---------------------------------------------------------------- 명령줄

def main(argv: list[str] | None = None) -> int:
    """명령줄 들머리(본문은 `order_ledger_checks.main`)."""
    import order_ledger_checks as chk
    return chk.main(argv)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
