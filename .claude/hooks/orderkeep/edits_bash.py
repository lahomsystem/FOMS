"""Bash 앞뒤 재기와 장부 감시(설계서 [A3] `bash_pre` · `bash_post` · 실패한 Bash · 뒤에서 도는 Bash, U7a).

`edits.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 이름은 `edits` 에서 부른다.

- 앞(`bash_pre`): 큰 일 카드 창에서만 잰다. 명령이 도는 저장소를 찾고(처음 보는 폴더만 `git rev-parse`,
  찾은 뿌리는 창 폴더 `roots.json` 에 둔다), 그 저장소 전체에 `git status` 를 한 번 불러
  나온 파일과 `tasks/` 아래 파일의 크기 · 고친 시각을 `bash_pre/<tool_use_id>.json` 에 적는다.
- 뒤(`bash_post` · `bash_fail`): 같은 `tool_use_id` 의 앞 기록과 (크기, 고친 시각)을 견줘 달라진 파일만
  `shell` 줄로 적고(앞에서 이미 dirty 였고 그대로인 남의 파일은 뺀다 — 본문 `edits_shell.py`),
  `tasks/` 아래 장부가 없어졌거나 줄었거나 사슬 · `.head` · 비교 보고서 지문이 어긋났으면 `tamper` 를 적는다.
  뒤에서 도는 Bash(`backgroundTaskId`)는 앞 기록을 지우지 않고 남겨 `bg_settle` 이 마저 견준다
  (본문은 `edits_sweep.py`). 끝난 명령의 앞 기록은 `claim_pre` 로 이름을 바꿔 먼저 쥔 쪽 하나만 맞춘다.
- 카드 없는 창의 뒤 훅은 `sync_commits` 가 줄을 적었을 때 카드를 여는 일만 한다.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable

from . import edits as core
from .status import (GIT_TIMEOUT, StatusFailed, cache_entry, claim_rename, defer_on, drop_prefetch,  # noqa: F401 — 밖에서 edits_bash.<이름> 으로 쓴다
                     folder_key, git_status, pre_name, prefetch_status, prefetch_t0)

ol = core.ol
tcsl = core.tcsl

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")
#: 원장에 적는 git 동작의 이름(`record_git_commit_ledger._GIT_ACTION_RE` 와 같다 — 시험이 맞춰 본다). 이 글자가 하나도 없는
#: 명령은 커밋을 만들 수 없으니 `pre_command_head` 를 불러오지 않는다(12-20).
RECORDED_ACTION_WORDS = ("commit", "cherry-pick", "revert", "merge")


# ---------------------------------------------------------------- 작은 도우미

def pre_path(sid: str, tool_use_id: str) -> Path:
    return core.session_dir(sid) / "bash_pre" / pre_name(tool_use_id)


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

def repo_for(sid: str, command: str, cwd: str | None, project: str) -> str | None:
    """명령이 도는 저장소 뿌리. 한 번 찾은 폴더는 `roots.json` 에서 꺼낸다(못 찾은 것도 None 으로 둔다)."""
    path = core.session_dir(sid) / "roots.json"
    roots = got if isinstance(got := _load_json(path), dict) else {}  # 목록 꼴 등은 버리고 새로 찾는다
    key = folder_key(command, cwd, project)
    if key in roots:
        return roots[key]
    low = command.lower()
    if any(word in low for word in RECORDED_ACTION_WORDS):  # 커밋을 만들 수 있는 명령만 무거운 쪽을 부른다
        from pre_command_head import shell_repo

        root = shell_repo(command, cwd, project)
    else:
        from effective_repo import plain_shell_repo

        root = plain_shell_repo(command, cwd, project)
    roots[key] = root
    core.dump_json(path, roots)
    return root


def watch_files(data: Any) -> list[str]:
    """카드의 목표 기준(goal) 줄에 적힌 지켜볼 파일."""
    out: list[str] = []
    for row in data.events:
        if row.get("k") != "goal":
            continue
        w = row.get("watch") or []
        out += [w] if isinstance(w, str) else [str(x) for x in w]
    return sorted(set(out))


def watched_rel(rel: str) -> bool:
    """`_findings` 가 들여다보는 파일인가 — 장부 후보(`.jsonl`) · 끝 표시(`_heads/**.head`) · 못 옮긴 tamper 기록 ·
    비교 보고서 폴더(`/compare/`). `_findings` 의 네 갈래와 글자 그대로 같다. 나머지(잠금 `.lock` · `ORDER.md` ·
    지문 칸 등)는 바뀌거나 없어져도 `_findings` 가 아무것도 적지 않으므로 사진에 넣지 않는다(12-16 훅 빠르게 셋째 —
    파일마다 `os.stat` 이 드는데 절반이 이런 파일이었다)."""
    return (rel.endswith(".jsonl") or (rel.startswith("_heads/") and rel.endswith(".head"))
            or (rel.startswith("_sessions/") and rel.endswith("/" + tcsl.PENDING_NAME)) or "/compare/" in rel)


def tasks_snapshot(skip_closed: bool = False) -> dict[str, list[int]]:
    """`tasks/` 아래 감시할 파일(`watched_rel`)의 크기 · 고친 시각. 비교 사진과 앞 기록 폴더는 뺀다.

    `skip_closed` 이면 닫힌 카드 폴더로는 내려가지 않는다(12-20: 닫힌 카드 하나의 비교 보고서가 799개라 명령마다
    75~110ms 가 들었다. 닫힌 카드는 판정에 쓰지 않는다). 훅은 이 길로 부른다. 안 주면 `os.walk` 와 같은 결과 ·
    같은 순서를 낸다(`tasks_walk`, 12-18)."""
    from .tasks_walk import snapshot
    return snapshot(str(ol.tasks_root()), watched_rel, IMAGE_EXT, skip_closed)


def _left_out(rel: str) -> bool:
    """사진에서 빠졌지만 파일은 그대로 있다 — 명령이 도는 사이 카드가 닫혀 닫힌 카드 폴더를 건너뛴 것이지 장부가
    없어진 게 아니다(파일 자리에 폴더가 들어선 것은 파일이 아니라서 여기에 걸리지 않는다)."""
    return (ol.tasks_root() / rel).is_file()


# ---------------------------------------------------------------- 앞

#: 앞 기록이 이보다 오래 그대로면 임자 없는 찌꺼기다(뒤에서 돈 명령의 알림이 끝내 안 온 것). 하루.
PRE_STALE_SECONDS = 24 * 3600
#: 앞 기록 치우기를 마지막으로 한 때(고친 시각). 모든 창 폴더를 훑는 일은 하루 한 번만 한다.
PRUNE_STAMP = "bash_pre_prune.stamp"


def prune_stale_pre_daily(now: float | None = None) -> int:
    """`prune_stale_pre` 를 하루 한 번만 부른다. 창이 많으면 훑는 데만 수십 ms 가 들어 Bash 마다 하지 않는다."""
    t = time.time() if now is None else now
    stamp = ol.tasks_root() / "_log" / PRUNE_STAMP
    try:
        if t - stamp.stat().st_mtime < PRE_STALE_SECONDS:
            return 0
    except OSError:
        pass
    try:  # 먼저 찍어 두어 같은 때 들어온 다른 훅이 또 훑지 않게 한다. 못 찍어도 치우기는 한다
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.touch()
        os.utime(stamp, (t, t))
    except OSError:
        pass
    return prune_stale_pre(t)


def prune_stale_pre(now: float | None = None) -> int:
    """모든 창의 `bash_pre/` 에서 하루 넘게 손대지 않은 앞 기록을 지운다. 치운 개수를 낸다.

    뒤에서 도는 명령은 앞 기록을 남겨 두고 알림이 와야 지우는데, 알림이 안 오면 영영 쌓인다.
    고친 시각이 하루 안인 것(지금 도는 명령)은 건드리지 않는다. 실패는 삼킨다. `bash_post/` 는 합류부터(`edits_defer`).
    """
    cutoff = (time.time() if now is None else now) - PRE_STALE_SECONDS
    removed = 0
    try:
        folders = [d / "bash_pre" for d in (ol.tasks_root() / "_sessions").iterdir()]
    except OSError:
        return 0
    for folder in folders:
        try:
            files = [*folder.glob("*.json"), *folder.glob("*.claim"), *folder.glob("*.out*"), *folder.glob("*.lock")]  # 쥔 채 죽은 기록 · 떨어진 git 결과 · 쥐기 표시도
        except OSError:
            continue
        for f in files:
            try:
                if f.stat().st_mtime < cutoff:
                    f.unlink()
                    removed += 1
            except OSError:
                continue
    from . import edits_defer
    return removed + edits_defer.sweep_stale(cutoff)


def bash_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """큰 일 카드 창의 Bash 앞 기록. 카드가 없거나 가벼운 카드면 git 을 부르지 않고 끝낸다."""
    sid, tid = payload.get("session_id"), payload.get("tool_use_id")
    if not sid or not tid or not core.active():
        return None
    card = core.current_card(sid)
    project = core.project_root(payload)
    if not card or project is None:
        return None
    command = str((payload.get("tool_input") or {}).get("command") or "")
    cwd = payload.get("cwd")
    # 저장소 뿌리를 이미 알면 git status 를 먼저 띄워 두고 카드 읽기 · 장부 사진과 겹쳐 돌린다(12-14 훅 빠르게).
    # 가벼운 카드라 쓰지 않게 되면 `drop_prefetch` 가 죽인다. 모르는 뿌리는 예전처럼 카드를 본 뒤에 찾는다.
    known = _load_json(core.session_dir(sid) / "roots.json")  # 사전 꼴이 아니면 미리 띄우지 않고 예전 길로 간다
    early_repo = known.get(folder_key(command, cwd, str(project))) if isinstance(known, dict) else None
    # git status 앞 — 이보다 늦게 고친 파일만 이 명령이 손댔을 수 있다. 훅 시작에 이미 띄웠으면 그 띄운 때를 쓴다
    t0_ns = (prefetch_t0(early_repo) or time.time_ns()) if early_repo else None
    try:
        if not (defer_on() and cache_entry(core.session_dir(sid), early_repo)):  # 캐시를 앞 상태로 쓸 때는 git 을 안 띄운다
            prefetch_status(early_repo)
        return _bash_pre_card(sid, tid, card, project, command, cwd, t0_ns, payload)
    finally:
        drop_prefetch()


def _bash_pre_card(sid: str, tid: str, card: str, project: Any, command: str, cwd: Any,
                   t0_ns: int | None, payload: dict[str, Any]) -> dict[str, Any] | None:
    from . import pre_fp

    watch = pre_fp.big_watch(card, project, watch_files)  # 큰 일이 아니거나 없는 카드면 None(지문이 같으면 안 읽는다)
    if watch is None:
        return None
    repo = repo_for(sid, command, cwd, str(project))
    if t0_ns is None:
        t0_ns = time.time_ns()
    from . import edits_defer, edits_shell, edits_tamper
    cached = edits_defer.cached_baseline(sid, repo, t0_ns)  # 앞선 결과(캐시)가 있으면 git 없이 그것을 앞 상태로 쓴다
    if not cached:
        prefetch_status(repo)  # 이미 띄운 것이 있으면 그대로 둔다 — git 이 도는 동안 장부 사진 · 남겨 둔 tamper 를 잰다
    early = {"pending_n": edits_tamper.pending_count(sid), "pending_sig": edits_tamper.pending_sig(sid),
             "tasks": tasks_snapshot(True)}
    status = git_status(repo, watch) if repo and not cached else []
    if repo and not cached and defer_on() and not isinstance(status, StatusFailed):
        edits_defer.remember(sid, repo, t0_ns, status)
    rec = {"t": time.time(), "card": card, "repo": repo, "watch": watch, "bg": None,
           "pending_n": early["pending_n"], "pending_sig": early["pending_sig"],
           "command": command, "cwd": cwd if isinstance(cwd, str) else None,
           **(cached or edits_shell.baseline(repo, status, t0_ns)), "tasks": early["tasks"]}
    core.dump_json(pre_path(sid, tid), rec)
    try:
        prune_stale_pre_daily()
    except Exception:  # 치우기가 막혀도 앞 기록 적기는 그대로
        pass
    transcript = payload.get("transcript_path")
    if isinstance(transcript, str) and transcript:
        # 일꾼이 뒤로 보낸 명령은 알림이 프롬프트로 안 온다 — 대화 기록에서 줍는다. 여기엔 커밋 옮기기가
        # 없으니 git 이 든 명령은 턴 끝 줍기에 넘기고, 방금 부른 git status 는 같은 저장소 기록에 같이 쓴다
        cache = {(repo, tuple(watch)): status} if repo and not cached else {}
        bg_sweep(sid, transcript, defer_git=True, status_cache=cache)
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
    """`prune` 이 치운 창 폴더(`what` 에 폴더 이름)의 파일인가. 글자를 정확히 견준다.

    Bash 앞 기록(`<창>/bash_pre/<파일>`)은 감시 사진(`tasks_snapshot`)에서 빠지므로 여기까지 오지 않는다."""
    parts = rel.split("/")[1:] if rel.startswith("_heads/") else rel.split("/")
    if len(parts) < 2 or parts[0] != "_sessions":
        return False
    log = ol.tasks_root() / "_log" / "gate_log.jsonl"
    try:
        rows = ol.read(log) if log.is_file() else []
    except ol.LedgerError:
        return False
    return any(r.get("k") == "pruned" and parts[1] in {str(w) for w in r.get("what") or []} for r in rows)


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
    from order_ledger_checks import is_ledger_rel

    found: dict[str, str] = {}
    ledgers: set[str] = set()
    for rel, st in pre.items():
        cur = now.get(rel)
        if cur == st or (cur is None and _left_out(rel)):
            continue
        head = f"_heads/{rel}.head"
        if is_ledger_rel(rel, head in pre or head in now):  # 사슬 없는 기록 파일(옛 `hook_ms.jsonl`)은 장부가 아니다
            if cur is None:
                if not _pruned(rel):
                    found[rel] = "장부 파일이 없어졌습니다"
            elif cur[0] < st[0]:
                found[rel] = "장부 파일이 줄었습니다"
            else:
                ledgers.add(rel)
        elif rel.startswith("_heads/") and rel.endswith(".head"):
            ledgers.add(rel[len("_heads/"):-len(".head")])
        elif rel.startswith("_sessions/") and rel.endswith("/" + tcsl.PENDING_NAME):
            if cur is None and not _pruned(rel):  # 훅은 다 적어도 지우지 않고 `[]` 로 둔다(`edits_tamper._save`)
                found[rel] = "아직 장부에 못 옮긴 tamper 기록 파일이 없어졌습니다"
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
    """앞 기록과 견줘 셸이 장부를 건드렸으면 `tamper` 를 적는다. 다른 창이 덧붙인 것은 걸지 않는다.

    견주기 전에 못 적고 남겨 둔 `tamper` 부터 다시 적고, `card` 파일이 열린 카드를 놓쳤는지 본다(`edits_tamper`).
    카드 장부와 `gate_log` 가 함께 깨져 적을 데가 없으면 창 폴더에 "아직 장부에 못 옮긴 기록"으로 남긴다 — 예외로 흘려보내면 흔적이 없다.
    """
    from . import edits_tamper as et

    rows: list[dict[str, Any]] = et.flush(sid, rec.get("card"), rec) + et.watch_card_file(sid, rec)
    now = tasks_snapshot(True)
    rec["tasks"] = seen = dict(rec.get("tasks") or {})
    for rel, why in _findings(dict(seen), now).items():
        card = _card_for(rel, sid)
        row = et.record(sid, card, rel, why)
        rows += [row] if row else []
        # 적은 것은 바로 기록에 — 맞추다 깨져 되돌린 기록을 다시 맞춰도 같은 tamper 줄을 겹쳐 적지 않게(`_shell_rows` 와 같다)
        for key in (rel, f"_heads/{rel}.head"):
            if key in now:
                seen[key] = now[key]
            else:
                seen.pop(key, None)
    return rows


# ---------------------------------------------------------------- 뒤

def _shell_rows(sid: str, tid: str, rec: dict[str, Any],
                status_cache: dict[tuple, list[str]] | None = None) -> list[dict[str, Any]]:
    """앞 기록과 견줘 `shell` 줄을 적는다(본문은 `edits_shell.py` — 500줄 넘지 않게 나눔)."""
    from . import edits_shell
    return edits_shell.shell_rows(sid, tid, rec, status_cache)


def settle(sid: str, tid: str, rec: dict[str, Any], final: bool,
           bg_task_id: Any = None, status_cache: dict[tuple, list[str]] | None = None) -> list[dict[str, Any]]:
    """앞 기록과 견줘 적는다. `final` 이 아니면(뒤에서 도는 중) 기록을 지금 상태로 고쳐 남긴다.

    뒤로 넘어간 명령이면 `bg_task_id`(`backgroundTaskId`)도 적어 둔다 — 알림이 어느 명령 것인지 대 볼 때 쓴다.
    """
    repo = rec.get("repo")
    defer = final and status_cache is None and bool(repo) and defer_on()  # git · shell 줄은 떨어진 git 과 합류가(`edits_defer`)
    if repo and not defer and (status_cache is None or (repo, tuple(rec.get("watch") or [])) not in status_cache):
        prefetch_status(repo)  # 장부 감시를 하는 동안 git 이 돈다 — 결과는 `_shell_rows` 의 git_status 가 받는다
    try:
        rows = watch_ledgers(sid, rec)
        from . import edits_defer
        if defer and edits_defer.hand_off(sid, tid, rec):
            return rows  # 자동 항목 줄도 합류할 때 적는다. 앞 기록은 뒤 기록으로 옮겼다
        rows += _shell_rows(sid, tid, rec, status_cache)
    finally:
        drop_prefetch()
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
        if bg_task_id:
            rec["bg_task_id"] = str(bg_task_id)
        rec["tasks"] = tasks_snapshot(True)
        core.dump_json(path, rec)
    return rows


def _card_lost(rec: Any, sid: str) -> bool:
    """앞 기록이 "큰 일 카드가 열려 있었다"고 적었는데 그 카드 장부(`events.jsonl`)가 지금 없거나,
    카드는 아직 이 창에 열려 있는데 창의 `card` 파일이 비었는가(`edits_tamper.card_dropped`).

    카드가 열려 있었다는 사실은 `events.jsonl` · `card` 파일이 아니라 앞 기록(`card` 칸)에 기대어 안다.
    장부를 통째로 지우거나 `card` 파일을 비우면 `current_card` 가 None 을 돌려주므로, 거기에만 기대면 감시를
    건너뛴다(§9.1-34 · 12-14 검토).
    """
    from . import edits_tamper

    card = rec.get("card") if isinstance(rec, dict) else None
    return bool(card) and (not (ol.tasks_root() / str(card) / "events.jsonl").exists()
                           or edits_tamper.card_dropped(sid, rec) is not None)


def bash_post(payload: dict[str, Any], synced: list[dict] | None = None) -> list[dict[str, Any]]:
    """Bash 뒤 정리. 미리 띄운 `git status` 가 남으면 끝에서 거둔다(12-14 훅 빠르게)."""
    try:
        return _bash_post(payload, synced)
    finally:
        drop_prefetch()


def _bash_post(payload: dict[str, Any], synced: list[dict] | None = None) -> list[dict[str, Any]]:
    """Bash 뒤. 카드 없는 창은 `synced` 가 있을 때 카드만 연다. 앞 기록이 없으면 할 일이 없다."""
    sid, tid = payload.get("session_id"), payload.get("tool_use_id")
    if not sid or not core.active():
        return []
    rec = _load_json(pre_path(sid, tid)) if tid else None
    if isinstance(rec, dict) and core.current_card(sid) and (not defer_on() or _response(payload).get("backgroundTaskId")):
        prefetch_status(rec.get("repo"))  # 장부 다시 적기 · 카드 읽기와 겹쳐 돌린다 — 안 쓰면 `bash_post` 가 거둔다
    from . import edits_tamper  # 남겨 둔 tamper 는 앞 기록이 없어도(깨진 카드라 앞 훅이 안 잼) 먼저 다시 적는다
    flushed = edits_tamper.flush(sid, *((rec.get("card"), rec) if isinstance(rec, dict) else ()))
    if not core.current_card(sid):
        if _card_lost(rec, sid):
            bg_id = _response(payload).get("backgroundTaskId")
            return flushed + settle(sid, tid, rec, final=not bool(bg_id), bg_task_id=bg_id)
        if synced:
            root = synced[0].get("root")
            core.ensure_card(sid, Path(root) if root else None)
        return flushed
    if not isinstance(rec, dict):
        return flushed
    bg_id = _response(payload).get("backgroundTaskId")
    return flushed + settle(sid, tid, rec, final=not bool(bg_id), bg_task_id=bg_id)


def bash_fail(payload: dict[str, Any],
              commits: Callable[[], list[dict] | None] | None = None) -> list[dict[str, Any]]:
    """실패한 Bash 뒤(`error` 가 오고 `tool_response` 는 없다). 하는 일은 `bash_post` 와 같다.
    `commits` 는 원장 기록(`record_commit_ledger.process`)과 `sync_commits` 를 부르고 새 줄을 돌려주는
    자리다. 실제 연결은 U20 이 하고, 시험은 여기에 가짜를 넣는다.
    """
    synced = commits() if commits else None
    return bash_post(payload, synced)


def claim_pre(sid: str, tid: str) -> Path | None:
    """끝난 명령의 앞 기록을 `.claim` 으로 이름을 바꿔 쥔다. 본 창과 일꾼이 같은 알림을 함께 주워도
    이름 바꾸기는 한쪽만 이기므로 `shell` 줄이 두 번 적히지 않는다. 못 쥐면(이미 누가 쥐었거나 없으면) None."""
    src = pre_path(sid, tid)
    dst = src.with_suffix(".claim")
    try:  # 쥔 때는 이름을 바꾸기 전에 남긴다 — 바꾼 뒤에 고치면 그 틈에 다른 훅이 옛 시각을 보고 되돌려 쥔다
        os.utime(src, None)
    except FileNotFoundError:
        return None
    except OSError as exc:  # 때를 못 남겨도 쥐기는 한다 — 고장 기록만 남긴다
        try:
            ol.log_error(core.DEVICE, f"claim_pre utime {exc}"[:300], sid)
        except ol.LedgerError:
            pass
    return dst if claim_rename(src, dst) else None  # Windows 는 `os.replace` 만으로 한쪽만 이기지 않는다


def bg_settle(tool_use_id: str, session: str | None = None,
              commits: Callable[..., list[dict] | None] | None = None,
              status_cache: dict[tuple, list[str]] | None = None) -> list[dict[str, Any]]:
    """뒤에서 돈 Bash 가 끝났다는 알림 뒤: 남겨 둔 앞 기록과 견주고 지운다(본문은 `edits_sweep.py`)."""
    from . import edits_sweep
    return edits_sweep.settle_notified(tool_use_id, session, commits, status_cache) or []


def bg_sweep(sid: str, transcript_path: str,
             commits: Callable[..., list[dict] | None] | None = None, *,
             defer_git: bool = False, status_cache: dict[tuple, list[str]] | None = None) -> list[str]:
    """대화 기록에서 끝난 알림을 주워 `bg_settle` 로 마저 맞춘다(본문은 `edits_sweep.py` — 500줄 넘지 않게 나눔)."""
    from . import edits_sweep
    return edits_sweep.bg_sweep(sid, transcript_path, commits, defer_git=defer_git, status_cache=status_cache)
