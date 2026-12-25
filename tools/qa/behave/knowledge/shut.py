"""물어보기만 여는 영업과 회사 지식을 못 여는 직원이 보는 화면. 고치기 스위치가 꺼진 사람의 옛 화면은 옮기지 않아 견주지 않는다."""
from __future__ import annotations

from tools.qa.behave.knowledge import LOOK, NEW_ADMIN, PAGE, runs, visit
from tools.qa.behave.knowledge.asking import ask_short
from tools.qa.behave.tab import Tab

__all__ = ["LOOK", "RUNS"]

CARD = f"{PAGE}/items/common/door"


def shut(tab: Tab) -> None:
    """주소를 치고 들어왔을 때."""
    for path in (PAGE, CARD, f"{PAGE}/requests/3", f"{PAGE}/ask"):
        visit(tab, path, path)


RUNS = [
    *runs("sales", "phone", ask_short), *runs("sales", "pc", ask_short, shut), *runs("staff", "pc", shut),
    *runs(NEW_ADMIN, "pc", shut)]
