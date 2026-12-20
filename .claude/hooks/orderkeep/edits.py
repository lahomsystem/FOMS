"""고친 파일 장부와 카드 자동 열기(설계서 [A3] 적기 · §3.2 · §3.3, U7a).

공개 함수
- `open_card(payload)` — 고치려는 것이 저장소 파일인데 이 창에 열린 카드가 없으면 가벼운 카드를 연다.
  같은 턴 안(닫은 뒤 사장님 글이 아직 안 옴)이면 닫은 카드를 다시 연다. `gate.edit_pre`(U7b)가 부른다.
- `note_pre(payload)` — `state.jsonl` 에 `pre` 줄(tool_use_id · 경로 · 고치기 전에 있던 파일인지).
- `edit_post(payload)` — PostToolUse(`Edit|Write|NotebookEdit`). `edits.jsonl` 에 `edit` 줄.
- `bash_pre` · `bash_post` · `bash_fail` · `bg_settle` — Bash 앞뒤 재기와 장부 감시(`edits_bash.py`).
- `handle(payload)` — 훅 입력 하나를 위 함수로 나눠 보낸다. 고장은 `hook_errors.jsonl` 에 적고 넘긴다.

git 을 부르지 않는다. 저장소 뿌리와 HEAD 는 `.git` 을 거슬러 파일로 읽는다(§3.1-6).
켜는 방식이 `off` 면 아무것도 하지 않는다. `log` 와 `enforce` 에서는 똑같이 적는다(적기는 막는 일이 아니다).
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
from sha_builtin import sha256  # noqa: E402
import task_card_state_items as tcsi  # noqa: E402
import task_card_state_load as tcsl  # noqa: E402

DEVICE = "edits"
BY = "orderkeep.edits"
EDIT_TOOLS = ("Edit", "Write", "NotebookEdit")
RUNTIME_PREFIX = "docs/harness/runtime/"
_TOOL_USE_ID_RE = re.compile(r"<tool-use-id>\s*([^<\s]+)\s*</tool-use-id>")


# ---------------------------------------------------------------- 자리 찾기

def active() -> bool:
    """켜는 방식이 off 가 아니면 참."""
    return ol.mode(DEVICE) != "off"


def session_dir(sid: str) -> Path:
    """창 폴더(`tasks/_sessions/<창 번호>`)."""
    return ol.tasks_root() / "_sessions" / sid


def card_file(sid: str) -> Path:
    return session_dir(sid) / "card"


def _norm(path: str | Path) -> str:
    return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))


def project_root(payload: dict[str, Any]) -> Path | None:
    """메인 체크아웃 뿌리. `CLAUDE_PROJECT_DIR` 가 먼저, 없으면 훅 입력 cwd 에서 거슬러 찾는다."""
    start = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    try:
        return ol.main_root(start)
    except (ol.LedgerError, OSError):
        return None


def _work_root_of(path: Path) -> Path | None:
    """파일이 든 작업 폴더 뿌리(`.git` 이 폴더든 파일이든 처음 만나는 곳)."""
    for d in (path.parent, *path.parent.parents):
        if (d / ".git").exists():
            return d
    return None


def repo_file(raw: str | None, payload: dict[str, Any]) -> tuple[Path, str] | None:
    """저장소 파일이면 (작업 폴더 뿌리, 그 뿌리에서 본 경로), 아니면 None(§3.1-8).

    메인 체크아웃이나 같은 저장소의 세션 작업 폴더 안이고 `docs/harness/runtime/` 밖이어야 한다.
    scratchpad 같은 저장소 밖 파일은 None 이라 카드를 열지 않는다.
    """
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        p = Path(payload.get("cwd") or os.getcwd()) / p
    p = Path(os.path.normpath(os.path.abspath(str(p))))
    work = _work_root_of(p)
    main = project_root(payload)
    if work is None or main is None:
        return None
    try:
        if _norm(ol.main_root(work)) != _norm(main):
            return None
    except (ol.LedgerError, OSError):
        return None
    rel = Path(os.path.relpath(str(p), str(work))).as_posix()
    if rel.startswith("../") or rel.lower().startswith(RUNTIME_PREFIX):
        return None
    return work, rel


def edit_target(payload: dict[str, Any]) -> str | None:
    """Edit · Write 는 `file_path`, NotebookEdit 는 `notebook_path`."""
    ti = payload.get("tool_input") or {}
    return ti.get("file_path") or ti.get("notebook_path")


def read_head(work_root: Path) -> str:
    """작업 폴더의 HEAD 커밋을 git 을 부르지 않고 파일로 읽는다. 못 읽으면 빈 글자."""
    g = work_root / ".git"
    try:
        if g.is_file():
            text = g.read_text(encoding="utf-8").strip()
            gitdir = Path(text.split(":", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = (work_root / gitdir).resolve()
        else:
            gitdir = g
        common = gitdir
        if (gitdir / "commondir").is_file():
            common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
        head = (gitdir / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref:"):
            return head
        ref = head.split(":", 1)[1].strip()
        for base in (gitdir, common):
            if (base / ref).is_file():
                return (base / ref).read_text(encoding="utf-8").strip()
        packed = common / "packed-refs"
        if packed.is_file():
            for line in packed.read_text(encoding="utf-8").splitlines():
                if line.endswith(" " + ref):
                    return line.split(" ", 1)[0]
    except (OSError, IndexError):
        return ""
    return ""


def sha256_file(path: Path) -> str:
    try:
        return sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


# ---------------------------------------------------------------- 카드

def current_card(sid: str) -> str | None:
    """`card` 파일에 적힌, 지금 열려 있고 이 창이 붙은 카드 이름. 비었거나 닫혔거나 이 창이 안 붙은 카드면 None.

    셸이 `card` 파일을 열린 남의 카드로 바꿔도 이 창의 카드로 치지 않는다 — 그러면 다음 고치기에서 `ensure_card` 가
    이 창의 닫힌 카드를 다시 열거나 새 카드를 연다(붙는 길 `task_card.py open · attach` 는 `attached` 를 먼저 적는다).
    """
    try:
        name = card_file(sid).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not name:
        return None
    events = ol.tasks_root() / name / "events.jsonl"
    if not events.is_file():
        return None
    got = _card_ranges(events)
    if got is None:
        return name  # 깨진 카드도 붙은 채로 둔다 — 읽는 쪽이 "깨짐"으로 보인다
    status, ranges = got
    return name if status == "open" and sid in ranges else None


#: 한 훅 안에서 같은 카드 장부를 여러 번 읽지 않게(뒤 훅이 `current_card` 를 세 번 부른다 — 12-16 훅 빠르게 셋째).
#: 열쇠는 읽기 전에 잰 장부와 끝 표시의 (크기, 고친 시각, 파일 번호). 그 사이 줄이 붙거나 바꿔 넣으면 다시 읽는다.
_RANGES_MEMO: dict[str, tuple[Any, Any]] = {}


def _file_key(path: Path) -> tuple[int, int, int] | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_size, st.st_mtime_ns, st.st_ino)


def _card_ranges(events: Path) -> tuple[str, dict[str, Any]] | None:
    """`ranges_from_events(ol.read(events))`. 깨진 장부면 None. 프로세스 안에서만 기억한다."""
    key = (_file_key(events), _file_key(ol.head_path(events)))
    hit = _RANGES_MEMO.get(str(events))
    if hit is not None and key[0] is not None and hit[0] == key:
        return hit[1]
    try:
        got: Any = tcsl.ranges_from_events(ol.read(events))
    except ol.LedgerError:
        got = None
    _RANGES_MEMO[str(events)] = (key, got)
    return got


def _write_card_file(sid: str, name: str) -> None:
    f = card_file(sid)
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="") as fh:
        fh.write(name + "\n")


def _closed_cards(sid: str) -> tuple[dict[str, int], tuple[str, dict[str, int]] | None]:
    """이 창이 붙었던 닫힌 카드를 훑어 (새 범위의 시작 줄 번호 셋, 가장 늦게 닫힌 (카드, 끝 줄 번호))."""
    floor = {f: 1 for f in tcsl.FILES}
    last: tuple[str, dict[str, int]] | None = None
    best = -1
    root = ol.tasks_root()
    for d in (sorted(root.iterdir()) if root.is_dir() else []):
        ev = d / "events.jsonl"
        if d.name.startswith("_") or not ev.is_file():
            continue
        try:
            status, ranges = tcsl.ranges_from_events(ol.read(ev))
        except ol.LedgerError:
            continue
        if status != "closed" or sid not in ranges:
            continue
        ends = {f: ranges[sid][f][1] for f in tcsl.FILES if ranges[sid][f][1] is not None}
        for f, end in ends.items():
            floor[f] = max(floor[f], end + 1)
        weight = sum(ends.values())
        if weight > best:
            best, last = weight, (d.name, ends)
    return floor, last


def _owner_spoke_since(sid: str, end_owner: int | None) -> bool:
    """닫은 뒤(`end_owner` 줄 다음부터) 사장님 글(기계 글 말고)이 왔나."""
    path = session_dir(sid) / "owner.jsonl"
    if not path.is_file():
        return False
    try:
        rows = ol.read(path)
    except ol.LedgerError:
        return True  # 깨진 장부로는 같은 턴인지 모른다 — 새 카드가 안전하다
    for r in rows:
        if int(r.get("n") or 0) > (end_owner or 0) and r.get("k") == "prompt" \
                and not ol.is_machine_text(str(r.get("text") or "")):
            return True
    return False


def _new_name(sid: str) -> str:
    base = f"w-{datetime.now(ol.KST):%m%d}-{sid[:8]}"
    name, i = base, 1
    while (ol.tasks_root() / name).exists():
        i += 1
        name = f"{base}-{i}"
    return name


def ensure_card(sid: str, work_root: Path | None) -> str:
    """이 창의 열린 카드 이름. 없으면 같은 턴이면 다시 열고, 아니면 가벼운 카드를 새로 연다."""
    name = current_card(sid)
    if name:
        return name
    from .status import has_pending
    if has_pending(session_dir(sid)):  # 미뤄 둔 셸 뒤 기록을 카드를 바꾸기 전에 합류한다 — 닫힌 카드 몫은 버린다(`edits_defer`)
        from . import edits_defer
        edits_defer.join([sid])
    floor, last = _closed_cards(sid)
    if last and not _owner_spoke_since(sid, last[1].get("owner")):
        ol.append(ol.tasks_root() / last[0] / "events.jsonl", "reopened", BY, session=sid)
        _write_card_file(sid, last[0])
        return last[0]
    name = _new_name(sid)
    events = ol.tasks_root() / name / "events.jsonl"
    ol.append(events, "open", BY, base_commit=read_head(work_root) if work_root else "")
    ol.append(events, "attached", BY, session=sid, starts=floor)
    _write_card_file(sid, name)
    return name


def open_card(payload: dict[str, Any]) -> str | None:
    """고치려는 것이 저장소 파일이면 이 창의 카드를 열어(없으면) 그 이름을, 아니면 None 을 돌려준다."""
    sid = payload.get("session_id")
    if not sid or not active():
        return None
    hit = repo_file(edit_target(payload), payload)
    if hit is None:
        return None
    return ensure_card(sid, hit[0])


def note_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """고치기 직전 `pre` 줄. 저장소 파일이 아니면 적지 않는다."""
    sid = payload.get("session_id")
    if not sid or not active():
        return None
    raw = edit_target(payload)
    hit = repo_file(raw, payload)
    if hit is None:
        return None
    work, rel = hit
    return ol.append(session_dir(sid) / "state.jsonl", "pre", BY,
                     tool_use_id=payload.get("tool_use_id"), path=rel,
                     existed=(work / rel).exists())


def _pre_existed(sid: str, tool_use_id: Any) -> bool | None:
    path = session_dir(sid) / "state.jsonl"
    if not tool_use_id or not path.is_file():
        return None
    try:
        rows = ol.read(path)
    except ol.LedgerError:
        return None
    pre = [r for r in rows if r.get("k") == "pre" and r.get("tool_use_id") == tool_use_id]
    return pre[-1].get("existed") if pre else None


def edit_post(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Edit · Write · NotebookEdit 뒤: 저장소 파일이면 `edit` 줄을 적는다(카드가 없으면 연다)."""
    sid = payload.get("session_id")
    if not sid or not active() or payload.get("tool_name") not in EDIT_TOOLS:
        return None
    hit = repo_file(edit_target(payload), payload)
    if hit is None:
        return None
    work, rel = hit
    from .status import touch_repo
    touch_repo(session_dir(sid), work)  # 셸 앞 훅이 이 저장소의 앞선 결과(캐시)를 앞 상태로 쓰지 않게(`edits_defer`)
    card = ensure_card(sid, work)
    tid = payload.get("tool_use_id")
    row = ol.append(session_dir(sid) / "edits.jsonl", "edit", BY, path=rel,
                    root=work.as_posix(), tool=payload.get("tool_name"),
                    agent_type=payload.get("agent_type"), sha=sha256_file(work / rel),
                    existed=_pre_existed(sid, tid), tool_use_id=tid)
    tcsi.write_auto_items(card, BY, project_root(payload))  # 자동 항목을 줄로 남겨 판정이 받게 한다
    return row


# ---------------------------------------------------------------- Bash 길(edits_bash.py)

def bash_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """PreToolUse(`Bash`). 큰 일 카드 창에서만 앞 기록을 남긴다."""
    from . import edits_bash
    return edits_bash.bash_pre(payload)


def bash_post(payload: dict[str, Any], synced: list[dict] | None = None) -> list[dict[str, Any]]:
    """PostToolUse(`Bash`). `synced` 는 바로 앞에서 `sync_commits` 가 적은 줄(카드 없는 창의 카드 열기용)."""
    from . import edits_bash
    return edits_bash.bash_post(payload, synced)


def bash_fail(payload: dict[str, Any],
              commits: Callable[[], list[dict] | None] | None = None) -> list[dict[str, Any]]:
    """PostToolUseFailure(`Bash`). `commits` 는 원장 기록 + `sync_commits` 를 부르는 자리(U20 이 넣는다)."""
    from . import edits_bash
    return edits_bash.bash_fail(payload, commits)


def bg_settle(tool_use_id: str, session: str | None = None,
              commits: Callable[[], list[dict] | None] | None = None) -> list[dict[str, Any]]:
    """뒤에서 돈 Bash 가 끝났다는 알림 뒤: 남겨 둔 앞 기록과 다시 견준다."""
    from . import edits_bash
    return edits_bash.bg_settle(tool_use_id, session, commits)


def notified_tool_use_ids(prompt: str) -> list[str]:
    """`<task-notification>` 글에서 `<tool-use-id>` 값들을 꺼낸다(기계 글이 아니면 빈 목록)."""
    text = prompt or ""
    if not text.lstrip().startswith("<task-notification"):
        return []
    return _TOOL_USE_ID_RE.findall(text)


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """훅 입력 하나를 맞는 함수로 보낸다. 출력할 것은 없다(적기만 한다)."""
    ev, tool = payload.get("hook_event_name"), payload.get("tool_name")
    try:
        if ev == "PostToolUse" and tool in EDIT_TOOLS:
            edit_post(payload)
        elif ev == "PreToolUse" and tool == "Bash":
            bash_pre(payload)
        elif ev == "PostToolUse" and tool == "Bash":
            bash_post(payload)
        elif ev == "PostToolUseFailure" and tool == "Bash":
            bash_fail(payload)
        elif ev == "UserPromptSubmit":
            for tid in notified_tool_use_ids(str(payload.get("prompt") or "")):
                bg_settle(tid, payload.get("session_id"))
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], payload.get("session_id"))
        except Exception:  # noqa: BLE001
            pass
    return None


def dump_json(path: Path, obj: Any) -> None:
    """작은 상태 파일(앞 기록 · roots.json)을 통째로 쓴다."""
    ol.atomic_write(path, json.dumps(obj, ensure_ascii=False))
