"""정산 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 정산의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import calendar
import datetime
import re
from pathlib import Path

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, key, narrow

PAGE = "/erp/settlement"
URLS = Path(__file__).resolve().parents[1] / "urls"
TABS = {"summary": "요약", "ops": "실무", "analytics": "분석", "products": "제품별", "channel": "네이버 정산"}
#: 옛 코드나 새 코드 한쪽만 붙이는 표시. 스크립트가 자리를 찾는 데만 쓰고 모양에는 걸리지 않는다.
MARKS = ("data-brand-label", "data-other-label", *(f"data-settlement-ch-{name}" for name in (
    "slot", "typesig", "own-range", "exception-count", "backfill", "progress", "export-menu", "strip-open", "holdback-detail")))
#: 견주지 않을 것. --s-ip-stick 은 시공비 탭이 창 크기가 바뀌는 사이에 재는 머리줄 높이라 재는 때에 따라 1px 오르내린다.
#: 시공비 탭은 옛 화면과 새 화면이 같은 스크립트를 쓴다.
UNSEEN = (*MARKS, "--s-ip-stick")


def tab(name: str) -> Step:
    return click(f'[data-settlement-tab="{name}"]')


def first_buttons(name: str) -> tuple[Step, ...]:
    """탭을 열고 그 안의 단추를 앞에서 셋까지 누른다."""
    buttons = f'[data-settlement-pane="{name}"] button:not([disabled]):not([data-settlement-tab])'
    return (tab(name), *(click(buttons, nth) for nth in range(3)))


CONTROLS = tuple(click(f"[data-settlement-{name}]") for name in ('preset="last_month"', "compare", "cumulative", 'fs-step="1"', "focus"))
PRESSES = (*CONTROLS, key("Escape"), narrow(-240), narrow(240),
           *(step for name in ("ops", "analytics", "products", "channel", "summary") for step in first_buttons(name)))
SHOTS = tuple(Shot(name, title, (tab(name),)) for name, title in TABS.items())


def _months(count: int) -> list[str]:
    """이번 달까지 이어지는 `count` 달(`2026-12` 꼴)."""
    today = datetime.date.today()
    numbers = range(today.year * 12 + today.month - count, today.year * 12 + today.month)
    return [f"{number // 12}-{number % 12 + 1:02}" for number in numbers]


def _last_day(month: str) -> str:
    """그 달(`2026-12`)의 마지막 날."""
    return f"{month}-{calendar.monthrange(*map(int, month.split('-')))[1]}"


def _listed(name: str, address: str) -> list[str]:
    """그 목록 파일에서 아무 계정이나 부르는 읽기 주소."""
    return re.findall(rf"^({address}\S*)$", (URLS / name).read_text(encoding="utf-8"), re.M)


def stage_addresses(_get: Get) -> list[str]:
    """화면 · 집계 · 제품별 · 건별 · 네이버를 최근 다섯 달에 걸쳐 묻는다."""
    months, days = _months(5), ("day", "week", "month")
    sums, products, rows = (f"/api/settlement/{name}" for name in ("aggregates", "products", "rows"))
    spans = ((months[0], months[-1]), (months[-2], months[-2]), (months[-1], months[-1]))
    each_month = [f"date_from={month}-01&date_to={month}-28" for month in months]
    out = [PAGE, f"{PAGE}?tab=ops", f"{PAGE}?tab=channel", sums, *(f"{sums}?granularity={unit}" for unit in days)]
    out += [f"{sums}?month_from={first}&month_to={last}&granularity={unit}" for first, last in spans for unit in ("day", "month")]
    out += [f"{sums}?{month}&granularity=day" for month in each_month]
    out += [products, *(f"{products}?{month}" for month in each_month), f"{products}?date_from={months[0]}-01&date_to={_last_day(months[-1])}"]
    out += [*_listed("settlement_read.txt", rows), *(f"{rows}?{month}" for month in each_month), *(f"{rows}?page={n}" for n in range(2, 6))]
    channel = _listed("settlement_channel.txt", "/api/settlement/channel")
    return list(dict.fromkeys(out + [address for address in channel if "sync" not in address or "progress" in address]))


def stage_steps(_get: Get, size: str) -> list[Step]:
    """휴대폰은 탭만, PC 와 태블릿은 기간 · 견주기 · 정렬 · 내보내기 차림표까지 누른다."""
    if size == "phone":
        return [tab(name) for name in ("ops", "analytics", "products", "channel", "summary")]
    controls = ('preset="last_month"', 'preset="last_3_months"', "compare", "cumulative", 'fs-step="1"')
    return [*(click(f"[data-settlement-{name}]") for name in controls), tab("ops"), click('[data-settlement-pane="ops"] th button'),
            tab("analytics"), tab("products"), click('[data-products-sort="actual"]'), tab("channel"),
            click("[data-settlement-ch-export-btn]"), key("Escape"), tab("summary")]


PROFILE = AreaProfile(
    page=PAGE,
    root="[data-foms-settlement-dashboard]",
    windows="#foms-settle-tooltip, .modal.show, dialog[open]",
    unseen=UNSEEN,
    fixture="settlement",
    tests="settlement.txt",
    away="/erp/completion",  # 정산 준비물에는 일부러 깨뜨린 주문이 있어 시공 화면이 500 을 낸다
    api=(
        ApiRun("read-day", "settlement_read.txt"),
        ApiRun("read-month", "settlement_read.txt", NEW_YEAR),
        ApiRun("read-pg", "settlement_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "settlement_write.txt"),
        ApiRun("write-pg", "settlement_write.txt", pg=True),
        ApiRun("channel-none", "settlement_channel.txt", env=("FOMS_FIXTURE_CHANNEL_SYNC=none",)),
        ApiRun("channel-broken", "settlement_channel.txt", env=("FOMS_FIXTURE_CHANNEL_SYNC=broken",)),
        ApiRun("channel-pg", "settlement_channel.txt", NEW_YEAR, pg=True, env=("FOMS_FIXTURE_CHANNEL_SYNC=ok",))),
    screens=(
        ScreenRun("summary-ops", "settlement_screens_summary_ops.txt"),
        ScreenRun("products-channel", "settlement_screens_products_channel.txt"),
        ScreenRun("main", "settlement_screens.txt", ("pc", "tablet"))),
    behave=tuple(BehaveRun(part, "settlement", (f"{part}_*",)) for part in ("summary", "ops", "products", "channel", "shapes", "sync")),
    shots=SHOTS,
    phone_shots=SHOTS,
    presses=PRESSES,
    phone_presses=PRESSES,
    # 받아 오는 중이면 걸린 시간을 지금까지로 세어 열 때마다 는다. 시작하고 끝난 시각은 그대로 견준다.
    without_text=(r'\s*"elapsed_seconds": \d+,?',),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
