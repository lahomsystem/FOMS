"""판정 지문을 뒤로 미룬다 — 부를 때는 시각만 적고, 기준은 떨어진 프로세스가 뜬다(12-20 훅 빠르게 넷 4 · 5번).

예전(`tree_print.call_fields`)에는 판정을 부르는 훅이 저장소마다 `git add -A` → `git write-tree` 를 직접 돌려
95% 선이 0.9초였다. 이제는

- 부를 때(`call_fields`, `brief._judge_call`): 부른 시각(`t_ns`)과 잴 저장소를 `<창>/tree_wait/<호출>/job.json` 에
  적고("뜨는 중" 표시), `tree_bg.py` 를 떨어진 프로세스로 띄운 뒤 기다리지 않는다. `judge_call` 줄에는
  `tree_wait`({dir · t_ns · roots}) · `tree_main` · `tree_main_mode` 를 적는다.
- 적을 때(`compare`, `judge_tree.check_tree`): `tree_bg` 가 쓴 기준 index 로 `git status` 를 돌려 그 뒤에 바뀐
  경로를 찾고, 기준을 뜨기 전에 바뀐 경로(`late` — 부른 시각 이후 고친 시각)를 더한다. 이 창이 혼자 쓰는 작업
  폴더는 바뀌면 버리고, 메인은 이 카드 고침 · 잣대 · 시안과 겹칠 때만 버린다(12-22 승인 — 메인은 여러 창이 함께 쓴다).
  다만 메인에서 일하던 창(`"solo"`)은 이 일의 파일을 하나도 모르거나 겹침을 못 따지면 버린다.
- 기준이 없거나(아직 뜨는 중 · 띄우지 못함) 저장소 하나라도 뜨다 실패했거나, 적을 때 status 가 실패하면
  '확실치 않음'으로 버린다(통과로 치지 않는다). 예전에는 못 뜬 저장소를 고장 줄만 남기고 건너뛰었다.

잴 저장소(5번, `pick_roots`): 이 카드가 실제로 고친 저장소만 — 카드 범위 `edit` · `shell` 줄의 뿌리, 메인에서 일하는
창(`"solo"`)이면 메인, 메인에 이 카드의 잣대 · 시안 파일이 있으면 메인(`tree_print.mine_paths` 가 비지 않음), 메인 밖
절대 경로 잣대 · 시안이 든 저장소. 고친 줄도 잣대도 없으면 부른 자리(`cwd`)의 작업 폴더 하나. 셸 감시가 본
저장소(`roots.json`)는 더 이상 재지 않는다 — 그 저장소에서 실제로 고친 것은 `shell` 줄로 카드에 이미 들어온다.

판정 중 고침을 잡는 길은 둘이다. 이 창이 Edit · Write · Bash 로 고친 것은 고친 파일 장부(`judge._check_unchanged`)
가, 그 밖(PowerShell · MCP 도구 · 다른 창 · 떨어진 프로세스 · 다른 저장소를 가리킨 셸 명령)은 이 지문이 잡는다.

어떤 예외도 훅 밖으로 새지 않는다. 시험은 `launch` 를 갈아 끼워 같은 프로세스 안에서 바로 뜬다.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

from . import edits, tree_bg, tree_print

ol = edits.ol

DIR_NAME = "tree_wait"
KEEP_SEC = 6 * 3600  # 이보다 오래된 기준 폴더는 다음에 부를 때 치운다
WAIT_SEC = 2.0  # 적을 때 결과가 아직 없으면 이만큼만 기다린다(판정 일꾼은 몇십 초 돌아 보통은 이미 있다)
POLL_SEC = 0.05
# 부른 시각을 이만큼 앞당겨 `late` 를 센다. Windows 파일 시각은 시계 틱(약 16ms) 단위로 찍혀, 부른 뒤에 고친 파일의
# 시각이 부른 시각(정밀 시계)보다 앞설 수 있다. 앞당긴 만큼(0.1초) 부르기 바로 앞의 고침도 '판정 중'으로 친다.
LATE_MARGIN_NS = 100_000_000
STATUS_CMD = ("status", "--porcelain", "-z", "-uall", "--no-renames", "--ignore-submodules=dirty")


def _spawn(job_dir: Path) -> bool:
    """`tree_bg.py` 를 떨어진 프로세스로 띄운다(`edits_defer.spawn` 과 같은 방식). 못 띄우면 False."""
    cmd = [sys.executable, str(Path(tree_bg.__file__)), str(job_dir)]
    kw: dict[str, Any] = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                          "stderr": subprocess.DEVNULL, "close_fds": True,
                          "cwd": tempfile.gettempdir()}  # Windows 는 cwd 폴더를 잡아 두어 기준 폴더를 못 치운다
    if os.name != "nt":
        attempts: list[dict[str, Any]] = [{"start_new_session": True}]
    else:
        base = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        attempts = [{"creationflags": base | subprocess.CREATE_BREAKAWAY_FROM_JOB}, {"creationflags": base}]
    for extra in attempts:
        try:
            subprocess.Popen(cmd, **kw, **extra)
            return True
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    return False


#: 기준을 뜨는 길. 시험이 `lambda d: tree_bg.run(d) or True` 로 갈아 끼워 같은 프로세스 안에서 바로 뜬다.
launch: Callable[[Path], bool] = _spawn


# ---------------------------------------------------------------- 부를 때

def _top(start: Any, device: str, sid: str) -> str | None:
    """`start` 폴더가 든 작업 폴더 뿌리 — git 을 띄우지 않고 `.git` 을 거슬러 찾는다. 모르면 None.

    찾다 어떤 예외가 나도 고장 줄만 남기고 None — 새면 카드 장부 · 메인 뿌리까지 못 잰다.
    """
    try:
        if not start or not os.path.isdir(str(start)):
            return None
        found = edits._work_root_of(Path(os.path.abspath(str(start))) / "_")
        return str(found) if found else None
    except Exception as exc:  # noqa: BLE001
        tree_print._log(device, f"부른 자리의 작업 폴더를 찾다 멈춤({start}): {type(exc).__name__}: {exc}", sid)
        return None


def _card_files(rows: list[dict[str, Any]]) -> list[str]:
    """카드의 잣대(`goal.watch`) · 시안(`cover.mockup`) 경로들."""
    out: list[str] = []
    for r in rows:
        if r.get("k") == "goal":
            w = r.get("watch") or []
            out += [x for x in ([w] if isinstance(w, str) else w) if isinstance(x, str) and x]
        elif r.get("k") == "cover" and isinstance(r.get("mockup"), str) and r.get("mockup"):
            out.append(r["mockup"])
    return out


def pick_roots(rows: list[dict[str, Any]], pairs: list[tuple[str, str, str]], work: str | None,
               main: str | None, mode: str | None) -> list[str]:
    """이 카드가 실제로 고친 저장소들(차례대로, 같은 곳은 하나만, 없는 폴더는 뺀다). 머리글 '잴 저장소' 참고."""
    found: list[str | None] = [root for _, _, root in pairs]
    if main and (mode == "solo" or tree_print.mine_paths(rows, main)):
        found.append(main)
    for raw in _card_files(rows):
        if os.path.isabs(raw):
            hit = edits._work_root_of(Path(raw))
            if hit and (not main or tree_print._key(hit) != tree_print._key(main)):
                found.append(str(hit))  # 메인 안 잣대 · 시안은 바로 위 `mine_paths` 가 맡는다
    out: dict[str, str] = {}
    for root in found:
        if root and os.path.isdir(root):
            out.setdefault(tree_print._key(root), root)
    if not out and work and os.path.isdir(work):
        out[tree_print._key(work)] = work
    return list(out.values())


def _prune(base: Path, keep: str) -> None:
    """오래된 기준 폴더를 치운다. 못 치워도 그만이다."""
    try:
        old = time.time() - KEEP_SEC
        for d in base.iterdir():
            if d.name != keep and d.is_dir() and d.stat().st_mtime < old:
                shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


def _job_dir(sid: str, tool_use_id: Any, t_ns: int) -> Path:
    base = edits.session_dir(sid) / DIR_NAME
    name = "".join(c for c in str(tool_use_id or "") if c.isalnum() or c in "_-")[:80] or f"t{t_ns}"
    if base.is_dir():
        _prune(base, name)
    job_dir = base / name
    if job_dir.exists():
        shutil.rmtree(job_dir, ignore_errors=True)  # 같은 호출 번호로 다시 부르면 예전 기준을 버린다
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_dir


def call_fields(payload: dict[str, Any], sid: str, device: str, card: str | None = None) -> dict[str, Any]:
    """`judge_call` 줄에 더할 칸 — `tree_wait` · `tree_main` · `tree_main_mode`. 잴 저장소가 없으면 빈 사전.

    기준은 기다리지 않는다(`launch`). 띄우지 못하면 이 자리에서 바로 뜬다(예전만큼 느리지만 판정은 지킨다).
    """
    if not tree_print.enabled():
        return {}
    t_ns = time.time_ns()
    roots: list[str] = []
    try:
        events = ol.tasks_root() / card / "events.jsonl" if card else None
        rows = ol.read(events) if events and events.is_file() else []
        pairs = tree_print._card_roots(card, device, sid)
        work, main = _top(payload.get("cwd"), device, sid), tree_print._main_root(payload, device, sid)
        mode = tree_print.main_mode(pairs, work, main, sid) if main else None
        roots = pick_roots(rows, pairs, work, main, mode)
        if not roots:
            return {}
        job_dir = _job_dir(sid, payload.get("tool_use_id"), t_ns)
        job = {"t_ns": t_ns, "since_ns": t_ns - LATE_MARGIN_NS, "roots": roots}
        (job_dir / tree_bg.JOB).write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        if not launch(job_dir):
            tree_print._log(device, "지문 뜨는 프로세스를 띄우지 못해 이 자리에서 뜸", sid)
            tree_bg.run(job_dir)
        fields: dict[str, Any] = {"tree_wait": {"dir": str(job_dir), "t_ns": t_ns, "roots": roots}}
        return {**fields, "tree_main": main, "tree_main_mode": mode} if main else fields
    except Exception as exc:  # noqa: BLE001 — 새면 judge_call 줄이 안 적힌다
        tree_print._log(device, f"지문 칸을 만들다 멈춤: {type(exc).__name__}: {exc}", sid)
        # 빈 사전을 내면 적을 때 지문 견주기를 건너뛰어 통과한다 — 기준 없는 칸을 남겨 '확실치 않음'으로 버리게 한다
        where = roots or [str(payload.get("cwd") or "") or "(잴 저장소를 정하지 못함)"]
        return {"tree_wait": {"dir": "", "t_ns": t_ns, "roots": where, "failed": type(exc).__name__}}


# ---------------------------------------------------------------- 적을 때

def _result(job_dir: Path) -> dict[str, Any] | None:
    """`tree_bg` 결과. 없으면 `WAIT_SEC` 까지 기다리고, 그래도 없거나 깨졌으면 None."""
    path = job_dir / tree_bg.RESULT
    end = time.monotonic() + WAIT_SEC
    while True:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) and isinstance(data.get("roots"), dict) else None
        except FileNotFoundError:
            if time.monotonic() >= end:
                return None
            time.sleep(POLL_SEC)
        except (OSError, ValueError):
            return None


def changed_since(root: str, idx: str, deadline: float | None = None) -> list[str]:
    """기준 index `idx` 뒤에 작업 폴더에서 바뀐 경로(고침 · 지움 · 무시 안 된 새 파일). 못 재면 `TreePrintError`.

    `deadline`(`time.monotonic()` 기준)이 있으면 git 에 남은 시간만 주고, 다 썼으면 부르지 않는다.

    HEAD 와 기준 사이(첫 칸)는 보지 않는다 — 판정 중 커밋만 해서는 바뀌지 않는다(예전 지문과 같다).
    잠금 없이 읽어(`GIT_OPTIONAL_LOCKS=0`) 기준 index 를 고쳐 쓰지 않는다 — 같은 일꾼이 다시 보고해도 같은 답이다.
    """
    env = {**os.environ, "GIT_INDEX_FILE": idx, "GIT_OPTIONAL_LOCKS": "0"}
    timeout = tree_print._left(deadline)
    if timeout <= 0:
        raise tree_print.TreePrintError(f"git status: 시간 상한 {tree_print.BUDGET_SEC}초를 다 써서 부르지 않음")
    try:  # `tree_print._git` 은 앞 공백을 깎아 첫 줄의 ` M` 을 `M ` 으로 읽게 만들어 따로 부른다
        proc = subprocess.run(["git", *STATUS_CMD], cwd=root, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise tree_print.TreePrintError(f"git status: {timeout:.1f}초 시간 넘김") from None
    except (OSError, subprocess.SubprocessError) as exc:
        raise tree_print.TreePrintError(f"git status: {type(exc).__name__}") from None
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()[-200:]
        raise tree_print.TreePrintError(f"git status 끝 코드 {proc.returncode}: {err}")
    paths: list[str] = []
    for entry in proc.stdout.decode("utf-8", "replace").split("\0"):
        if len(entry) > 3 and (entry[:2] == "??" or entry[1] != " "):
            paths.append(entry[3:])
    return paths


def _one(root: str, got: Any, deadline: float) -> list[str] | str:
    """저장소 하나 — 바뀐 경로들, 못 따지면 까닭 글."""
    if not isinstance(got, dict) or not got.get("ok") or not got.get("idx"):
        return str(got.get("err") if isinstance(got, dict) else "") or "기준이 없음"
    try:
        late = [str(p) for p in got.get("late") or []]
        return sorted(set(changed_since(root, str(got["idx"]), deadline)) | set(late))
    except tree_print.TreePrintError as exc:
        return f"적을 때 git status 실패: {exc}"


def compare(call: dict[str, Any], rows: list[dict[str, Any]], device: str, sid: str | None = None
            ) -> tuple[dict[str, list[str]], list[str], list[str], list[str]]:
    """부를 때 뜬 기준과 지금을 견준다.

    Returns:
        (버릴 저장소 {뿌리: 바뀐 경로들}, 바뀌었지만 이 카드 고침과 안 겹친 메인, 겹침을 못 따진 메인,
         기준이 덜 떴거나 못 떠서 '확실치 않음'인 저장소). 끄였거나 칸이 깨졌으면 넷 다 빈 값.
    """
    wait = call.get("tree_wait")
    if not tree_print.enabled() or not isinstance(wait, dict) or not wait.get("roots"):
        return {}, [], [], []
    roots = [str(r) for r in wait["roots"]]
    main, solo = call.get("tree_main"), call.get("tree_main_mode") == "solo"
    try:
        deadline = time.monotonic() + tree_print.BUDGET_SEC  # 기다림과 저장소마다의 status 가 한 상한을 함께 쓴다
        result = _result(Path(str(wait["dir"]))) if wait.get("dir") else None  # 부를 때 칸을 못 만든 줄은 기준이 없다
        if result is None:
            tree_print._log(device, f"판정 지문 기준이 아직 없음(덜 뜸 · 못 띄움): {wait.get('dir')}", sid)
            return {}, [], [], roots
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=max(1, min(4, len(roots)))) as pool:
            got = list(pool.map(lambda r: _one(r, result["roots"].get(r), deadline), roots))
        drop: dict[str, list[str]] = {}
        quiet: list[str] = []
        unsure: list[str] = []
        missing: list[str] = []
        for root, paths in zip(roots, got):
            if isinstance(paths, str):
                tree_print._log(device, f"판정 지문을 견주지 못함({root}): {paths}", sid)
                missing.append(root)
            elif paths and (not main or tree_print._key(root) != tree_print._key(str(main))):
                drop[root] = paths
            elif paths:
                try:
                    mine = tree_print.mine_paths(rows, root, solo)
                    known = not solo or tree_print.edited_paths(rows, root, True)[0]
                    hits = sorted(p for p in paths if tree_print._pkey(p) in mine)
                except Exception as exc:  # noqa: BLE001 — 겹침을 못 따져도 판정은 지킨다
                    tree_print._log(device, f"메인 겹침을 따지지 못함({root}): {type(exc).__name__}: {exc}", sid)
                    (missing if solo else unsure).append(root)  # 메인에서 일하던 창이면 통과로 치지 않는다
                    continue
                if hits or not known:  # 이 일의 파일을 하나도 모르면 가릴 수 없어 예전처럼 버린다
                    drop[root] = hits or paths
                else:
                    quiet.append(root)
        return drop, quiet, unsure, missing
    except Exception as exc:  # noqa: BLE001 — 새면 judge_seen 만 남고 판정이 사라진다
        tree_print._log(device, f"판정 지문을 견주다 멈춤: {type(exc).__name__}: {exc}", sid)
        return {}, [], [], roots
