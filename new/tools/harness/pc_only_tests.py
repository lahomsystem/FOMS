"""GitHub 에서 돌지 못하는 시험 파일을 찾는다 — 모든 화면에 닿는 파일을 고친 푸시에서 PC 는 이 시험만 맡는다.

설계서: docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.2 · §4. 쓰는 곳은 smoke_select.py(`pc_share`)이다.

여기서 빠뜨린 시험은 PC 에서도 GitHub 에서도 돌지 않는다. 손으로 적은 목록은 낡으므로 시험 소스에서 매번 새로 찾는다.
  1. 브라우저를 띄우는 시험. GitHub 에는 크롬이 없어 건너뛴다. 브라우저를 대신 띄워 주는 도우미를 부르는 시험도 여기에 든다.
  2. 윈도우가 아니면 건너뛴다고 적은 시험. GitHub 는 리눅스다.
  3. tests/visual 가운데 ci.yml 의 화면 시험 단계에 적혀 있지 않은 파일. GitHub 의 전체 시험은 이 폴더를 통째로 뺀다.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import PurePosixPath

CI_WORKFLOW = ".github/workflows/ci.yml"
#: ci.yml 에서 화면 시험 파일을 하나씩 적어 돌리는 단계의 이름(tests/domains/test_visual_lane_registry.py 와 같은 글자).
VISUAL_STEP = "Run UI structural tests (no Playwright PNG regression)"
VISUAL_DIR = "tests/visual/"

BROWSER = re.compile(r"sync_playwright|playwright\.sync_api|playwright\.async_api")
WINDOWS_ONLY = re.compile(
    r"skipif\([^)]*(?:win32|\"nt\"|'nt'|Windows|powershell|pwsh)|skip\([^)]*(?:윈도우|Windows|windows|powershell|PowerShell)"
)


def visual_tests_on_github(ci_text: str) -> set[str]:
    """ci.yml 의 화면 시험 단계에 적힌 파일. 그런 단계가 없으면 빈 묶음."""
    _, found, tail = ci_text.partition(VISUAL_STEP)
    if not found:
        return set()
    return set(re.findall(r"tests/visual/[\w/]+\.py", re.split(r"\n    - name:", tail, maxsplit=1)[0]))


def find(tests: Mapping[str, str], helpers: Mapping[str, str], ci_text: str) -> dict[str, str]:
    """GitHub 가 못 하는 시험 파일 → 까닭. tests 는 시험 파일의 글, helpers 는 tests/ 아래 나머지 파일의 글이다."""
    launchers = [PurePosixPath(p).stem for p, text in helpers.items() if p.endswith(".py") and BROWSER.search(text)]
    # conftest 는 pytest 가 저절로 읽어 시험이 이름을 적지 않는다. 이름을 적은 시험은 대개 그 파일을 읽어 보기만 한다
    names = [re.compile(rf"\b{re.escape(stem)}\b") for stem in launchers if stem != "conftest"]
    on_github = visual_tests_on_github(ci_text)
    found: dict[str, str] = {}
    for path, text in tests.items():
        if BROWSER.search(text) or any(name.search(text) for name in names):
            found[path] = "브라우저를 띄운다"
        elif WINDOWS_ONLY.search(text):
            found[path] = "윈도우에서만 돈다"
        elif path.startswith(VISUAL_DIR) and path not in on_github:
            found[path] = "GitHub 의 화면 시험 목록에 없다"
    return found
