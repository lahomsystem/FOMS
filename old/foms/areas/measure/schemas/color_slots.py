"""실측 담당마다 줄 색 칸을 정한다."""

from __future__ import annotations

import zlib
from typing import Any, Iterable, Mapping, Optional

from foms.services.orders.order_mutation_policy import normalize_team

#: 담당 색 칸 수 — CSS ``[data-mgr-color="1"]`` ~ ``"8"`` 과 같아야 한다.
MANAGER_COLOR_SLOT_COUNT = 8

#: 색을 주는 팀(정규화 뒤 값).
MANAGER_COLOR_TEAM = "SALES"


def manager_color_key(name: Any) -> str:
    """담당자를 묶을 때 쓰는 이름. 앞뒤 빈칸을 떼고 소문자로 바꾸며 '-' 는 빈 글자로 본다.

    PC 이미지 저장이 담당자를 묶는 규칙과 같아야 한다.
    """
    key = (name or "").strip().lower() if isinstance(name, str) else ""
    return "" if key == "-" else key


def build_manager_color_slots(users: Iterable[Any]) -> dict:
    """``(id, name, team)`` 행들 → ``{담당 키: 칸}``. 영업팀만, id 오름차순 순위로 칸을 준다."""
    roster = []
    for row in users or []:
        user_id, name, team = row[0], row[1], row[2]
        if normalize_team(team) != MANAGER_COLOR_TEAM:
            continue
        try:
            roster.append((int(user_id), name))
        except (TypeError, ValueError):
            continue
    roster.sort(key=lambda item: item[0])
    slots: dict = {}
    rank = 0
    for _, name in roster:
        key = manager_color_key(name)
        if not key or key in slots:
            continue
        slots[key] = (rank % MANAGER_COLOR_SLOT_COUNT) + 1
        rank += 1
    return slots


def manager_color_slot(key: Any, slots: Optional[Mapping] = None) -> int:
    """담당 키 → 칸(1~8). 빈 키는 0, 명부에 없으면 crc32 예비 칸."""
    key = manager_color_key(key)
    if not key:
        return 0
    slot = (slots or {}).get(key)
    if slot:
        return int(slot)
    return zlib.crc32(key.encode("utf-8")) % MANAGER_COLOR_SLOT_COUNT + 1
