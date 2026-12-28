"""git post-rewrite 훅 — rebase/amend로 재작성된 커밋을 세션 ledger에 승계한다.

stdin으로 `old_sha new_sha [extra-info]` 쌍(줄당 1쌍, git post-rewrite 규격)을
읽어 **new_sha 기준으로 그룹핑**한 뒤, 그 그룹의 모든 old_sha가 **동일한 단일
세션 소유일 때만** new_sha를 그 세션에 append한다(ledger의 `append_commit`
재사용). squash/fixup은 `old1 new` / `old2 new`처럼 여러 old를 하나의 new로
접기 때문에, 줄 단위로 처리하면 소유한 첫 줄만 보고 승계해 나머지 old(타
세션·미보유)의 내용이 내 커밋으로 세탁된다 — 그룹 판정이 그 경로를 막는다.

승계는 이 저장소의 **모든 작업 폴더 원장**(`git worktree list`)에서 옛 SHA 가 적힌 곳마다 한다 — 직접 만든 폴더에서
rebase 해도 메인 원장에 새 SHA 가 이어진다(설계서 2026-12-08). `imported`(들여온) 칸도 주인으로 본다.

누가 돌렸는지도 본다(설계서 2026-12-09 F2). git 이 첫 인자로 주는 `amend` · `rebase` 와 환경 변수
`CLAUDE_CODE_SESSION_ID`(돌린 세션)를 읽어, 남이 고쳐 내용이 달라진 커밋은 **아무에게도 적지 않는다**(올릴 때 한 번 묻는다).
내용이 같은 rebase(번호만 바뀜)는 누가 돌렸든 옛 주인에게 이어 적는다.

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
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_commit_ledger as scl  # noqa: E402  (harness 디렉터리 sys.path 주입 후 임포트)

REWRITE_LOG = os.path.join("docs", "harness", "runtime", "record_rewrite_ledger.log")
SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
PATCH_ID_TIMEOUT = 30


class RewriteContext(NamedTuple):
    """훅이 불린 사정 — `kind` 는 git 이 준 첫 인자(`amend` · `rebase`), `runner` 는 돌린 세션(모르면 None)."""

    kind: str
    runner: str | None


def context_from_env(argv: list[str], environ: dict[str, str] | None = None) -> RewriteContext:
    """훅 인자와 환경 변수로 `RewriteContext` 를 만든다. 인자가 없거나 낯설면 `rebase`(옛 꼴) 규칙으로 다룬다."""
    env = os.environ if environ is None else environ
    kind = argv[0].strip().lower() if argv else ""
    runner = (env.get(SESSION_ENV) or "").strip() or None
    return RewriteContext(kind if kind == "amend" else "rebase", runner)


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


def _group_owner(ledger: dict, olds: list[str]) -> tuple[str, str | None, str | None]:
    """그룹의 old 가 이 원장에서 누구 것인가 — `(상태, 세션 id, 칸)`. 상태는 `ok` · `none`(주인 없음) · `mixed`(소유가 갈림).

    전부 같은 한 세션 것일 때만 `ok` 다. 하나라도 `imported`(들여온 것)면 칸은 `imported` — 남의 내용이 섞인 커밋이
    "만든 커밋"으로 올라서지 않게.
    """
    owners = [scl.owner_of(ledger, old) for old in olds]
    found = [owner for owner in owners if owner is not None]
    if not found:
        return "none", None, None
    if len(found) < len(owners) or len({sid for sid, _field in found}) > 1:
        return "mixed", None, None
    field = "imported" if any(f == "imported" for _sid, f in found) else "shas"
    return "ok", found[0][0], field


def _same_content(project_root: str, pairs: list[tuple[str, str]]) -> dict[tuple[str, str], bool]:
    """`(옛 번호, 새 번호)` 짝마다 내용이 같은가. 지문을 못 구한 짝은 False(달라졌다고 친다)."""
    from push_scope_content_match import patch_ids_or_empty  # 함수 안에서: 그쪽이 이 모듈의 REWRITE_LOG 를 가져다 쓴다

    wanted = list(dict.fromkeys(sha for pair in pairs for sha in pair))
    # 주변 줄 없는(`-U0`) 지문 — 주변 줄을 넣어 재면 바로 옆 줄이 바뀐 깨끗한 rebase 가 "다르다"로 나온다(설계서 1.2 다).
    # git 이 실패하거나 시간이 넘으면 빈 dict — 아래에서 "달라졌다"로 친다(묻는 쪽).
    ids = patch_ids_or_empty(project_root, wanted, context=0, seconds=PATCH_ID_TIMEOUT)
    return {(old, new): bool(ids.get(old)) and ids.get(old) == ids.get(new) for old, new in pairs}


def _may_carry(ctx: RewriteContext, sid: str, olds: list[str], new_sha: str, same: dict[tuple[str, str], bool]) -> bool:
    """옛 주인(sid)에게 새 번호를 이어 적어도 되는가(설계서 2026-12-09 F2 표).

    돌린 세션이 옛 주인이면 언제나 예. 남이거나 모르면 — amend 는 아니오, rebase 는 옛 번호 하나에 내용이 같을 때만 예.
    """
    if ctx.runner is not None and ctx.runner == sid:
        return True
    if ctx.kind == "amend" or len(olds) != 1:
        return False
    return same.get((olds[0], new_sha), False)


def _carry_in_ledger(
    root: str, ledger: dict, new_sha: str, olds: list[str], ctx: RewriteContext, same: dict[tuple[str, str], bool],
) -> tuple[str, str | None]:
    """원장 한 벌(root, 이미 읽은 ``ledger``)에 new_sha 를 이어 적는다. 결과는 `(상태, 옛 주인 세션 id)`.

    상태는 `done` · `none`(이 원장에 주인 없음) · `mixed`(소유가 갈림) · `foreign`(남이 고쳐 쓴 커밋이라 적지 않음).
    그룹의 old 가 이 원장에서 **전부 같은 한 세션 것**일 때만 적는다(squash 세탁 차단). `_may_carry` 가 막으면 `foreign`.
    주인 id 는 `done` · `foreign` 일 때만 있다.
    """
    status, sid, field = _group_owner(ledger, olds)
    if status != "ok" or sid is None:
        return status, None
    if not _may_carry(ctx, sid, olds, new_sha, same):
        return "foreign", sid
    if field == "imported":
        scl.append_imported(root, sid, new_sha)
    else:
        scl.append_commit(root, sid, new_sha)
    return "done", sid


def _foreign_pairs(
    ledgers: dict[str, dict], groups: list[tuple[str, list[str]]], ctx: RewriteContext
) -> list[tuple[str, str]]:
    """내용을 견줘야 하는 `(옛, 새)` 짝 — rebase 에서 옛 번호가 하나이고 주인이 돌린 세션이 아닌 그룹만."""
    if ctx.kind == "amend":
        return []
    pairs: list[tuple[str, str]] = []
    for new_sha, olds in groups:
        if len(olds) != 1:
            continue
        for ledger in ledgers.values():
            _status, sid, _field = _group_owner(ledger, olds)
            if sid is not None and sid != ctx.runner:
                pairs.append((olds[0], new_sha))
                break
    return pairs


def _skip_reason(results: list[str], olds: list[str]) -> tuple[str, str]:
    """승계 못 한 그룹의 로그 머리말과 사유."""
    if "mixed" in results:
        return "refuse", f"승계 거부 — old {len(olds)}개의 소유가 단일하지 않음 (squash 세탁 차단)"
    if "foreign" in results:
        return "skip", "승계 안 함 — 다른 세션이 고쳐 쓴 커밋(누구 것도 아님, 올릴 때 한 번 묻는다)"
    return "skip", f"승계 안 함 — old {len(olds)}개 전부 어느 작업 폴더 ledger 에도 없음 (타 저장소/외부 커밋 재작성)"


def process_rewrite(project_root: str, lines: list[str], ctx: RewriteContext) -> int:
    """post-rewrite stdin 라인들을 처리해 이 저장소의 모든 작업 폴더 원장에 승계한다.

    원장 한 벌마다 new_sha 그룹의 old_sha 가 **전부 같은 한 세션 소유**일 때만 승계한다(squash 승계 세탁 차단).
    ``ctx``(훅 인자 · 돌린 세션)에 따라 남이 고쳐 쓴 커밋은 적지 않는다 — amend 는 돌린 세션이 옛 주인일 때만,
    rebase 는 내용이 같거나 돌린 세션이 옛 주인일 때만. 원장이 없는 폴더는 건너뛰고 새로 만들지 않는다.
    원장은 폴더마다 처음에 한 번 읽고, 실제로 적은 폴더만 다시 읽는다. 승계하지 않은 그룹은 **메인 체크아웃** 로그에
    새 번호 · 옛 번호 · 돌린 세션 · 옛 주인 · 폴더와 함께 남긴다(폴더를 지워도 흔적이 남게).

    파라미터:
        project_root: rebase 가 일어난 저장소(작업 폴더) 루트.
        lines: `old_sha new_sha [extra-info]` 형식의 줄 목록.
        ctx: 훅이 불린 사정(`context_from_env`).
    반환:
        어느 원장에든 실제로 승계(append)한 new_sha 수.
    """
    roots = scl.worktree_roots(project_root) or [project_root]
    roots = list(dict.fromkeys([*roots, project_root]))
    ledgers = {root: scl.load_ledger(root) for root in roots}
    groups = _group_by_new_sha(lines)
    same = _same_content(project_root, _foreign_pairs(ledgers, groups, ctx))
    handled = 0
    for new_sha, olds in groups:
        results: list[str] = []
        owners: list[str] = []
        for root in roots:
            status, sid = _carry_in_ledger(root, ledgers[root], new_sha, olds, ctx, same)
            results.append(status)
            if sid and sid not in owners:
                owners.append(sid)
            if status == "done":
                ledgers[root] = scl.load_ledger(root)
        if "done" in results:
            handled += 1
            continue
        head, reason = _skip_reason(results, olds)
        who = f" 돌린 세션 {ctx.runner or '모름'}, 옛 주인 {','.join(owners) or '-'},"
        stamp = datetime.now().isoformat(timespec="seconds")
        _log_failure(
            roots[0],
            f"[{head}] {new_sha[:10]} {reason} — 옛 {','.join(o[:10] for o in olds)},{who} [폴더 {project_root}, {stamp}]",
        )
    return handled


def main(argv: list[str] | None = None) -> int:
    """훅 엔트리포인트: stdin 전체를 읽어 처리. 항상 0을 반환한다(fail-open).

    파라미터:
        argv: git 이 주는 훅 인자(첫 칸이 `amend` 또는 `rebase`). None 이면 `sys.argv[1:]`.
    """
    project_root = _project_root()
    try:
        lines = sys.stdin.read().splitlines()
        process_rewrite(project_root, lines, context_from_env(sys.argv[1:] if argv is None else argv))
    except Exception as exc:  # noqa: BLE001 - 훅 fail-open, 단 원인은 반드시 로그로 남긴다
        _log_failure(project_root, f"[error] record_rewrite_ledger 실패: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
