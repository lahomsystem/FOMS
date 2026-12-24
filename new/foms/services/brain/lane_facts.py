"""카드 가르기 재료 센 것(:func:`.sure.lane_of` 에 넘길 DB 쪽 값) — 카드 전부를 질의 두 번으로.

- 두 끝 지식의 지금 줄에서 **종류 · 상표**(바깥 자리 끝이면 없음). 시작 상표는 지금 줄이 없으면 제안 줄 것.
- **저절로 넣기를 끈 종류**(:mod:`.auto_switch` — 설정 한 줄 읽기).
- **앞서 거절된 적**: 같은 종류 · 같은 시작 · 같은 끝 연결 더하기가 거절된 제안이 이미 있나(이 제안 자신은 빼고).
읽기만 한다.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.auto_switch import off_kinds
from foms.services.brain.constants import CHANGE_REJECTED, LINK_OPS, OP_LINK_ADD
from foms.services.brain.sure import SINGLE, lane_of
from foms.services.brain.store import is_current

__all__ = ["lane_facts", "lanes_of"]


def lane_facts(session: Any, changes: Iterable[Any]) -> dict[int, dict[str, Any]]:
    """제안 번호 → ``{"start_type", "end_type", "start_brand", "end_brand", "auto_off", "rejected_before"}``(연결 제안만)."""
    links = [c for c in changes if c.op in LINK_OPS]
    keys = sorted({k for c in links for k in (c.link_from, c.link_to) if k})
    objects = {row.item_key: row for row in session.execute(
        select(BrainObject.item_key, BrainObject.item_type, BrainObject.brand)
        .where(is_current(BrainObject), BrainObject.item_key.in_(keys))).all()} if keys else {}
    adds = [c for c in links if c.op == OP_LINK_ADD]
    rejected: set[tuple[Optional[str], Optional[str], Optional[str], int]] = set()
    if adds:
        rows = session.execute(select(BrainChange.id, BrainChange.link_kind, BrainChange.link_from, BrainChange.link_to).where(
            BrainChange.status == CHANGE_REJECTED, BrainChange.op == OP_LINK_ADD,
            BrainChange.link_kind.in_({c.link_kind for c in adds}), BrainChange.link_from.in_({c.link_from for c in adds}),
            BrainChange.link_to.in_({c.link_to for c in adds}))).all()
        rejected = {(r.link_kind, r.link_from, r.link_to, r.id) for r in rows}
    off = off_kinds(session)
    out: dict[int, dict[str, Any]] = {}
    for change in links:
        start, end = objects.get(change.link_from), objects.get(change.link_to)
        out[change.id] = {
            "start_type": start.item_type if start is not None else change.item_type,
            "end_type": end.item_type if end is not None else None,
            "start_brand": start.brand if start is not None else change.brand,
            "end_brand": end.brand if end is not None else None,
            "auto_off": off,
            "rejected_before": any(k == change.link_kind and f == change.link_from and t == change.link_to
                                   and i != change.id for k, f, t, i in rejected),
        }
    return out


def lanes_of(session: Any, changes: Iterable[Any], view: dict[int, dict[str, Any]]) -> dict[int, str]:
    """제안 번호 → 길(``auto`` · ``group`` · ``single``). ``view`` 는 :attr:`.card_evidence.Bits.view`(근거 · 고를 곳 · 다시 보기).
    연결 더하기가 아닌 제안은 재료 없이도 ``single``."""
    changes = list(changes)
    facts = lane_facts(session, changes)
    return {c.id: lane_of(c, {**(view.get(c.id) or {}), **facts.get(c.id, {})}) if c.id in facts else SINGLE
            for c in changes}
