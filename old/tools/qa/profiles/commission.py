"""영업 수수료 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 영업 수수료의 옛 코드를 지울 때 함께 지운다.

화면은 셋이다. 프리랜서가 보는 '내 수수료', 회계가 정산 화면 안에서 여는 '수수료' 탭, 관리자가 사람과 요율을 정하는 '프리랜서 수수료 설정'이다.
"""
from __future__ import annotations

import json

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot, recent_months
from tools.qa.page_steps import Step, click, go, key, narrow, pick

MINE, TAB, API = "/erp/my-commission", "/erp/settlement?tab=commission", "/api/sales-commission"
#: 준비물의 첫 프리랜서. 관리자는 누구 것을 볼지 적어야 내 수수료가 열린다.
MY_PAGE = f"{MINE}?user_id=9"
#: 스위치가 바뀌었는지 보는 첫 화면. 주소에 물음표가 있으면 옮겨 간 곳을 알아보지 못한다.
PAGE = "/erp/settlement"
ROW, DRAWING, ESCAPE = ".foms-mc__sum", ".foms-mc__item[open] [data-foms-mc-drawing]", key("Escape")
OPEN_ROW = click(f'.foms-mc__item:has([data-foms-mc-drawing]) {ROW}')
#: 탭은 이름 차례로 첫 프리랜서의 지난달(11월)을 연다.
NOVEMBER = (go(TAB),)
CLOSE_WINDOW, DEDUCT_WINDOW = click("[data-settlement-cm-close-open]"), click("[data-settlement-cm-ded]")

MY_FIRST = Shot("first", "처음", (go(MY_PAGE),))


def _freelancers(get: Get) -> list[int]:
    """그 서버에서 켜 둔 프리랜서의 계정 번호. 없으면 빈 화면끼리 견주고 '같다'고 하게 되므로 멈춘다."""
    numbers = [person["user_id"] for person in json.loads(get(f"{API}/freelancers")[1])["data"]["freelancers"]]
    if not numbers:
        raise RuntimeError("켜 둔 프리랜서가 없어 견줄 것이 없습니다. '프리랜서' 관리 화면에서 한 사람을 정한 뒤 다시 합니다")
    return numbers


def stage_addresses(get: Get) -> list[str]:
    """프리랜서마다 달과 기준을 바꿔 가며 묻는다. 마감 · 지급 · 저장은 부르지 않는다."""
    out = [f"{API}/freelancers"]
    for number in _freelancers(get)[:4]:
        out += [f"{API}/closings?user_id={number}", f"{MINE}?user_id={number}"]
        for month in recent_months(8):
            who = f"user_id={number}&month={month}"
            out += [f"{path}?{who}{basis}" for path in (f"{API}/rows", MINE) for basis in ("&basis=completion", "&basis=measurement")]
            out.append(f"{API}/closings/preview?{who}")
    return out


MY_PRESSES: tuple[Step, ...] = (
    go(MY_PAGE), click(ROW), OPEN_ROW, click(DRAWING), key("ArrowRight"), ESCAPE, click(".foms-mc__basis-btn", 1), click(ROW),
    click(".foms-mc__basis-btn"), click(".foms-mc__step"), click(ROW), click(".foms-mc__recent-month"))
TAB_PRESSES: tuple[Step, ...] = (
    *NOVEMBER, click('[data-settlement-cm-basis="measurement"]'), click('[data-settlement-cm-basis="completion"]'),
    pick("[data-settlement-cm-user]", 1), pick("[data-settlement-cm-user]", 0), click("[data-settlement-cm-near] summary"),
    click("[data-settlement-cm-peek-open]"), click("[data-settlement-cm-peek-close]"), DEDUCT_WINDOW, ESCAPE, CLOSE_WINDOW, ESCAPE)


def stage_steps(get: Get, size: str) -> list[Step]:
    """준비물의 직원 번호 대신 그 서버의 첫 프리랜서 번호로 연다."""
    first = go(f"{MINE}?user_id={_freelancers(get)[0]}")
    return [first if step == MY_FIRST.steps[0] else step for step in PROFILE.presses_for(size)]


PROFILE = AreaProfile(
    page=PAGE,
    root=".foms-mc-page, #foms-settle-cm-root, .foms-sf",
    windows="#global-image-viewer.d-flex, .modal.show, dialog[open]",
    fixture="commission",
    tests="commission.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "commission_read.txt"),
        ApiRun("read-year", "commission_read.txt", NEW_YEAR),
        ApiRun("read-pg", "commission_read.txt", pg=True),
        ApiRun("read-phone", "commission_read.txt", phone=True),
        ApiRun("write", "commission_write.txt"),
        ApiRun("write-pg", "commission_write.txt", pg=True)),
    # 알림 판의 '로딩 중' 표시는 계속 돌아서 잴 때마다 각도가 다르다. 수수료 화면의 것이 아니라 빼고 견준다.
    screens=(ScreenRun("main", "commission_screens.txt", without=(".spinner-border",)),),
    behave=(
        BehaveRun("mine", "commission", ("mine_*",)),
        BehaveRun("tab", "commission", ("tab_*",)),
        BehaveRun("settings", "commission", ("settings_*",))),
    shots=(
        MY_FIRST,
        Shot("row", "주문을 펼침", (OPEN_ROW,)),
        Shot("viewer", "도면 크게 보기", (click(DRAWING),)),
        Shot("measured", "실측 기준", (ESCAPE, click(".foms-mc__basis-btn", 1))),
        Shot("closed", "마감한 달", (go(f"{MY_PAGE}&month=2026-10"),)),
        Shot("tab", "정산 화면의 수수료 탭", NOVEMBER),
        Shot("deduct", "차감 창", (DEDUCT_WINDOW,)),
        Shot("close", "마감 창", (ESCAPE, CLOSE_WINDOW))),
    phone_shots=(
        MY_FIRST,
        Shot("row", "주문을 펼침", (OPEN_ROW,)),
        Shot("viewer", "도면 크게 보기", (click(DRAWING),)),
        Shot("closed", "마감한 달", (go(f"{MY_PAGE}&month=2026-10"),))),
    presses=(*MY_PRESSES, narrow(-240), narrow(240), *TAB_PRESSES),
    phone_presses=MY_PRESSES,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
