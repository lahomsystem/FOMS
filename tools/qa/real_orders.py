"""견줄 주소를 그 서버에 정말 있는 주문으로 채운다. 구역 목록(`profiles/`)의 `stage_addresses` 가 함께 쓴다.

    stage_addresses=plan("/edit/{order}", "/?search={name}", "/erp/shipment?date={built}")

`{…}` 자리에는 주문마다 다른 값(`FACTS`)과 날짜(`DAYS`)가 들어간다. 값은 서버의 답에서 그때그때 꺼내 주소에만 쓴다.
손님 이름과 전화번호이므로 찍거나 파일에 남기지 않는다.
"""
from __future__ import annotations

import json
import re
import string
from collections.abc import Callable, Iterable, Iterator
from datetime import timedelta
from typing import Any
from urllib.parse import quote

from tools.qa.area_profiles import Get

Row = dict[str, Any]

#: 한 구역의 주소는 여기까지다. 곧 켤 구역은 역할마다 이만큼을 밤마다 다 연다.
MOST = 60
#: 번호만 쓸 때와, 이름 · 날짜까지 쓸 때 보는 주문 수. 뒤의 것은 주문마다 자료를 한 번 더 읽는다.
NUMBERS, READ_ORDERS = 40, 18
#: 주문이 어디까지 왔는지에 따라 화면이 다르다. 목록마다 번갈아 뽑아 고루 섞는다.
STAGES = ("RECEIVED", "MEASURE", "MEASURED", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED",
          "AS_RECEIVED", "AS_COMPLETED", "SCHEDULED", "SHIPPED_PENDING", "ON_HOLD")
LISTS = (*(f"/?status={stage}" for stage in STAGES), "/?region=regional", "/erp/dashboard?hold=1")
#: 시공을 나눠 하는 주문은 시공 목록에서 이 표시가 붙은 줄에 있다.
SPLIT_LIST, SPLIT_MARK = "/erp/construction/dashboard?view=list", 'class="spl'
#: 주문마다 다른 값. `tail` 은 전화번호 끝 네 자리, `address` 는 주소의 앞부분이다.
FACTS = ("name", "phone", "tail", "address", "full_address", "manager", "worker", "measured", "built")
#: 오늘에서 며칠 떨어진 날인지.
DAYS = {"today": 0, "yesterday": -1, "tomorrow": 1, "week_ago": -7, "next_week": 7, "month_ago": -30, "next_month": 30,
        "year_ago": -365}

#: 할 일이 아직 없는 주문의 `/quest` 는 물을 때마다 그 시각으로 지어 답한다. 구역 목록의 `without_text` 에 넣는다.
QUEST_MADE_NOW = r'\s*"(?:created|updated)_at": "[^"]*",?'


def json_at(get: Get, path: str, *keys: str) -> Any:
    """JSON 답의 그 칸. 열리지 않거나 칸이 없으면 빈 목록."""
    code, body = get(path)
    if code != 200 or not body.lstrip().startswith(("{", "[")):
        return []
    found = json.loads(body)
    for key in keys:
        found = found.get(key) if isinstance(found, dict) else None
    return found or []


def tonight() -> int:
    """밤마다 하나씩 커지는 수. 어제와 다른 주문부터 보는 데 쓴다."""
    from foms.services.datetime_kst import get_today_kst

    return get_today_kst().toordinal()


def turn(values: list[Any], count: int) -> list[Any]:
    """오늘 밤 볼 `count` 개. 내일은 그다음 것부터 본다."""
    start = tonight() * count % len(values) if values else 0
    return (values[start:] + values[:start])[:count]


def _split_orders(get: Get) -> list[str]:
    """시공을 나눠 하는 주문. 표시보다 앞에 나온 가장 가까운 번호가 그 줄의 주문이다."""
    parts = get(SPLIT_LIST)[1].split(SPLIT_MARK)
    return [numbers[-1] for part in parts[:-1] if (numbers := re.findall(r'data-order-id="(\d+)"', part))]


def order_numbers(get: Get, count: int = NUMBERS) -> list[str]:
    """단계가 고루 섞인 주문 번호. 목록마다 하나씩 번갈아 뽑는다.

    Raises:
        RuntimeError: 주문이 하나도 없다. 없는 번호로 견주면 늘 '같다'고 나온다.
    """
    lists = [re.findall(r'(?:/edit/|data-order-id=")(\d+)', get(path)[1]) for path in LISTS]
    lists = [turn(list(dict.fromkeys(found)), count) for found in (*lists, _split_orders(get)) if found]
    mixed = [found[place] for place in range(count) for found in lists if place < len(found)]
    if not mixed:
        raise RuntimeError("주문이 하나도 없어 견줄 것이 없습니다")
    return list(dict.fromkeys(mixed))[:count]


def _inside(found: Any, *keys: str) -> Any:
    for key in keys:
        found = found.get(key) if isinstance(found, dict) else None
    return found


def order_row(get: Get, number: str) -> Row:
    """그 주문의 번호와, 적혀 있는 `FACTS` 값."""
    data = json_at(get, f"/api/orders/{number}/structured", "structured_data")
    phone, address = (_inside(data, *keys) or "" for keys in (("parties", "customer", "phone"), ("site", "address_full")))
    workers = _inside(data, "shipment", "construction_workers")
    row = {"order": number, "name": _inside(data, "parties", "customer", "name"), "phone": phone, "tail": str(phone)[-4:],
           "address": str(address)[:6].strip(), "full_address": address, "manager": _inside(data, "parties", "manager", "name"),
           "worker": workers[0] if workers and isinstance(workers, list) else None,
           "measured": _inside(data, "schedule", "measurement", "date"), "built": _inside(data, "schedule", "construction", "date")}
    return {key: value for key, value in row.items() if value and isinstance(value, (str, int))}


def _days() -> Row:
    from foms.services.datetime_kst import get_today_kst

    today = get_today_kst()
    days = {name: today + timedelta(days=away) for name, away in DAYS.items()}
    return {**{name: day.isoformat() for name, day in days.items()}, "month": today.strftime("%Y-%m"),
            "last_month": (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")}


def _blanks(shape: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(shape) if name}


def _filled(shapes: Iterable[str], rows: list[Row], days: Row, most: int) -> Iterator[str]:
    """주문을 쓰지 않는 주소를 먼저, 나머지는 주문을 돌려 가며 `most` 개까지."""
    ready = [(quote(shape, safe=string.punctuation), _blanks(shape) - days.keys()) for shape in shapes]
    yield from (shape.format(**days) for shape, blanks in ready if not blanks)
    fits = [(shape, [row for row in rows if blanks <= row.keys()]) for shape, blanks in ready if blanks]
    fits = [(shape, usable) for shape, usable in fits if usable]
    for place in range(most if fits else 0):
        shape, usable = fits[place % len(fits)]
        row = usable[place % len(usable)] if len(usable) % len(fits) else usable[(place + place // len(usable)) % len(usable)]
        yield shape.format(**days, **{key: quote(str(value), safe="/") for key, value in row.items()})


def plan(*shapes: str, most: int = MOST, more: Callable[[Get], list[Row]] | None = None) -> Callable[[Get], list[str]]:
    """구역 목록의 `stage_addresses` 로 쓸 함수를 만든다.

    Args:
        shapes: 주소의 꼴. 쓰인 자리의 값을 모두 가진 주문이 없으면 그 꼴은 건너뛴다.
        most: 많아도 이만큼만 연다. 큰 화면을 여는 구역은 줄여 적는다.
        more: 주문 말고 다른 번호가 드는 구역이, 그 값을 담은 줄들을 준다. 칸 이름은 `shapes` 의 자리 이름이다.
    """
    wanted = set().union(*map(_blanks, shapes))

    def stage_addresses(get: Get) -> list[str]:
        rows = more(get) if more else []
        if wanted & set(FACTS):
            rows = [*(order_row(get, number) for number in order_numbers(get, READ_ORDERS)), *rows]
        elif "order" in wanted and not any("order" in row for row in rows):
            rows = [*({"order": number} for number in order_numbers(get)), *rows]
        return list(dict.fromkeys(_filled(shapes, rows, _days(), most)))[:most]

    return stage_addresses
