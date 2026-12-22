"""작업 폴더 지문 — 판정하는 동안 파일이 고쳐졌는지를 고친 도구와 상관없이 잡는다(설계서 [E1]).

고친 파일 장부(`edit` · `shell` 줄)는 Edit · Write 와, 셸 감시가 보는 파일(`templates` · `static` · 잣대 파일)만
잡는다. 셸 명령(python · sed 등)으로 그 밖의 파일을 고치면 놓친다. 그래서 판정을 부를 때(`brief._judge_call`)
와 보고를 적을 때(`judge.record`) 저장소마다 작업 폴더 전체의 지문을 떠서 견준다.

지문: 저장소의 index 를 임시 파일로 복사해 `GIT_INDEX_FILE` 로 가리키고 `git add -A` → `git write-tree`.
그 트리 번호가 지문이다. 진짜 index 는 건드리지 않고 임시 파일은 지운다. 커밋만 해서는 바뀌지 않고(작업 폴더
내용이 같다), 무시하지 않는 파일을 어느 도구로 고치든 바뀐다. `.gitignore` 에 걸린 파일(카드 폴더
`docs/harness/runtime/tasks/` 등)은 지문에 들지 않는다. `git add -A` 가 새 파일의 내용을 저장소 객체로
써 두는 것은 남는다(나중에 `git gc` 가 치운다).

재는 저장소: 부를 때 `cwd` 가 든 작업 폴더 · 메인 checkout · 이 창의 셸 감시가 적어 둔 저장소(`roots.json`) ·
카드 장부의 `edit` · `shell` 줄이 가리키는 뿌리. 같은 곳은 한 번만 재고, 없는 폴더는 조용히 건너뛴다
(`roots.json` 이 없으면 조용히, 깨졌거나 못 읽으면 고장 줄). git 한 번에 `GIT_TIMEOUT` 초, 부를 때 · 적을 때
저마다 모두 합쳐 `BUDGET_SEC` 초 — 부를 때는 cwd 의 작업 폴더를 찾는 git 도 이 예산 안에서 돈다. git 마다 남은
시간만 주고, 다 쓰면 남은 저장소는 건너뛴다. 못 잰 저장소(git 실패 · 시간 넘김)는 그 저장소만 빼고
`hook_errors.jsonl` 에 남긴다 — 판정을 버리는 까닭은 아니다(고친 파일 장부 검사가 그대로 대비한다).
cwd 의 작업 폴더 · 메인 checkout · 카드 장부 뿌리는 부를 때 한 번씩만 찾고(`_lookup`), 하나를 못 찾아도(뜻밖의
예외 포함) 고장 줄을 남기고 나머지로 잰다.

버리는 규칙: 이 창이 혼자 쓰는 작업 폴더(메인이 아닌 곳)는 지문이 다르면 버린다. 메인 checkout(부를 때
`edits.project_root` 로 찾아 `judge_call.tree_main` 에 적은 곳)은 일하는 곳을 따르고, 부를 때 그 판단을
`judge_call.tree_main_mode` 에 적는다(`main_mode`). ① 판정을 부른 창 자기 줄을 `MODE_TIERS` 차례로 본다 —
`edit` 줄이 있으면 `edit` 줄만(셸 감시는 다른 창의 고침도 이 창 줄로 적을 수 있어서다), 없으면 `shell` 줄만.
본 줄에 메인 뿌리가 있으면 `"solo"`. ② 부른 창 자기 줄이 하나도 없으면 부른 자리(`cwd`)의 작업 폴더가 메인일 때
`"solo"`. ③ 카드 범위 어느 창이든 메인 뿌리 `edit` 줄이 있으면 `"solo"`. 그 밖은 `"overlap"`(카드 범위 줄이
있거나, 줄이 하나도 없고 부른 자리가 메인이 아니거나 모르는 곳).
메인은 여러 창이 함께 쓰므로 `"solo"` 든 `"overlap"` 이든 지문이 달라졌을 때(12-22 사장님 승인 — 상관없는
파일이 바뀐 것만으로 버리지 않는다. `"solo"` 는 이 일의 파일을 모르거나 겹침을 못 따지면 버린다) `git diff-tree`
로 바뀐 경로를 뽑아 이 카드의 메인 고침(창마다 `MODE_TIERS` 로 고른 줄 경로 · 잣대 파일 · 시안 파일)과 겹칠 때만
버린다. 적을 때는 `cwd` 를 다시 보지 않고 적어 둔 값만 쓴다. 그 칸이 없는 옛 `judge_call` 은 겹침으로 본다.
`"solo"` 의 겹침은 `edit` · `shell` · `shell-commit` 줄을 모두 보고, 그 밖의 판단에는 커밋 줄을 넣지 않는다. 겹침을 못 따지면(옛 트리가 치워짐 · 시간 상한을
다 씀) 버리지 않고 '겹침을 못 따짐'으로 따로 남긴다. 버릴 때는 바뀐 경로를 까닭 글에 보탠다.

어떤 예외도 훅 밖으로 새지 않는다 — 부를 때 새면 `judge_call` 줄이 안 적히고, 적을 때 새면 `judge_seen` 만
남고 판정이 사라진다. 그래서 바깥 함수(`snapshot` · `call_fields` · `compare` · `overlap`)는 예외를 통째로
잡아 고장 줄만 남기고 빈 값을 낸다(`call_fields` 는 메인을 못 찾아도 지문은 남긴다).

`FOMS_ORDER_TREE_PRINT=off` 면 재지 않는다(시험이 진짜 저장소를 재지 않게 `tests/harness/conftest.py` 가 켠다).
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
from typing import Any

from . import edits

ol = edits.ol

GIT_TIMEOUT = 8
BUDGET_SEC = 20.0
SWITCH_ENV = "FOMS_ORDER_TREE_PRINT"
# 메인 겹침에 넣는 고친 파일 줄. `shell-commit` 은 이미 `edit` · `shell` 줄로 잡힌 고침을 커밋으로 옮길 뿐이라 뺀다.
MINE_KINDS = ("edit", "shell")
# 판정을 부른 창 자기 줄로 일하는 곳(solo · overlap)을 가를 때 보는 줄, 앞 칸부터. 셸 감시는 이 창이 셸을 도는
# 사이 다른 창이 고친 것도 이 창의 `shell` 줄로 적을 수 있어(검토 Q5) `edit` 줄이 있으면 그것만 본다. `edit` 줄이
# 없을 때만 `shell` 줄로 가른다 — 메인에서 셸로만 고친 창이 메인 밖에서 불러도 메인 창으로 보려는 것이다(검토 5차).
# 자기 줄이 하나도 없으면 다른 창 줄보다 부른 자리(cwd)를 먼저 본다(검토 7차 — 메인에서 셸로만 고친 창이 작업
# 폴더 창과 같은 카드에 붙어도 놓치지 않게). 다른 창의 줄은 메인 `edit` 줄만 본다(검토 7차 총괄 판단, 12-13 사장님이 「그대로 두기」로 승인).
MODE_TIERS = (("edit",), ("shell",))
WIDE_KINDS = ("edit", "shell", "shell-commit")  # 메인에서 일하는 창(solo)은 놓치지 않게 셋을 모두 이 일의 파일로 본다


class TreePrintError(RuntimeError):
    """지문을 뜨지 못함(git 실패 · 시간 넘김 · 파일 오류)."""


def enabled() -> bool:
    """지문을 재는가(`FOMS_ORDER_TREE_PRINT=off` 가 아니면 잰다)."""
    return os.environ.get(SWITCH_ENV, "").strip().lower() != "off"


def _log(device: str, err: str, sid: str | None = None) -> None:
    """고장 줄 하나. 그 줄조차 못 쓰면 stderr 에 남긴다(훅 밖으로 예외를 내지 않는다)."""
    try:
        ol.log_error(device, err[:300], sid)
    except Exception as exc:  # noqa: BLE001 — 고장 줄 쓰기 실패가 판정 길을 깨면 안 된다
        sys.stderr.write(f"[orderkeep tree_print] 고장 줄을 못 씀({type(exc).__name__}): {err[:200]}\n")


def _left(deadline: float | None) -> float:
    """다음 git 에 줄 시간 — `GIT_TIMEOUT` 과 남은 예산 가운데 작은 것(0 이하면 부르지 않는다)."""
    if deadline is None:
        return float(GIT_TIMEOUT)
    return min(float(GIT_TIMEOUT), deadline - time.monotonic())


def _git(root: str, args: list[str], env: dict[str, str] | None = None, timeout: float = GIT_TIMEOUT) -> str:
    """git 한 번. 실패 · 시간 넘김 · 남은 시간 없음은 `TreePrintError`."""
    if timeout <= 0:
        raise TreePrintError(f"git {args[0]}: 시간 상한 {BUDGET_SEC}초를 다 써서 부르지 않음")
    try:
        proc = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise TreePrintError(f"git {args[0]}: {timeout:.1f}초 시간 넘김") from None
    except (OSError, subprocess.SubprocessError) as exc:
        raise TreePrintError(f"git {args[0]}: {type(exc).__name__}") from None
    if proc.returncode != 0:
        # 앞쪽은 autocrlf 경고가 채우기 쉬워 끝쪽을 남긴다
        err = proc.stderr.decode("utf-8", "replace").strip()[-200:]
        raise TreePrintError(f"git {args[0]} 끝 코드 {proc.returncode}: {err}")
    return proc.stdout.decode("utf-8", "replace").strip()


def _unlink_quiet(path: str) -> None:
    """임시 파일 지우기. 없으면 그만이고, 못 지우면 고장 줄만 남긴다(지문 결과는 그대로 쓴다)."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    except OSError as exc:
        _log("tree_print", f"임시 index 를 지우지 못함({path}): {type(exc).__name__}")


def fingerprint(root: str, deadline: float | None = None) -> str:
    """저장소 `root` 의 작업 폴더 전체 지문(트리 번호). 진짜 index 는 그대로 둔다.

    Args:
        root: 작업 폴더 뿌리(워크트리면 그 워크트리 뿌리).
        deadline: `time.monotonic()` 기준 끝 시각. git 마다 남은 시간만 준다(None 이면 `GIT_TIMEOUT`).

    Returns:
        `git write-tree` 가 낸 트리 번호.

    Raises:
        TreePrintError: git 이 실패하거나 시간을 넘기거나 임시 파일을 못 다룸.
    """
    tmp: str | None = None
    try:
        import git_dirs  # git 을 띄우지 않고 `.git` 을 읽는다(12-18 — 저장소마다 70ms). 못 읽으면 예전처럼 git 에 묻는다
        index = git_dirs.index_file(root) \
            or Path(root) / _git(root, ["rev-parse", "--git-path", "index"], timeout=_left(deadline))
        fd, tmp = tempfile.mkstemp(prefix="foms_tree_", suffix=".idx")
        os.close(fd)
        if index.is_file():
            # 고친 시각까지 그대로 옮긴다(copy2). index 시각이 새것이 되면 git 이 index 와 같은 초에 고친 파일을
            # '안 바뀜'으로 믿어(racy git) 크기가 같은 고침(X = 1 → X = 3)을 놓친다 — 시험이 잡은 결함.
            shutil.copy2(index, tmp)
        else:
            os.unlink(tmp)  # 빈 파일은 깨진 index 로 읽힌다 — 없는 채로 두면 git 이 새로 만든다
        env = {**os.environ, "GIT_INDEX_FILE": tmp}
        _git(root, ["add", "-A"], env, timeout=_left(deadline))
        return _git(root, ["write-tree"], env, timeout=_left(deadline))
    except OSError as exc:
        raise TreePrintError(f"임시 index: {type(exc).__name__}") from None
    finally:
        if tmp:
            for leftover in (tmp, tmp + ".lock"):
                _unlink_quiet(leftover)


# ---------------------------------------------------------------- 잴 저장소

def _inside_git(start: str) -> bool:
    """`start` 나 그 위 폴더에 `.git` 이 있는가(git 을 부르지 않고 본다)."""
    p = Path(os.path.abspath(start))
    return any((d / ".git").exists() for d in (p, *p.parents))


def _work_root(start: str | None, device: str = "tree_print", sid: str | None = None,
               deadline: float | None = None) -> str | None:
    """`start` 가 든 작업 폴더 뿌리(하위 폴더면 그 뿌리로 올린다).

    모르는 자리 · 없는 폴더 · git 이 아닌 곳(위로 `.git` 이 없음)은 조용히 None. git 안인데 git 이 실패하면
    (시간 넘김 · 깨진 저장소 · 예산을 다 씀) 고장 줄을 남기고 None. 뜻밖의 예외(폴더를 못 읽음 등)도 고장 줄을
    남기고 None — 새면 메인 · 카드 장부 뿌리까지 못 잰다. `deadline` 이 있으면 남은 시간만 준다.
    """
    try:
        if not start or not os.path.isdir(start):
            return None
        try:
            return _git(start, ["rev-parse", "--show-toplevel"], timeout=_left(deadline)) or None
        except TreePrintError as exc:
            if _inside_git(start):
                _log(device, f"부른 자리의 작업 폴더를 찾지 못함({start}): {exc}", sid)
            return None
    except Exception as exc:  # noqa: BLE001 — 하나를 못 찾아도 나머지 뿌리로 잰다
        _log(device, f"부른 자리의 작업 폴더를 찾다 멈춤({start}): {type(exc).__name__}: {exc}", sid)
        return None


def _shell_roots(sid: str, device: str = "tree_print") -> list[str]:
    """이 창의 셸 감시가 적어 둔 저장소 뿌리(`roots.json` 의 값). 없으면 조용히, 깨졌거나 못 읽으면 고장 줄."""
    path = edits.session_dir(sid) / "roots.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        _log(device, f"roots.json 을 읽지 못함({path}): {type(exc).__name__}", sid)
        return []
    return [str(v) for v in data.values() if v] if isinstance(data, dict) else []


def _card_rows(rows: list[dict[str, Any]], kinds: tuple[str, ...] = MINE_KINDS):
    """카드 범위 안의 고친 파일 줄(`edit` · `shell`, 뿌리와 경로가 있는 것)을 (창 번호, 줄)로 — 붙은 창마다
    `_sessions/<창>/edits.jsonl` 에서."""
    from task_card_state_load import ranges_from_events

    for sid, rng in ranges_from_events(rows)[1].items():
        path = ol.tasks_root() / "_sessions" / sid / "edits.jsonl"
        if not path.is_file():
            continue
        start, end = rng["edits"]
        for r in ol.read(path):
            n = int(r.get("n") or 0)
            if r.get("k") in kinds and n >= start and (end is None or n <= end) \
                    and r.get("root") and r.get("path"):
                yield sid, r


def _card_roots(card: str | None, device: str, sid: str) -> list[tuple[str, str, str]]:
    """카드 장부의 `edit` · `shell` 줄마다 (창 번호, 줄 종류, 뿌리) — 붙은 창 모두의 줄. 못 읽으면 고장 줄 · 빈 목록."""
    if not card:
        return []
    try:
        events = ol.tasks_root() / card / "events.jsonl"
        rows = _card_rows(ol.read(events)) if events.is_file() else ()
        return [(str(who), str(r["k"]), str(r["root"])) for who, r in rows]
    except Exception as exc:  # noqa: BLE001 — 장부가 깨져도 나머지 저장소는 잰다
        _log(device, f"카드 장부의 고친 뿌리를 읽지 못함({card}): {type(exc).__name__}: {exc}", sid)
        return []


def _key(root: str | Path) -> str:
    return os.path.normcase(os.path.normpath(str(root)))


def _pkey(path: str) -> str:
    """저장소 안 경로 비교용 — 대소문자 · 슬래시를 맞춘다."""
    return os.path.normcase(os.path.normpath(path)).replace("\\", "/")


def _main_root(payload: dict[str, Any], device: str, sid: str) -> str | None:
    """메인 checkout 뿌리. 못 찾으면 None, 찾다 어떤 예외가 나도 고장 줄만 남기고 None."""
    try:
        main = edits.project_root(payload)
    except Exception as exc:  # noqa: BLE001 — 새면 judge_call 줄이 안 적힌다
        _log(device, f"메인 뿌리를 찾지 못함: {type(exc).__name__}: {exc}", sid)
        return None
    return str(main) if main else None


def _lookup(payload: dict[str, Any], sid: str, device: str, card: str | None,
            deadline: float | None = None) -> tuple[str | None, str | None, list[tuple[str, str, str]]]:
    """(cwd 의 작업 폴더, 메인 checkout, 카드 장부의 (창 번호, 줄 종류, 뿌리)) — 부를 때 한 번씩만 찾는다.

    셋은 저마다 실패를 삼키므로 하나를 못 찾아도 나머지는 남는다(메인을 못 찾아도 작업 폴더 지문은 뜬다).
    """
    return _work_root(payload.get("cwd"), device, sid, deadline), _main_root(payload, device, sid), \
        _card_roots(card, device, sid)


def roots_of(work: str | None, main: str | None, card_roots: list[tuple[str, str, str]], sid: str,
             device: str = "tree_print") -> list[str]:
    """잴 저장소들 — cwd 의 작업 폴더 · 메인 checkout · 셸 감시가 본 저장소 · 카드 장부의 고친 뿌리 순, 같은 곳은 하나만.

    `work` · `main` · `card_roots` 는 `_lookup` 이 찾은 값을 그대로 받는다(여기서 다시 찾지 않는다).
    """
    found = [work, main, *_shell_roots(sid, device), *(root for _, _, root in card_roots)]
    out: dict[str, str] = {}
    for root in found:
        if root and os.path.isdir(root):  # 없는 폴더(지운 워크트리 등)는 조용히 건너뛴다
            out.setdefault(_key(root), root)
    return list(out.values())


def measure(roots: list[str], device: str, sid: str | None = None, deadline: float | None = None) -> dict[str, str]:
    """저장소마다 지문을 뜬다. 없는 폴더는 조용히 건너뛰고, 못 뜬 저장소는 빼고 고장 줄로 남긴다.

    Args:
        roots: 잴 작업 폴더 뿌리들(한꺼번에 재고, 돌려줄 때는 이 차례).
        device: 고장 줄에 적을 장치 이름.
        sid: 창 번호(없으면 지금 창).
        deadline: `time.monotonic()` 기준 끝 시각(None 이면 지금부터 `BUDGET_SEC`).

    Returns:
        {뿌리: 트리 번호}. 끄였으면 빈 사전.
    """
    if not enabled():
        return {}
    if deadline is None:
        deadline = time.monotonic() + BUDGET_SEC
    todo = [root for root in roots if os.path.isdir(root)]
    if deadline - time.monotonic() <= 0:
        for root in todo:
            _log(device, f"지문 시간 상한 {BUDGET_SEC}초를 넘겨 건너뜀: {root}", sid)
        return {}

    def one(root: str) -> str | TreePrintError:
        try:
            return fingerprint(root, deadline)
        except TreePrintError as exc:
            return exc

    # 저장소마다 git 이 따로 돌므로 한꺼번에 띄운다(12-18 — 하나씩 재면 저장소 수만큼 늘었다). 결과 · 고장 줄은 `roots` 차례.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, min(4, len(todo)))) as pool:  # 큰 저장소 git add -A 가 한꺼번에 몰려 8초 상한을 넘지 않게 넷까지만
        results = list(pool.map(one, todo))
    out: dict[str, str] = {}
    for root, got in zip(todo, results):
        if isinstance(got, TreePrintError):
            _log(device, f"지문을 뜨지 못함({root}): {got}", sid)
        else:
            out[root] = got
    return out


def snapshot(looked: tuple[str | None, str | None, list[tuple[str, str, str]]], sid: str, device: str,
             deadline: float | None = None) -> dict[str, str]:
    """판정을 부를 때 적어 둘 {뿌리: 트리 번호}(`looked` 는 `_lookup` 이 낸 값). 어떤 예외든 고장 줄만 남기고 빈 사전."""
    if not enabled():
        return {}
    try:
        return measure(roots_of(*looked, sid, device), device, sid, deadline)
    except Exception as exc:  # noqa: BLE001 — 새면 judge_call 줄이 안 적힌다
        _log(device, f"지문을 뜨다 멈춤: {type(exc).__name__}: {exc}", sid)
        return {}


def main_mode(card_roots: list[tuple[str, str, str]], work: str | None, main: str, sid: str | None = None) -> str:
    """메인 checkout 을 어떻게 볼지 — `"solo"`(이 창이 일하는 곳) 또는 `"overlap"`(다른 곳에서 일함).

    Args:
        card_roots: 카드 범위 안 이 카드 창들의 (창 번호, 줄 종류, 뿌리) — `_card_roots` 가 낸 값(`shell-commit` 은 없다).
        work: 부른 자리(`cwd`)의 작업 폴더 뿌리(모르거나 git 이 아니면 None).
        main: 메인 checkout 뿌리.
        sid: 판정을 부른 창 번호.

    Returns:
        `"solo"` — ① 부른 창 자기 줄을 `MODE_TIERS` 차례로 봐서(`edit` 줄이 있으면 `edit` 줄만, 없으면 `shell` 줄)
        그 줄에 메인 뿌리가 있을 때, ② 자기 줄이 하나도 없고 부른 자리의 작업 폴더가 메인일 때(하위 폴더 포함),
        ③ 어느 창이든 메인 뿌리 `edit` 줄이 있을 때. 그 밖은 `"overlap"`.
    """
    def in_main(root: str) -> bool:
        return _key(root) == _key(main)

    for tier in MODE_TIERS:
        own = [root for who, kind, root in card_roots if who == sid and kind in tier]
        if own:
            if any(in_main(r) for r in own):
                return "solo"
            break
    else:  # 자기 줄이 하나도 없다 — 다른 창 줄보다 부른 자리를 먼저 본다
        if work and in_main(work):
            return "solo"
    if any(kind == "edit" and in_main(root) for _, kind, root in card_roots):
        return "solo"
    return "overlap"


def call_fields(payload: dict[str, Any], sid: str, device: str, card: str | None = None) -> dict[str, Any]:
    """`judge_call` 줄에 더할 칸 — `tree`({뿌리: 트리 번호}) · `tree_main`(메인 checkout 뿌리) ·
    `tree_main_mode`(`main_mode`). 못 쟀으면 빈 사전, 메인을 못 찾았으면 `tree` 만.

    뿌리 찾기(`_lookup`)와 지문 뜨기가 한 시간 상한(`BUDGET_SEC`)을 함께 쓴다.
    """
    if not enabled():
        return {}
    try:
        deadline = time.monotonic() + BUDGET_SEC
        looked = _lookup(payload, sid, device, card, deadline)
        tree = snapshot(looked, sid, device, deadline)
        work, main, pairs = looked
        if not tree:
            return {}
        if not main:
            return {"tree": tree}
        mode = main_mode(pairs, work, main, sid)
        return {"tree": tree, "tree_main": main, "tree_main_mode": mode}
    except Exception as exc:  # noqa: BLE001 — 새면 judge_call 줄이 안 적힌다
        _log(device, f"지문 칸을 만들다 멈춤: {type(exc).__name__}: {exc}", sid)
        return {}


# ---------------------------------------------------------------- 적을 때 견주기

def _card_path(raw: Any, main: str, rel_ok: bool = True) -> str | None:
    """카드에 적힌 잣대 · 시안 경로를 메인에서 본 경로로. 메인 밖이면 None(`rel_ok` 가 꺼지면 상대 경로도 None)."""
    if not raw or not isinstance(raw, str):
        return None
    if not os.path.isabs(raw):
        return _pkey(raw) if rel_ok else None
    try:
        rel = os.path.relpath(os.path.normpath(raw), os.path.normpath(main))
    except ValueError:  # Windows 에서 드라이브가 다르다
        return None
    return None if rel.startswith("..") else _pkey(rel)


def edited_paths(rows: list[dict[str, Any]], main: str, wide: bool = False) -> tuple[set[str], bool]:
    """(이 카드가 메인에서 고친 경로, 카드에 고친 줄이 있나). `wide` 면 `WIDE_KINDS` 줄을 모두, 아니면 창마다 `MODE_TIERS` 로."""
    seen = list(_card_rows(rows, WIDE_KINDS) if wide else _card_rows(rows))
    mains: set[str] = set()
    for sid in {who for who, _ in seen}:
        own = [r for who, r in seen if who == sid]
        tier = WIDE_KINDS if wide else next((t for t in MODE_TIERS if any(r["k"] in t for r in own)), ())
        mains |= {_pkey(str(r["path"])) for r in own if r["k"] in tier and _key(str(r["root"])) == _key(main)}
    return mains, bool(seen)


def mine_paths(rows: list[dict[str, Any]], main: str, wide: bool = False) -> set[str]:
    """이 카드가 메인에서 고친 경로와 잣대 · 시안 파일.

    고친 경로는 `edited_paths` 가 고른다. 상대 경로 잣대 · 시안은 메인에서 고친 줄이 있거나 카드에 고친 줄이 없을 때만
    메인 파일로 친다(작업 폴더 카드는 작업 폴더에서 본다). 경로는 `_pkey` 로 맞춘다.
    """
    mains, seen = edited_paths(rows, main, wide)
    rel_ok = bool(mains) or not seen
    out = set(mains)
    for r in rows:
        if r.get("k") == "goal":
            w = r.get("watch") or []
            out |= {p for p in (_card_path(x, main, rel_ok) for x in ([w] if isinstance(w, str) else w)) if p}
        elif r.get("k") == "cover" and (p := _card_path(r.get("mockup"), main, rel_ok)):
            out.add(p)
    return out


def _diff(root: str, old: str, new: str, deadline: float | None) -> list[str]:
    """`old` → `new` 사이 바뀐 경로(저장소 안 posix 경로). 못 뽑으면 `TreePrintError`."""
    out = _git(root, ["diff-tree", "-r", "--name-only", "-z", old, new], timeout=_left(deadline))
    return [p for p in out.split("\0") if p]


def overlap(root: str, old: str, new: str, rows: list[dict[str, Any]], device: str,
            sid: str | None = None, deadline: float | None = None, wide: bool = False) -> list[str] | None:
    """메인 `root` 에서 `old` → `new` 사이 바뀐 경로 가운데 이 카드 고침과 겹치는 것.

    못 따지면(옛 트리가 치워짐 · 시간 상한을 다 씀 등) 고장 줄을 남기고 None — 빈 목록(안 겹침)과 가른다.
    """
    try:
        mine = mine_paths(rows, root, wide)
        return sorted({p for p in _diff(root, old, new, deadline) if _pkey(p) in mine})
    except Exception as exc:  # noqa: BLE001 — 새면 judge_seen 만 남고 판정이 사라진다
        _log(device, f"메인 겹침을 따지지 못함({root}): {type(exc).__name__}: {exc}", sid)
        return None


def compare(saved: Any, main: Any, rows: list[dict[str, Any]], device: str,
            sid: str | None = None, mode: Any = None) -> tuple[dict[str, list[str]], list[str], list[str]]:
    """부를 때 적어 둔 지문과 지금 지문을 견준다.

    Args:
        saved: `judge_call.tree`({뿌리: 트리 번호}).
        main: `judge_call.tree_main`(메인 checkout 뿌리, 없으면 모든 저장소를 혼자 쓰는 곳으로 본다).
        rows: 카드 장부 줄들(메인 겹침을 따질 때 쓴다).
        device: 고장 줄에 적을 장치 이름.
        sid: 창 번호.
        mode: `judge_call.tree_main_mode`. `"solo"` 면 겹침을 못 따질 때 버리고, 그 밖(옛 줄의 None 포함)은 남긴다.

    Returns:
        (버릴 저장소 {뿌리: 바뀐 경로들 — 혼자 쓰는 곳은 diff-tree 로 뽑고 못 뽑으면 빈 목록, 메인은 겹친 경로},
         지문이 바뀌었지만 이 카드 고침과 안 겹쳐 버리지 않는 메인,
         지문이 바뀌었는데 겹침을 못 따져 버리지 않는 메인). 견주지 못하면 셋 다 빈 값.
    """
    if not isinstance(saved, dict) or not saved or not enabled():
        return {}, [], []
    solo = mode == "solo"
    try:
        deadline = time.monotonic() + BUDGET_SEC
        now = measure([str(r) for r in saved], device, sid, deadline)
        drop: dict[str, list[str]] = {}
        quiet: list[str] = []
        unsure: list[str] = []
        for root, tree in saved.items():
            if root not in now or now[root] == tree:
                continue
            shared = bool(main) and _key(root) == _key(str(main))
            hits = overlap(root, str(tree), now[root], rows, device, sid, deadline, solo) if shared else []
            if hits or (solo and hits is None):
                drop[root] = hits or []  # 메인에서 일하던 창은 겹침을 못 따지면 버린다
            elif not shared or (solo and not edited_paths(rows, root, True)[0]):  # 이 일의 파일을 모르면 혼자 쓰는 곳처럼 본다
                try:
                    drop[root] = _diff(root, str(tree), now[root], deadline)
                except TreePrintError:
                    drop[root] = []  # 바뀐 경로는 까닭 글에 보탤 뿐이라 못 뽑으면 뺀다
            elif hits is None:
                unsure.append(root)
            else:
                quiet.append(root)
        return drop, quiet, unsure
    except Exception as exc:  # noqa: BLE001 — 새면 judge_seen 만 남고 판정이 사라진다
        _log(device, f"지문을 견주지 못함: {type(exc).__name__}: {exc}", sid)
        return {}, [], []


def changed(saved: Any, device: str, sid: str | None = None) -> list[str]:
    """지문이 달라진 저장소들(메인 겹침 규칙 없이). 지금 못 뜬 저장소는 빼고 고장 줄로 남긴다."""
    return list(compare(saved, None, [], device, sid)[0])
