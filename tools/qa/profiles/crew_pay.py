"""시공비 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 시공비의 옛 코드를 지울 때 함께 지운다.

시공비 화면은 둘이다. 사무실은 정산 화면의 '설치 시공비' 탭에서, 기사님은 '내 시공비'(`/erp/my-installer-pay`)에서 본다.
"""
from __future__ import annotations

import json
from typing import Any

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot, recent_months
from tools.qa.page_steps import Step, click, fill, go, key, narrow

PAGE = "/erp/settlement"
TAB = f"{PAGE}?tab=installer-pay"
MINE = "/erp/my-installer-pay"
API = "/api/installer-pay"
OPEN_WORKER = "[data-settlement-ip-open]"
CLOSE_PANEL = "[data-settlement-ip-pclose]"
SEARCH = "[data-settlement-ip-q]"
#: 정산 화면이 창 크기가 바뀌는 사이에 재는 머리줄 높이. 재는 때에 따라 1px 오르내린다.
UNSEEN = ("--s-ip-stick",)


def month(name: str) -> Step:
    """시공비 탭을 그 달(`2026-10`)로 연다."""
    return go(f"{TAB}&ip_month={name}")


SHOTS = (
    Shot("open", "마감 전 달", (month("2026-10"),)),
    Shot("worker", "기사님 내역 창", (click(OPEN_WORKER),)),
    Shot("closed", "마감한 달", (click(CLOSE_PANEL), month("2026-07"))),
    Shot("paid", "돈을 드린 달", (month("2026-08"),)),
    Shot("year", "한 해", (click('[data-settlement-ip-mode="year"]'),)),
    Shot("settings", "설정", (month("2026-10"), click("[data-settlement-ip-settings-open]"))))
PRESSES = (
    click('[data-settlement-tab="installer-pay"]'), click('[data-settlement-ip-quick="prev"]'), click('[data-settlement-ip-view="unchecked"]'),
    click('[data-settlement-ip-view="all"]'), fill(SEARCH, "마루"), fill(SEARCH, ""),
    click(OPEN_WORKER), key("Escape"), click("[data-settlement-ip-charts-toggle]"), narrow(-240), narrow(240),
    click('[data-settlement-ip-mode="year"]'), click('[data-settlement-ip-mode="month"]'),
    click("[data-settlement-ip-settings-open]"), click("[data-settlement-ip-settings-back]"))
PHONE_PRESSES = (*PRESSES[:2], click(OPEN_WORKER), key("Escape"))


def stage_addresses(_get: Get) -> list[str]:
    """최근 여덟 달의 달 화면 · 확인할 것 · 마감 미리 보기와, 한 해 · 설정을 묻는다. 모두 읽기만 한다."""
    months = recent_months(8)
    asks = [f"{API}/{name}?month={one}" for one in months for name in ("month", "issues", "closings/preview")]
    years = [f"{API}/year?year={year}" for year in sorted({one[:4] for one in months})]
    return [PAGE, TAB, *asks, *years, f"{API}/settings", *(f"{MINE}?month={one}" for one in months)]


def _fullest_month(get: Get) -> tuple[str, list[dict[str, Any]]]:
    """최근 여덟 달 가운데 기사님이 가장 많은 달과 그 달의 기사님들."""
    people = {name: json.loads(get(f"{API}/month?month={name}")[1])["data"]["people"] for name in recent_months(8)}
    fullest = max(people, key=lambda name: len(people[name]))
    if not people[fullest]:
        raise RuntimeError("최근 여덟 달에 시공비 내역이 없어 견줄 것이 없습니다")
    return fullest, people[fullest]


def stage_steps(get: Get, size: str) -> list[Step]:
    """저장하지 않는 단추만 누른다. 기사님이 가장 많은 달에서 누르고, 휴대폰은 기사님 내역 창까지만 본다.

    스테이징에서는 창이 늦게 열려 Esc 가 먼저 눌린다. 그래서 창이 뜰 때까지 기다리는 닫기 단추로 닫는다.
    """
    name, people = _fullest_month(get)
    instead = {key("Escape"): click(CLOSE_PANEL), fill(SEARCH, "마루"): fill(SEARCH, people[0]["worker"][:2])}
    steps = PHONE_PRESSES if size == "phone" else PRESSES
    return [*steps[:2], month(name), *(instead.get(step, step) for step in steps[2:])]


PROFILE = AreaProfile(
    page=PAGE,
    root="#foms-settle-ip-root, .foms-ip-page",
    windows="[data-settlement-ip-panel], [data-settlement-ip-dbackdrop], .modal.show, dialog[open]",
    unseen=UNSEEN,
    fixture="installer_pay",
    tests="crew_pay.txt",
    away="/erp/completion",
    api=(
        ApiRun("read-day", "crew_pay_read.txt"),
        ApiRun("read-year", "crew_pay_read.txt", NEW_YEAR),
        ApiRun("read-phone", "crew_pay_read.txt", phone=True),
        ApiRun("read-pg", "crew_pay_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-no-remake", "crew_pay_read.txt", env=("FOMS_REMAKE_ENABLED=0",)),
        ApiRun("write", "crew_pay_write.txt"),
        ApiRun("write-pg", "crew_pay_write.txt", pg=True)),
    screens=(ScreenRun("main", "crew_pay_screens.txt"),),
    behave=(
        BehaveRun("office", "crew_pay", ("office_*",)),
        BehaveRun("close", "crew_pay", ("close_*",)),
        BehaveRun("phone", "crew_pay", ("phone_*",))),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=PRESSES,
    phone_presses=PHONE_PRESSES,
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
