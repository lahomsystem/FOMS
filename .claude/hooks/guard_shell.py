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
#: 읽기 명령 빠른 길(`bash_fast.early`)이 읽어 둔 훅 입력. 명령줄로 돌 때만 찬다.
_EARLY: dict | None = None
_RECORDED_ACTION_WORDS = ("commit", "cherry-pick", "revert", "merge")
#: `git status` 미리 띄우기를 이미 했는가(아래 불러오기 앞에서 한 번만 한다).
_PREFETCHED = False


def _orderkeep_prefetch(payload: dict) -> None:
    """일 지키기 앞 기록이 쓸 `git status` 를 판정 앞에서 먼저 띄운다(12-14 훅 빠르게). 판정 모듈을 불러오기 전에
    부른다 — 불러오는 동안 git 이 돈다(12-16). 깨져도 판정은 그대로 간다."""
    global _PREFETCHED
    _PREFETCHED = True
    try:
        import order_hook  # type: ignore[import-not-found]

        order_hook.prefetch("bash_pre", payload)
    except BaseException as exc:  # noqa: BLE001 - fail-open, 단 반드시 기록
        from shared_utils import hook_log  # type: ignore[import-not-found]

        hook_log(f"order_hook 미리 띄우기 건너뜀: {type(exc).__name__}: {exc}", tag="guard_shell")


if __name__ == "__main__":
    os.environ.setdefault("FOMS_ORDER_DEFER", "1")  # 훅으로 돌 때만 셸 뒤 git 을 미룬다(`orderkeep/status.py`)
    try:
        import bash_fast  # type: ignore[import-not-found]

        _EARLY = bash_fast.early("bash_pre")
        if _EARLY is None:  # 읽기 명령 — 시간만 적고 끝(2026-12-15 사장님 결정)
            sys.exit(0)
    except Exception:  # noqa: BLE001 — 빠른 길이 깨지면 예전 길로(stdin 을 아직 안 읽었으면 main 이 읽는다)
        pass
    try:  # 입력 꼴이 틀리면 여기서 죽지 말고 `main` 이 예전처럼 판정한다(판정 불가 → ask)
        _early_cmd = (_EARLY.get("tool_input") or {}).get("command", "") if isinstance(_EARLY, dict) else ""
    except Exception:  # noqa: BLE001
        _early_cmd = ""
    if _early_cmd:
        try:
            _orderkeep_prefetch(_EARLY)
        except BaseException:  # noqa: BLE001 — 기록마저 깨지면 `main` 이 예전 자리에서 다시 한다
            _PREFETCHED = False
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
    low = command.lower()
    # git 이 없거나 커밋류 동작 이름(`record_git_commit_ledger` 와 같다 — 시험이 맞춰 본다)이 없으면 pre_command_head 를 불러오지도 않는다
    if "git" not in low or not any(word in low for word in _RECORDED_ACTION_WORDS):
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


def _output(decision: str, label: str, command: str) -> dict:
    """PreToolUse 신스키마 판정 출력을 만든다."""
    reason = f"[{'차단' if decision == 'deny' else '확인'}] {label}: {command[:100]}"
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }


def _decide(payload: dict, command: str) -> dict | None:
    """기존 안전장치 판정. allow 면 None, ask/deny 면 기록을 남기고 출력을 돌려준다."""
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
        return None

    normalized = " ".join(str(command).split())
    _log_command(project_root, decision, label, normalized)
    return _output(decision, label, normalized)


def _with_orderkeep(payload: dict, existing: dict | None) -> dict | str | None:
    """일 지키기 Bash 앞 장치(`order_hook` 의 `bash_pre`: 고친 파일 앞 기록 · 운영 올리기 감시)를 부르고
    기존 판정 뒤에 합친다. 기존 판정이 먼저라 기존이 막거나 물으면 그대로 남는다. 불러오기부터 깨져도
    기존 판정을 그대로 돌려준다(설계서 [W])."""
    try:
        import order_hook  # type: ignore[import-not-found]

        return order_hook.attach("bash_pre", payload, existing)
    except BaseException as exc:  # noqa: BLE001 - fail-open, 단 반드시 기록
        hook_log(f"order_hook bash_pre 건너뜀: {type(exc).__name__}: {exc}", tag="guard_shell")
        return existing


def main(preloaded: dict | None = None) -> None:
    """PreToolUse 훅 진입점. 판정 중 예외는 통과가 아니라 ask(사용자 확인)로 닫는다.

    `preloaded` — 읽기 명령 빠른 길이 이미 읽은 입력(읽기 명령이 아니라 예전 길로 넘어온 것).
    """
    command = ""
    payload: dict = {}
    existing: dict | None = None
    try:
        payload = read_stdin_json() if preloaded is None else preloaded
        command = (payload.get("tool_input") or {}).get("command", "")
        if not command:
            return
        if not (_PREFETCHED and preloaded is not None):
            _orderkeep_prefetch(payload)
        existing = _decide(payload, command)
    except Exception as exc:  # noqa: BLE001 - 판정 불가는 확인으로 닫는다(SEC-13)
        hook_log(f"guard_shell 예외 → ask: {exc}", tag="guard_shell")
        existing = _output("ask", "가드 오류 — 확인 필요", " ".join(str(command).split()))
    out = _with_orderkeep(payload, existing) if isinstance(payload, dict) and payload else existing
    if not isinstance(out, dict) or not out:
        return
    try:
        write_stdout_json(out)
    except Exception as emit_exc:  # noqa: BLE001 - 출력조차 실패하면 기록만
        hook_log(f"guard_shell ask 출력 실패: {emit_exc}", tag="guard_shell")


if __name__ == "__main__":
    main(_EARLY)
