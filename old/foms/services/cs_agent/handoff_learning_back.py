"""밤 뒷길 — 그 밤 새로 생기거나 이름표가 바뀐(합친) 지식을, 그 이름을 글에 말하는 **옛 지식**에도 잇는다(설계 글
``docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`` 4절 단계 4). 패널 '새로 생기거나 합친 지식을 옛 지식에도 잇기'
(:data:`.handoff_learn_settings.BACK_FIELD`)가 켜져 있을 때만 돈다(처음 끔 — 끄면 표도 읽지 않는다).

밤 이어 붙이기(:mod:`.handoff_learning_link`)는 그 밤 새로 배운 지식만 시작으로 본다. 그래서 나중에 대상 지식이 생기거나 이름표가
바뀌거나 합쳐져도 그 이름을 말하는 옛 지식을 다시 잇는 길이 없었다. 여기서 옛 지식을 골라 같은 부르기에 얹는다 — 그 밤 새로 배운
지식이 먼저, 남는 자리만, 한 번에 :data:`BACK_ITEMS` 개까지. 그 뒤 길(글자 맞춤 + AI → 거르기 → 7.2 조건 다섯)은 그대로다.

1. **대상** — 지금 판 · 반영 · 기간 안 · 모두가 보는 정체 유형 지식 가운데 지금 판이 그 밤 0시(한국) 뒤에 생겼고, 첫 판이거나 앞
   판과 이름표(이름 · 한글 이름 · 다른 이름)가 다른 것. 합치기 남길 지식(다른 이름이 더해짐)이 여기 든다.
2. **이름** — 그 대상의 이름표 가운데 띄어쓰기 뺀 3자 이상이고 가리키는 지식이 그 대상 하나뿐인 것.
3. **옛 지식** — 지금 판 · 반영 · 기간 안 · 모두가 보는 사실 · 정책 · 상황 · 제작 조건 가운데 오늘 처음 생긴 것이 아니고, 글에 그
   이름이 있고, 대상과 지금 연결이 없는 것(만든 이는 가리지 않는다). 대상 · 옛 지식 모두 라홈 · 공통만(하우드 멈춤 — D317).
4. **사람 근거 둘이 없는 옛 지식**(사람 · 옮기기가 만든 판)은 에이전트 제안의 근거 관문에 막히니 보내지 않고 수만 센다(``back_held``
   — 사장님 ⑥ 카드로 올리는 일은 합치기가 끝난 뒤, 12절 Q5).

밤 이어 붙이기 모듈이 이 모듈을 부르므로 여기서 불러오지 않고 넘겨받는다(``host`` — 이름 기준 · 보낸 판 표지 · 근거 · 상한이 한 벌).
숫자만 돌려준다(글 · 키 없음).
"""

from __future__ import annotations

import datetime
from typing import Any, Sequence

from sqlalchemy import and_, or_, select

from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.ai_gates import PASS, evidence_gate
from foms.services.brain.constants import BRAND_COMMON, IDENTITY_TYPES, SCOPE_ALL, STATUS_ACTIVE
from foms.services.brain.labels import mention_labels, norm
from foms.services.brain.store import in_force, is_current, object_version
from foms.services.cs_agent.handoff_learn_settings import BACK_FIELD

__all__ = ["BACK_ITEMS", "BRANDS", "extend", "targets"]

BACK_ITEMS = 10
#: 대상 · 옛 지식 브랜드(하우드 멈춤 — D317, 있는 밤 배우기 범위 그대로).
BRANDS: tuple[str, ...] = ("LAHOM", BRAND_COMMON)


def _alive(today: datetime.date) -> list[Any]:
    """지금 판 · 반영 · 기간 안 · 모두가 보는 · 라홈 · 공통."""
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
            if host._mark(row) not in sent] if names else []  # noqa: SLF001
    evidence = host.source_evidence(session, olds) if olds else {}
    ready = [row for row in olds if evidence_gate(evidence.get(row.item_key, [])) == PASS]
    counts.update(back=len(ready[:room]), back_held=len(olds) - len(ready))
    return [*picked, *ready[:room]], counts
