"""Claude Code SessionStart hook: 배포 누락 · 메인 폴더 뒤처짐 알림.

stdin으로 {"session_id": ..., "source": "startup"|"resume"|"clear"|"compact"|"fork", ...}
형태의 페이로드를 받아, 세션을 열거나 이어 갈 때(startup · resume) 두 가지를 본다 —
머지됐는데 Railway 가 배포하지 않은 커밋, 그리고 origin/deploy 보다 뒤처진 메인 폴더의
하네스 파일. 있으면 additionalContext 로 알린다. 실패해도 fail-open(exit 0).

2026-09-10 ablation v2: MEMORY-GATE(160줄 권고)·CONCURRENT-EDIT(타 창 편집 감지)·
ctx_gate baseline 기록을 제거했다 — 각각 드리프트 가드 테스트(MEMORY.md 상한)로 이관,
워크트리 격리 뒤 발화 0, 발화 뒤 원장 갱신 0 이 근거다(원장 H-03·H-04·H-05~H-08).

2026-11-30 걷어내기 3차: SESSION_LOG 기록과 compact 재개 안내를 제거했다 — SESSION_LOG 는
읽는 곳이 없었고, 압축 뒤 복원은 Claude Code 요약과 CLAUDE.md `# Compact instructions` 가
한다(설계서 docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md).
"""
import os
import subprocess
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _dir)
from shared_utils import (  # type: ignore[import-not-found]  # noqa: E402
    hook_log,
    read_stdin_json,
    write_stdout_json,
)


# 2026-11-03 부터 drift 도구가 판정 전에 `git fetch origin deploy production` 을 한다 — 여유를 둔다.
_DRIFT_TIMEOUT_S = 20

#: 메인 체크아웃이 뒤처졌을 때 훅·세션 규칙에 영향을 주는 경로. 앱 코드만 달라진 것은 알리지 않는다
#: (deploy 는 하루 수십 번 움직인다 — 매 세션 잡음이면 사람이 경고를 무시하게 된다).
_HARNESS_PATHS = (".claude", "CLAUDE.md", "AGENTS.md", "tools/harness", "tools/ops", "scripts/ops")


def _git_out(root: str, *args: str) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", root, *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def _main_checkout_stale_note(root: str) -> tuple[str, str]:
    """메인 체크아웃이 origin/deploy 보다 뒤처져 하네스 파일이 다르면 (모델용, 사용자용) 안내.

    훅은 `${CLAUDE_PROJECT_DIR}`(메인 체크아웃) 파일로 돈다. 2026-10-21 ~ 11-03 메인이 304커밋
    뒤처진 채 아무도 몰라, 그 사이 deploy 에 올린 하네스 수정(푸시 가드 등)이 훅에 하나도
    적용되지 않았다(설계서 docs/specs/2026-11-02-push-guard-effective-repo_SPEC.md F5·F6).
    fetch 는 하지 않는다 — 바로 앞 drift 도구가 받아 온 origin/deploy 를 쓴다. 판정 불가는 조용히 넘긴다.
    """
    counts = _git_out(root, "rev-list", "--left-right", "--count", "origin/deploy...HEAD")
    if not counts:
        return "", ""
    behind, ahead = (int(x) for x in counts.split())
    if behind == 0:
        return "", ""
    changed = _git_out(root, "diff", "--name-only", "HEAD", "origin/deploy", "--", *_HARNESS_PATHS)
    if not changed:
        return "", ""
    files = len(changed.splitlines())
    if ahead == 0:
        how = f"`git -C {root} merge --ff-only origin/deploy` 로 맞춘다(작업 중 변경이 있으면 먼저 사용자 확인)"
    else:
        how = "로컬 커밋이 앞서 있어 갈라졌다 — 백업 브랜치를 만든 뒤 맞출지 사용자에게 먼저 묻는다"
    model = (
        f"[MAIN-STALE] 메인 체크아웃({root})이 origin/deploy 보다 {behind}커밋 뒤(앞섬 {ahead}), "
        f"하네스·세션 규칙 파일 {files}개가 다르다 — 훅이 옛 코드로 돈다. 사용자에게 알리고, {how}."
    )
    user = (
        f"메인 폴더가 서버보다 {behind}커밋 뒤처져 있어요. 안전장치·규칙 파일 {files}개가 옛날 것이라 "
        "푸시 승인 창이 다시 자주 뜰 수 있어요. Claude 에게 '메인 폴더 최신으로'라고 말해 주세요."
    )
    return model, user


def _deploy_drift_note() -> str:
    """머지됐는데 Railway 가 배포하지 않은 커밋이 있으면 한 줄로 알린다.

    2026-09-22: PR #414 머지 이벤트를 Railway 가 흘려 1시간 13분간 운영이 옛 코드로
    돌았다. CI 는 green, 브랜치는 정상, 실패는 없었다 — **저장소에는 아무 신호가 없다.**
    push 훅은 `git push`·`gh pr merge` 만 잡으므로 **브라우저 Merge 버튼으로 머지하면
    아무도 안 본다.** 세션 시작에 한 번 대조해 그 구멍을 덮는다.

    예약 작업(GitHub Actions)으로 만들지 않은 이유: Railway 토큰은 배포·환경변수 변경
    권한까지 있어 DB 비번보다 세고, 이 저장소는 "운영 접속 정보를 GitHub 에 두지 않는다"를
    이미 결정했다(drift-audit-daily.yml 주석). 로컬 토큰으로 세션 시작에 한 번 보는 쪽이
    자격증명을 옮기지 않고 대부분을 덮는다. 재발이 확인되면 그때 예약을 따로 결정한다.

    판정 불가(토큰 없음·오프라인·CLI 없음)는 **조용히 넘긴다** — 세션마다 잡음을 내면
    사람이 훅 전체를 무시하게 된다. 침묵은 "배포가 일치한다"는 주장이 아니며, 사유는
    hook_log 에 남긴다. 실패는 전부 fail-open.
    """
    root = os.path.dirname(os.path.dirname(_dir))
    tool = os.path.join(root, "tools", "ops", "check_deploy_drift.py")
    if not os.path.exists(tool):
        return ""
    try:
        proc = subprocess.run(
            [sys.executable, tool],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_DRIFT_TIMEOUT_S,
        )
    except Exception as exc:  # noqa: BLE001 - fail-open
        hook_log(f"deploy drift 건너뜀: {type(exc).__name__}: {exc}", tag="session_start")
        return ""
    if proc.returncode == 0:
        return ""
    if proc.returncode != 1:
        hook_log(f"deploy drift 판정 불가(exit {proc.returncode}): {proc.stderr.strip()[:200]}", tag="session_start")
        return ""
    detail = " / ".join(line.strip() for line in proc.stdout.splitlines() if line.strip())[:600]
    return (
        "[DEPLOY-DRIFT] 머지됐는데 Railway 가 배포하지 않은 커밋이 있다 — "
        f"{detail}. 사용자에게 알리고, 먼저 처리할지 물어라. "
        "재확인: `python tools/ops/check_deploy_drift.py`."
    )


def _ensure_ledger_rewrite_hook(root: str) -> None:
    """rebase · amend 로 커밋 번호가 바뀔 때 원장을 이어 주는 git post-rewrite 훅이 없으면 깐다.

    예전에는 ``session_worktree.py create`` 를 한 번이라도 돌린 PC 에만 깔렸다 — 안 깔린 PC 에서 ``pull --rebase`` 를 하면
    내 커밋 번호가 바뀌어 푸시 가드가 "타 세션 커밋"으로 물었다(설계서 2026-12-02-push-scope-ask-reduction).
    실패해도 세션은 연다(fail-open + 로그).
    """
    try:
        harness = os.path.join(root, "tools", "harness")
        if harness not in sys.path:
            sys.path.insert(0, harness)
        from pathlib import Path

        from session_worktree import _ensure_post_rewrite_hook  # type: ignore[import-not-found]

        _ensure_post_rewrite_hook(Path(root))
    except Exception as exc:  # noqa: BLE001 - fail-open + 로그
        hook_log(f"post-rewrite 훅 설치 생략: {type(exc).__name__}: {exc}", tag="session_start")


def _build_context(source: str) -> tuple[str, str]:
    """SessionStart additionalContext 텍스트와 사용자에게 바로 보일 경고를 조립한다.

    정적 RPI/AI_STATUS 안내는 CLAUDE.md와 중복이라 제거했다(2026-08-03 하네스
    ablation). 세션을 열거나 이어 갈 때만 본다 — 압축 재개(compact) · clear 는 알릴 것이 없다.

    파라미터:
        source: "startup"|"resume"|"clear"|"compact" 중 하나.
    반환: (주입할 안내, 사용자 경고) — 없으면 빈 문자열.
    """
    if source in ("startup", "resume"):
        _ensure_ledger_rewrite_hook(os.path.dirname(os.path.dirname(_dir)))
        drift = _deploy_drift_note()  # origin/deploy 를 받아 온다 — 낡음 판정보다 먼저
        stale_model, stale_user = _main_checkout_stale_note(os.path.dirname(os.path.dirname(_dir)))
        return "\n".join(part for part in (drift, stale_model) if part), stale_user
    return "", ""


def _with_orderkeep(payload: dict, existing: dict | None) -> dict | str | None:
    """일 지키기 장치(`order_hook` 의 `session_start`: 압축 뒤 카드 되살리기 · 하루 한 번 장부 정리)를 부르고
    기존 출력 뒤에 합친다. 불러오기부터 깨져도 기존 출력을 그대로 돌려준다(설계서 [W])."""
    try:
        import order_hook  # type: ignore[import-not-found]

        return order_hook.attach("session_start", payload, existing)
    except Exception as exc:  # noqa: BLE001 - fail-open + 로그
        hook_log(f"order_hook session_start 건너뜀: {type(exc).__name__}: {exc}", tag="session_start")
        return existing


def main() -> None:
    """SessionStart 페이로드를 처리하고 additionalContext를 주입한다.

    훅은 startup · resume · compact · clear · fork 모두에서 불리지만, 기존 알림은 `_build_context` 가
    startup · resume 에서만 만든다. 나머지 셋에서는 일 지키기 장치만 돈다.
    """
    payload = read_stdin_json()
    output: dict | None = None
    try:
        source = str(payload.get("source") or "startup")
        context, user_warning = _build_context(source)
        if context or user_warning:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": context,
                }
            }
            if user_warning:
                output["systemMessage"] = user_warning  # 창을 열 때 사용자 화면에 바로 보인다
    except Exception as exc:  # noqa: BLE001 - fail-open + 로그
        hook_log(f"session_start fail-open: {type(exc).__name__}: {exc}", tag="session_start")
    out = _with_orderkeep(payload, output) if isinstance(payload, dict) else output
    if isinstance(out, dict) and out:
        write_stdout_json(out)
    sys.exit(0)


if __name__ == "__main__":
    main()
