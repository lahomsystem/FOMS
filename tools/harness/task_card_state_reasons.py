"""큰 일 사유 여섯을 카드 범위 안 줄로 다시 센다(설계서 §3.2 사유 표).

`task_card_state.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 함수는 `task_card_state.big_reasons()`.
"""

from __future__ import annotations

import re
from typing import Any

from task_card_state_load import (CardData, counted_edits, existed, is_new_screen_path,
                                  is_screen)

REASONS = ("spec", "planner", "new-screen", "screens", "files", "mockup")
SCREENS_OVER = 3
FILES_OVER = 10
# 큰 일 사유를 사장님이 읽는 말로 — 훅(`turn_end.REASON_WORDS`)과 카드 요약(`task_card_read_summary`)이 함께 쓰는 정본.
# 숫자는 위 SCREENS_OVER · FILES_OVER 보다 하나 큰 값에서부터다("넘음" = 4개 이상 · 11개 이상).
REASON_TEXT = {
    "spec": "설계서나 계획서를 새로 쓰고 코드나 화면도 고침",
    "planner": "큰 계획 일꾼에게 계획을 받고 코드나 화면도 고침",
    "new-screen": "새 화면 파일을 만듦",
    "screens": "화면 파일을 네 개 이상 고침",
    "files": "파일을 열한 개 이상 고침",
    "mockup": "시안(목업) 파일을 고쳤거나, 시안 얘기가 나온 뒤 화면 파일을 고침",
}
SPEC_PREFIXES = ("docs/specs/", "docs/plans/")
MOCKUP_PREFIX = "docs/design/mockups/"
# 시안은 시안 폴더의 html 파일만이다. 안내 글(README) · 함께 쓰는 css · js 는 세지 않는다
# (2026-12-12 사장님 결정 "시안은 html 파일만 시안으로 칩니다").
MOCKUP_ONLY = (".html", ".htm")


def is_mockup(rel: str) -> bool:
    """시안 파일인가(시안 폴더 아래의 html 파일만)."""
    return rel.startswith(MOCKUP_PREFIX) and rel.lower().endswith(MOCKUP_ONLY)

# "시안" · "목업" 바로 뒤(토씨 하나와 빈칸까지)에 "없" 이 붙으면 세지 않는다("시안 없이" · "목업은 없고").
_MOCK_WORD = re.compile(r"(?:시안|목업)(?!\s*(?:은|는|이|가|도|을|를)?\s*없)")


def mentions_mockup(text: str) -> bool:
    """사장님 글에 시안 낌새가 있나."""
    return bool(_MOCK_WORD.search(text or ""))


def _prompts(data: CardData) -> list[dict[str, Any]]:
    return [r for r in data.owner if r.get("k") == "prompt"]


def mockup_by_words(data: CardData, screen_ts: list[str]) -> bool:
    """(가) 시안 말이 나온 글부터 사장님 글 `window` 개 안에 화면 파일을 고쳤나."""
    prompts = _prompts(data)
    for i, row in enumerate(prompts):
        if not mentions_mockup(str(row.get("text", ""))):
            continue
        start = str(row.get("t", ""))
        end = str(prompts[i + data.window].get("t", "")) if i + data.window < len(prompts) else None
        if data.window > 0 and any(t >= start and (end is None or t < end) for t in screen_ts):
            return True
    return False


def big_reasons_of(data: CardData) -> list[str]:
    """카드 범위 안의 센 줄로 사유를 센다. 옮겨 간 카드는 사유가 없다."""
    if data.status in ("moved", "missing"):
        return []
    edits = counted_edits(data)
    paths = {rel for _, rel in edits}
    screens = {rel for rel in paths if is_screen(rel)}
    code_or_screen = any(not rel.startswith("docs/") for rel in paths)
    new_files = [rel for row, rel in edits if not existed(row, data.state)]
    found = set()
    if code_or_screen and any(rel.startswith(SPEC_PREFIXES) for rel in new_files):
        found.add("spec")
    if code_or_screen and any(r.get("k") == "planner_call" for r in data.state):
        found.add("planner")
    if any(is_new_screen_path(rel) for rel in new_files):
        found.add("new-screen")
    if len(screens) > SCREENS_OVER:
        found.add("screens")
    if len(paths) > FILES_OVER:
        found.add("files")
    screen_ts = [str(row.get("t", "")) for row, rel in edits if is_screen(rel)]
    if any(is_mockup(rel) for rel in paths) or mockup_by_words(data, screen_ts):
        found.add("mockup")
    return [r for r in REASONS if r in found]


def mockup_by_file(data: CardData) -> bool:
    """(나) 이 카드가 `docs/design/mockups/` 아래 시안 파일(안내 글 .md 는 빼고)을 만들거나 고쳤나(센 줄)."""
    return any(is_mockup(rel) for _, rel in counted_edits(data))


def edited_screen(data: CardData) -> bool:
    """이 카드가 화면 파일을 한 번이라도 고쳤나(센 줄)."""
    return any(is_screen(rel) for _, rel in counted_edits(data))
