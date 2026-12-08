"""git post-rewrite 훅 — rebase/amend로 재작성된 커밋을 세션 ledger에 승계한다.

stdin으로 `old_sha new_sha [extra-info]` 쌍(줄당 1쌍, git post-rewrite 규격)을
읽어 **new_sha 기준으로 그룹핑**한 뒤, 그 그룹의 모든 old_sha가 **동일한 단일
세션 소유일 때만** new_sha를 그 세션에 append한다(ledger의 `append_commit`
재사용). squash/fixup은 `old1 new` / `old2 new`처럼 여러 old를 하나의 new로
접기 때문에, 줄 단위로 처리하면 소유한 첫 줄만 보고 승계해 나머지 old(타
세션·미보유)의 내용이 내 커밋으로 세탁된다 — 그룹 판정이 그 경로를 막는다.

승계는 이 저장소의 **모든 작업 폴더 원장**(`git worktree list`)에서 옛 SHA 가 적힌 곳마다 한다 — 직접 만든 폴더에서
rebase 해도 메인 원장에 새 SHA 가 이어진다(설계서 2026-12-08). `imported`(들여온) 칸도 주인으로 본다.

승계하지 않은 그룹은 사유를 **메인 체크아웃**의 harness 런타임 로그에 남긴다. 조용히 무시하면
나중에 `sync`/push가 refuse했을 때 원인을 추적할 수 없다(FOMS 훅 규칙).

이 스크립트는 훅에서 `|| exit 0`로 감싸 실행되므로 항상 fail-open이지만,
원인 없는 swallow는 FOMS 규칙 위반이다 — 예상 못 한 실패는 harness 런타임
로그에 남긴다.

설계 정본: docs/plans/2026-07-27-session-worktree-isolation-phase1.md
"""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_commit_ledger as scl  # noqa: E402  (harness 디렉터리 sys.path 주입 후 임포트)

REWRITE_LOG = os.path.join("docs", "harness", "runtime", "record_rewrite_ledger.log")


def _project_root() -> str:
    """훅이 실행되는 워크트리(cwd)의 최상위 경로. 조회 실패 시 cwd로 대체."""
    proc = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    top = (proc.stdout or "").strip()
    return top if proc.returncode == 0 and top else os.getcwd()


def _group_by_new_sha(lines: list[str]) -> list[tuple[str, list[str]]]:
    """post-rewrite stdin 라인을 new_sha 기준으로 묶는다(등장 순서 유지).

    파라미터:
        lines: `old_sha new_sha [extra-info]` 형식의 줄 목록. 토큰 2개 미만은 버린다.
    반환:
        `(new_sha, [old_sha, ...])` 목록. squash/fixup은 한 new_sha에 old가 여럿이다.
    """
    groups: dict[str, list[str]] = {}
    for line in lines:
        parts = line.split()
        if len(parts) < 2:
            continue
        groups.setdefault(parts[1], []).append(parts[0])
    return list(groups.items())


def _log_failure(project_root: str, msg: str) -> None:
    """예상 못 한 실패를 harness 런타임 로그에 남긴다. 로그 자체 실패는 무시(훅 안정성 우선)."""
    try:
        path = os.path.join(project_root, REWRITE_LOG)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except OSError:
        pass


def _carry_in_ledger(root: str, new_sha: str, olds: list[str]) -> str:
    """원장 한 벌(root)에 new_sha 를 이어 적는다. 결과는 `done` · `none`(이 원장에 주인 없음) · `mixed`(소유가 갈림).

    그룹의 old 가 이 원장에서 **전부 같은 한 세션 것**일 때만 적는다. 옛 SHA 가 전부 `shas` 면 `shas` 에, 하나라도
    `imported`(들여온 것)면 `imported` 에 적는다 — 남의 내용이 섞인 커밋이 "만든 커밋"으로 올라서지 않게.
    """
    ledger = scl.load_ledger(root)
    owners = [scl.owner_of(ledger, old) for old in olds]
    found = [owner for owner in owners if owner is not None]
    if not found:
        return "none"
    if len(found) < len(owners) or len({sid for sid, _field in found}) > 1:
        return "mixed"
    sid = found[0][0]
    if any(field == "imported" for _sid, field in found):
        scl.append_imported(root, sid, new_sha)
    else:
        scl.append_commit(root, sid, new_sha)
    return "done"


def process_rewrite(project_root: str, lines: list[str]) -> int:
    """post-rewrite stdin 라인들을 처리해 이 저장소의 모든 작업 폴더 원장에 승계한다.

    원장 한 벌마다 new_sha 그룹의 old_sha 가 **전부 같은 한 세션 소유**일 때만 승계한다(squash 승계 세탁 차단).
    원장이 없는 폴더는 건너뛰고 새로 만들지 않는다. 어느 원장에서도 주인을 못 찾았거나 소유가 갈려 거부한 그룹은
    **메인 체크아웃** 로그에 rebase 한 폴더 경로와 함께 남긴다(폴더를 지워도 흔적이 남게).

    파라미터:
        project_root: rebase 가 일어난 저장소(작업 폴더) 루트.
        lines: `old_sha new_sha [extra-info]` 형식의 줄 목록.
    반환:
        어느 원장에든 실제로 승계(append)한 new_sha 수.
    """
    roots = scl.worktree_roots(project_root) or [project_root]
    roots = list(dict.fromkeys([*roots, project_root]))
    log_root = roots[0]
    handled = 0
    for new_sha, olds in _group_by_new_sha(lines):
        results = [_carry_in_ledger(root, new_sha, olds) for root in roots]
        if "done" in results:
            handled += 1
            continue
        where = f"[폴더 {project_root}, {datetime.now().isoformat(timespec='seconds')}]"
        if "mixed" in results:
            _log_failure(
                log_root,
                f"[refuse] {new_sha[:10]} 승계 거부 — old {len(olds)}개의 소유가 단일하지 않음"
                f" (squash 세탁 차단) {where}",
            )
        else:
            _log_failure(
                log_root,
                f"[skip] {new_sha[:10]} 승계 안 함 — old {len(olds)}개 전부 어느 작업 폴더 ledger 에도 없음"
                f" (타 저장소/외부 커밋 재작성) {where}",
            )
    return handled


def main() -> int:
    """훅 엔트리포인트: stdin 전체를 읽어 처리. 항상 0을 반환한다(fail-open)."""
    project_root = _project_root()
    try:
        lines = sys.stdin.read().splitlines()
        process_rewrite(project_root, lines)
    except Exception as exc:  # noqa: BLE001 - 훅 fail-open, 단 원인은 반드시 로그로 남긴다
        _log_failure(project_root, f"[error] record_rewrite_ledger 실패: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
