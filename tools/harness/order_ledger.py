"""사장님 지시 장부 공통 도구(설계서 §3.1 · §3.3 · [A] 원문 대조 규칙).

장부는 모두 git 밖 `docs/harness/runtime/tasks/` 에 줄 단위 JSON 으로 덧붙인다.
줄마다 번호 n 과 앞 줄 지문 p 를 넣어 사슬을 만들고, 파일마다 `_heads/<상대 경로>.head`
에 마지막 줄 번호와 지문을 따로 적어 끝 줄 잘라내기 · 통째 삭제를 잡는다.

명령: mode · set <칸> <값> · verify [카드] · prune · check-approval
끝 코드: 0 됨 · 1 장부가 깨짐 · 2 쓰임 오류 · 3 원문 · 승인 대조 실패.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

if os.name == "nt":
    import msvcrt
else:
    import fcntl

KST = timezone(timedelta(hours=9))
RUNTIME_REL = "docs/harness/runtime/tasks"
GATE_REL = "docs/harness/policy/order_gate.json"
MODES = ("off", "log", "enforce")
BRIEF_MODES = ("start", "rewrite", "deny")

# 뺄 머리(기계 글)는 이 둘뿐이다. 그 밖의 꺾쇠 글은 사장님 글로 적는다([A1]).
MACHINE_HEADS = ("<task-notification", "<agent-message")

# 줄 종류와 칸 이름의 정본. 다른 파일은 이 표의 이름만 쓴다(§3.3).
LINE_KINDS: dict[str, dict[str, tuple[str, ...]]] = {
    "owner.jsonl": {
        "prompt": ("prompt_id", "text"),
        "ask": ("tool_use_id", "qs", "tag"),
        "answer": ("tool_use_id", "q", "picked"),
        "no-answer": ("tool_use_id", "q"),
        "closed": ("tool_use_id",),
    },
    "edits.jsonl": {
        "edit": ("path", "root", "tool", "agent_type", "sha", "existed", "tool_use_id"),
        "shell": ("path", "root", "sha", "tool_use_id"),
        "shell-commit": ("path", "root", "sha", "commit", "existed", "tool_use_id"),
    },
    "state.jsonl": {
        "pre": ("tool_use_id", "path", "existed"),
        "planner_call": ("tool_use_id",),
        "judge_call": ("tool_use_id", "card", "items", "tagged"),
        # 판정 일꾼이 시작할 때의 일꾼 번호([C]). Cursor 창의 PreToolUse 에는 transcript_path 가 없어
        # meta.json 을 못 찾으므로, SendMessage 의 받는 이가 판정 일꾼인지 이 줄로도 가린다.
        "judge_agent": ("agent_id",),
        "compact": ("count",),
        "promoted": (),
        "notified": ("what",),
    },
    "events.jsonl": {
        "open": ("base_commit",),
        "attached": ("session", "starts"),
        "moved": ("to",),
        "reopened": (),
        "closed": ("ends",),
        "order": ("pick", "text", "part"),
        "cover": ("mockup", "lines", "state", "viewport", "data", "sha", "anchor"),
        "clause": ("order", "index", "text"),
        "goal": ("criterion", "cmd", "for", "watch"),
        "check": ("item", "kind", "auto"),
        # 판정 줄들의 report 는 판정 일꾼 보고 글(verdicts/<agent>.md)의 sha256 이다([E1]).
        "verdict": ("item", "result", "evidence", "quote", "agent", "report"),
        "goal_check": ("item", "clause", "target", "measures", "counterexample", "result",
                       "agent", "report"),
        "new_area": ("file", "what", "result", "agent", "report"),
        "allow": ("item", "pick"),
        "short": ("item", "pick"),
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
        "gate": ("session", "card", "device", "rule", "would", "did", "ms", "reasons", "remaining"),
        "gate-set": ("field", "old", "new"),
        "pruned": ("what",),
        "unknown-head": ("session", "head"),
        # 셸이 장부를 건드렸는데 그 카드의 events 가 깨져 거기 못 적을 때([A3] 장부 감시).
        "tamper": ("session", "card", "file", "why"),
    },
    "hook_errors.jsonl": {"error": ("session", "device", "err", "notified")},
    "labels.jsonl": {"label": ("card", "device", "rule", "label", "report")},
}
COMMON_FIELDS = ("n", "p", "t", "by", "k")


class LedgerError(Exception):
    """장부 모양 · 쓰임 오류."""


def now_kst() -> str:
    """한국 시간 시각 글자."""
    return datetime.now(KST).isoformat(timespec="seconds")


# ---------------------------------------------------------------- 자리 찾기

_START: list[str] = []  # root_from 안에서만 차 있다


@contextmanager
def root_from(start: str | Path) -> Iterator[None]:
    """이 안에서는 `main_root()` 가 지금 폴더 대신 `start` 에서 뿌리를 찾는다(저장소 밖에서 부르는 도구용)."""
    _START.append(str(start))
    try:
        yield
    finally:
        _START.pop()


def main_root(start: str | Path | None = None) -> Path:
    """`.git` 을 거슬러 올라가 메인 체크아웃 뿌리를 파일만 읽어 찾는다(git 을 부르지 않는다)."""
    cur = Path(start or (_START[-1] if _START else os.getcwd())).resolve()
    for d in (cur, *cur.parents):
        g = d / ".git"
        if g.is_dir():
            return d
        if g.is_file():
            return _root_from_gitfile(g, d)
    raise LedgerError("저장소를 찾지 못했습니다")


def _root_from_gitfile(gitfile: Path, workdir: Path) -> Path:
    """작업 폴더의 `.git` 파일에서 공통 git 폴더를 따라가 메인 뿌리를 낸다."""
    text = gitfile.read_text(encoding="utf-8").strip()
    if not text.startswith("gitdir:"):
        return workdir
    gitdir = Path(text.split(":", 1)[1].strip())
    if not gitdir.is_absolute():
        gitdir = (workdir / gitdir).resolve()
    common = gitdir / "commondir"
    if common.is_file():
        gitdir = (gitdir / common.read_text(encoding="utf-8").strip()).resolve()
    return gitdir.parent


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
        self.fd = os.open(str(self.lock_path), os.O_RDWR | os.O_CREAT)
        if os.name == "nt":
            if os.fstat(self.fd).st_size == 0:
                os.write(self.fd, b"0")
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
    return hashlib.sha256(line_text.encode("utf-8")).hexdigest()[:16]


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8", newline="")
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 19:
                raise
            time.sleep(0.05)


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


def _head_problems(path: Path, lines: list[str]) -> list[str]:
    hp = head_path(path)
    if not hp.is_file():
        return ["`.head` 가 없습니다"] if lines else []
    try:
        head = json.loads(hp.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return ["`.head` 를 읽지 못했습니다"]
    if not path.is_file():
        return ["장부 파일이 통째로 없어졌습니다"]
    last = fingerprint(lines[-1]) if lines else "0"
    if head.get("n") != len(lines) or head.get("h") != last:
        return [f"끝이 어긋납니다(.head {head.get('n')}번 · 실제 {len(lines)}번)"]
    return []


def read_checked(path: Path | str) -> tuple[list[dict[str, Any]], list[str]]:
    """줄들과 깨진 곳 목록을 낸다. 깨진 곳이 비어 있어야 믿을 수 있다."""
    path = Path(path)
    with _Lock(path):
        lines = _raw_lines(path)
        rows, problems = _chain_problems(lines)
        problems += _head_problems(path, lines)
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
    if kind not in kinds_for(path):
        raise LedgerError(f"{path.name} 에 없는 줄 종류입니다: {kind}")
    bad = [k for k in fields if k in COMMON_FIELDS]
    if bad:
        raise LedgerError(f"공통 칸은 직접 줄 수 없습니다: {bad}")
    hp = head_path(path)
    with _Lock(path):
        lines = _raw_lines(path)
        _, problems = _chain_problems(lines)
        problems += _head_problems(path, lines)
        if problems:
            raise LedgerError(f"{path}: " + " · ".join(problems))
        prev = fingerprint(lines[-1]) if lines else "0"
        row = {"n": len(lines) + 1, "p": prev, "t": now_kst(), "by": by, "k": kind, **fields}
        text = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="") as fh:
            fh.write(text + "\n")
        head = {"n": row["n"], "h": fingerprint(text)}
        _atomic_write(hp, json.dumps(head) + "\n")
    return row


def is_machine_text(text: str) -> bool:
    """맨 앞이 기계 머리 둘 가운데 하나인 글인가. `<span` 같은 꺾쇠 글은 아니다."""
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


def _coerce(field: str, value: str) -> Any:
    if field == "mode" or field.startswith("devices."):
        allowed = MODES if field == "mode" else ("log", "enforce")
        if value not in allowed:
            raise LedgerError(f"{field} 값은 {'/'.join(allowed)} 중 하나여야 합니다")
        return value
    if field == "brief":
        if value not in BRIEF_MODES:
            raise LedgerError("brief 값은 start/rewrite/deny 중 하나여야 합니다")
        return value
    if field == "mockup_window":
        if not value.isdigit():
            raise LedgerError("mockup_window 는 0 이상의 정수여야 합니다")
        return int(value)
    raise LedgerError(f"바꿀 수 없는 칸입니다: {field}")


def set_field(field: str, value: str) -> dict[str, Any]:
    """`order_gate.json` 의 칸 하나를 바꾸고 `gate_log.jsonl` 에 남긴다."""
    new = _coerce(field, value)
    gate = load_gate()
    if field.startswith("devices."):
        old = gate.setdefault("devices", {}).get(field[8:])
        gate["devices"][field[8:]] = new
    else:
        old = gate.get(field)
        gate[field] = new
    _atomic_write(gate_path(), json.dumps(gate, ensure_ascii=False, indent=2) + "\n")
    append(tasks_root() / "_log" / "gate_log.jsonl", "gate-set", "order_ledger set",
           field=field, old=old, new=new)
    return gate


# ---------------------------------------------------------------- 명령줄

def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="order_ledger.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("mode")
    s = sub.add_parser("set")
    s.add_argument("field")
    s.add_argument("value")
    v = sub.add_parser("verify")
    v.add_argument("card", nargs="?")
    sub.add_parser("prune")
    c = sub.add_parser("check-approval")
    c.add_argument("--pick", required=True)
    c.add_argument("--card", required=True)
    c.add_argument("--items", default="")
    c.add_argument("--action", default="", choices=["", "닫기", "올리기"])
    return ap


def _cmd_verify(card: str | None) -> int:
    import order_ledger_checks as chk
    bad = chk.verify(card)
    for name, why in bad.items():
        print(f"깨짐 {name}: {' · '.join(why)}")
    if not bad:
        print("장부가 온전합니다")
    return 1 if bad else 0


def _cmd_approval(a: argparse.Namespace) -> int:
    items = {int(x) for x in re.findall(r"\d+", a.items)}
    import order_ledger_checks as chk
    ok, why = chk.check_approval(a.pick, a.card, items, a.action)
    print(why)
    return 0 if ok else 3


def main(argv: list[str] | None = None) -> int:
    """명령줄 들머리."""
    a = _build_parser().parse_args(argv)
    try:
        if a.cmd == "mode":
            print(mode())
        elif a.cmd == "set":
            set_field(a.field, a.value)
            print(f"{a.field} = {a.value}")
        elif a.cmd == "verify":
            return _cmd_verify(a.card)
        elif a.cmd == "prune":
            import order_ledger_checks as chk
            print(f"치운 것 {len(chk.prune())}개")
        else:
            return _cmd_approval(a)
    except LedgerError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
