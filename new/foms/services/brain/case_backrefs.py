"""지식 카드의 '받침 상담' · '기다리는 말' 수 — 읽기만(설계 글 ``docs/plans/2026-12-07-link-cases-held-photos-design.md`` 1 · 2절).

- **받침 상담**(:func:`backing_cases`): 지식 노드 → 반영된 제안(``BrainChange.item_key`` · 상태 ``applied``) → 제안 근거의
  ``case:<차례 번호>`` 를 거꾸로 읽는다. 상담마다 노드를 만들지 않으므로 옛 ``evidence_of`` 링크 세기(``inbox.similar_cases``)는
  늘 비어 있었다. 숫자와 날짜만 낸다(손님 글 없음). 원본 차례가 보관 기간으로 지워졌으면 날짜 없이 ``deleted`` 로 센다.
- **기다리는 말**(:func:`waiting_near`): :class:`models.CsAgentLearnHeld` 중 아직 기다리는 줄의 근거에 ``item:<지식 키>`` 가 든 수.

둘 다 키 묶음으로 질의 한두 번에 읽는다(카드 수와 질의 수가 상관없다).
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange
from foms.services.brain.case_link import COUNTED_CONF
from foms.services.brain.constants import CHANGE_APPLIED
from foms.services.datetime_kst import format_datetime_kst
from models import CsAgentLearnHeld, CsAgentTurn

__all__ = ["backing_cases", "waiting_near"]


CASE_REF, ITEM_REF = "case:", "item:"
WAITING = "waiting"


def _ids(refs: Any, prefix: str) -> list[str]:
    """근거 목록에서 ``prefix`` 로 시작하는 글의 나머지(목록이 아니면 빈 목록)."""
    if not isinstance(refs, (list, tuple)):
        return []
    return [r[len(prefix):] for r in refs if isinstance(r, str) and r.startswith(prefix)]


def _day(value: Optional[datetime.datetime]) -> Optional[str]:
    """UTC naive 시각 → 한국 날짜 글."""
    return format_datetime_kst(value, "%Y-%m-%d") if value else None


def backing_cases(session: Any, keys: Iterable[str]) -> dict[str, dict[str, Any]]:
    """지식 키 → ``{"count", "deleted", "first", "last"}`` — 반영된 제안 근거의 서로 다른 상담 차례 수(지워진 것 포함) ·
    살아 있는 차례의 처음 · 마지막 날. 근거가 하나도 없는 키는 싣지 않는다."""
    wanted = sorted({k for k in keys if k})
    if not wanted:
        return {}
    per_key: dict[str, set[int]] = {}
    for key, evidence in session.execute(select(BrainChange.item_key, BrainChange.evidence).where(
            BrainChange.item_key.in_(wanted), BrainChange.status == CHANGE_APPLIED)):
        ids = {int(i) for i in _ids(evidence, CASE_REF) if i.isdigit()}
        if ids:
            per_key.setdefault(key, set()).update(ids)
    # 차례가 기댄 지식 칸(knowledge_link) — 키가 같고 확신이 높음·중간인 차례도 합친다(같은 차례는 한 번만, 질의 한 번).
    link_key = CsAgentTurn.knowledge_link["key"].as_string()
    link_conf = CsAgentTurn.knowledge_link["conf"].as_string()
    made: dict[int, Any] = {}
    for turn_id, created, key in session.execute(
            select(CsAgentTurn.id, CsAgentTurn.created_at, link_key)
            .where(link_key.in_(wanted), link_conf.in_(COUNTED_CONF))):
        per_key.setdefault(key, set()).add(turn_id)
        made[turn_id] = created
    every = sorted(set().union(*per_key.values()) - set(made)) if per_key else []
    if every:
        made.update(dict(session.execute(
            select(CsAgentTurn.id, CsAgentTurn.created_at).where(CsAgentTurn.id.in_(every))).all()))
    out: dict[str, dict[str, Any]] = {}
    for key, ids in per_key.items():
        days = sorted(d for d in (_day(made.get(i)) for i in ids) if d)
        out[key] = {"count": len(ids), "deleted": sum(1 for i in ids if i not in made),
                    "first": days[0] if days else None, "last": days[-1] if days else None}
    return out


def waiting_near(session: Any, keys: Iterable[str]) -> dict[str, int]:
    """지식 키 → 근거에 ``item:<키>`` 가 든 기다리는 말 수(0 인 키는 싣지 않는다 — 한 질의)."""
    wanted = {k for k in keys if k}
    if not wanted:
        return {}
    out: dict[str, int] = {}
    for (evidence,) in session.execute(select(CsAgentLearnHeld.evidence).where(CsAgentLearnHeld.state == WAITING)):
        for key in set(_ids(evidence, ITEM_REF)) & wanted:
            out[key] = out.get(key, 0) + 1
    return out
