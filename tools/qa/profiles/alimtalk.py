"""알림톡에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 알림톡의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go, narrow, pick

PAGE = "/admin/alimtalk-failures"
#: 안내 종류를 실측 예약 안내로 바꿔 조회한다.
KIND = pick("#kind", 1)
SEARCH = click(".card-body form button[type=submit]")
NEXT = click(".page-item:not(.disabled):not(.active) .page-link")
#: 받는 번호를 묶어 둔 서버. 스테이징이 이렇게 돈다.
ONLY_ONE_NUMBER = ("FOMS_OUTBOUND_MSG_ALLOWLIST=01000000001",)


def stage_addresses(get: Get) -> list[str]:
    """못 보낸 알림톡 목록의 기간과 종류. 주문의 미리 보기는 손님 전화가 답에 실리므로 부르지 않는다."""
    return [PAGE, *(f"{PAGE}?days={days}" for days in (1, 7, 30, 90)), *(f"{PAGE}?kind={kind}" for kind in ("measure", "share"))]


def stage_steps(get: Get, size: str) -> list[Step]:
    """못 보낸 알림톡의 종류를 바꿔 조회해 본다. 보내지 않는다."""
    return [KIND, SEARCH, narrow(-240), narrow(240)]


PROFILE = AreaProfile(
    page=PAGE,
    root=".container.mt-4",  # .container-fluid 는 주문 현황에도 있어, 화면을 떠났는지 가릴 수 없다
    new_mark="dist/alimtalk-trace.js",
    windows=".modal.show, dialog[open]",
    fixture="alerts",
    tests="alimtalk.txt",
    api=(
        ApiRun("read", "alimtalk_read.txt", NEW_YEAR),
        ApiRun("read-pg", "alimtalk_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "alimtalk_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "alimtalk_write.txt"),
        ApiRun("write-pg", "alimtalk_write.txt", pg=True),
        ApiRun("write-one-number", "alimtalk_write.txt", env=ONLY_ONE_NUMBER)),
    screens=(ScreenRun("main", "alimtalk_screens.txt", without=(".spinner-border",)),),
    behave=(
        *(BehaveRun(f"look-{size}", "alimtalk", tuple(f"sales-{size}-{act}_{size}" for act in ("closed", "history", "refused")))
          for size in ("pc", "phone")),
        *(BehaveRun(f"send-{size}", "alimtalk", (f"sales-{size}-send_{size}",)) for size in ("pc", "phone")),
        BehaveRun("failures", "alimtalk", ("failures",))),
    shots=(FIRST, Shot("next", "다음 쪽", (go(f"{PAGE}?days=90"), NEXT), optional=True)),
    phone_shots=(FIRST,),
    presses=(KIND, SEARCH, narrow(-240), narrow(240)),
    phone_presses=(KIND, SEARCH),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
