"""누가 패킹을 보고, 체크하고, 어느 공장 줄을 맡는지 정한다. 이미 읽은 사용자 칸만 본다."""

from __future__ import annotations

from typing import Any

from foms.areas.packing.schemas.packing_access import (
    PACKING_VIEW_TEAMS,
    PACKING_WRITE_TEAMS,
    PRODUCTION_TEAMS,
)
from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    FACTORIES,
)
from foms.areas.production_base.service.part_access import (
    user_factory,
    writable_factories,
)
from foms.services.orders.order_mutation_policy import team_has_capability


def _role(user: Any) -> str:
    return str(getattr(user, "role", None) or "").strip().upper()


def _live(user: Any) -> bool:
    if user is None or getattr(user, "is_active", None) is False:
        return False
    return getattr(user, "partner_org_id", None) is None


def is_production_account(user: Any) -> bool:
    """생산팀 계정인지. 관리자는 아니다. 생산팀은 자기 공장 줄만 체크한다."""
    return _role(user) != "ADMIN" and team_has_capability(getattr(user, "team", None), PRODUCTION_TEAMS)


def can_write_packing(user: Any) -> bool:
    """패킹 줄을 체크할 수 있는지. 저장 주소의 권한과 화면 단추가 함께 쓴다.

    관리자, 시공팀 직원과 매니저, 부품을 쓸 수 있는 생산팀 계정이면 True 다. 파트도 반장도 아닌 생산팀은
    매니저여도 False 다. 출고, CS, 영업은 보기만 한다(`can_view_packing`).
    """
    if not _live(user):
        return False
    role = _role(user)
    if role == "ADMIN":
        return True
    if role not in ("STAFF", "MANAGER"):
        return False
    team = getattr(user, "team", None)
    if team_has_capability(team, PACKING_WRITE_TEAMS):
        return True
    if team_has_capability(team, PRODUCTION_TEAMS):
        return bool(writable_factories(user))
    return False


def can_view_packing(user: Any) -> bool:
    """패킹 목록을 열 수 있는지.

    체크할 수 있는 사람과 모든 팀의 매니저, 그리고 출고 · CS · 영업 · 시공 팀의 직원과 조회 전용 계정이 연다.
    """
    if can_write_packing(user):
        return True
    if not _live(user):
        return False
    role = _role(user)
    if role == "MANAGER":
        return True
    return role in ("STAFF", "VIEWER") and team_has_capability(getattr(user, "team", None), PACKING_VIEW_TEAMS)


def packing_factories(user: Any) -> tuple[int, ...]:
    """이 사람이 체크할 수 있는 공장. 생산팀은 자기 공장 하나, 다른 사람은 두 공장이고, 못 하면 비어 있다."""
    if not can_write_packing(user):
        return ()
    if is_production_account(user):
        return (user_factory(user),)
    return FACTORIES


def single_factory_can_check(user: Any) -> list[int]:
    """1공장뿐인 주문에서 이 사람이 체크할 수 있는 공장. 1공장을 맡으면 `[1]`, 아니면 `[]` 다."""
    return [DEFAULT_FACTORY] if DEFAULT_FACTORY in packing_factories(user) else []
