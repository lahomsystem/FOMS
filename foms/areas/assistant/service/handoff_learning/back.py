"""그날 밤 새로 생겼거나 이름이 바뀐 지식을, 그 이름을 글에서 말하는 옛 지식과도 이을 수 있게 옛 지식을 골라 준다.

밤 이어 붙이기(`handoff_learning.link`)는 그날 밤 배운 지식에서만 시작하므로, 옛 지식은 여기서 골라 뒤에 붙인다.
관리 화면 칸(BACK_FIELD)이 꺼져 있거나 남은 자리가 없으면 표를 읽지 않는다. 한 번에 BACK_ITEMS 개까지 붙인다.

1. 대상: 이름을 가진 유형의 지식 중 지금 판이 그날 0시(한국 시각) 뒤에 생긴 것. 첫 판이거나 앞 판과 이름이 달라야 한다.
2. 이름: 대상의 이름 중 그 대상 하나만 가리키는 것. 같은 이름을 쓰는 지식이 둘 이상이면 쓰지 않는다.
3. 옛 지식: 글에 그 이름이 있고 그 대상과 아직 이어지지 않은 지식. 그날 처음 생긴 것과 이미 고른 것은 뺀다.
4. 근거로 삼은 사람이 둘이 안 되는 옛 지식은 제안 단계에서 막히므로 붙이지 않고 back_held 로 수만 센다.

`handoff_learning.link` 가 이 파일을 부른다. 서로 불러오지 않도록 그 모듈은 host 인자로 넘겨받는다.
"""

from __future__ import annotations

import datetime
from typing import Any, Sequence

from sqlalchemy import and_, or_, select

from foms.areas.assistant.service.handoff.learn_settings import BACK_FIELD
from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.ai_gates import PASS, evidence_gate
from foms.services.brain.constants import BRAND_COMMON, IDENTITY_TYPES, SCOPE_ALL, STATUS_ACTIVE
from foms.services.brain.labels import mention_labels, norm
from foms.services.brain.store import in_force, is_current, object_version

__all__ = ["BACK_ITEMS", "BRANDS", "extend", "targets"]
BACK_ITEMS = 10

#: 대상 · 옛 지식 브랜드(하우드 멈춤 — D317, 있는 밤 배우기 범위 그대로).
BRANDS: tuple[str, ...] = ("LAHOM", BRAND_COMMON)  # noqa: FOMS1 — 상담 표에 저장된 브랜드 코드다


def _alive(today: datetime.date) -> list[Any]:
    """지금 판 · 반영 · 기간 안 · 모두가 보는 · 기본 브랜드 · 공통."""
    return [is_current(BrainObject), BrainObject.status == STATUS_ACTIVE, in_force(BrainObject, today),
            BrainObject.visibility == SCOPE_ALL, BrainObject.brand.in_(BRANDS)]


def targets(session: Any, start: datetime.datetime, today: datetime.date) -> list[Any]:
    """대상(모듈 설명 1) — 지금 판이 ``start`` 뒤에 생겼고 첫 판이거나 앞 판과 이름표가 다른 정체 지식."""
    rows = session.scalars(select(BrainObject).where(*_alive(today), BrainObject.item_type.in_(IDENTITY_TYPES),
                                                     BrainObject.recorded_at >= start).order_by(BrainObject.item_key))
    out = []
    for row in rows:
        before = object_version(session, row.item_key, row.version - 1) if row.version > 1 else None
        if before is None or mention_labels(before) != mention_labels(row):
            out.append(row)
    return out


def _olds(session: Any, names: dict[str, str], start: datetime.datetime, today: datetime.date, types: Sequence[str],
          taken: set[str]) -> list[Any]:
    """옛 지식(모듈 설명 3) — 새 것부터. 글이 대상 이름을 말하고 그 대상과 지금 연결이 없는 것만."""
    rows = session.scalars(select(BrainObject).where(*_alive(today), BrainObject.item_type.in_(tuple(types)))
                           .order_by(BrainObject.recorded_at.desc(), BrainObject.item_key)).all()
    named: dict[str, set[str]] = {}
    for row in rows:
        if row.item_key in taken or (row.version == 1 and row.recorded_at >= start):  # 그 밤 몫 · 오늘 처음 생긴 것은 뺀다
            continue
        plain = norm(row.text)
        found = {target for label, target in names.items() if label in plain and target != row.item_key}
        if found:
            named[row.item_key] = found
    if not named:
        return []
    ends = sorted(set(names.values()))
    tied = set(session.execute(select(BrainLink.from_key, BrainLink.to_key).where(is_current(BrainLink), or_(
        and_(BrainLink.from_key.in_(sorted(named)), BrainLink.to_key.in_(ends)),
        and_(BrainLink.from_key.in_(ends), BrainLink.to_key.in_(sorted(named)))))).all())
    return [row for row in rows if row.item_key in named
            and any((row.item_key, t) not in tied and (t, row.item_key) not in tied for t in named[row.item_key])]


def extend(session: Any, day: str, picked: Sequence[Any], *, cfg: Any, sent: frozenset[str],
           host: Any) -> tuple[list[Any], dict[str, int]]:
    """그 밤 이을 지식(``picked``) 뒤에 옛 지식을 붙인다 — (새 목록, ``{"back", "back_held"}``). 스위치가 꺼져 있으면 그대로(표를
    읽지 않는다). ``host`` 는 밤 이어 붙이기 모듈(이름 기준 ``label_owners`` · 보낸 판 표지 ``_mark`` · 근거 ``source_evidence`` ·
    상한 ``MAX_ITEMS`` · 시작 유형 ``SOURCE_TYPES`` · 그 밤 0시 ``_day_start``)."""
    counts = {"back": 0, "back_held": 0}
    room = min(BACK_ITEMS, host.MAX_ITEMS - len(picked))
    if cfg.get(BACK_FIELD) is not True or room <= 0:
        return list(picked), counts
    start, today = host._day_start(day), datetime.date.fromisoformat(day)  # noqa: SLF001 — 같은 밤 표지 · 0시
    found = targets(session, start, today)
    owners = host.label_owners(session, today) if found else {}
    names = {label: row.item_key for row in found for label in mention_labels(row) if owners.get(label) == {row.item_key}}
    olds = [row for row in _olds(session, names, start, today, host.SOURCE_TYPES, {r.item_key for r in picked})
            if host._mark(row) not in sent] if names else []  # noqa: SLF001 — 같은 구역이 함께 쓰는 안쪽 함수다
    evidence = host.source_evidence(session, olds) if olds else {}
    ready = [row for row in olds if evidence_gate(evidence.get(row.item_key, [])) == PASS]
    counts.update(back=len(ready[:room]), back_held=len(olds) - len(ready))
    return [*picked, *ready[:room]], counts
