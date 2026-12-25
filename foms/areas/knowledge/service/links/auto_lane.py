"""제안함 '저절로' 카드를 밤마다 사람 손 없이 넣는다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.knowledge.service.inbox.card_evidence import card_bits
from foms.areas.knowledge.service.inbox.inbox import open_rows
from foms.areas.knowledge.service.inbox.lane_facts import lane_facts
from foms.areas.knowledge.service.inbox.sure import AUTO, lane_of
from foms.areas.knowledge.service.items.constants import AUTO_WHY
from foms.areas.knowledge.service.items.errors import BrainError
from foms.areas.knowledge.service.items.scope import Viewer
from foms.areas.knowledge.service.links.auto_recheck import turn_off_many
from foms.areas.knowledge.service.propose.apply import AutoLearn, apply_change
from models import User

__all__ = ["LIMIT", "admin_viewer", "plan", "run_auto", "why_line"]
LIMIT = 30


def admin_viewer(session: Any) -> Optional[Viewer]:
    """감사 줄에 이름을 남길 켜진 ADMIN 한 명(가장 먼저 만든 계정) — 없으면 ``None``(넣지 않는다)."""
    row = session.execute(select(User.id, User.team).where(func.upper(User.role) == "ADMIN", User.is_active.is_(True))
                          .order_by(User.id).limit(1)).first()
    return Viewer(int(row.id), "ADMIN", str(row.team or ""), True) if row is not None else None


def why_line(bits: dict[str, Any]) -> str:
    """'왜 바로 넣었나' 한 줄 — 두 끝 상표와 근거(상담 사례 · 지식 글)를 풀어 쓴다."""
    start, end = bits.get("start_brand"), bits.get("end_brand")
    brand = "같은 브랜드 안에서" if start == end else "한쪽이 공통 지식이라"
    proof = "상담 사례에 이름이 나와" if (bits.get("proof") or {}).get("from") == "case" else "지식 글에 이름이 나와"
    return f"{brand} {proof} 바로 넣었습니다."


def plan(session: Any, viewer: Viewer, now: datetime.datetime) -> list[tuple[Any, str]]:
    """저절로 넣을 열린 카드(오래된 것부터) — ``(제안 줄, 왜 넣나 한 줄)``. 같은 연결의 겹친 제안은 하나만."""
    rows = [(change, cur) for change, cur, _end in open_rows(session, viewer, now)]
    view = card_bits(session, viewer, rows, now).view
    facts = lane_facts(session, [c for c, _r in rows])
    seen: set[tuple[Any, ...]] = set()
    out = []
    for change, _cur in rows:
        if change.id not in facts:
            continue
        bits = {**(view.get(change.id) or {}), **facts[change.id]}
        pair = (change.link_kind, change.link_from, change.link_to)
        if lane_of(change, bits) == AUTO and pair not in seen:
            seen.add(pair)
            out.append((change, why_line(bits)))
    return out


def _mark_why(change: Any, why: str) -> None:
    """닫힌 제안 줄 ``gates`` 에 한 줄 남긴다(deepcopy → 고침 → 다시 넣기 → ``flag_modified``)."""
    gates = copy.deepcopy(change.gates or {})
    gates[AUTO_WHY] = why
    change.gates = gates
    flag_modified(change, "gates")


def _put_card(session: Any, change: Any, why: str, *, now: datetime.datetime, admin_id: Any) -> bool:
    """카드 한 장 넣기 — 그 사이 막혔으면(끝이 사라짐 · 보기 범위 · 옛 판) 이 카드만 되돌리고 거짓."""
    try:
        with session.begin_nested():
            apply_change(session, change.id, actor=None, now=now, auto=AutoLearn(admin_id, lane=True), detail={"why": why})
            _mark_why(change, why)
    except BrainError:
        return False
    return True


def run_auto(session: Any, *, now: datetime.datetime, limit: int = LIMIT, apply: bool = False) -> dict[str, Any]:
    """저절로 카드를 ``limit`` 장까지 넣는다. ``apply`` 가 아니면 저장점째 되돌린다(쓰기 0). 수만 낸다."""
    viewer = admin_viewer(session)
    if viewer is None:
        return {"applied": False, "auto_cards": 0, "put": 0, "skipped": 0, "left": 0, "by_kind": {}, "no_admin": True}
    put, skipped, by_kind, todo = 0, 0, {}, []
    outer = session.begin_nested()
    try:
        turn_off_many(session, now)  # 끄기 판정을 밤 작업 앞에서도 돌린다 — 끈 종류는 이 밤에 바로 묶음으로 간다(주 1회면 늦다)
        todo = plan(session, viewer, now)
        for change, why in todo:
            if put >= max(0, limit):
                break
            kind = change.link_kind
            if not _put_card(session, change, why, now=now, admin_id=viewer.user_id):
                skipped += 1
                continue
            put += 1
            by_kind[kind] = by_kind.get(kind, 0) + 1
        session.flush()
    finally:
        (outer.commit if apply else outer.rollback)()
    if apply:
        session.commit()
    return {"applied": bool(apply), "auto_cards": len(todo), "put": put, "skipped": skipped,
            "left": max(0, len(todo) - put - skipped), "by_kind": dict(sorted(by_kind.items()))}
