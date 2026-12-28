"""'배운 지식 · 사장님 결정 · 더 자세한 규칙도 따라가기' — 걸린 물건 칸이 읽는 연결을 넓힌다(DB 읽기만).

설계서 2026-12-05-draft-reads-links(사장님 12-05 '이대로 만들고 운영까지' — 새 관리 칸 처음 끔 :data:`.onto_settings
.ONTO_WIDE_FIELD`). '물건 찾아 따라가기'가 켜지고 이 칸도 켜진 차례만 :func:`onto_lines` 가 :func:`widen` 을 부른다. **끄면 이
모듈의 넓힘은 돌지 않는다** — 두뇌 재료는 글자까지 지금 그대로(시험이 강제).

- **가. 걸린 지식 넓힘**: 제품 · 옵션으로 오는 ``applies_to`` 를 정책 · 가격 규칙 · 규격에 더해 사실 · 제작 조건 · 상황
  (:data:`WIDE_SOURCES` — 밤 배우기가 붙인 '배운 지식 → 제품' 연결)까지 읽는다.
- **다. 옵션 묶음**: 찾은 물건이 ``broader`` 로 가리키는 넓은 항목(한 걸음)에 걸린 지식도 그 물건에 걸린 것으로 본다.
- **나. 한 걸음 더**: 고른 걸린 지식마다(제품 · 옵션뿐 아니라 공정 단계 · 상황에 걸린 지식도) 그 지식이 따르는 사장님 결정
  (``decided_by`` 나가는 쪽)과 그 지식을 더 자세히 푼 지식(``refines`` 들어오는 쪽)을 지식 id · 이름으로 붙인다. 보기 범위가
  관리자뿐인 사장님 결정은 싣지 않는다(보기 조건 그대로 — 12-05 운영에서 31개 가운데 27개가 그렇다).
- **상한**: 물건당 걸린 줄 :data:`.onto_find.MAX_RULES`(쓰인 횟수 많은 순 — 배운 지식은 새것이라 쓰인 횟수가 적으므로
  :data:`KEEP_WIDE` 줄은 넓힘 유형 몫으로 먼저 잡는다 · 꼭 같이 · 같이 못 함 줄은 빼지 않는다) + 한 걸음 더 줄을 합쳐
  :data:`WIDE_RULES`. 금액 · 키 · 지식 글은 싣지 않는다.
- 보기 조건(지금 판 · 반영 · 보기 범위 모두 · 그 브랜드와 공통 · 유효 기간 안)은 :func:`.onto_find.visible` 그대로다.
- **상담 전체 공통**(설계서 2026-12-09-brain-common-situation-group — 사장님 12-09 "상황에 맞게 파악해 대응해"): 이름표로 찾은 물건과
  따로, '상담 전체 공통' 묶음 상황 아래 상황과 기준 답을 칸 맨 앞에 늘 싣는다(:mod:`.onto_common`). 묶음이 없으면 이 줄은 비어
  칸이 지금 그대로다. 걸린 물건 칸은 이 줄이 차지한 글자를 뺀 나머지 안에서 자른다.

:func:`onto_lines` 는 운영 초안 바퀴(:mod:`.drafting_pass`)와 'AI 시험'(:mod:`foms.services.ai_staff.evals_run`)이 같이 부르는 한
곳이다 — 시험이 운영과 같은 칸을 받아야 연결의 효과를 잴 수 있다(설계서 2.1).
"""

from __future__ import annotations

import dataclasses
import datetime
from typing import Any, Iterable, Sequence

from foms.persistence.brain.models import BrainLink
from foms.services.cs_agent.onto_block import onto_block
from foms.services.cs_agent.onto_common import common_block
from foms.services.cs_agent.onto_find import ITEM_TYPES, MAX_RULES, RULE_TYPES, OntoHit, OntoRule, find_items
from foms.services.cs_agent.onto_follow import _linked, clashes, follow_items
from foms.services.cs_agent.onto_meaning import find_by_meaning
from foms.services.cs_agent.onto_settings import onto_follow_on, onto_graph_on, onto_meaning_on, onto_wide_on

__all__ = ["KEEP_WIDE", "ROLE_DECIDED", "ROLE_DETAIL", "WIDE_RULES", "WIDE_SOURCES", "onto_lines", "widen"]

#: 넓힘이 더 읽는 ``applies_to`` 시작 유형(지금 길 :data:`.onto_find.RULE_TYPES` 밖).
WIDE_SOURCES: tuple[str, ...] = ("fact", "build_rule", "situation")
ROLE_DECIDED, ROLE_DETAIL = "decided_by", "refines"
#: 물건당 줄 상한(걸린 줄 + 한 걸음 더 줄) · 걸린 줄 가운데 넓힘 유형 몫으로 먼저 잡는 수.
WIDE_RULES, KEEP_WIDE = 8, 2
_DETAIL_SOURCES: tuple[str, ...] = ("fact", "policy")


def _by_end(pairs: Iterable[tuple[str, OntoRule]]) -> dict[str, list[OntoRule]]:
    out: dict[str, list[OntoRule]] = {}
    for end, rule in pairs:
        out.setdefault(end, []).append(rule)
    return out


def _pick(rules: Sequence[OntoRule]) -> list[OntoRule]:
    """걸린 줄 고르기 — 꼭 같이 · 같이 못 함 줄(사람이 볼 제작 조건)과 넓힘 유형 :data:`KEEP_WIDE` 줄을 먼저 잡고 나머지를 쓰인
    횟수 많은 순으로, 상한 :data:`.onto_find.MAX_RULES`. 같은 지식 · 같은 갈래는 한 줄."""
    seen: set[tuple[str, str]] = set()
    unique = [rule for rule in rules if (rule.key, rule.role) not in seen and not seen.add((rule.key, rule.role))]
    ordered = [rule for _i, rule in sorted(enumerate(unique), key=lambda pair: (-pair[1].usage, pair[0]))]
    kept = [rule for rule in ordered if rule.role][:MAX_RULES]
    kept += [rule for rule in ordered if rule.item_type in WIDE_SOURCES and not rule.role][:KEEP_WIDE]
    rest = [rule for rule in ordered if rule not in kept][:max(0, MAX_RULES - len(kept))]
    return [rule for rule in ordered if rule in kept or rule in rest]


def widen(session: Any, hits: Sequence[OntoHit], *, brand: str, day: datetime.date) -> list[OntoHit]:
    """찾은 물건들 → 넓힌 줄을 단 물건들(모듈 설명 가 · 나 · 다)."""
    things = [hit.key for hit in hits if hit.item_type in ITEM_TYPES]
    common = {"brand": brand, "day": day}
    parents = _by_end(_linked(session, "broader", things, near=BrainLink.from_key, far=BrainLink.to_key,
                              types=ITEM_TYPES, **common))
    ends = list(dict.fromkeys([*things, *(rule.key for rules in parents.values() for rule in rules)]))
    applied = _by_end(_linked(session, "applies_to", ends, near=BrainLink.to_key, far=BrainLink.from_key,
                              types=(*RULE_TYPES, *WIDE_SOURCES), **common))
    picked: dict[str, list[OntoRule]] = {}
    for hit in hits:
        if hit.item_type not in ITEM_TYPES:
            picked[hit.key] = list(hit.rules)  # 공정 단계 · 상황 — 줄은 그대로, 한 걸음 더만 붙인다
            continue
        above = [rule for parent in parents.get(hit.key, ()) for rule in applied.get(parent.key, ())]
        picked[hit.key] = _pick([*hit.rules, *applied.get(hit.key, ()), *above])
    sources = list(dict.fromkeys(rule.key for rules in picked.values() for rule in rules if not rule.role))
    decided = _by_end(_linked(session, "decided_by", sources, near=BrainLink.from_key, far=BrainLink.to_key,
                              types=("owner_decision",), **common))
    detail = _by_end(_linked(session, "refines", sources, near=BrainLink.to_key, far=BrainLink.from_key,
                             types=_DETAIL_SOURCES, **common))
    out: list[OntoHit] = []
    for hit in hits:
        lines: list[OntoRule] = []
        shown = {rule.key for rule in picked[hit.key]}
        for rule in picked[hit.key]:
            lines.append(rule)
            more = [] if rule.role else [
                *(dataclasses.replace(extra, role=ROLE_DECIDED) for extra in decided.get(rule.key, ())),
                *(dataclasses.replace(extra, role=ROLE_DETAIL) for extra in detail.get(rule.key, ()))]
            for extra in more:
                if extra.key not in shown:
                    shown.add(extra.key)
                    lines.append(extra)
        while len(lines) > WIDE_RULES:  # 넘치면 한 걸음 더 줄을 뒤에서부터 뺀다(걸린 줄은 남긴다)
            last = max((i for i, rule in enumerate(lines) if rule.role in (ROLE_DECIDED, ROLE_DETAIL)), default=None)
            lines.pop(len(lines) - 1 if last is None else last)
        out.append(dataclasses.replace(hit, rules=tuple(lines)))
    return out


def onto_lines(session: Any, cfg: Any, texts: Sequence[str], *, brand: str, day: datetime.date,
               now: datetime.datetime, extra: Iterable[str] = (), customer_names: Sequence[str] = (),
               staff_names: Sequence[str] = ()) -> tuple[tuple[str, ...], bool]:
    """손님 글(+ 확인된 주문 품목 이름) → (걸린 물건 칸 줄, 손님이 고른 조합이 '같이 못 함'인가). 관리 칸을 그대로 따른다 —
    '물건 찾아 따라가기' 끔이면 빈 칸, '공정 단계 · 제약 · 상황도' 켬이면 넓혀 찾고, 이름표로 제품 · 옵션을 못 찾으면 '뜻으로도
    물건 찾기'(켬일 때), 이 모듈의 넓힘은 :data:`.onto_settings.ONTO_WIDE_FIELD` 가 켜졌을 때만."""
    if not onto_graph_on(cfg):
        return (), False
    follow, wide = onto_follow_on(cfg), onto_wide_on(cfg)
    hits = (follow_items if follow else find_items)(session, texts, brand=brand, day=day, extra=extra)
    clash = follow and clashes(hits)
    if not any(hit.item_type in ITEM_TYPES for hit in hits) and onto_meaning_on(cfg):  # 이름표로 제품 · 옵션을 못 찾으면
        hits = [*hits, *find_by_meaning(session, texts, brand=brand, day=day, now=now,  # 뜻으로(D197 ②)
                                        customer_names=customer_names, staff_names=staff_names)]
    common, shown = common_block(session, brand=brand, day=day)  # 묶음이 없으면 빈 줄 — 아래는 지금 그대로
    hits = [hit for hit in hits if hit.key not in shown]  # 공통 칸에 실린 상황은 걸린 물건 칸에서 또 싣지 않는다
    if wide:
        hits = widen(session, hits, brand=brand, day=day)
    reserve = sum(len(line) + 1 for line in common)
    return (*common, *onto_block(hits, follow=follow, wide=wide, reserve=reserve)), clash
