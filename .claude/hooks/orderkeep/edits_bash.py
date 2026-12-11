"""Bash 앞뒤 재기와 장부 감시(설계서 [A3] `bash_pre` · `bash_post` · 실패한 Bash · 뒤에서 도는 Bash, U7a).

`edits.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 이름은 `edits` 에서 부른다.

- 앞(`bash_pre`): 큰 일 카드 창에서만 잰다. 명령이 도는 저장소를 찾고(처음 보는 폴더만 `git rev-parse`,
  찾은 뿌리는 창 폴더 `roots.json` 에 둔다), 그 저장소에서 `git status` 를 한 번 불러
  나온 파일과 `tasks/` 아래 파일의 크기 · 고친 시각을 `bash_pre/<tool_use_id>.json` 에 적는다.
- 뒤(`bash_post` · `bash_fail`): 같은 `tool_use_id` 의 앞 기록과 견줘 달라진 파일을 `shell` 줄로 적고,
  `tasks/` 아래 장부가 없어졌거나 줄었거나 사슬 · `.head` · 비교 보고서 지문이 어긋났으면 `tamper` 를 적는다.
  뒤에서 도는 Bash(`backgroundTaskId`)는 앞 기록을 지우지 않고 남겨 `bg_settle` 이 마저 견준다.
  `<task-notification>` 글에는 명령 글 · cwd 가 없으므로, 앞 기록에 `command` · `cwd` 를 함께 적어 두었다가
  `bg_settle` 이 꺼내 `bash_post` 와 같은 입력으로 원장 기록 · 커밋 옮기기를 부른다.
- 카드 없는 창의 뒤 훅은 `sync_commits` 가 줄을 적었을 때 카드를 여는 일만 한다.
"""

from __future__ import annotations

import inspect
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from . import edits as core

ol = core.ol
tcsl = core.tcsl

GIT_TIMEOUT = 10
SCREEN_DIRS = ("templates", "static")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")
_SAFE_RE = re.compile(r"[^A-Za-z0-9_.-]")


# ---------------------------------------------------------------- 작은 도우미

def pre_path(sid: str, tool_use_id: str) -> Path:
    return core.session_dir(sid) / "bash_pre" / (_SAFE_RE.sub("_", str(tool_use_id)) + ".json")


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _stat(path: Path) -> list[int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns]


def _response(payload: dict[str, Any]) -> dict[str, Any]:
    resp = payload.get("tool_response")
    if isinstance(resp, str):
        try:
            resp = json.loads(resp)
        except ValueError:
            return {}
    return resp if isinstance(resp, dict) else {}


# ---------------------------------------------------------------- 저장소 찾기 · git status

def folder_key(command: str, cwd: str | None, project: str) -> str:
    """명령이 도는 폴더 글자(`roots.json` 의 열쇠). git 을 부르지 않는다."""
    from effective_repo import native_path
    from guard_policy import first_cd_dir, git_command_dir
    from record_git_commit_ledger import recorded_git_actions

    actions = recorded_git_actions(command)
    raw = git_command_dir(command, actions[0]) if actions else first_cd_dir(command)
    base = native_path(cwd or project)
    target = base if raw is None else native_path(raw)
    if not os.path.isabs(target):
        target = os.path.join(base, target)
    return os.path.normcase(os.path.normpath(target))


def repo_for(sid: str, command: str, cwd: str | None, project: str) -> str | None:
    """명령이 도는 저장소 뿌리. 한 번 찾은 폴더는 `roots.json` 에서 꺼낸다(못 찾은 것도 None 으로 둔다)."""
    path = core.session_dir(sid) / "roots.json"
    roots = _load_json(path) or {}
    key = folder_key(command, cwd, project)
    if key in roots:
        return roots[key]
    from pre_command_head import shell_repo

    root = shell_repo(command, cwd, project)
    roots[key] = root
    core.dump_json(path, roots)
    return root


def git_status(repo: str, watch: list[str]) -> list[str]:
    """`git status --porcelain` 한 번으로 화면 폴더와 지켜볼 파일 가운데 바뀐 경로를 낸다."""
    cmd = ["git", "status", "--porcelain", "-z", "--untracked-files=all", "--",
           *SCREEN_DIRS, *watch]
    try:
        proc = subprocess.run(cmd, cwd=repo, capture_output=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    out: list[str] = []
    parts = proc.stdout.decode("utf-8", "replace").split("\0")
    i = 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        out.append(entry[3:])
        if entry[0] in "RC":
            i += 1  # -z 에서 옮긴 줄은 옛 경로가 다음 칸에 온다
    return out


def watch_files(data: Any) -> list[str]:
    """카드의 목표 기준(goal) 줄에 적힌 지켜볼 파일."""
    out: list[str] = []
    for row in data.events:
        if row.get("k") != "goal":
            continue
        w = row.get("watch") or []
        out += [w] if isinstance(w, str) else [str(x) for x in w]
    return sorted(set(out))


def tasks_snapshot() -> dict[str, list[int]]:
    """`tasks/` 아래 파일의 크기 · 고친 시각. 비교 사진과 앞 기록 폴더는 뺀다."""
    root = ol.tasks_root()
    snap: dict[str, list[int]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "bash_pre"]
        in_compare = os.path.basename(dirpath) == "compare"
        for name in filenames:
            if in_compare and name.lower().endswith(IMAGE_EXT):
                continue
            full = os.path.join(dirpath, name)
            st = _stat(Path(full))
            if st is not None:
                snap[Path(os.path.relpath(full, root)).as_posix()] = st
    return snap


# ---------------------------------------------------------------- 앞

def bash_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """큰 일 카드 창의 Bash 앞 기록. 카드가 없거나 가벼운 카드면 git 을 부르지 않고 끝낸다."""
    sid, tid = payload.get("session_id"), payload.get("tool_use_id")
    if not sid or not tid or not core.active():
        return None
    card = core.current_card(sid)
    project = core.project_root(payload)
    if not card or project is None:
        return None
    import task_card_state as tcs

    try:
        data = tcsl.load_card(card, project)
    except ol.LedgerError:
        return None
    if not tcs.is_big(data):
        return None
    command = str((payload.get("tool_input") or {}).get("command") or "")
    cwd = payload.get("cwd")
    repo = repo_for(sid, command, cwd, str(project))
    watch = watch_files(data)
    status = git_status(repo, watch) if repo else []
    rec = {"t": time.time(), "card": card, "repo": repo, "watch": watch, "bg": None,
           "command": command, "cwd": cwd if isinstance(cwd, str) else None,
           "files": {p: _stat(Path(repo) / p) for p in status} if repo else {},
           "tasks": tasks_snapshot()}
    core.dump_json(pre_path(sid, tid), rec)
    return rec


# ---------------------------------------------------------------- 장부 감시

def _card_for(rel: str, sid: str) -> str | None:
    """바뀐 장부 파일에 기대는 카드."""
    parts = rel.split("/")
    if parts[0] == "_heads":
        parts = parts[1:]
    if parts and not parts[0].startswith("_"):
        return parts[0]
    if len(parts) > 1 and parts[0] == "_sessions":
        return core.current_card(parts[1]) or core.current_card(sid)
    return core.current_card(sid)


def _pruned(rel: str) -> bool:
    log = ol.tasks_root() / "_log" / "gate_log.jsonl"
    try:
        rows = ol.read(log) if log.is_file() else []
    except ol.LedgerError:
        return False
    return any(r.get("k") == "pruned" and rel in str(r.get("what") or "") for r in rows)


def _same_report(report: str, rel: str, sub: str) -> bool:
    """`compare` 줄의 `report`(카드 폴더 기준 상대, 옛 줄은 절대 경로일 수 있다)가 이 파일인가. 이름만 맞추지 않는다."""
    rep = report.replace("\\", "/")
    return rep == sub or rep == rel or rep.endswith("/" + rel)


def _compare_problem(rel: str) -> str | None:
    """비교 보고서가 카드의 `compare` 줄 지문과 달라졌나."""
    card = rel.split("/", 1)[0]
    try:
        rows = ol.read(ol.tasks_root() / card / "events.jsonl")
    except (ol.LedgerError, OSError):
        return None
    sub = rel.split("/", 1)[1] if "/" in rel else rel  # 카드 폴더 기준 상대 경로(`compare/<때>-<번호>/report.json`)
    want = [r for r in rows if r.get("k") == "compare" and _same_report(str(r.get("report") or ""), rel, sub)]
    if not want:
        return None
    if core.sha256_file(ol.tasks_root() / rel) != want[-1].get("sha"):
        return "비교 보고서 지문이 compare 줄과 다릅니다"
    return None


def _ledger_problem(rel: str) -> str | None:
    path = ol.tasks_root() / rel
    if not path.exists() and not ol.head_path(path).exists():
        return None
    try:
        _, problems = ol.read_checked(path)
    except (ol.LedgerError, OSError) as exc:
        return f"장부를 읽지 못합니다: {exc}"
    return ("사슬이나 .head 가 어긋났습니다: " + problems[0]) if problems else None


def _findings(pre: dict[str, list[int]], now: dict[str, list[int]]) -> dict[str, str]:
    found: dict[str, str] = {}
    ledgers: set[str] = set()
    for rel, st in pre.items():
        cur = now.get(rel)
        if cur == st:
            continue
        if rel.endswith(".jsonl"):
            if cur is None:
                if not _pruned(rel):
                    found[rel] = "장부 파일이 없어졌습니다"
            elif cur[0] < st[0]:
                found[rel] = "장부 파일이 줄었습니다"
            else:
                ledgers.add(rel)
        elif rel.startswith("_heads/") and rel.endswith(".head"):
            ledgers.add(rel[len("_heads/"):-len(".head")])
        elif "/compare/" in rel:
            why = "비교 보고서가 없어졌습니다" if cur is None else None
            why = why or _compare_problem(rel)
            if why and not (cur is None and _pruned(rel)):
                found[rel] = why
    for rel in sorted(ledgers - set(found)):
        why = _ledger_problem(rel)
        if why:
            found[rel] = why
    return found


def watch_ledgers(sid: str, rec: dict[str, Any]) -> list[dict[str, Any]]:
    """앞 기록과 견줘 셸이 장부를 건드렸으면 `tamper` 를 적는다. 다른 창이 덧붙인 것은 걸지 않는다."""
    rows: list[dict[str, Any]] = []
    for rel, why in _findings(rec.get("tasks") or {}, tasks_snapshot()).items():
        card = _card_for(rel, sid)
        try:
            if not card:
                raise ol.LedgerError("카드 없음")
            rows.append(ol.append(ol.tasks_root() / card / "events.jsonl", "tamper", core.BY,
                                  file=rel, why=why))
        except ol.LedgerError:
            rows.append(ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "tamper", core.BY,
                                  session=sid, card=card, file=rel, why=why))
    return rows


# ---------------------------------------------------------------- 뒤

def _shell_rows(sid: str, tid: str, rec: dict[str, Any]) -> list[dict[str, Any]]:
    repo = rec.get("repo")
    if not repo:
        return []
    before = rec.get("files") or {}
    paths = sorted(set(before) | set(git_status(repo, rec.get("watch") or [])))
    now = {p: _stat(Path(repo) / p) for p in paths}
    rows: list[dict[str, Any]] = []
    for p in paths:
        if now[p] == before.get(p):
            continue
        try:
            rows.append(ol.append(core.session_dir(sid) / "edits.jsonl", "shell", core.BY, path=p,
                                  root=Path(repo).as_posix(), sha=core.sha256_file(Path(repo) / p),
                                  tool_use_id=tid))
        except ol.LedgerError:
            break  # 장부가 깨졌으면 감시가 이미 tamper 로 적었다
    rec["files"] = {**before, **now}
    return rows


def settle(sid: str, tid: str, rec: dict[str, Any], final: bool) -> list[dict[str, Any]]:
    """앞 기록과 견줘 적는다. `final` 이 아니면(뒤에서 도는 중) 기록을 지금 상태로 고쳐 남긴다."""
    rows = watch_ledgers(sid, rec)
    rows += _shell_rows(sid, tid, rec)
    card = core.current_card(sid)
    if card:
        core.tcsi.write_auto_items(card, core.BY)  # 셸이 고친 뒤에도 자동 항목을 줄로 남긴다
    path = pre_path(sid, tid)
    if final:
        try:
            path.unlink()
        except OSError:
            pass
    else:
        rec["bg"] = True
        rec["tasks"] = tasks_snapshot()
        core.dump_json(path, rec)
    return rows


def _card_lost(rec: Any) -> bool:
    """앞 기록이 "큰 일 카드가 열려 있었다"고 적었는데 그 카드 장부(`events.jsonl`)가 지금 없는가.

    카드가 열려 있었다는 사실은 `events.jsonl` 이 아니라 앞 기록(`card` 칸)에 기대어 안다.
    장부를 통째로 지우면 `current_card` 가 None 을 돌려주므로, 거기에만 기대면 감시를 건너뛴다(§9.1-34).
    """
    card = rec.get("card") if isinstance(rec, dict) else None
    return bool(card) and not (ol.tasks_root() / str(card) / "events.jsonl").exists()


def bash_post(payload: dict[str, Any], synced: list[dict] | None = None) -> list[dict[str, Any]]:
    """Bash 뒤. 카드 없는 창은 `synced` 가 있을 때 카드만 연다. 앞 기록이 없으면 할 일이 없다."""
    sid, tid = payload.get("session_id"), payload.get("tool_use_id")
    if not sid or not core.active():
        return []
    rec = _load_json(pre_path(sid, tid)) if tid else None
    if not core.current_card(sid):
        if _card_lost(rec):
            return settle(sid, tid, rec, final=not bool(_response(payload).get("backgroundTaskId")))
        if synced:
            root = synced[0].get("root")
            core.ensure_card(sid, Path(root) if root else None)
        return []
    if not isinstance(rec, dict):
        return []
    bg = bool(_response(payload).get("backgroundTaskId"))
    return settle(sid, tid, rec, final=not bg)


def bash_fail(payload: dict[str, Any],
              commits: Callable[[], list[dict] | None] | None = None) -> list[dict[str, Any]]:
    """실패한 Bash 뒤(`error` 가 오고 `tool_response` 는 없다). 하는 일은 `bash_post` 와 같다.

    `commits` 는 원장 기록(`record_commit_ledger.process`)과 `sync_commits` 를 부르고 새 줄을 돌려주는
    자리다. 실제 연결은 U20 이 하고, 시험은 여기에 가짜를 넣는다.
    """
    synced = commits() if commits else None
    return bash_post(payload, synced)


def _settle_payload(sid: str, tid: str, rec: dict[str, Any]) -> dict[str, Any]:
    """알림 글에는 없는 명령 글 · cwd 를 앞 기록에서 꺼내 `bash_post` 입력처럼 꾸민다."""
    payload: dict[str, Any] = {"session_id": sid, "tool_use_id": tid, "hook_event_name": "PostToolUse",
                               "tool_name": "Bash", "tool_input": {"command": str(rec.get("command") or "")}}
    if isinstance(rec.get("cwd"), str):
        payload["cwd"] = rec["cwd"]
    return payload


def _run_commits(commits: Callable[..., list[dict] | None] | None,
                 payload: dict[str, Any] | None) -> list[dict] | None:
    """`commits` 가 입력을 받는 꼴이면 꾸민 입력을 넘기고, 아니면 옛 방식대로 그냥 부른다."""
    if commits is None:
        return None
    if payload is not None:
        try:
            inspect.signature(commits).bind(payload)
        except TypeError:
            pass
        else:
            return commits(payload)
    return commits()


def bg_settle(tool_use_id: str, session: str | None = None,
              commits: Callable[..., list[dict] | None] | None = None) -> list[dict[str, Any]]:
    """뒤에서 돈 Bash 가 끝났다는 `<task-notification>` 뒤: 남겨 둔 앞 기록과 견주고 지운다.

    앞 기록에 적어 둔 명령 글 · cwd 로 `commits` 를 불러 `bash_post` 와 같은 길을 탄다. 앞 기록이 없으면
    (큰 일 카드 창이 아니었거나 이미 정리됐으면) 장부는 건드리지 않고 조용히 끝낸다.
    """
    sid = session or ol.session_id()
    if not sid or not tool_use_id or not core.active():
        return []
    rec = _load_json(pre_path(sid, tool_use_id))
    synced = _run_commits(commits, _settle_payload(sid, tool_use_id, rec) if isinstance(rec, dict) else None)
    if synced and not core.current_card(sid):
        root = synced[0].get("root")
        core.ensure_card(sid, Path(root) if root else None)
    if not isinstance(rec, dict):
        return []
    return settle(sid, tool_use_id, rec, final=True)
