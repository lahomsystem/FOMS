"""생산 공정을 이름이 아니라 구실로 부른다(첫 작업 · 마지막 작업 · 보기만 · 아무 작업 공정).

시험에 '재단' · '엣지' 를 그대로 적으면 공정 규칙이 바뀔 때마다 그 시험을 모두 고쳐야 한다. 구실 이름은 앱 상수에서
끌어오므로 따라 움직이고, 실제 글자를 손으로 적어 맞춰 보는 곳은 ``test_production_pin_parts.py`` 하나뿐이다.
"""
from __future__ import annotations

from foms.services.production.part_constants import (
    COLOR_LABEL_PARTS,
    PRODUCTION_PART_KEYS,
    PRODUCTION_PART_LABELS,
    VIEW_ONLY_PARTS,
    WORK_PART_KEYS,
)

#: 첫 작업 공정(보기만 하는 공정은 세지 않는다).
FIRST_WORK: str = WORK_PART_KEYS[0]
#: 둘째 작업 공정.
NEXT_WORK: str = WORK_PART_KEYS[1]
#: 마지막 작업 공정(지금은 검수).
LAST_WORK: str = WORK_PART_KEYS[-1]
#: 마지막 작업 공정 앞에 끝나 있어야 하는 작업 공정들(보기만 하는 공정은 뺀다).
BEFORE_LAST: tuple[str, ...] = WORK_PART_KEYS[:-1]
#: 보기만 하는 공정 묶음(단추가 없다).
VIEW_ONLY: tuple[str, ...] = tuple(VIEW_ONLY_PARTS)
#: 시험이 공정을 가리지 않을 때 예로 드는 공정. 색 이름표가 없고, 앞 공정을 기다리는 마지막 공정도 아닌 첫 작업 공정이라
#: 딸린 특별 규칙이 가장 적다(지금은 조립). 그런 공정이 하나도 안 남으면 첫 작업 공정을 쓴다.
ANY_WORK: str = next(
    (part for part in WORK_PART_KEYS if part not in COLOR_LABEL_PARTS and part != LAST_WORK), FIRST_WORK)
#: 보기만 하는 공정 하나. 그런 공정이 없어지면 작업 공정을 대신 준다 — 그래야 시험 파일이 열리고, 어긋난 시험만 하나씩 빨개진다.
LOOK: str = next(iter(VIEW_ONLY), ANY_WORK)


def label(part: str) -> str:
    """공정의 한글 이름."""
    return PRODUCTION_PART_LABELS[part]


def rest_after(part: str) -> tuple[str, ...]:
    """``part`` 다음 차례에 남은 작업 공정들(보기만 하는 공정은 뺀다. ``part`` 자리에는 보기만 하는 공정도 된다)."""
    later = PRODUCTION_PART_KEYS[PRODUCTION_PART_KEYS.index(part) + 1:]
    return tuple(key for key in later if key in WORK_PART_KEYS)
