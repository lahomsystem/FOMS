"""단계 2 '물건 찾아 따라가기'."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Iterable, Iterator, Sequence

from sqlalchemy import select

from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.constants import BRAND_COMMON, SCOPE_ALL, STATUS_ACTIVE
from foms.services.brain.labels import MIN_LABEL, aliases_of, norm, pref_of
from foms.services.brain.store import in_force, is_current, not_group
from foms.services.brain.usage import usage_total

__all__ = ["ITEM_TYPES", "MAX_ITEMS", "MAX_RULES", "OntoHit", "OntoRule", "RULE_TYPES", "find_items", "hits_for",
           "doc_id_of", "hits_from", "matches", "visible"]
ITEM_TYPES: tuple[str, ...] = ("product_line", "option")
RULE_TYPES: tuple[str, ...] = ("policy", "price_rule", "spec")
MAX_ITEMS, MAX_RULES = 8, 6


@dataclass(frozen=True)
class OntoRule:
    """물건에 걸린 규칙 하나 — 지식 문서 id(있으면) · 유형 · 대표 이름 · 쓰인 횟수 · 줄 갈래.

    ``role`` 은 빈 글(걸린 규칙 — 지금 길)이거나 :mod:`.onto_follow` 가 다는 ``requires`` · ``excludes``(꼭 같이 · 같이 못 함) ·
    ``to``(상황이 걸린 제품 · 공정 단계)다."""

    key: str
    doc_id: str
    item_type: str
    name: str
    usage: int = 0
    role: str = ""


@dataclass(frozen=True)
class OntoHit:
    """찾은 물건 하나 — 키 · 유형 · 대표 이름 · 실음 칸(속성) · 걸린 규칙 · 뜻으로 찾았나(:mod:`.onto_meaning`) · 같이 못 함
    다른 쪽 키 전부(:mod:`.onto_follow` 만 채운다 — 묶음 글에 싣지 않고 제약 넘김 판정에만 쓴다)."""

    key: str
    item_type: str
    name: str
    payload: dict
    rules: tuple[OntoRule, ...] = ()
    by_meaning: bool = False
    clash_keys: frozenset[str] = frozenset()


def visible(model: Any, brand: str, day: datetime.date) -> tuple[Any, ...]:
    """상담 에이전트가 보는 줄 — 지금 판 · 반영 · 보기 범위 모두 · 그 브랜드와 공통 · 유효 기간 안 · 묶음 아님(묶음 이름으로는 찾지
    않는다 — 설계 글 brain-cq-ruler 3단계. 상황 묶음 '상담 전체 공통'은 :mod:`.onto_common` 이 따로 늘 싣는다)."""
    return (is_current(model), model.status == STATUS_ACTIVE, model.visibility == SCOPE_ALL,
            model.brand.in_((brand, BRAND_COMMON)), in_force(model, day), not_group(model))


def _labels(name: str, payload: Any) -> list[str]:
    """그 물건을 부르는 이름표(이름 · 대표 이름 · 다른 이름 — 숨은 이름 포함, 두 글자 이상)."""
    return [label for label in dict.fromkeys([name, pref_of(name, payload), *aliases_of(payload)])
            if len(norm(label)) >= MIN_LABEL]


def _ascii_alnum(ch: str) -> bool:
    """영문 · 숫자 한 글자인가(빈 글은 아님)."""
    return bool(ch) and ch.isascii() and ch.isalnum()


def _cut_inside(body: str, start: int, end: int) -> bool:
    """이름표 끝이 영문 · 숫자인데 바로 옆도 영문 · 숫자면 더 긴 낱말 안이다('타입1' 은 '타입10' 안에서 맞지 않는다)."""
    return ((_ascii_alnum(body[start]) and start > 0 and _ascii_alnum(body[start - 1]))
            or (_ascii_alnum(body[end - 1]) and _ascii_alnum(body[end:end + 1])))


def _places(body: str, needle: str) -> Iterator[int]:
    """원문에서 이름표가 제 낱말로 나온 자리(더 긴 낱말의 일부인 자리는 뺀다)."""
    start = body.find(needle)
    while start >= 0:
        if not _cut_inside(body, start, start + len(needle)):
            yield start
        start = body.find(needle, start + 1)


def matches(rows: Iterable[tuple[str, str, Any]], texts: Sequence[str]) -> list[str]:
    """(키, 이름, 실음 칸) 줄 · 원문 → 맞은 키(긴 이름표 먼저 · 겹치면 긴 쪽 · 영문 · 숫자 경계 · 처음 맞은 순 · 상한
    :data:`MAX_ITEMS`)."""
    body = norm(" ".join(texts))
    found: list[tuple[int, int, int, str]] = []  # (-길이, 시작, 끝, 키)
    for key, name, payload in rows:
        for label in _labels(name, payload):
            size = len(norm(label))
            found.extend((-size, start, start + size, key) for start in _places(body, norm(label)))
    taken: list[tuple[int, int]] = []
    picked: dict[str, int] = {}
    for _neg, start, end, key in sorted(found):
        if any(start < b and a < end for a, b in taken):
            continue
        taken.append((start, end))
        picked.setdefault(key, start)
    return sorted(picked, key=picked.get)[:MAX_ITEMS]


def doc_id_of(payload: Any) -> str:
    """실음 칸의 지식 문서 id(없으면 빈 글)."""
    return str(payload.get("doc_id") or "") if isinstance(payload, dict) else ""


def _rules(session: Any, keys: Sequence[str], brand: str, day: datetime.date) -> dict[str, list[OntoRule]]:
    """물건 키마다 들어오는 ``applies_to`` 규칙(쓰인 횟수 많은 순 · 물건당 :data:`MAX_RULES`)."""
    used = usage_total(BrainObject).label("usage")  # 판 줄 옛 값 + 따로 센 합(같은 select 안 상관 부분 질의)
    rows = session.execute(
        select(BrainLink.to_key, BrainObject.item_key, BrainObject.item_type, BrainObject.name, BrainObject.payload,
               used)
        .join(BrainObject, BrainObject.item_key == BrainLink.from_key)
        .where(is_current(BrainLink), BrainLink.kind == "applies_to", BrainLink.to_key.in_(list(keys)),
               BrainObject.item_type.in_(RULE_TYPES), *visible(BrainObject, brand, day))
        .order_by(used.desc(), BrainObject.item_key)).all()
    out: dict[str, list[OntoRule]] = {key: [] for key in keys}
    for to_key, key, item_type, name, payload, usage in rows:
        if len(out[to_key]) < MAX_RULES:
            out[to_key].append(OntoRule(key, doc_id_of(payload), item_type, name, int(usage or 0)))
    return out


def named_in(session: Any, texts: Sequence[str], extra: Iterable[str], types: Sequence[str], *, brand: str,
             day: datetime.date) -> tuple[list[Any], list[str]]:
    """원문에 이름이 나온 물건 찾기 — (볼 수 있는 ``types`` 물건 줄 전부, 맞은 키). 글이 비었으면 DB 를 읽지 않는다."""
    words = [*texts, *extra]
    if not any(word.strip() for word in words):
        return [], []
    rows = session.execute(select(BrainObject.item_key, BrainObject.name, BrainObject.payload, BrainObject.item_type)
                           .where(BrainObject.item_type.in_(types), *visible(BrainObject, brand, day))).all()
    return rows, matches([(key, name, payload) for key, name, payload, _t in rows], words)


def find_items(session: Any, texts: Sequence[str], *, brand: str, day: datetime.date,
               extra: Iterable[str] = ()) -> list[OntoHit]:
    """손님 원문(+ 확인된 주문 품목 이름) → 찾은 물건과 걸린 규칙. 없으면 빈 목록."""
    rows, keys = named_in(session, texts, extra, ITEM_TYPES, brand=brand, day=day)
    return hits_from(session, rows, keys, brand, day) if keys else []


def hits_for(session: Any, keys: Sequence[str], *, brand: str, day: datetime.date,
             by_meaning: bool = False) -> list[OntoHit]:
    """정한 키들 → 물건과 걸린 규칙(볼 수 있는 제품 라인 · 옵션만 · 키 순서 그대로)."""
    if not keys:
        return []
    rows = session.execute(select(BrainObject.item_key, BrainObject.name, BrainObject.payload, BrainObject.item_type)
                           .where(BrainObject.item_key.in_(list(keys)), BrainObject.item_type.in_(ITEM_TYPES),
                                  *visible(BrainObject, brand, day))).all()
    found = {row[0] for row in rows}
    return hits_from(session, rows, [key for key in keys if key in found], brand, day, by_meaning=by_meaning)


def hits_from(session: Any, rows: Sequence[Any], keys: Sequence[str], brand: str, day: datetime.date, *,
          by_meaning: bool = False) -> list[OntoHit]:
    """(키, 이름, 실음 칸, 유형) 줄 · 고른 키 → :class:`OntoHit` 목록."""
    kinds = {key: item_type for key, _name, _payload, item_type in rows}
    by_key = {key: (name, payload) for key, name, payload, _t in rows}
    rules = _rules(session, keys, brand, day)
    return [OntoHit(key, kinds[key], pref_of(by_key[key][0], by_key[key][1]),
                    dict(by_key[key][1] or {}) if isinstance(by_key[key][1], dict) else {}, tuple(rules[key]),
                    by_meaning=by_meaning)
            for key in keys]
