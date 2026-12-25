"""알림 · 공지 · 알림톡 장면이 함께 쓰는 준비 동작. 세 구역의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.tab import Tab

URGENT = "#foms-urgent-alert button:visible"
NOTICE = "[data-foms-notice-ok]:visible"
STILL = """document.addEventListener('DOMContentLoaded', () => {
    const style = document.createElement('style');
    style.textContent = '.spinner-border{animation:none!important}';
    document.head.append(style);
});"""


def still(tab: Tab) -> None:
    """빙글빙글 도는 표시를 멈춘다. 도는 각도는 찍을 때마다 달라 견줄 수 없다."""
    tab.page.add_init_script(STILL)


def close_urgent(tab: Tab) -> None:
    """떠 있는 급한 알림을 모두 확인한다. 이 창이 떠 있으면 그 아래 단추를 누를 수 없다."""
    for _ in range(5):
        if not tab.page.locator(URGENT).count():
            return
        tab.click(URGENT, 0, name="급한 알림 확인", ms=1200)


def close_notices(tab: Tab) -> None:
    """떠 있는 공지 창을 모두 확인한다."""
    for _ in range(5):
        if not tab.page.locator(NOTICE).count():
            return
        tab.click(NOTICE, name="공지 창 확인", ms=1200)
