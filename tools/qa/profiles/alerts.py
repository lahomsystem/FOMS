"""알림 종 · 급한 알림 · 휴대폰 알림에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 알림의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, narrow

PAGE = "/admin/notifications"
#: 도는 표시. 찍는 순간마다 각도가 달라 양쪽에서 빼고 견준다.
SPINNER = (".spinner-border",)
#: 저장하는 장면. 앞 장면이 읽거나 보관한 알림이 다음 장면에 남지 않게 하나씩 새 자료로 시작한다.
SAVES = ("bell", "bell_all", "urgent_shown")
#: 급한 호출 창. 태블릿에는 없는 장면이다.
CALLS = ("urgent_call", "urgent_call_refused")
TEAM = click("#tt-team")
USER = click("#tt-user")


def stage_addresses(get: Get) -> list[str]:
    """알림 목록 · 배지 · 아직 확인하지 않은 급한 알림 · 부를 사람 · 기기 상태와 보내기 화면. 모두 읽기만 한다."""
    api = "/erp/api/notifications"
    return [api, f"{api}/badge", f"{api}/pending-urgent", f"{api}/pending-interrupts", "/erp/api/urgent-targets", f"{api}/push/subscriptions-status", PAGE]


def stage_steps(get: Get, size: str) -> list[Step]:
    """보내기 화면에서 받을 사람 칸만 바꿔 본다. 보내지 않는다."""
    return [TEAM, USER, click("#tt-all"), click("#noti-urgent")]


PROFILE = AreaProfile(
    page=PAGE,
    root=".col-lg-8.mx-auto",
    new_mark="dist/alerts-panel.js",
    windows=".modal.show, dialog[open], #foms-urgent-alert, #erp-mobile-notification-sheet.show",
    fixture="alerts",
    tests="alerts.txt",
    api=(
        ApiRun("read", "alerts_read.txt", NEW_YEAR),
        ApiRun("read-pg", "alerts_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "alerts_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "alerts_write.txt"),
        ApiRun("write-pg", "alerts_write.txt", pg=True),
        ApiRun("write-pg-only", "alerts_write_pg.txt", pg=True)),
    screens=(ScreenRun("main", "alerts_screens.txt", without=SPINNER),),
    behave=(
        BehaveRun("look", "alerts", ("bell_focus", "bell_refused", "bell_row", "push_steps")),
        *(BehaveRun(f"{act.replace('_', '-')}-{size}", "alerts", (f"*-{size}-{act}",))
          for size in ("pc", "tablet", "phone") for act in (*SAVES, *(() if size == "tablet" else CALLS))),
        *(BehaveRun(f"send-{size}", "alerts", (f"admin-{size}-send_notice",)) for size in ("pc", "phone"))),
    shots=(
        FIRST,
        Shot("team", "팀을 고름", (TEAM,)),
        Shot("user", "사람을 고름", (USER,))),
    phone_shots=(FIRST, Shot("team", "팀을 고름", (TEAM,))),
    presses=(TEAM, USER, click("#tt-all"), click("#noti-urgent"), narrow(-240), narrow(240)),
    phone_presses=(TEAM, USER, click("#tt-all")),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
