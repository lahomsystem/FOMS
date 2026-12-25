"""담당 바꾸기에서 도면을 넘겨받을 수 있는 사람을 찾고 고르기 창에 보일 글을 만든다."""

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

#: 맡은 사람이 없을 때 쓰는 말("담당 미정 → 담당 (이름)").
NO_HOLDER_WORD = "미정"


def can_receive(user: Any, part: str, factory: Any) -> bool:
    """그 공정 · 그 공장 도면을 넘겨받을 수 있는 사람인지. 켜져 있는 파트 계정이고, 그 공정을 가졌고, 그 공장 도면을 쓸 수 있어야 한다.

    ``factory`` 가 None 이면 1공장이다. DB 는 읽지 않는다.
    """
    return user is not None and part in part_account_parts(user) and can_write_sheet(user, factory)


def order_and_mark(db: Any, order_id: int, key: str, part: str) -> tuple[Optional[Order], Optional[ProductionPartMark]]:
    """주문과 그 도면 · 공정의 표시 줄(없으면 None)을 쿼리 한 번으로 읽는다. 잠그지 않는다."""
    hit = (db.query(Order, ProductionPartMark)
           .outerjoin(ProductionPartMark, and_(ProductionPartMark.order_id == Order.id,
                                               ProductionPartMark.drawing_key == key, ProductionPartMark.part == part))
           .filter(Order.id == order_id).first())
    return (hit[0], hit[1]) if hit is not None else (None, None)


def _seat(crew: list[dict[str, Any]], seat_uid: Any) -> Optional[dict[str, Any]]:
    """자리를 내줄 사람. 고르지 않았으면 아직 작업 중인 사람이 하나일 때만 그 사람이다. 쓰기 판정의 ``_pick_target`` 과 규칙이 같아야 한다."""
    if seat_uid is not None:
        return mc.find(crew, seat_uid)
    if len(crew) == 1:
        return crew[0]
    pending = [m for m in crew if not mc.is_done(m)]
    return pending[0] if len(pending) == 1 else None


def swap_line(crew: list[dict[str, Any]], seat_uid: Any, name: str) -> str:
    """고르기 창에 보일 "담당 (지금 이름들) → 담당 (바뀔 이름들)" 글."""
    seat = _seat(crew, seat_uid)
    after = [name if m is seat else m.get("name") for m in crew] if seat is not None else [name]
    before = mc.name_line(mc.names(crew)) or NO_HOLDER_WORD
    return f"담당 {before} → 담당 {mc.name_line(str(n or '') for n in after)}"


def list_people(db: Any, viewer: Any, part: str, factory: Any, row: Any, seat_uid: Any = None) -> list[dict[str, Any]]:
    """고르기 창 "누구에게 줄까요?"에 보일 사람들. 맨 앞은 '나', 그다음은 이름 순이다(쿼리 한 번).

    이미 그 도면에서 작업 중이거나 자기 몫을 완료한 사람은 뺀다. ``seat_uid`` 는 자리를 내줄 사람이고 바뀔 글에만 쓴다. 누른 사람이
    반장 · 관리자인지는 부르는 쪽이 본다.

    Returns:
        ``[{user_id, name, me, line}]``. ``name`` 은 단추 글이고 같은 이름이 있으면 아이디를 붙인다. ``line`` 은 고르면 보일 글이다.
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
