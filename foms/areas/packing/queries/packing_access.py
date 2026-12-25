"""packing_access.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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
    """생산팀 계정(관리자 아님)인지 — 패킹은 자기 공장 몫만."""
    return _role(user) != "ADMIN" and team_has_capability(getattr(user, "team", None), PRODUCTION_TEAMS)


def can_write_packing(user: Any) -> bool:
    """출고 패킹 줄을 체크(쓰기)할 수 있는지 — 정책 ``PACKING_WRITE`` 문지기 · 화면 단추가 같이 본다.

    Args:
        user: 사용자 객체(None 허용). 이미 읽은 행의 칸만 본다 — 쿼리 0.

    Returns:
        관리자, 시공팀 직원 · 매니저, 카드 · 공정을 쓰는 생산팀 계정(파트 계정 · 반장 — 직원 · 매니저 같음)이면 True. 출고 · CS ·
        영업 · 다른 팀은 False(보기만 — :func:`can_view_packing`). 파트도 반장도 아닌 생산팀은 매니저여도 False(사장님 2026-11-25).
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
    """패킹 목록(GET)을 열 수 있는지 — 체크할 수 있는 사람 + 출고 · CS(회계) · 영업 · 시공 팀 직원 · 매니저 · 조회 전용(예전 읽기 문)
    + 팀과 상관없이 켜진 MANAGER(보기만 — 2026-11-25)."""
    if can_write_packing(user):
        return True
    if not _live(user):
        return False
    role = _role(user)
    if role == "MANAGER":
        return True
    return role in ("STAFF", "VIEWER") and team_has_capability(getattr(user, "team", None), PACKING_VIEW_TEAMS)


def packing_factories(user: Any) -> tuple[int, ...]:
    """이 사람이 체크할 수 있는 공장 줄 — 생산팀 계정은 자기 공장 하나, 그 밖 체크하는 사람은 두 공장, 못 하면 빈 tuple."""
    if not can_write_packing(user):
        return ()
    if is_production_account(user):
        return (user_factory(user),)
    return FACTORIES


def single_factory_can_check(user: Any) -> list[int]:
    """1공장뿐인 주문(옛 꼴) 응답의 ``can_check`` — 공장 꼴 응답의 ``can_check``(체크할 수 있는 공장들)와 같은 뜻.

    모든 줄이 1공장 몫이라 1공장 줄을 체크하는 사람만 ``[1]``, 그 밖(보기만 · 2공장 생산팀 계정)은 ``[]``. 저장 문
    (``packing_factory.require_first_factory``)과 같은 판정이다.
    """
    return [DEFAULT_FACTORY] if DEFAULT_FACTORY in packing_factories(user) else []
