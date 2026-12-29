"""보류를 다시 확인할 사람을 고른다."""

from __future__ import annotations

from typing import Any, Optional

from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.order_hold.reasons import SALES, STAGE_TEAMS, TEAM_NAMES, stage_of
from models import OrderFreelancerLink, PartnerOrg, User

Owner = dict[str, Any]
#: 협력사가 고르는 본사. 저장할 때 그 단계를 맡은 우리 팀으로 바꾼다.
HEAD_OFFICE: Owner = {"kind": "team", "id": "HQ", "name": "본사"}


def _team(code: str) -> Owner:
    return {"kind": "team", "id": code, "name": TEAM_NAMES[code]}


def _partner(db: Any, partner_org_id: int) -> Owner:
    return {"kind": "partner", "id": partner_org_id, "name": db.get(PartnerOrg, partner_org_id).name}


def _freelancer(db: Any, order_id: int) -> Optional[Owner]:
    """이 주문을 맡은 프리랜서. 대표 담당이 먼저다."""
    links = db.query(OrderFreelancerLink.relation, User).join(User, User.id == OrderFreelancerLink.user_id).filter(
        OrderFreelancerLink.order_id == order_id, User.is_active.is_(True)).order_by(OrderFreelancerLink.id).all()
    links.sort(key=lambda link: link.relation != "MANAGER_PRIMARY")
    return next(({"kind": "user", "id": user.id, "name": user.name} for _, user in links if is_list_freelancer(user)), None)


def seller_of(db: Any, order: Any) -> Owner:
    """영업팀 자리에 보일 담당. 협력사 주문이면 그 협력사, 프리랜서 주문이면 그 프리랜서다."""
    if order.partner_org_id:
        return _partner(db, order.partner_org_id)
    return _freelancer(db, order.id) or _team(SALES)


def owner_choices(db: Any, order: Any, is_partner: bool) -> list[Owner]:
    """창에서 고를 확인 담당. 협력사는 자기 회사와 본사만 고른다."""
    seller = seller_of(db, order)
    if is_partner:
        return [seller, HEAD_OFFICE]
    return [seller if code == SALES else _team(code) for code in TEAM_NAMES]


def owner_to_save(db: Any, order: Any, is_partner: bool, asked: Owner) -> Optional[Owner]:
    """고른 담당을 저장할 모양으로 바꾼다. 고를 수 없는 담당이면 None 이다."""
    picked = next((owner for owner in owner_choices(db, order, is_partner)
                   if (owner["kind"], owner["id"]) == (asked.get("kind"), asked.get("id"))), None)
    if picked != HEAD_OFFICE:
        return picked
    code = STAGE_TEAMS[stage_of(order) or "CS"]
    return _team("CS" if code == SALES else code)  # 협력사 주문은 우리 영업팀이 맡지 않는다
