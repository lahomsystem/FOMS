"""Claude Code PreToolUse 훅: Bash 명령 실행 전 위험 명령 차단.

stdin 으로 {"tool_name": "Bash", "tool_input": {"command": "..."}} 페이로드를 받아
공유 정책 모듈(tools/harness/guard_policy.py)의 classify_command 로 판정한다.

출력 스키마 (신 PreToolUse 계약):
  - deny  → hookSpecificOutput.permissionDecision="deny"  (실행 차단)
  - ask   → hookSpecificOutput.permissionDecision="ask"   (사용자 확인)
  - allow → 무출력 (통과)

레거시 top-level `decision` 키는 제거되었다(무확인 자동 승인 결함 제거).
ask/deny 판정은 docs/harness/logs/SHELL_GUARD_LOG.md 에 기록하며(공용 writer tools/harness/guard_log.py),
로그 실패는 shared_utils.hook_log 로 남긴다(묵시적 삼킴 금지).
"""
import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)
from shared_utils import (  # type: ignore[import-not-found]  # noqa: E402
    find_key_recursive,
    get_project_root,
    hook_log,
    read_stdin_json,
    write_stdout_json,
)


def _use_harness_dir(project_root: str) -> None:
    """tools/harness 를 import 경로에 한 번만 넣는다."""
    harness_dir = os.path.join(project_root, "tools", "harness")
    if harness_dir not in sys.path:
        sys.path.insert(0, harness_dir)


def _load_classifier(project_root: str):
    """tools/harness 의 guard_policy.classify_command 를 로드한다.

    파라미터:
        project_root: 저장소 루트 절대 경로.
    반환: classify_command 콜러블.
    """
    _use_harness_dir(project_root)
    from guard_policy import classify_command  # type: ignore[import-not-found]

    return classify_command


def _load_guard_log(project_root: str):
    """tools/harness 의 guard_log 모듈(공용 SHELL_GUARD_LOG writer)을 로드한다.

    파라미터:
        project_root: 저장소 루트 절대 경로.
    반환: guard_log 모듈.
    """
    _use_harness_dir(project_root)
    import guard_log  # type: ignore[import-not-found]

    return guard_log


def _note_pre_head(project_root: str, session_id: str, command: str, payload_cwd: str | None) -> None:
    """커밋을 만드는 git 명령이면 돌기 전 HEAD 를 적어 둔다(설계서 2026-12-09 F3). 판정은 건드리지 않는다.

    PostToolUse 기록 훅(record_commit_ledger)이 그 뒤에 생긴 reflog 줄만 이 세션 커밋으로 적는다.
    실패는 안전장치 판정과 무관하므로 삼키되 기록으로 남긴다(묵시적 삼킴 금지).
    """
    if "git" not in command.lower():  # git 명령이 아니면 pre_command_head 를 불러오지도 않는다
        return
    try:
        _use_harness_dir(project_root)
        from pre_command_head import note_command_start  # type: ignore[import-not-found]

        note_command_start(project_root, session_id, command, payload_cwd)
    except Exception as exc:  # noqa: BLE001 - fail-open, 단 반드시 기록
        hook_log(f"pre_head 기록 실패(판정 영향 없음): {type(exc).__name__}: {exc}", tag="guard_shell")


def _log_command(project_root: str, decision: str, label: str, command: str) -> None:
    """ask/deny 판정을 SHELL_GUARD_LOG.md 에 1행 기록(공용 writer, 3,000행 캡 + 월별 보관).

    파라미터:
        project_root: 저장소 루트.
        decision: "ask" 또는 "deny".
        label: 판정 사유 요약.
        command: 정규화된 명령 문자열.
    반환: 없음. 파일 로그 실패 시 hook_log 로 사유를 남긴다.
    """
    try:
        guard_log = _load_guard_log(project_root)
        guard_log.append_guard_row(guard_log.resolve_log_dir(project_root), decision, label, command)
    except Exception as exc:  # noqa: BLE001 - fail-open, 단 반드시 기록
        hook_log(f"SHELL_GUARD_LOG 기록 실패: {exc}", tag="guard_shell")


def _emit(decision: str, label: str, command: str) -> None:
    """PreToolUse 신스키마로 판정 결과를 출력한다."""
    reason = f"[{'차단' if decision == 'deny' else '확인'}] {label}: {command[:100]}"
    write_stdout_json(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": reason,
            }
        }
    )


def main() -> None:
    """PreToolUse 훅 진입점. 판정 중 예외는 통과가 아니라 ask(사용자 확인)로 닫는다."""
    command = ""
    try:
        payload = read_stdin_json()
        command = (payload.get("tool_input") or {}).get("command", "")
        if not command:
            return

        project_root = get_project_root()
        session_id = find_key_recursive(
            payload,
            ["session_id", "sessionId", "conversation_id", "conversationId", "id"],
            default="unknown",
        )
        # 훅은 메인 체크아웃에서 돌지만 명령은 워크트리에서 돌 수 있다 — payload cwd 를 넘겨
        # push 범위를 실제 저장소로 판정한다(설계서 2026-11-02 push-guard-effective-repo F1).
        payload_cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
        _note_pre_head(project_root, session_id, command, payload_cwd)
        classify_command = _load_classifier(project_root)
        try:
            decision, label = classify_command(
                command, project_root=project_root, session_id=session_id, cwd=payload_cwd
            )
        except TypeError:  # cwd 인자를 모르는 옛 guard_policy(메인 체크아웃이 뒤처진 경우)
            decision, label = classify_command(
                command, project_root=project_root, session_id=session_id
            )

        if decision == "allow":
            return

        normalized = " ".join(str(command).split())
        _log_command(project_root, decision, label, normalized)
        _emit(decision, label, normalized)
    except Exception as exc:  # noqa: BLE001 - 판정 불가는 확인으로 닫는다(SEC-13)
        hook_log(f"guard_shell 예외 → ask: {exc}", tag="guard_shell")
        try:
            _emit("ask", "가드 오류 — 확인 필요", " ".join(str(command).split()))
        except Exception as emit_exc:  # noqa: BLE001 - 출력조차 실패하면 기록만
            hook_log(f"guard_shell ask 출력 실패: {emit_exc}", tag="guard_shell")


if __name__ == "__main__":
    main()
