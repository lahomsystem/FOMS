"""물건 찾기를 넓혀 공정 단계 · 제약 · 상황도 따라간다(DB 읽기만).

'공정 단계 · 제약 · 상황도 따라가기' 칸이 켜진 때에만 onto.wide.onto_lines 가 follow_items 를 부른다.

- 찾기: 제품 · 옵션에 공정 단계 · 상황을 더해 이름으로 찾는다. 이어진 다른 쪽 항목도 보기 조건을 지나야 한다.
- 공정 단계: 그 단계로 오는 at_step 지식. 제품 · 옵션: 지금 걸린 규칙에 requires(꼭 같이)와
  excludes(같이 못 함) 상대를 더한다.
- 상황: 나가는 applies_to 제품 · 옵션, at_step 공정 단계, 들어오는 answers 기준 답.
- 줄은 쓰인 횟수 많은 순으로 물건마다 MAX_RULES 까지다. 금액 · 키는 싣지 않는다.
- 제약 넘김: 이름으로 찾은 두 물건이 excludes 로 이어지면(clashes) 답을 '안 된다'고 단정하지 않고 사람에게 넘긴다.
  거절이나 뚜렷한 까닭의 넘김은 그대로 둔다.
- HANDOFF_CONSTRAINT 는 코드만 쓰는 까닭이라 두뇌 출력 enum 에 넣지 않는다(넣으면 칸을 꺼도 요청이 바뀐다).
"""

from __future__ import annotations

import dataclasses
import datetime
from typing import Any, Iterable, Sequence

from sqlalchemy import select

from foms.areas.assistant.service.ai.prompt import HANDOFF_UNSURE
from foms.areas.assistant.service.onto.find import (
    ITEM_TYPES,
    MAX_RULES,
    OntoHit,
    OntoRule,
    doc_id_of,
    hits_from,
    named_in,
    visible,
)
from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.constants import ALLOWED_LINKS
from foms.services.brain.labels import pref_of
from foms.services.brain.store import is_current
from foms.services.brain.usage import usage_total

__all__ = ["FOLLOW_TYPES", "HANDOFF_CONSTRAINT", "ROLE_EXCLUDES", "ROLE_REQUIRES", "ROLE_TO", "STEP_SOURCES",
           "clashes", "constraint_handoff", "follow_items"]
STEP, SITUATION = "process_step", "situation"
FOLLOW_TYPES: tuple[str, ...] = (STEP, SITUATION)

#: 공정 단계로 오는 ``at_step`` 의 시작 유형(허용 짝 그대로 — 정책 · 사실 · 제작 조건 · 기준 답 · 상황).
STEP_SOURCES: tuple[str, ...] = tuple(sorted(ALLOWED_LINKS["at_step"][0]))
ROLE_REQUIRES, ROLE_EXCLUDES, ROLE_TO = "requires", "excludes", "to"

#: 코드만 쓰는 넘김 까닭(두뇌 출력 enum 밖) — 메모 말은 :data:`handoff.memo.HANDOFF_TEXTS`.
HANDOFF_CONSTRAINT = "constraint"

#: 제약 넘김이 덮어쓰는 두뇌 넘김 까닭 — 모름 · 그 밖만(불만 · 할인 · 일정 같은 뚜렷한 까닭은 그대로 둔다).
_VAGUE_REASONS: frozenset[str] = frozenset({HANDOFF_UNSURE, "other"})


def _linked(session: Any, kind: str, ends: Sequence[str], *, near: Any, far: Any, types: Iterable[str], brand: str,
            day: datetime.date, role: str = "") -> list[tuple[str, OntoRule]]:
    """``near`` 끝이 ``ends`` 안인 지금 링크의 다른 쪽(``far``) 항목 — (가까운 끝, 줄) 목록, 쓰인 횟수 많은 순. ``role`` 이 있으면
    (꼭 같이 · 같이 못 함 · 상황이 걸린 곳) 대표 이름 · 지식 id 없음, 없으면(걸린 지식) 지금 길처럼 이름 · 지식 id.

    다른 쪽도 보기 조건(:func:`onto.find.visible`)을 지나야 한다 — 은퇴 · 좁은 범위 · 다른 브랜드 끝은 잇지 않는다."""
    if not ends:
        return []
    used = usage_total(BrainObject).label("usage")  # 판 줄 옛 값 + 따로 센 합(같은 select 안 상관 부분 질의)
    rows = session.execute(
        select(near, BrainObject.item_key, BrainObject.item_type, BrainObject.name, BrainObject.payload,
               used)
        .join(BrainObject, BrainObject.item_key == far)
        .where(is_current(BrainLink), BrainLink.kind == kind, near.in_(list(ends)),
               BrainObject.item_type.in_(list(types)), *visible(BrainObject, brand, day))
        .order_by(used.desc(), BrainObject.item_key)).all()
    return [(end, OntoRule(key, "" if role else doc_id_of(payload), item_type, pref_of(name, payload) if role else name,
                           int(usage or 0), role))
            for end, key, item_type, name, payload, usage in rows]


def _ties(session: Any, keys: Sequence[str], brand: str, day: datetime.date) -> tuple[dict, dict]:
    """제품 · 옵션 키마다 (꼭 같이 · 같이 못 함 줄, 같이 못 함 다른 쪽 키 전부 — 상한 없음)."""
    ends = (*ITEM_TYPES, "spec", "build_rule")
    lines: dict[str, list[OntoRule]] = {key: [] for key in keys}
    banned: dict[str, set[str]] = {key: set() for key in keys}
    common = {"types": ends, "brand": brand, "day": day}
    for end, rule in _linked(session, "requires", keys, near=BrainLink.from_key, far=BrainLink.to_key,
                             role=ROLE_REQUIRES, **common):
        lines[end].append(rule)
    out_ex = _linked(session, "excludes", keys, near=BrainLink.from_key, far=BrainLink.to_key, role=ROLE_EXCLUDES,
                     **common)
    in_ex = _linked(session, "excludes", keys, near=BrainLink.to_key, far=BrainLink.from_key, role=ROLE_EXCLUDES,
                    **common)
    for end, rule in sorted((*out_ex, *in_ex), key=lambda pair: (-pair[1].usage, pair[1].key)):
        if rule.key not in banned[end]:  # 양쪽으로 둘 다 이어져 있어도 한 줄
            banned[end].add(rule.key)
            lines[end].append(rule)
    return lines, banned


def _top(rules: Iterable[OntoRule]) -> tuple[OntoRule, ...]:
    """줄을 쓰인 횟수 많은 순으로 상한 :data:`onto.find.MAX_RULES` 까지(같으면 들어온 차례)."""
    ordered = sorted(enumerate(rules), key=lambda pair: (-pair[1].usage, pair[0]))
    return tuple(rule for _i, rule in ordered[:MAX_RULES])


def follow_items(session: Any, texts: Sequence[str], *, brand: str, day: datetime.date,
                 extra: Iterable[str] = ()) -> list[OntoHit]:
    """손님 원문(+ 확인된 주문 품목 이름) → 찾은 제품 · 옵션 · 공정 단계 · 상황과 그 줄(모듈 설명). 없으면 빈 목록."""
    rows, keys = named_in(session, texts, extra, (*ITEM_TYPES, *FOLLOW_TYPES), brand=brand, day=day)
    if not keys:
        return []
    kinds = {key: item_type for key, _n, _p, item_type in rows}
    by_key = {key: (name, payload) for key, name, payload, _t in rows}
    things = [key for key in keys if kinds[key] in ITEM_TYPES]
    steps = [key for key in keys if kinds[key] == STEP]
    places = [key for key in keys if kinds[key] == SITUATION]
    base = {hit.key: hit for hit in hits_from(session, rows, things, brand, day)}
    ties, banned = _ties(session, things, brand, day)
    extra_rules: dict[str, list[OntoRule]] = {key: [] for key in (*steps, *places)}
    common = {"brand": brand, "day": day}
    for end, rule in _linked(session, "at_step", steps, near=BrainLink.to_key, far=BrainLink.from_key,
                             types=STEP_SOURCES, **common):
        extra_rules[end].append(rule)
    for kind, types in (("applies_to", ITEM_TYPES), ("at_step", (STEP,))):
        for end, rule in _linked(session, kind, places, near=BrainLink.from_key, far=BrainLink.to_key, types=types,
                                 role=ROLE_TO, **common):
            extra_rules[end].append(rule)
    for end, rule in _linked(session, "answers", places, near=BrainLink.to_key, far=BrainLink.from_key,
                             types=("template",), **common):
        extra_rules[end].append(rule)
    out: list[OntoHit] = []
    for key in keys:
        if key in base:
            hit = base[key]
            lines = _top((*hit.rules, *ties[key]))
            out.append(dataclasses.replace(hit, rules=lines, clash_keys=frozenset(banned[key])))
        else:
            name, payload = by_key[key]
            lines = _top(extra_rules[key])
            out.append(OntoHit(key, kinds[key], pref_of(name, payload), {}, lines))
    return out


def clashes(hits: Sequence[Any]) -> bool:
    """이름표로 찾은 제품 · 옵션 둘이 '같이 못 함'으로 이어져 있나(뜻으로 찾은 물건은 손님이 고른 것이 아니라 뺀다)."""
    chosen = {hit.key for hit in hits if hit.item_type in ITEM_TYPES and not getattr(hit, "by_meaning", False)}
    return any(chosen & set(getattr(hit, "clash_keys", ())) for hit in hits if hit.key in chosen)


def constraint_handoff(result: Any) -> Any:
    """같이 못 함 조합 차례의 두뇌 답 → 넘김 까닭 :data:`HANDOFF_CONSTRAINT`(초안은 놓지 않는다 — 넘김 길). 거절 · 뚜렷한
    까닭의 넘김은 그대로."""
    if result.refused or (result.handoff and result.handoff_reason not in _VAGUE_REASONS):
        return result
    return dataclasses.replace(result, handoff=True, handoff_reason=HANDOFF_CONSTRAINT)
