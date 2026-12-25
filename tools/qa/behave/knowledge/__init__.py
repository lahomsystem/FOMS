"""회사 지식 화면에서 하는 일들. 화면마다 한 파일이고, 지식 구역의 옛 코드를 지울 때 이 폴더를 함께 지운다.

    python -X utf8 tools/qa/same_actions.py knowledge.inbox --data knowledge …      부르는 법은 same_actions.py 맨 위

번호(제안 45~66 · 고치기 묶음 1~9)는 `tools/qa/fixtures/knowledge_changes.py` 가 심는 차례로 정해진다.
"""
from __future__ import annotations

from functools import wraps
from typing import Callable

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/brain"
#: 새 화면 · 옛 화면 · 옛 지식 카드의 뿌리. 어느 것이 그려지는지는 계정의 접목판이 가른다.
ROOTS = ("[data-ds-shell]", ".brain-page", "[data-brain-card]")
LOOK = Look(page=PAGE, screen=Screen(
    whole=(*ROOTS, ".modal.show"), texts=ROOTS, unseen=("data-brain3d-fps",), history=True))
#: 새 화면을 보는 사람(관리자 · 팀장)과 옛 화면을 보는 사람(같은 권한에 접목판만 끔).
NEW_ADMIN, NEW_LEAD, OLD_ADMIN, OLD_LEAD = "admin", "cs_manager", "old_admin", "old_manager"
#: 화면이 스스로 재는 시간(카드를 몇 밀리초 보았는지)을 한 값에 멈춘다. 그 값이 저장 요청과 기록에 실려 돌릴 때마다 달라진다.
STILL_WATCH = "window.performance.now = () => 1000"


def visit(tab: Tab, path: str, name: str = "처음") -> None:
    """주소를 열고, 화면이 스스로 읽어 오는 것이 다 온 뒤에 적는다."""
    tab.page.goto(tab.base + path, wait_until="networkidle")
    tab.snap(name)


def write(tab: Tab, box: str, words: str) -> bool:
    """보이는 첫 칸에 적는다. 칸이 없으면 못 했다고 적고 False."""
    found = tab.visible(box)
    if not found.count():
        tab.log.append(f"!! {box} 없음")
        return False
    found.first.fill(words)
    return True


def runs(who: str, size: str, *acts: Callable[[Tab], None]) -> list[Run]:
    """한 계정이 한 크기에서 할 일들. 일마다 시작하기 전에 화면의 재는 시계를 멈춘다."""
    def still(act: Callable[[Tab], None]) -> Callable[[Tab], None]:
        @wraps(act)
        def go(tab: Tab) -> None:
            tab.context.add_init_script(STILL_WATCH)
            act(tab)
        return go

    return [Run(who, size, still(act)) for act in acts]
