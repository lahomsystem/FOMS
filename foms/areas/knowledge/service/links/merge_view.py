"""승인 대기 합치기 카드 재료 — 읽기만."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy import select

from foms.areas.knowledge.service.inbox.inbox_bins import ref_label
from foms.areas.knowledge.service.items.constants import BUNDLE_ACTIONS, MERGE_ACTION, OP_UPDATE, external_type
from foms.areas.knowledge.service.items.display import LINK_DISPLAY
from foms.areas.knowledge.service.items.labels import pref_of
from foms.areas.knowledge.service.items.scope import Viewer
from foms.areas.knowledge.service.items.store import current_object, is_current, kst_day
from foms.areas.knowledge.service.links.bundle_view import bundle_bits, bundle_items
from foms.areas.knowledge.service.links.merge_plan import (
    DROP,
    MERGE_REF,
    MOVE,
    STAY,
    merged_aliases,
    plan_moves,
    retire_refs,
)
from foms.areas.knowledge.service.propose.proposals import after_values
from foms.persistence.brain.models import BrainObject

#: 합치기 카드의 '승인의 뜻' 한 줄(3절).
MEANING = "승인하면 아래 지식은 사용을 중지하고, 그 지식의 연결과 다른 이름은 남길 지식으로 옮깁니다. 나중에 되돌릴 수 있습니다."
_EMPTY: dict[str, Any] = {"retire": [], "moves": [], "drops": [], "stays": [], "overflow": 0}
_HIDDEN_REFS: tuple[str, ...] = ("photo:", MERGE_REF)


def _names(session: Any, keys: Iterable[str]) -> dict[str, str]:
    """연결 끝 키 → 화면 이름(지금 항목의 한글 이름 · 바깥 자리 이름표). 한 질의."""
    wanted = sorted({key for key in keys if external_type(key) is None})
    rows = session.execute(select(BrainObject.item_key, BrainObject.name, BrainObject.payload).where(
        is_current(BrainObject), BrainObject.item_key.in_(wanted))).all() if wanted else []
    found = {key: pref_of(name, payload) for key, name, payload in rows}
    return {key: found.get(key) or ref_label(key) for key in keys}


def _line(ident: tuple[str, str, str], names: Mapping[str, str]) -> str:
    """연결 한 줄 — "○○ (적용: ○○)"(시작 지식 뒤 괄호에 연결 이름과 끝 지식)."""
    kind, start, end = ident
    label = LINK_DISPLAY.get(kind, (kind,))[0]
    return f"{names.get(start, '')} ({label}: {names.get(end, '')})"


def _card(session: Any, change: Any, today: datetime.date) -> dict[str, Any]:
    """합치기 카드 하나의 줄 재료 — 지식이 없어졌으면 빈 줄(승인하면 반영 동작이 막는다)."""
    keep = current_object(session, change.item_key)
    retired = [current_object(session, key) for key, _version in retire_refs(change.evidence)]
    if keep is None or not retired or any(row is None for row in retired):
        return dict(_EMPTY)
    moves = plan_moves(session, keep, retired, today)
    olds = [(m.link.kind, m.link.from_key, m.link.to_key) for m in moves]
    names = _names(session, {key for ident in [*olds, *(m.new for m in moves if m.new)] for key in ident[1:]})
    return {
        "retire": [{"title": pref_of(row.name, row.payload), "text": row.text or ""} for row in retired],
        "moves": [_line(m.new, names) for m in moves if m.verdict == MOVE],
        "drops": [_line(old, names) for m, old in zip(moves, olds) if m.verdict == DROP],
        "stays": [_line(old, names) for m, old in zip(moves, olds) if m.verdict == STAY],
        "overflow": merged_aliases(keep, retired)[1],
    }


def merge_items(session: Any, viewer: Viewer, changes: Iterable[Any],
                now: datetime.datetime) -> dict[int, dict[str, Any]]:
    """제안 번호 → 합치기 카드 줄 재료(관리자만 — 그 밖은 빈 dict) + 묶음 · 결정 기록 카드 줄 재료(:mod:`.bundle_view`)."""
    changes = list(changes)
    picked = [c for c in changes if getattr(c, "action", None) == MERGE_ACTION and c.op == OP_UPDATE]
    bundles = bundle_items(session, viewer, changes, now)
    if not picked or not viewer.is_admin:
        return bundles
    today = kst_day(now)
    return {**bundles, **{change.id: _card(session, change, today) for change in picked}}


def merge_bits(change: Any, merges: Optional[Mapping[int, dict[str, Any]]]) -> dict[str, Any]:
    """제안 화면 재료에 얹는 칸(모듈 설명) — 합치기 카드가 아니면 빈 dict(묶음 · 결정 기록 카드는 :func:`.bundle_view.bundle_bits`)."""
    if getattr(change, "action", None) in BUNDLE_ACTIONS:
        return bundle_bits(change, merges)
    if getattr(change, "action", None) != MERGE_ACTION:
        return {}
    evidence = [str(e) for e in (change.evidence or []) if not str(e).startswith(_HIDDEN_REFS)]
    text = after_values(change.fields).get("text")
    return {"meaning": MEANING, "evidence": evidence,
            "merge": {"keep_text": text if isinstance(text, str) else "", **((merges or {}).get(change.id) or _EMPTY)}}
