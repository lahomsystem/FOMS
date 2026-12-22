"""git post-commit 훅 — 커밋하는 순간 그 커밋을 세션 원장에 적는다.

설계서 `docs/specs/2026-12-22-push-ledger-guard-fixes_SPEC.md` 2.2절 (나).

Claude 의 명령 뒤 훅은 명령 줄이 다 끝나야 불린다. `git commit … && python tools/harness/deploy_push.py` 처럼
묶으면 푸시 검사가 도는 동안 내 커밋이 아직 안 적혀 있어 푸시가 멈췄다. 이 스크립트는 git 이 커밋 직후에 부른다
(훅을 까는 곳은 `post_rewrite_hook.py`).

HEAD reflog 줄로 무엇을 했는지 가른다.
  - 커밋 · 첫 커밋 · 부딪힌 merge 마무리 · revert → 만든 것(`shas`)
  - cherry-pick → 들여온 것(`imported`)
  - amend · rebase · 그 밖의 모르는 줄 → 적지 않는다. amend 와 rebase 는 `record_rewrite_ledger.py` 가 잇는다.

git 은 이 훅에 커밋 번호를 알려 주지 않아 HEAD reflog 맨 윗줄을 내 커밋으로 본다. 이 스크립트가 뜨는 사이 같은 폴더에서
다른 창이 커밋하면 맨 윗줄이 남의 것일 수 있다. 그럴 낌새가 보이면(`_unowned_neighbour`) 1초 안쪽으로 원장을 다시 읽어
보고, 그 사이 이웃 커밋이 다른 창 것으로 적히면 내 커밋을 적는다. 끝까지 알 수 없으면 적지 않는다.

누구 커밋인지는 환경변수 `CLAUDE_CODE_SESSION_ID` 로 안다. 없으면 적지 않고 로그만 남긴다. 여기서 적지 못한 커밋은
명령이 끝난 뒤 Claude 의 명령 뒤 훅(`record_git_commit_ledger.record_head_commit`)이 메운다. 커밋을 막지 않도록
무슨 일이 있어도 종료 코드 0으로 끝난다.
"""
from __future__ import annotations

import os
import sys
import time
from datetime import datetime
from pathlib import Path

SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
LOG_NAME = "record_post_commit.log"
MADE_PREFIXES = ("commit:", "commit (initial):", "commit (merge):", "revert:")
IMPORTED_PREFIXES = ("cherry-pick:", "commit (cherry-pick):")
#: `git cherry-pick --ff` 가 HEAD 만 옮긴 줄. git 이 이 훅을 부르지 않으니 아직 안 적혔어도 이상한 것이 아니다.
_FF_PICK = "cherry-pick: fast-forward"
#: 맨 윗줄보다 이만큼(초) 안에 앞서 생긴 줄까지 "거의 동시에 한 커밋"으로 본다.
NEIGHBOUR_SECONDS = 3
_NEIGHBOUR_ROWS = 20
#: 어느 것이 내 커밋인지 헷갈릴 때 원장을 다시 읽는 횟수와 간격(초). 합쳐 0.8초다. 헷갈리지 않으면 한 번도 쉬지 않는다.
_CONFUSED_WAITS = 8
_CONFUSED_WAIT_SECONDS = 0.1
#: git 이 훅에 걸어 주는 값. 두면 메인 폴더를 찾는 git 까지 이것을 따르므로 치운다(훅의 현재 폴더가 작업 폴더 맨 위다).
_GIT_LOCATION_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")


def _log(message: str) -> None:
    """이 스크립트가 있는 폴더(메인)의 하네스 로그에 한 줄 남긴다. 못 남겨도 커밋은 그대로 둔다."""
    try:
        path = Path(__file__).resolve().parents[2] / "docs" / "harness" / "runtime" / LOG_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"[{datetime.now().isoformat(timespec='seconds')}] [{os.getcwd()}] {message}\n")
    except OSError:
        pass


def kind_of(subject: str) -> str | None:
    """reflog 동작 글이 만든 것이면 ``"made"``, 들여온 것이면 ``"imported"``, 적지 않을 것이면 None."""
    if subject.startswith(MADE_PREFIXES):
        return "made"
    if subject.startswith(IMPORTED_PREFIXES) and subject != _FF_PICK:
        return "imported"
    return None


def _when(row: tuple[str, str, str]) -> int:
    """reflog 줄이 생긴 때(unix 초). 표시가 `HEAD@{<초>}` 꼴이다."""
    return int(row[1][len("HEAD@{"):-1])


def _unowned_neighbour(rows: list[tuple[str, str, str]], ledgers: list[dict]) -> str | None:
    """맨 윗줄과 거의 동시에 생겼는데 어느 원장에도 없는 커밋. 있으면 어느 쪽이 내 것인지 알 수 없다.

    바로 아래 줄부터 커밋 줄이 이어지는 동안만 내려간다. 한 창이 잇달아 커밋했으면 앞 커밋은 이미 적혀 있어 걸리지 않는다.
    """
    from session_commit_ledger import owner_of

    for row in rows[1:]:
        if kind_of(row[2]) is None or abs(_when(rows[0]) - _when(row)) > NEIGHBOUR_SECONDS:
            return None
        if not any(owner_of(ledger, row[0]) for ledger in ledgers):
            return row[0]
    return None


def record(top: str, session_id: str, rows: list[tuple[str, str, str]]) -> None:
    """작업 폴더 `top` 에서 방금 만든 커밋(`rows` = HEAD reflog, 맨 윗줄이 그 커밋)을 두 원장에 적는다."""
    import post_rewrite_hook
    from record_git_commit_ledger import _ledger_roots, write_ledgers
    from session_commit_ledger import load_ledger, owner_of

    sha, _selector, subject = rows[0]
    kind = kind_of(subject)
    if kind is None:
        return
    main_tree = post_rewrite_hook.main_tree(Path(top))
    main_root = str(main_tree) if main_tree else None
    roots = _ledger_roots(top, main_root)
    for waits_left in range(_CONFUSED_WAITS, -1, -1):
        ledgers = [load_ledger(root) for root in roots]
        owners = [owner for owner in (owner_of(ledger, sha) for ledger in ledgers) if owner]
        if any(owner[0] != session_id for owner in owners):
            _log(f"{sha[:10]} 는 이미 다른 창의 것으로 적혀 있어 그대로 두었습니다. 내 커밋은 명령 뒤 훅이 적습니다.")
            return
        neighbour = _unowned_neighbour(rows, ledgers)
        if not neighbour or not waits_left:
            break
        time.sleep(_CONFUSED_WAIT_SECONDS)  # 이웃 커밋을 만든 창의 훅이 적는 중일 수 있다
    if neighbour:
        _log(
            f"{sha[:10]} 와 {neighbour[:10]} 가 거의 동시에 생겨 어느 것이 이 창의 커밋인지 알 수 없습니다. "
            "적지 않고 명령 뒤 훅에 맡깁니다."
        )
        return
    made, imported = ([sha], []) if kind == "made" else ([], [sha])
    if not write_ledgers(top, main_root, session_id, made, imported):
        _log(f"{sha[:10]} 를 원장에 적지 못했습니다(원장을 읽을 수 없음 — session_commit_ledger.log 참고).")


def main() -> int:
    """훅 진입점. 늘 0을 돌려준다."""
    sha = ""
    try:
        for name in _GIT_LOCATION_ENV:
            os.environ.pop(name, None)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import git_dirs

        top = os.getcwd()
        rows = git_dirs.head_reflog(top, _NEIGHBOUR_ROWS)
        if rows is None:
            from record_git_commit_ledger import _head_reflog

            rows = (_head_reflog(top) or [])[:_NEIGHBOUR_ROWS]
        sha = rows[0][0][:10] if rows else ""
        session_id = (os.environ.get(SESSION_ENV) or "").strip()
        if not session_id:
            _log(f"{sha or 'HEAD'} 는 창 번호({SESSION_ENV})가 없어 원장에 적지 않았습니다.")
        elif not rows:
            _log("HEAD 기록을 읽지 못해 원장에 적지 않았습니다.")
        else:
            record(top, session_id, rows)
    except BaseException as exc:  # noqa: BLE001 - 커밋은 이미 끝났다. 까닭만 남기고 조용히 끝낸다
        _log(f"{sha or 'HEAD'} 를 원장에 적지 못했습니다({type(exc).__name__}: {exc}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
