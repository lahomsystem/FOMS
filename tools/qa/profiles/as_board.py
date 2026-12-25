"""AS 화면 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, fill, go, narrow

LIST = "/erp/as"
SEARCH = ".erp-as-dashboard input[name='q']"
TABS = (f"{LIST}?tab=completed", f"{LIST}?tab=sales_delivery")
BUCKETS = tuple(f"{LIST}?bucket={name}" for name in ("visit_confirmed", "pending", "paid_unconfirmed"))
#: 태블릿은 표 대신 카드를 보여 주고 기록 창이 없어, 카드의 손님 이름을 누른다.
TABLET_CARD = ".foms-as-compare-card__customer"
ROW_BUTTON = ".as-tl-cell__expand"
OPEN_RECORD = click(f"{ROW_BUTTON}, {TABLET_CARD}")
OPEN_CARD = click(".erp-as-mobile-card__detail-toggle")
OPEN_FILTERS = click(".erp-as-mobile-controls__open")
CLOSE_FILTERS = click("#erp-as-mobile-filter-drawer .btn-close")

SHOTS = (
    FIRST,
    Shot("completed", "완료 탭", (go(TABS[0]),)),
    Shot("delivery", "영업 택배 탭", (go(TABS[1]),)),
    Shot("pending", "미완료 가운데 방문일을 못 정한 건", (go(BUCKETS[1]),)),
    Shot("record", "기록 창", (go(BUCKETS[0]), OPEN_RECORD), optional=True))
PHONE_SHOTS = (
    *SHOTS[:4],
    Shot("filters", "거르는 칸", (go(LIST), OPEN_FILTERS)),
    Shot("record", "카드 상세와 기록", (go(BUCKETS[0]), OPEN_CARD), optional=True))


def _orders(get: Get, address: str, most: int) -> list[str]:
    """목록에 보이는 주문 번호를 겹치지 않게 앞에서부터."""
    found = re.findall(r'id="as-(?:row|card)-(\d+)"', get(address)[1])
    return list(dict.fromkeys(found))[:most]


def stage_addresses(get: Get) -> list[str]:
    """탭과 묶음과 거르는 값마다 목록 하나씩, 그리고 탭마다 주문 몇 건의 기록과 카드 상세."""
    out = [LIST, *TABS, *BUCKETS, f"{LIST}?billing=paid", f"{LIST}?billing=free", f"{LIST}?page=2",
           f"{LIST}?sort_key=visit&sort_dir=asc"]
    numbers = [number for address in (LIST, *TABS) for number in _orders(get, address, 5)]
    for number in dict.fromkeys(numbers):
        out += [f"{LIST}/timeline/{number}", f"{LIST}/timeline/{number}?readonly=1", f"{LIST}/card-detail/{number}"]
    return out


def stage_steps(get: Get, size: str) -> list[Step]:
    """탭과 묶음을 옮겨 다니며 기록을 연다. 저장하거나 밖으로 보내는 단추는 누르지 않는다."""
    opened: list[Step] = []
    for number in _orders(get, LIST, 3):
        button = {"phone": f"#as-card-{number} {OPEN_CARD.target}", "tablet": TABLET_CARD}.get(
            size, f"#as-row-{number} {ROW_BUTTON}")
        opened += [go(f"{LIST}?focus_order={number}"), click(button)]
    return [*(go(address) for address in (*TABS, *BUCKETS)), *opened, go(LIST)]


PROFILE = AreaProfile(
    page=LIST,
    root=".erp-as-dashboard, .erp-as-installer",
    new_mark=None,  # 새 코드도 같은 템플릿을 쓰므로 첫 화면이 옛 화면과 글자까지 같다
    fixture="as_board",
    tests="as_board.txt",
    windows=".modal.show, .offcanvas.show, dialog[open]",
    api=(
        ApiRun("read", "as_board_read.txt"),
        ApiRun("read-pg", "as_board_read.txt", pg=True),
        ApiRun("read-phone", "as_board_read.txt", phone=True)),
    screens=(
        ScreenRun("desk", "as_board_screens_pc.txt", ("pc", "tablet")),
        ScreenRun("hand", "as_board_screens_phone.txt", ("phone",))),
    shots=SHOTS,
    phone_shots=PHONE_SHOTS,
    presses=(OPEN_RECORD, fill(SEARCH, "홍길동"), fill(SEARCH, ""), narrow(-240), narrow(240), go(TABS[0]), OPEN_RECORD),
    phone_presses=(OPEN_FILTERS, CLOSE_FILTERS, OPEN_CARD, go(TABS[0]), OPEN_CARD),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
