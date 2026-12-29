"""본 시공자 칸 — AS 접수가 시공자 칸을 비워도 처음 시공한 사람을 남긴다(설계서 2026-12-15-as-main-installer-and-as-pay §2.1).

시공자 칸(``shipment.construction_workers``)은 "지금 맡은 사람"이라 AS 중이면 AS 담당이다. 본 시공을 누가 했는지는
AS 접수가 칸을 처음 비울 때 ``shipment.main_installers``(이름 목록) · ``shipment.main_item_workers``(품목마다 나눈 주문의
품목 칸)에 적어 둔다. 완료 탭 · 내 주문 · 출고 시공 줄 · 시공비 정산 본 시공 줄이 이 칸을 읽는다.

- 적기: :func:`remember_main` — 아직 비어 있을 때만(두 번째 AS 때 칸의 이름은 AS 담당일 수 있다).
- 읽기: :func:`main_names` · :func:`main_view` — 칸이 없는 주문(AS 를 안 받았거나 칸을 비우지 않은 주문)은 지금 시공자 칸.
- 날짜: 칸을 적은 AS 접수 날을 ``shipment.main_installers_until`` 에 함께 적는다. 본 시공자 이름은 그날까지(같은 날 포함)의
  시공일에만 쓴다(:func:`main_applies`) — 강제 단계 변경으로 다시 시공할 때 넣은 새 시공일은 지금 시공자 칸을 읽는다.
"""
from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from foms.services.orders.drawing_confirm_partial import active_items
from foms.services.shipment.item_workers import (
    ITEM_WORKERS_KEY,
    ORDER_WORKERS_KEY,
    clean_names,
    day_item_names,
    is_split,
    norm_name,
    union_names,
)

MAIN_INSTALLERS_KEY = 'main_installers'
MAIN_ITEM_WORKERS_KEY = 'main_item_workers'
# 본 시공자 칸을 적은 AS 접수 날(KST 'YYYY-MM-DD') — 이 날 뒤 시공일(다시 시공)에는 본 시공자 칸을 쓰지 않는다.
MAIN_UNTIL_KEY = 'main_installers_until'
# 접수 원장(pre_register)에 "이번 접수가 본 시공자 칸을 적었다" 표시 — 접수 취소가 이 표시가 있을 때만 지운다.
WROTE_MAIN_KEY = 'wrote_main_installers'


def _shipment(sd: Any) -> dict[str, Any]:
    shipment = sd.get('shipment') if isinstance(sd, dict) else None
    return shipment if isinstance(shipment, dict) else {}


def has_main(sd: Any) -> bool:
    """본 시공자 칸이 적힌 주문인가."""
    return bool(clean_names(_shipment(sd).get(MAIN_INSTALLERS_KEY)))


def _day_text(day: Any) -> str:
    """날(date · datetime · 'YYYY-MM-DD…' 글) → 'YYYY-MM-DD'. 모르면 빈 글."""
    if isinstance(day, (datetime.date, datetime.datetime)):
        return day.isoformat()[:10]
    return str(day or '').strip()[:10]


def main_applies(sd: Any, day: Any = None) -> bool:
    """그날 시공 줄에 본 시공자 칸을 쓰는가 — 칸이 적혔고, 날을 모르거나 칸을 적은 AS 접수 날까지(같은 날 포함)의 시공일이면 참.

    접수 날이 안 적힌 칸(옛 채우기 · 접수 날을 못 찾은 주문)은 모든 날에 쓴다.
    """
    if not has_main(sd):
        return False
    until = _day_text(_shipment(sd).get(MAIN_UNTIL_KEY))
    text = _day_text(day)
    return not until or not text or text <= until


def main_names(sd: Any) -> list[str]:
    """본 시공자 이름 — 칸이 없으면 지금 시공자 칸."""
    shipment = _shipment(sd)
    names = clean_names(shipment.get(MAIN_INSTALLERS_KEY))
    return names if names else clean_names(shipment.get(ORDER_WORKERS_KEY))


def related_names(sd: Any) -> list[str]:
    """이 주문에 이름이 걸린 사람 전부 — 지금 시공자 칸 + 본 시공자 칸(내 주문 · 완료 탭 판정)."""
    shipment = _shipment(sd)
    return union_names([clean_names(shipment.get(ORDER_WORKERS_KEY)), clean_names(shipment.get(MAIN_INSTALLERS_KEY))])


def main_view(sd: Any, day: Any = None) -> Any:
    """본 시공자 칸을 시공자 칸 자리에 놓은 얕은 사본 — ``day_item_names`` 같은 기존 읽기 함수에 그대로 넘긴다.

    본 시공자 칸이 없거나 ``day`` 가 칸을 적은 AS 접수 날 뒤면(:func:`main_applies`) ``sd`` 를 그대로 돌려준다
    (읽기만 — 사본을 고치지 마라). ``day`` 를 안 넘기면 날과 상관없이 본 시공자 칸을 쓴다.
    """
    if not main_applies(sd, day):
        return sd
    shipment = _shipment(sd)
    names = clean_names(shipment.get(MAIN_INSTALLERS_KEY))
    view_shipment = dict(shipment)
    view_shipment[ORDER_WORKERS_KEY] = names
    items = shipment.get(MAIN_ITEM_WORKERS_KEY)
    if isinstance(items, dict) and items:
        view_shipment[ITEM_WORKERS_KEY] = items
    else:
        view_shipment.pop(ITEM_WORKERS_KEY, None)
    view = dict(sd)
    view['shipment'] = view_shipment
    return view


def installer_products(sd: Any) -> list[dict[str, Any]]:
    """공동 시공한 주문에서 본 시공자마다 맡은 제품 — ``[{"name": 이름, "items": [제품 이름]}]``.

    제품마다 시공자를 나눠 적은 주문만 돌려준다. 나눠 적지 않은 주문은 누가 무엇을 했는지 알 수 없어 빈 목록이다.
    둘이 함께 한 제품은 두 사람 모두에게 넣고, 시공자를 안 적은 제품은 이름을 빈 글로 해서 맨 끝에 모은다.
    """
    view = main_view(sd)
    if not is_split(view):
        return []
    items = [item for item in active_items(view) if isinstance(item, dict)]
    by_person: dict[str, dict[str, Any]] = {}
    unassigned: list[str] = []
    for item, names in zip(items, day_item_names(view, items, None)):
        product = str(item.get('product_name') or '').strip() or '이름 없는 제품'
        for name in names:
            by_person.setdefault(norm_name(name), {'name': name, 'items': []})['items'].append(product)
        if not names:
            unassigned.append(product)
    rows = list(by_person.values())
    return rows + [{'name': '', 'items': unassigned}] if unassigned else rows


def remember_main(shipment: dict[str, Any], before: Any, items_before: Optional[dict[str, Any]],
                  until: Optional[str] = None) -> bool:
    """AS 접수가 시공자 칸을 비울 때 비우기 전 값을 본 시공자 칸에 적는다 — 이미 있으면 건드리지 않는다.

    ``until`` 은 그 AS 접수 날(KST 'YYYY-MM-DD') — :data:`MAIN_UNTIL_KEY` 에 같이 적는다. 없으면 안 적는다(모든 날에 씀).

    Returns:
        이번에 적었으면 True(접수 원장에 :data:`WROTE_MAIN_KEY` 로 남겨 접수 취소가 지운다).
    """
    names = clean_names(before)
    if not names or clean_names(shipment.get(MAIN_INSTALLERS_KEY)):
        return False
    shipment[MAIN_INSTALLERS_KEY] = names
    if isinstance(items_before, dict) and items_before:
        shipment[MAIN_ITEM_WORKERS_KEY] = copy.deepcopy(items_before)
    until_text = _day_text(until)
    if until_text:
        shipment[MAIN_UNTIL_KEY] = until_text
    return True


def _last_cycle_received_day(sd: Any) -> str:
    """지금(없으면 마지막) AS 건의 접수 날 'YYYY-MM-DD'. AS 건이 없으면 빈 글."""
    lifecycle = sd.get('as_lifecycle') if isinstance(sd, dict) else None
    cycles = lifecycle.get('cycles') if isinstance(lifecycle, dict) else None
    if not isinstance(cycles, list) or not cycles:
        return ''
    current_id = lifecycle.get('current_cycle_id')
    picked = next((c for c in cycles if isinstance(c, dict) and current_id and c.get('cycle_id') == current_id), None)
    if picked is None:
        picked = cycles[-1] if isinstance(cycles[-1], dict) else {}
    return _day_text(picked.get('received_date'))


def _main_construction_day(sd: Any) -> str:
    """본 시공일(``schedule.construction.date``) 'YYYY-MM-DD'. 모르면 빈 글."""
    schedule = sd.get('schedule') if isinstance(sd, dict) else None
    construction = schedule.get('construction') if isinstance(schedule, dict) else None
    return _day_text(construction.get('date')) if isinstance(construction, dict) else ''


def built_by_last_register(sd: Any) -> bool:
    """본 시공일이 (지금 · 마지막) AS 접수 날 이전(같은 날 포함)인가 — 본 시공을 이미 한 뒤 받은 AS 라는 뜻.

    둘 중 하나라도 모르면 False. :func:`keep_main_on_change` 와 ``as_assignees.note_assign_on_change`` 가 같이 쓴다.
    """
    received = _last_cycle_received_day(sd)
    built = _main_construction_day(sd)
    return bool(received and built and built <= received)


def keep_main_on_change(old_sd: Any, new_sd: Any) -> bool:
    """AS 를 받은 주문에서 시공자 칸을 바꾸면 바꾸기 전 이름을 본 시공자 칸에 적는다(아직 비었을 때만).

    시공 완료 전에 받은 AS 는 접수가 시공자 칸을 비우지 않아 본 시공자 칸이 안 적힌다. 그 뒤 출고 화면 · 주문 화면에서
    AS 나갈 사람으로 시공자 칸을 바꾸면 본 시공자 이름이 사라졌다(6021 박원영 — 하규섭 → 김대수, 2026-12-18 사장님
    "원 시공자는 바뀌면 안 돼"). 본 시공일이 그 AS 접수 날 이전(같은 날 포함)일 때만 적는다 — 본 시공을 이미 한
    사람이라는 뜻이고, 본 시공 전에 시공팀을 바로잡는 일은 건드리지 않는다. 접수 날을 ``main_installers_until`` 에 같이 적는다.

    Args:
        old_sd: 고치기 전 ``structured_data``(AS 건 · 본 시공일 · 바꾸기 전 이름을 여기서 읽는다).
        new_sd: 고친 ``structured_data`` — 적을 때 이 사본의 ``shipment`` 를 고친다.

    Returns:
        본 시공자 칸을 적었으면 True.
    """
    if not isinstance(new_sd, dict) or has_main(new_sd) or has_main(old_sd):
        return False
    old_ship = _shipment(old_sd)
    before = clean_names(old_ship.get(ORDER_WORKERS_KEY))
    if not before or before == clean_names(_shipment(new_sd).get(ORDER_WORKERS_KEY)):
        return False
    if not built_by_last_register(old_sd):
        return False
    received = _last_cycle_received_day(old_sd)
    items = old_ship.get(ITEM_WORKERS_KEY)
    ship = new_sd.get('shipment')
    if not isinstance(ship, dict):
        ship = {}
        new_sd['shipment'] = ship
    return remember_main(ship, before, items if isinstance(items, dict) else None, received)


def edit_main(sd: Any, apply: Any) -> dict[str, Any]:
    """본 시공자 줄에서 고른 시공자를 본 시공자 칸에만 적는다(지금 시공자 칸 · AS 담당은 그대로, 2026-12-17 사장님 결정).

    본 시공자 칸을 시공자 칸 자리에 끼운 사본에 ``apply``(시공자 칸을 고치는 기존 함수)를 돌리고, 결과의 시공자 칸을
    본 시공자 칸으로 옮긴 뒤 원래 시공자 칸을 되돌린다 — 품목 칸 규칙(나눈 주문 · 품목 참조)은 기존 함수 그대로 따른다.

    Args:
        sd: 저장 전 ``structured_data``(본 시공자 칸이 있어야 한다).
        apply: ``sd`` 사본을 받아 고친 새 ``sd`` 를 돌려주는 함수.

    Returns:
        새 ``structured_data``. 본 시공자 이름이 하나도 안 남으면 ``ValueError``(칸이 사라지면 줄이 AS 담당을 보인다).
    """
    old_ship = _shipment(sd)
    view = copy.deepcopy(main_view(sd))
    new_sd = apply(view)
    ship = new_sd.setdefault('shipment', {})
    names = clean_names(ship.get(ORDER_WORKERS_KEY))
    if not names:
        raise ValueError('본 시공자를 모두 뺄 수는 없습니다.')
    items = ship.get(ITEM_WORKERS_KEY)
    ship[MAIN_INSTALLERS_KEY] = names
    if isinstance(items, dict) and items:
        ship[MAIN_ITEM_WORKERS_KEY] = items
    else:
        ship.pop(MAIN_ITEM_WORKERS_KEY, None)
    for key in (ORDER_WORKERS_KEY, ITEM_WORKERS_KEY):
        if key in old_ship:
            ship[key] = copy.deepcopy(old_ship[key])
        else:
            ship.pop(key, None)
    return new_sd


def forget_main(shipment: dict[str, Any]) -> None:
    """접수 취소 — 그 접수가 적은 본 시공자 칸을 지운다."""
    shipment.pop(MAIN_INSTALLERS_KEY, None)
    shipment.pop(MAIN_ITEM_WORKERS_KEY, None)
    shipment.pop(MAIN_UNTIL_KEY, None)


__all__ = [
    'MAIN_INSTALLERS_KEY', 'MAIN_ITEM_WORKERS_KEY', 'MAIN_UNTIL_KEY', 'WROTE_MAIN_KEY', 'edit_main', 'forget_main', 'has_main',
    'keep_main_on_change', 'main_applies', 'main_names', 'main_view', 'related_names', 'remember_main',
]
