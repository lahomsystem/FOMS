"""deploy 에 올린 뒤 "화면을 띄워 눌러 보라"고 알리는 글 — `deploy_push.py` · `push_own_session_commits.py` 가 함께 쓴다.

설계서: docs/specs/2026-12-22-keep-rebuild_SPEC.md §2-2 '푸시 도구 글'.

올린 커밋에 화면 파일(templates · static/css · static/js)이 없으면 아무것도 찍지 않는다.
안내만 하는 곳이라 git 이 실패하면 조용히 넘어가지 않고 한 줄만 남긴다. 끝 코드는 부르는 쪽이 정한다.
"""
from __future__ import annotations

import subprocess

SCREEN_PREFIXES = ("templates/", "static/css/", "static/js/")
MAX_LISTED = 8
JUDGE_THRESHOLD = 6


def _is_server(path: str) -> bool:
    """앱의 파이썬 코드인가 — `foms/` 아래와 저장소 맨 위의 파일(`models.py` 따위). 시험 · 도구 · 문서는 아니다."""
    return path.endswith(".py") and (path.startswith("foms/") or "/" not in path)


def changed_files(root: str, before: str, after: str) -> list[str]:
    """올리기 앞의 원격 커밋 `before` 와 올린 커밋 `after` 사이에 달라진 파일."""
    if not before or not after:
        raise ValueError("올린 커밋 번호를 읽지 못했습니다")
    proc = subprocess.run(
        ["git", "diff", "--name-only", "-z", before, after], cwd=root,
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    return [path for path in proc.stdout.split("\0") if path]


def message(files: list[str]) -> str:
    """찍을 글. 화면 파일이 없으면 빈 글."""
    screen = [path for path in files if path.startswith(SCREEN_PREFIXES)]
    if not screen:
        return ""
    server = [path for path in files if _is_server(path)]
    lines = [f"[화면 확인] 이번에 올린 화면 파일 {len(screen)}개"]
    lines += [f"  - {path}" for path in screen[:MAX_LISTED]]
    if len(screen) > MAX_LISTED:
        lines.append(f"  - 그 밖에 {len(screen) - MAX_LISTED}개")
    lines.append("스테이징에 새 판이 뜨면 그 화면을 띄워서 눌러 보십시오.")
    total = len(screen) + len(server)
    if server and total >= JUDGE_THRESHOLD:
        lines.append(f"화면과 서버 파일을 합쳐 {total}개를 고쳤으니 판정 일꾼(mockup-judge)을 부르십시오.")
    return "\n".join(lines)


def announce(root: str, before: str, after: str) -> None:
    text = message(changed_files(root, before, after))
    if text:
        print(text, flush=True)
