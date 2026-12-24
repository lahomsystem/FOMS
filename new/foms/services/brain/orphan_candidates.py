"""외톨이 지식(살아 있는데 지금 유효한 연결이 하나도 없는 항목)마다 이을 후보를 뽑는다 — **읽기 전용**(쓰기 0).

후보는 세 갈래다.

1. 글자 맞춤 — 그 지식의 이름 · 글 안에 다른 지식의 이름 · ``payload.aliases`` 가 나오는 것.
2. 닮은 이웃 — ``brain_embeddings``(``brain_item``)가 있으면 코사인으로 가까운 다섯.
3. 허용 종류 — 두 끝 유형으로 :data:`ALLOWED_LINKS` · :data:`NARROW_ENDS` · :data:`SAME_TYPE_KINDS` 가 허용하는 연결 종류와
   방향(``out`` = 외톨이가 시작, ``in`` = 외톨이가 끝). 하나도 없으면 ``no_allowed`` 로 표시한다(새 잇는 길을 만들 재료).

외톨이 판정은 밤 장치(:mod:`foms.services.cs_agent.handoff_learning_orphans`)와 같다 — 지식 · 연결 모두 지금 판이고 오늘 기준
유효 기간 안. 후보는 그 외톨이와 같은 브랜드 또는 공통만 낸다(상담 AI 는 다른 브랜드 지식을 보지 않는다). 보기 범위가 admin 인
사장님 결정 카드는 후보에서 뺀다.

성능: 항목 · 연결 · 벡터를 한 번에 읽어 메모리에서 계산한다(:func:`load_context`). 외톨이마다 질의하지 않는다.
"""

from __future__ import annotations

import datetime
import json
import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from sqlalchemy import inspect, select

from foms.persistence.brain.models import BrainLink, BrainObject
from foms.persistence.brain.vectors import brain_embeddings
from foms.services.brain.constants import ALLOWED_LINKS, BRAND_COMMON, SCOPE_ADMIN, STATUS_ACTIVE, link_allowed
from foms.services.brain.store import in_force, is_current, kst_day
from foms.services.datetime_kst import now_utc_naive

NEIGHBOURS = 5
MIN_TERM_LEN = 2
SOURCE = "brain_item"


@dataclass
class Context:
    """한 번에 읽은 재료 — 지금 판 항목 · 지금 유효한 연결 끝 키 · 벡터."""

    objects: dict[str, Any] = field(default_factory=dict)  # 키 → BrainObject 줄(지금 판 · active)
    linked: set[str] = field(default_factory=set)
    vectors: dict[str, list[float]] = field(default_factory=dict)
    terms: list[tuple[str, str]] = field(default_factory=list)  # (찾을 말, 항목 키)


def _aliases(payload: Any) -> list[str]:
    """``payload.aliases`` 의 글자 목록(없거나 꼴이 다르면 빈 목록)."""
    raw = payload.get("aliases") if isinstance(payload, Mapping) else None
    return [a.strip() for a in raw if isinstance(a, str)] if isinstance(raw, (list, tuple)) else []


def _load_vectors(session: Any) -> dict[str, list[float]]:
    """``brain_item`` 벡터(가장 줄이 많은 모델 하나). 표가 없으면 빈 값."""
    if not inspect(session.get_bind()).has_table(brain_embeddings.name):
        return {}
    cols = brain_embeddings.c
    rows = session.execute(select(cols.source_key, cols.model, cols.embedding).where(cols.source_kind == SOURCE)).all()
    by_model: dict[str, dict[str, list[float]]] = {}
    for key, model, vec in rows:
        by_model.setdefault(model, {})[key] = vec
    return max(by_model.values(), key=len) if by_model else {}


def load_context(session: Any, today: Optional[datetime.date] = None) -> Context:
    """지금 판 항목 · 지금 유효한 연결 · 벡터를 질의 몇 번으로 읽는다(``today`` 기본 오늘 KST)."""
    today = today or kst_day(now_utc_naive())
    ctx = Context()
    for row in session.execute(select(BrainObject).where(is_current(BrainObject), BrainObject.status == STATUS_ACTIVE,
                                                         in_force(BrainObject, today))).scalars():
        ctx.objects[row.item_key] = row
    links = select(BrainLink.from_key, BrainLink.to_key).where(is_current(BrainLink), in_force(BrainLink, today))
    for a, b in session.execute(links).all():
        ctx.linked.update((a, b))
    ctx.vectors = _load_vectors(session)
    for key, row in ctx.objects.items():
        for term in {row.name or "", *_aliases(row.payload)}:
            if len(term.strip()) >= MIN_TERM_LEN:
                ctx.terms.append((term.strip(), key))
    return ctx


def orphans(session: Any, ctx: Optional[Context] = None) -> list[str]:
    """살아 있는데(active · 지금 판) 지금 유효한 연결 어느 쪽에도 안 나오는 항목 키(정렬)."""
    ctx = ctx or load_context(session)
    return sorted(key for key in ctx.objects if key not in ctx.linked)


def allowed_kinds(from_type: str, to_type: str) -> list[dict[str, str]]:
    """두 끝 유형 사이에 허용된 연결 종류 — (외톨이 ``a`` · 상대 ``b``) 기준 ``out``(a→b) · ``in``(b→a)."""
    found = []
    for kind in ALLOWED_LINKS:
        if link_allowed(from_type, kind, to_type):
            found.append({"kind": kind, "direction": "out"})
        if link_allowed(to_type, kind, from_type):
            found.append({"kind": kind, "direction": "in"})
    return found


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def _text_matches(ctx: Context, key: str) -> dict[str, list[str]]:
    """그 항목 이름 · 글 안에 나오는 다른 항목의 말 — 상대 키 → 맞은 말."""
    me = ctx.objects[key]
    haystack = f"{me.name or ''}\n{me.text or ''}"
    hits: dict[str, list[str]] = {}
    for term, other in ctx.terms:
        if other != key and term in haystack and term not in hits.setdefault(other, []):
            hits[other].append(term)
    return hits


def _neighbours(ctx: Context, key: str) -> list[tuple[str, float]]:
    """벡터가 가까운 이웃 다섯(자기 제외 · 살아 있는 항목만)."""
    mine = ctx.vectors.get(key)
    if not mine:
        return []
    scored = [(other, _cosine(mine, vec)) for other, vec in ctx.vectors.items() if other != key and other in ctx.objects]
    return sorted(scored, key=lambda pair: -pair[1])[:NEIGHBOURS]


def _offerable(me: Any, other: Any) -> bool:
    """후보로 낼 수 있나 — 같은 브랜드 또는 공통이고, 보기 범위가 admin(사장님 결정 카드)이 아님."""
    return other.brand in (me.brand, BRAND_COMMON) and other.visibility != SCOPE_ADMIN


def candidates(session: Any, key: str, ctx: Optional[Context] = None) -> list[dict[str, Any]]:
    """그 항목에 이을 후보 목록 — 글자 맞춤 · 닮은 이웃을 상대 키로 합친다(``via`` 에 갈래)."""
    ctx = ctx or load_context(session)
    if key not in ctx.objects:
        return []
    me = ctx.objects[key]
    merged: dict[str, dict[str, Any]] = {}
    for other, terms in _text_matches(ctx, key).items():
        if not _offerable(me, ctx.objects[other]):
            continue
        merged[other] = {"via": ["text"], "matched": terms, "similarity": None}
    for other, score in _neighbours(ctx, key):
        if not _offerable(me, ctx.objects[other]):
            continue
        entry = merged.setdefault(other, {"via": [], "matched": [], "similarity": None})
        entry["via"].append("embedding")
        entry["similarity"] = round(score, 4)
    out = []
    for other, entry in merged.items():
        target = ctx.objects[other]
        allowed = allowed_kinds(me.item_type, target.item_type)
        out.append({"key": other, "name": target.name, "item_type": target.item_type, **entry,
                    "allowed": allowed, "no_allowed": not allowed, "other_linked": other in ctx.linked})
    return sorted(out, key=lambda c: (-len(c["via"]), -(c["similarity"] or 0.0), c["key"]))


def report(session: Any) -> dict[str, Any]:
    """외톨이 전부와 후보 · 요약 숫자 — JSON 으로 쓸 수 있는 꼴."""
    return report_from(session, load_context(session))


def report_from(session: Any, ctx: Context) -> dict[str, Any]:
    """읽어 둔 재료(``ctx``)로만 :func:`report` 를 만든다 — 재료를 다 읽은 뒤 세션을 닫고 불러도 된다(``expunge_all`` 한 줄)."""
    items = []
    for key in orphans(session, ctx):
        me = ctx.objects[key]
        items.append({"key": key, "name": me.name, "item_type": me.item_type, "candidates": candidates(session, key, ctx)})
    with_cand = [i for i in items if i["candidates"]]
    only_no_allowed = [i for i in with_cand if all(c["no_allowed"] for c in i["candidates"])]
    summary = {"orphans": len(items), "with_candidates": len(with_cand),
               "with_allowed_candidate": len(with_cand) - len(only_no_allowed),
               "only_no_allowed": len(only_no_allowed), "no_candidates": len(items) - len(with_cand),
               "embeddings_loaded": len(ctx.vectors)}
    return {"summary": summary, "orphans": items}


def dumps(data: dict[str, Any]) -> str:
    """JSON 글(한글 그대로)."""
    return json.dumps(data, ensure_ascii=False, indent=1)
