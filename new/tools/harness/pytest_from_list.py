"""목록 파일에 적힌 시험만 pytest 로 돌린다 — 시험이 많으면 명령 줄에 다 적히지 않는다(Windows 한도 32,767자).

설계서: docs/specs/2026-12-22-push-faster_SPEC.md §2.2. 부르는 곳: scripts/ops/pre_push_smoke.ps1.

    python tools/harness/pytest_from_list.py <목록 파일> [pytest 옵션…]

목록은 한 줄에 시험 파일 하나(저장소 뿌리에서 본 경로, UTF-8)다. 그 밖에는 `python -m pytest <옵션> <시험…>` 과 같다.
종료 코드도 pytest 의 것 그대로다(0 통과 · 1 실패 · 4 쓰는 법이 틀림 · 5 모인 시험 없음).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
USAGE_ERROR = 4  # pytest.ExitCode.USAGE_ERROR


def read_list(path: str) -> list[str]:
    return [line.strip() for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def main(argv: list[str]) -> int:
    tests = read_list(argv[0]) if argv else []
    if not tests:
        # 시험을 하나도 안 넘기면 pytest 는 tests/ 를 전부 돈다 — 빈 목록이 그 길로 새지 않게 막는다.
        print("돌릴 시험이 없다 — 쓰는 법: python tools/harness/pytest_from_list.py <목록 파일> [pytest 옵션…]", file=sys.stderr)
        return USAGE_ERROR
    os.chdir(ROOT)
    sys.path[0] = str(ROOT)  # `python -m pytest` 처럼 — xdist 일꾼도 이 경로를 물려받는다
    import pytest

    return int(pytest.main([*argv[1:], *tests]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
