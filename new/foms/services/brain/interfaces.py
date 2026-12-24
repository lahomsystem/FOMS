"""brain 인터페이스 — 여러 유형이 함께 지키는 모양(팔란티어 Foundry 온톨로지의 Interface).

유형 묶음 상수(:mod:`.constants` 의 ``IDENTITY_TYPES`` 등)는 '어떤 유형이 있나'만 말한다. 여기서는 '그 유형들이 함께 갖춰야 할
것'을 데이터(:data:`INTERFACES`)로 정하고, 지금 살아 있는 지식 가운데 못 갖춘 것을 :func:`violations` 로 센다.
새 규칙을 짓지 않는다 — 연결 개수 최소는 :func:`.constants.cardinality`(``LINK_CARDINALITY`` · ``BASIS_RULES``)를 그대로 쓴다.

- ``Evidenced`` 근거 있는 지식: 정체 유형 전부 — ``evidence_kind`` 가 비지 않아야 한다. 계산기 묶음(키 머리 ``option/group-`` 인
  옵션)은 설계상 위 항목이라 근거가 없으니 예외.
- ``Valued`` 값 정본을 가진 지식: 규격 · 옵션 · 가격 규칙 · 자재표 규칙 · 공정 단계 — 정본 자리 연결(``value_from``) 개수가 최소 이상.
- ``Staged`` 단계에 놓이는 지식: 정책 · 사실 · 제작 조건 · 상황 · 기준 답 — 공정 단계 연결(``at_step``) 최소는 0 이라 강제가
  아니다. 그래서 위반이 아니라 '단계 없음' 수로 센다(결과 목록 = 단계 없는 항목).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Callable, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.constants import (
    ALLOWED_LINKS, GROUP_KEY_HEAD, IDENTITY_TYPES, PRICE_RULE_TYPE, STATUS_ACTIVE, basis_rule, cardinality,
    external_type,
)
from foms.services.brain.store import in_force, is_current, kst_day, started
from foms.services.datetime_kst import now_utc_naive

#: 한 항목을 검사하는 데 쓰는 읽은 값 — (항목 줄, 그 항목에서 나가는 링크 종류별 끝 키 목록).
_Check = Callable[[Any, dict[str, list[str]]], bool]


@dataclass(frozen=True)
class Interface:
    """인터페이스 하나 — 이름 · 구현 유형 · 필수 칸 · 검사 함수(``True`` 면 갖춤) · 강제 여부."""

    name: str
    types: tuple[str, ...]
    required: tuple[str, ...]  # 필수 칸(항목 칸 이름 또는 링크 종류)
    check: _Check
    enforced: bool = True  # False 면 위반이 아니라 '없는 수'로만 센다
    exempt: Callable[[Any], bool] = lambda row: False  # 예외로 명시한 항목


def _is_calculator_group(row: Any) -> bool:
    """계산기 묶음 — 키 머리 ``option/group-`` 인 옵션(설계상 위 항목이라 근거가 없다)."""
    return row.item_type == "option" and str(row.item_key).startswith(GROUP_KEY_HEAD)


def _evidenced(row: Any, _out: dict[str, list[str]]) -> bool:
    return bool(row.evidence_kind)


def _valued(row: Any, out: dict[str, list[str]]) -> bool:
    low, _high = cardinality(row.item_type, "value_from", row.payload)
    if low <= 0:
        return True
    ends = basis_rule(row.payload)[2] if row.item_type == PRICE_RULE_TYPE else None
    keys = out.get("value_from", [])
    have = sum(1 for k in keys if ends is None or external_type(k) in ends)
    return have >= low


def _staged(_row: Any, out: dict[str, list[str]]) -> bool:
    return bool(out.get("at_step"))


INTERFACES: tuple[Interface, ...] = (
    Interface("Evidenced", IDENTITY_TYPES, ("evidence_kind",), _evidenced, exempt=_is_calculator_group),
    Interface("Valued", ("spec", "option", "price_rule", "bom_rule", "process_step"), ("value_from",), _valued),
    Interface("Staged", tuple(sorted(ALLOWED_LINKS["at_step"][0])), ("at_step",), _staged, enforced=False),
)
INTERFACE_NAMES: tuple[str, ...] = tuple(i.name for i in INTERFACES)
_LINK_KINDS = ("value_from", "at_step")


def violations(session: Any, *, today: Optional[datetime.date] = None) -> dict[str, list[str]]:
    """살아 있는 지식(지금 판 · 사용 중 · 유효 기간 안 — 초안 · 사용 중지 제외)이 인터페이스마다 못 갖춘 항목 키 목록.

    ``Staged`` 칸은 위반이 아니라 '단계 없음'(:attr:`Interface.enforced` 가 거짓). 항목 한 번 · 링크 한 번, 모두 두 번 읽는다."""
    today = today or kst_day(now_utc_naive())
    wanted = sorted({t for i in INTERFACES for t in i.types})
    rows = session.execute(select(BrainObject).where(
        BrainObject.item_type.in_(wanted), is_current(BrainObject), BrainObject.status == STATUS_ACTIVE,
        in_force(BrainObject, today), started(BrainObject, today)).order_by(BrainObject.item_key)).scalars().all()
    out: dict[str, dict[str, list[str]]] = {}
    for kind, from_key, to_key in session.execute(select(BrainLink.kind, BrainLink.from_key, BrainLink.to_key).where(
            BrainLink.kind.in_(_LINK_KINDS), BrainLink.from_key.in_([r.item_key for r in rows]), is_current(BrainLink),
            in_force(BrainLink, today))).all():
        out.setdefault(from_key, {}).setdefault(kind, []).append(to_key)
    result: dict[str, list[str]] = {i.name: [] for i in INTERFACES}
    for row in rows:
        links = out.get(row.item_key, {})
        for face in INTERFACES:
            if row.item_type in face.types and not face.exempt(row) and not face.check(row, links):
                result[face.name].append(row.item_key)
    return result


__all__ = ["INTERFACES", "INTERFACE_NAMES", "Interface", "violations"]
