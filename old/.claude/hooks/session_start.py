"""Claude Code SessionStart hook: 창을 열 때 꼭 기다려야 하는 일만 한다.

stdin으로 {"session_id": ..., "source": "startup"|"resume"|"clear"|"compact"|"fork", ...}
형태의 페이로드를 받아, 세션을 열거나 이어 갈 때(startup · resume) 원장 이어 주는 git 훅을 깔고,
일 지키기 장치를 부른다. 실패해도 fail-open(exit 0).

2026-12-14: 배포 누락 · 메인 폴더 뒤처짐 알림은 `session_start_drift.py`(기다리지 않는 훅)로 옮겼다 —
창 열기 p95 가 6.4초였다.

2026-09-10 ablation v2: MEMORY-GATE(160줄 권고)·CONCURRENT-EDIT(타 창 편집 감지)·
ctx_gate baseline 기록을 제거했다 — 각각 드리프트 가드 테스트(MEMORY.md 상한)로 이관,
워크트리 격리 뒤 발화 0, 발화 뒤 원장 갱신 0 이 근거다(원장 H-03·H-04·H-05~H-08).

2026-11-30 걷어내기 3차: SESSION_LOG 기록과 compact 재개 안내를 제거했다 — SESSION_LOG 는
읽는 곳이 없었다(설계서 docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md). 압축 뒤에는 Claude Code 요약과
CLAUDE.md `# Compact instructions` 에 더해, 사장님 말씀을 일 지키기 장치가 다시 넣는다(2026-12-23).
"""
import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _dir)
from shared_utils import (  # type: ignore[import-not-found]  # noqa: E402
    hook_log,
    read_stdin_json,
    write_stdout_json,
)


def _ensure_ledger_rewrite_hook(root: str) -> None:
    """rebase · amend 로 커밋 번호가 바뀔 때 원장을 이어 주는 git post-rewrite 훅이 없으면 깐다.

    예전에는 ``session_worktree.py create`` 를 한 번이라도 돌린 PC 에만 깔렸다 — 안 깔린 PC 에서 ``pull --rebase`` 를 하면
    내 커밋 번호가 바뀌어 푸시 가드가 "타 세션 커밋"으로 물었다(설계서 2026-12-02-push-scope-ask-reduction).
    실패해도 세션은 연다(fail-open + 로그).
    `session_worktree` 대신 가벼운 `post_rewrite_hook` 을 부른다 — 무거운 불러오기와 git 띄우기가 창 열 때 훅
    시간의 절반이었다(2026-12-17).
    """
    try:
        harness = os.path.join(root, "tools", "harness")
        if harness not in sys.path:
            sys.path.insert(0, harness)
        from pathlib import Path

        import post_rewrite_hook  # type: ignore[import-not-found]

        post_rewrite_hook.ensure(Path(root))
    except Exception as exc:  # noqa: BLE001 - fail-open + 로그
        hook_log(f"post-rewrite 훅 설치 생략: {type(exc).__name__}: {exc}", tag="session_start")


def _with_orderkeep(payload: dict, existing: dict | None) -> dict | str | None:
    """일 지키기 장치(`order_hook` 의 `session_start`: 압축 뒤 사장님 말씀 다시 넣기 · 하루 한 번 장부 정리)를
    부르고 기존 출력 뒤에 합친다. 불러오기부터 깨져도 기존 출력을 그대로 돌려준다."""
    try:
        import order_hook  # type: ignore[import-not-found]

        return order_hook.attach("session_start", payload, existing)
    except Exception as exc:  # noqa: BLE001 - fail-open + 로그
        hook_log(f"order_hook session_start 건너뜀: {type(exc).__name__}: {exc}", tag="session_start")
        return existing


def main() -> None:
    """SessionStart 페이로드를 처리한다.

    훅은 startup · resume · compact · clear · fork 모두에서 불리지만, git 훅 설치는 startup · resume 에서만 한다.
    나머지 셋에서는 일 지키기 장치만 돈다.
    """
    payload = read_stdin_json()
    try:
        source = str(payload.get("source") or "startup")
        if source in ("startup", "resume"):
            _ensure_ledger_rewrite_hook(os.path.dirname(os.path.dirname(_dir)))
    except Exception as exc:  # noqa: BLE001 - fail-open + 로그
        hook_log(f"session_start fail-open: {type(exc).__name__}: {exc}", tag="session_start")
    out = _with_orderkeep(payload, None) if isinstance(payload, dict) else None
    if isinstance(out, dict) and out:
        write_stdout_json(out)
    sys.exit(0)


if __name__ == "__main__":
    main()
