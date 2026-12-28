"""공용 훅 로그 유틸리티 — CLAUDE_HOOK_LOG 줄 기록 · 로테이션과 트리 판정.

`.claude/hooks/*` 가 이 모듈을 import 한다.

- **CLAUDE_HOOK_LOG**: 라인 append + 300행 캡(`append_with_rotation`).
- 트리밖 경로 판정은 `os.path.commonpath` 기반(startswith prefix 매칭 폐기).
- **로그 쓰기는 파일락 + tmp/`os.replace` 원자 교체**: 같은 워킹트리를 여러 창의 훅
  프로세스가 함께 쓰므로 무잠금 read-modify-write 는 서로의 줄을 잃게 한다. 락 획득
  실패는 fail-open(락 없이 진행 + 사유 기록) — 훅을 절대 블로킹하지 않는다.

2026-11-30 걷어내기 3차: SESSION_LOG · EDIT_LOG 포맷 · 로테이션 함수를 지웠다 — 두 기록을
쓰던 Claude 훅(묶음 2)과 Cursor 훅(묶음 3)이 모두 없어졌다
(설계서 docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md).
"""
from __future__ import annotations

import os
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from typing import Iterator

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:  # spec_from_file_location 으로 바로 불러와도 옆 모듈을 찾게
    sys.path.insert(0, _HERE)
from atomic_replace import discard, replace_with_retry  # noqa: E402

try:  # Windows 운영 환경
    import msvcrt
except ImportError:  # pragma: no cover - POSIX(CI ubuntu)
    msvcrt = None  # type: ignore[assignment]
try:  # POSIX(CI ubuntu)
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

# --- 상수 (SSOT) -----------------------------------------------------------
HOOK_LOG_MAX_LINES = 300
LOCK_SUFFIX = ".lock"
LOCK_TIMEOUT_SEC = 2.0

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_HOOK_LOG_PATH = os.path.join(_PROJECT_ROOT, "docs", "harness", "logs", "CLAUDE_HOOK_LOG.md")


def _hook_log_path() -> str:
    """CLAUDE_HOOK_LOG 경로 — env `FOMS_HARNESS_LOG_DIR` 가 있으면 그 아래(테스트 격리)."""
    override = os.environ.get("FOMS_HARNESS_LOG_DIR")
    if override:
        return os.path.join(override, "CLAUDE_HOOK_LOG.md")
    return _HOOK_LOG_PATH

def _now() -> str:
    """현재 시각을 `%Y-%m-%d %H:%M:%S` 문자열로 반환한다."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# --- 원자 저장 · 파일락 -----------------------------------------------------
def _ensure_parent(path: str) -> None:
    """`path`의 부모 디렉터리를 만든다(부모가 없는 상대 경로는 no-op)."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def _warn(message: str) -> None:
    """모듈 내부 fail-open 사유를 CLAUDE_HOOK_LOG에 한 줄 남긴다.

    `shared_utils.hook_log`는 `append_with_rotation`을 호출하므로 그 함수의 실패를
    거쳐 기록하면 무한 재귀가 된다. 여기서는 로테이션·락 없이 plain append 하고
    (캡은 다음 정상 `append_with_rotation` 호출이 복원한다), 그마저 실패하면
    stderr로 폴백해 조용한 삼킴을 피한다.

    파라미터:
        message: 기록할 사유 문자열.
    반환: 없음.
    """
    line = f"- {_now()} [hook_log_utils] {message}\n"
    try:
        path = _hook_log_path()
        _ensure_parent(path)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line)
    except OSError as exc:
        try:
            sys.stderr.write(f"hook_log_utils warn failed: {exc} | {line}")
        except (OSError, ValueError):  # pragma: no cover - stderr도 죽은 경우
            pass


def _acquire(fd: int) -> None:
    """열린 fd에 비블로킹 배타 락을 건다(실패 시 OSError)."""
    if msvcrt is not None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    elif fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    else:  # pragma: no cover - 락 프리미티브 없는 플랫폼
        raise OSError("no file locking primitive available")


def _release(fd: int) -> None:
    """`_acquire`로 건 락을 해제한다."""
    if msvcrt is not None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    elif fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_UN)


@contextmanager
def _file_lock(path: str, timeout: float = LOCK_TIMEOUT_SEC) -> Iterator[bool]:
    """`<path>.lock` 락파일로 프로세스 간 배타 구간을 연다(fail-open).

    훅은 어떤 경우에도 블로킹되면 안 되므로, `timeout` 안에 못 잡으면 사유를
    기록하고 **락 없이** 본문을 진행한다(최악의 경우 기존 무잠금 동작으로 퇴화).

    파라미터:
        path: 보호 대상 파일 경로.
        timeout: 락 획득 재시도 상한(초).
    반환(yield): 락을 실제로 잡았으면 True, fail-open 진행이면 False.
    """
    lock_path = path + LOCK_SUFFIX
    fd = -1
    locked = False
    try:
        _ensure_parent(lock_path)
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
        deadline = time.monotonic() + timeout
        while True:
            try:
                _acquire(fd)
                locked = True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    _warn(f"파일락 타임아웃 — 락 없이 진행: {path}")
                    break
                time.sleep(0.02)
    except OSError as exc:
        _warn(f"파일락 실패 — 락 없이 진행: {path} ({exc})")
    try:
        yield locked
    finally:
        if fd >= 0:
            if locked:
                try:
                    _release(fd)
                except OSError:  # pragma: no cover - 해제 실패는 close가 정리
                    pass
            try:
                os.close(fd)
            except OSError:  # pragma: no cover
                pass


def _atomic_write(path: str, content: str) -> None:
    """tmp 파일에 쓴 뒤 `os.replace`로 교체한다(부분 기록·절단 노출 차단).

    파라미터:
        path: 최종 대상 경로.
        content: 파일 전체 내용.
    반환: 없음.
    """
    _ensure_parent(path)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(content)
        replace_with_retry(tmp, path)
    except BaseException:
        discard(tmp)
        raise


def _read_text(path: str) -> str:
    """파일 내용을 UTF-8로 읽는다(없으면 빈 문자열)."""
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


# --- 트리 멤버십 -----------------------------------------------------------
def is_within_tree(project_root: str, path: str) -> bool:
    """`path`가 `project_root` 서브트리 안이면 True를 반환한다.

    startswith 상대경로 prefix 매칭은 `../../..` 형태의 트리밖 경로를 놓쳐
    전역 메모리·스크래치패드 편집이 로그·게이트를 오염시켰다. `commonpath`
    기반으로 교정한다. 서로 다른 드라이브(Windows)면 `commonpath`가
    `ValueError`를 던지므로 트리밖으로 판정한다.

    파라미터:
        project_root: 저장소 루트(절대/상대 무관).
        path: 검사할 파일 경로(절대/상대 무관).
    반환: 트리 안이면 True, 밖이거나 판정 불가면 False.
    """
    try:
        root = os.path.abspath(project_root)
        target = os.path.abspath(path)
        return os.path.commonpath([root, target]) == root
    except (ValueError, TypeError):
        return False


# --- 범용 로테이션 로그 ----------------------------------------------------
def append_with_rotation(path: str, entry: str, max_lines: int) -> None:
    """`entry`를 한 줄로 append 하고 최신 `max_lines`줄만 유지한다.

    CLAUDE_HOOK_LOG 처럼 헤더 없는 라인 로그의 무한 성장을 차단한다. 여러 훅
    프로세스가 같은 파일을 동시에 갱신하므로 read-modify-write 전 구간을 파일락으로
    감싸고 원자 교체한다(무잠금이면 동시 append가 서로를 덮어썼다).

    파라미터:
        path: 로그 파일 절대 경로.
        entry: 기록할 한 줄(개행 없으면 자동 추가).
        max_lines: 유지할 최대 줄 수(초과분은 오래된 앞줄부터 절단).
    반환: 없음.
    """
    _ensure_parent(path)
    line = entry if entry.endswith("\n") else entry + "\n"
    with _file_lock(path):
        lines = _read_text(path).splitlines(keepends=True)
        lines.append(line)
        if len(lines) > max_lines:
            lines = lines[-max_lines:]
        _atomic_write(path, "".join(lines))
