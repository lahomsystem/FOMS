"""도면 전달 창의 비교 칸(``frontend/drawing_base/compare``)을 진짜 크롬에서 사람처럼 누른다."""
from __future__ import annotations

from typing import Any

ROOT = "#dwTransferModal [data-dc-root]"


def show(page: Any, name: str) -> None:
    """보내는 도면이 여럿이면 목록에서 그 도면을 고른다. 한 장이면 목록이 없다."""
    page.wait_for_selector(f"{ROOT} .dc-work")
    row = page.locator(f"{ROOT} .dc-list button").filter(has_text=name)
    if row.count():
        row.first.click()


def place(page: Any, name: str, target: str) -> None:
    """``name`` 도면이 바꿀 지금 도면(key)을 고른다. ``NEW`` 면 바꾸지 않고 새로 더한다."""
    show(page, name)
    page.locator(f'{ROOT} [data-dc="to"][data-value="{target}"]').click()


def choose_item(page: Any, name: str, item_name: str) -> None:
    """``name`` 도면이 어느 제품 것인지 고른다."""
    show(page, name)
    page.locator(f'{ROOT} [data-dc="item"]').filter(has_text=item_name).click()
