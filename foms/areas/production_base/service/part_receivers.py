"""part_receivers.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import and_

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_access import (
    can_write_sheet,
    part_account_parts,
)
from foms.areas.production_base.service.part_mark_notes import actor_name
from models import Order, ProductionPartMark, User

#: 사람 없는 줄의 바뀔 줄 앞쪽 낱말("담당 미정 → 담당 오재단").
NO_HOLDER_WORD = "미정"


def can_receive(user: Any, part: str, factory: Any) -> bool:
    """이 사람이 그 파트 · 그 공장 도면을 넘겨받을 수 있는지(쿼리 0 — 이미 읽은 행).

    Args:
        user: 받는 사람 행(없는 계정이면 None).
        part: 파트 key.
        factory: 그 도면의 공장(1 · 2 · None = 1공장).

    Returns:
        켜진 파트 계정이고 그 파트를 가졌고 그 공장 도면을 쓸 수 있으면 True.
    """
    return user is not None and part in part_account_parts(user) and can_write_sheet(user, factory)


def order_and_mark(db: Any, order_id: int, key: str, part: str) -> tuple[Optional[Order], Optional[ProductionPartMark]]:
    """주문 한 줄 + 그 도면 · 그 파트 표시 줄(없으면 None) — 쿼리 1(읽기 전용 · 잠금 없음)."""
    hit = (db.query(Order, ProductionPartMark)
           .outerjoin(ProductionPartMark, and_(ProductionPartMark.order_id == Order.id,
                                               ProductionPartMark.drawing_key == key, ProductionPartMark.part == part))
           .filter(Order.id == order_id).first())
    return (hit[0], hit[1]) if hit is not None else (None, None)


def _seat(crew: list[dict[str, Any]], seat_uid: Any) -> Optional[dict[str, Any]]:
    """자리를 내줄 사람 — 고른 사람, 안 골랐으면 아직 작업 중인 사람이 하나일 때만(쓰기 판정 ``_pick_target`` 과 같은 규칙)."""
    if seat_uid is not None:
        return mc.find(crew, seat_uid)
    if len(crew) == 1:
        return crew[0]
    pending = [m for m in crew if not mc.is_done(m)]
    return pending[0] if len(pending) == 1 else None


def swap_line(crew: list[dict[str, Any]], seat_uid: Any, name: str) -> str:
    """고르기 창의 바뀔 줄 "담당 김재단 · 오재단 → 담당 박반장 · 오재단"(이름 줄은 둘까지 + "외 n" — :func:`~mark_crew.name_line`)."""
    seat = _seat(crew, seat_uid)
    after = [name if m is seat else m.get("name") for m in crew] if seat is not None else [name]
    before = mc.name_line(mc.names(crew)) or NO_HOLDER_WORD
    return f"담당 {before} → 담당 {mc.name_line(str(n or '') for n in after)}"


def list_people(db: Any, viewer: Any, part: str, factory: Any, row: Any, seat_uid: Any = None) -> list[dict[str, Any]]:
    """고르기 창 "누구에게 줄까요?"의 사람들 — 맨 앞 '나', 그다음 이름 순(쿼리 1).

    Args:
        db: 세션.
        viewer: 누른 사람(반장 · 관리자 — 문은 부르는 쪽이 본다).
        part: 파트 key.
        factory: 그 도면의 공장.
        row: 그 도면 · 그 파트 표시 줄(없으면 None) — 이미 작업 중이거나 자기 몫을 완료한 사람은 뺀다.
        seat_uid: 자리를 내줄 사람(여럿이 같이 작업 중일 때 고른 사람 — 바뀔 줄 글에만 쓴다).

    Returns:
        ``[{user_id, name, me, line}]`` — ``name`` = 단추 글(같은 이름이 둘이면 "김재단 (kim2)"), ``line`` = 고르면 보일 바뀔 줄.
    """
    crew = mc.crew_of(row)
    inside = {m.get("uid") for m in crew}
    me = getattr(viewer, "id", None)
    staff = db.query(User).filter(User.is_active.is_(True), User.partner_org_id.is_(None)).all()
    others = sorted((u for u in staff if u.id != me and u.id not in inside and can_receive(u, part, factory)),
                    key=lambda u: (actor_name(u) or "", u.id))
    names = [actor_name(u) or "" for u in others]
    mine = actor_name(viewer) or ""
    people = [] if me in inside else [{"user_id": me, "name": mine, "me": True, "line": swap_line(crew, seat_uid, mine)}]
    for user, name in zip(others, names):
        label = f"{name} ({user.username})" if names.count(name) > 1 else name
        people.append({"user_id": user.id, "name": label, "me": False, "line": swap_line(crew, seat_uid, name)})
    return people
