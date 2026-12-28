"""deploy push 범위 vs 세션 레저 분류.

`origin/deploy..HEAD` 의 SHA 가 현재 세션 ledger 에 모두 있으면 own,
하나라도 없으면 foreign, ledger/세션 불명이거나 baseline(`origin/deploy`)
조회 자체가 실패하면 unknown(=ask).

세션 worktree(basename `foms-s-*`)는 예외로 **전 세션 union** 을 기준으로
판정한다. worktree-로컬 ledger 에는 이 창에서 만든 커밋만 쌓이므로
세션 키가 여러 개 쌓여도 union 이면 전부 이 창 계보 = own 이다.

"이 세션 몫"은 명령이 도는 폴더의 원장과 메인 체크아웃의 원장에서 **같은 세션 id** 로 적힌 커밋(만든 것 + 들여온 것)이다.
커밋 훅이 커밋한 폴더와 메인 두 곳에 적기 때문이다(설계서 2026-12-08). 다른 세션 id 로 적힌 커밋은 읽지 않는다.
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from typing import Literal

from session_commit_ledger import (
    all_known_shas,
    ledger_roots,
    normalize_session_id,
    session_known_shas,
    sha_in_list,
)

#: 확인 창을 띄우기 전에 원격 deploy 를 한 번 받아 오는 제한 시간(초). 넘기면 받아 오지 않은 것으로 치고 묻는다.
REFRESH_TIMEOUT_SECONDS = 15

ScopeKind = Literal["empty", "own", "foreign", "unknown"]


@dataclass(frozen=True)
class ScopeResult:
    """deploy push 범위 분류 결과."""

    kind: ScopeKind
    shas: tuple[str, ...]
    foreign_shas: tuple[str, ...]
    label: str


def _run_git(project_root: str, *args: str) -> tuple[int, str, str]:
    """git 서브프로세스 실행. (code, stdout, stderr)."""
    proc = subprocess.run(
        ["git", *args],
        cwd=project_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()


def _unpushed_deploy_shas(project_root: str) -> tuple[bool, tuple[str, ...]]:
    """(baseline_ok, SHA 목록). baseline 조회 실패와 "정상적으로 빈 범위"를 구분한다.

    `origin/deploy` ref 부재나 `git log` 실패를 빈 튜플로 뭉개면 호출부가
    empty(=allow)로 오인한다 — 범위를 모르는 것과 범위가 없는 것은 다르다.

    파라미터:
        project_root: 저장소(또는 worktree) 루트.
    반환:
        `(True, shas)` 정상 조회(shas 가 비면 진짜 empty),
        `(False, ())` baseline 조회 실패(=판정 불가).
    """
    code, _out, _err = _run_git(project_root, "rev-parse", "--verify", "origin/deploy")
    if code != 0:
        return False, ()
    code, out, _err = _run_git(
        project_root, "log", "--reverse", "--format=%H", "origin/deploy..HEAD"
    )
    if code != 0:
        return False, ()
    return True, tuple(line.strip().lower() for line in out.splitlines() if line.strip())


def list_unpushed_deploy_shas(project_root: str) -> tuple[str, ...]:
    """`origin/deploy..HEAD` SHA 목록(오래된 순). remote 없으면 빈 튜플.

    fetch 는 호출하지 않는다(가드 경로 지연·네트워크 회피). 로컬
    `origin/deploy` ref 가 있으면 그걸 쓴다. 조회 실패까지 알아야 하는
    호출부는 `_unpushed_deploy_shas` 를 쓴다.
    """
    return _unpushed_deploy_shas(project_root)[1]


def _is_session_worktree(project_root: str) -> bool:
    """세션 worktree(c:/tmp/foms-s-*) 여부 — 경로 basename 프리픽스 판정.

    파라미터:
        project_root: 저장소 루트(또는 worktree) 경로.
    반환:
        basename 이 `foms-s-` 로 시작하면 True. Windows 경로는 대소문자를
        구분하지 않으므로 소문자로 비교한다. 상대경로('.' 등)는 abspath 로
        정규화해 판정한다 — normpath('.') 의 basename 은 '.' 이라 오판한다.
    """
    return os.path.basename(os.path.abspath(project_root)).lower().startswith("foms-s-")


def _refresh_origin_deploy(project_root: str) -> bool:
    """원격 deploy 를 받아 와 로컬 ``origin/deploy`` 기억을 새로 한다. 성공하면 True.

    기억이 낡으면 이미 원격에 올라간 남의 커밋까지 "아직 안 올라간 것"으로 세어 묻게 된다. 물어야 할 때만 한 번 부른다
    (통과할 푸시에는 지연이 없다). 실패 · 시간 초과면 False — 호출부는 낡은 기억 그대로 묻는다(닫힌 쪽으로 실패).
    """
    try:
        proc = subprocess.run(
            ["git", "fetch", "--quiet", "origin", "deploy"],
            cwd=project_root, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=REFRESH_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def classify_deploy_scope(
    project_root: str,
    session_id: str | None,
    extra_ledger_roots: tuple[str, ...] = (),
) -> ScopeResult:
    """현재 세션 기준 deploy push 범위를 분류한다. 물어야 하는 결과면 원격 deploy 를 한 번 받아 와 다시 센다.

    extra_ledger_roots: 이 세션 몫을 더 찾아볼 원장 폴더(훅이 도는 메인 체크아웃 등). 메인 체크아웃은 늘 같이 본다.
    """
    result = _classify_once(project_root, session_id, extra_ledger_roots)
    if result.kind in ("empty", "own") or not result.shas:
        return result
    if _refresh_origin_deploy(project_root):
        result = _classify_once(project_root, session_id, extra_ledger_roots)
    if result.kind != "foreign" or not result.foreign_shas:
        return result
    # 그래도 남의 커밋으로 남았으면 내용 · 글쓴 시각으로 한 번 더 본다(설계서 F3). 통과할 푸시는 여기까지 오지 않는다.
    from push_scope_content_match import content_match_all

    if content_match_all(project_root, session_id, extra_ledger_roots, result.shas, result.foreign_shas):
        return ScopeResult("own", result.shas, (), "")
    return result


def _session_known(project_root: str, session_id: str | None, extra_roots: tuple[str, ...]) -> list[str]:
    """이 세션 몫(만든 것 + 들여온 것) — 명령이 도는 폴더와 메인 체크아웃 원장에서 같은 세션 id 로 적힌 것."""
    known: list[str] = []
    for root in ledger_roots(project_root, extra_roots):
        known.extend(session_known_shas(root, session_id))
    return known


def _classify_once(
    project_root: str,
    session_id: str | None,
    extra_ledger_roots: tuple[str, ...] = (),
) -> ScopeResult:
    """현재 세션 기준 deploy push 범위를 분류한다(받아 오지 않고 로컬 기억으로).

    파라미터:
        project_root: 저장소 루트.
        session_id: 현재 에이전트 세션 id (없으면 unknown 취급).
        extra_ledger_roots: 이 세션 몫을 더 찾아볼 원장 폴더.
    반환:
        ScopeResult (empty/own/foreign/unknown).
    """
    baseline_ok, shas = _unpushed_deploy_shas(project_root)
    if not baseline_ok:
        return ScopeResult(
            "unknown", (), (),
            "deploy baseline(origin/deploy) 조회 실패 — push 범위 판정 불가",
        )
    if not shas:
        return ScopeResult("empty", (), (), "")

    if _is_session_worktree(project_root):
        union = all_known_shas(project_root)
        if union:
            foreign = tuple(s for s in shas if not sha_in_list(s, union))
            sid_wt = normalize_session_id(session_id)
            if foreign and sid_wt != "unknown":  # 이 세션이 들여온 자기 커밋은 둘째로 한 번 더 본다
                mine = _session_known(project_root, sid_wt, extra_ledger_roots)
                foreign = tuple(s for s in foreign if not sha_in_list(s, mine))
            if not foreign:
                return ScopeResult("own", shas, (), "")
            preview = ", ".join(s[:8] for s in foreign[:5])
            return ScopeResult(
                "foreign",
                shas,
                foreign,
                (
                    f"세션 worktree ledger 밖 커밋({len(foreign)}/{len(shas)}: {preview}) "
                    f"— cherry-pick/merge 유입 여부 확인 필요"
                ),
            )
        # ledger 가 빈 worktree(훅 미작동 창) → 아래 기존 세션 단일 기준으로 폴백

    sid = normalize_session_id(session_id)
    if sid == "unknown":
        preview = ", ".join(s[:8] for s in shas[:5])
        return ScopeResult(
            "unknown",
            shas,
            shas,
            f"deploy 푸시 세션 불명({len(shas)}커밋: {preview})",
        )

    known = _session_known(project_root, sid, extra_ledger_roots)
    if not known:
        preview = ", ".join(s[:8] for s in shas[:5])
        return ScopeResult(
            "unknown",
            shas,
            shas,
            (
                f"deploy 푸시 레저 없음({len(shas)}커밋: {preview}) — 이 세션이 만든 기록이 없는 커밋이다. "
                f"전부 올리려면 승인, 아니면 푸시하지 않는다"
            ),
        )

    foreign = tuple(s for s in shas if not sha_in_list(s, known))
    if not foreign:
        return ScopeResult("own", shas, (), "")

    preview = ", ".join(s[:8] for s in foreign[:5])
    return ScopeResult(
        "foreign",
        shas,
        foreign,
        (
            f"deploy 푸시 타 세션 커밋 포함({len(foreign)}/{len(shas)}: {preview}) "
            f"— 전체 포함 승인 또는 자기 몫만: "
            f"python tools/harness/push_own_session_commits.py --session-id {sid}"
            " — 이 창이 만든 커밋이 섞여 있다면 두 창이 거의 동시에 커밋해 원장에 적지 못한 것일 수 있다. "
            "그때 자기 몫만 올리면 그 커밋이 빠지니 docs/harness/runtime/session_commit_ledger.log 를 먼저 본다"
        ),
    )


def push_targets_deploy(targets: set[str], *, implicit_branch: str | None = None) -> bool:
    """refspec 대상 또는 암시 브랜치가 deploy 이면 True."""
    lowered = {t.lower() for t in targets if t}
    if "deploy" in lowered:
        return True
    if not lowered and (implicit_branch or "").lower() == "deploy":
        return True
    return False
