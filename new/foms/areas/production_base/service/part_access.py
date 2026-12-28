"""생산 계정이 어느 공정과 공장을 보고 쓸 수 있는지 정한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    FACTORIES,
    account_production_factory,
    factory_label,
    stored_production_factory,
)
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.part_constants import (
    PART_INSPECT,
    WORK_PART_KEYS,
    account_production_lead,
    account_production_parts,
)
from foms.areas.production_base.service.write_access import can_write_production
from foms.services.auth.freelancer_lists import is_list_freelancer

#: 보기 모드 — 파트 계정 · 반장 · 관리자 · 읽기 전용 · 못 봄.
VIEW_PART = "part"
VIEW_SUB = "sub"
VIEW_ADMIN = "admin"
VIEW_READONLY = "readonly"
VIEW_NONE = "none"

#: 파트 계정이 주문의 공정 칸을 직접 쓰려 할 때의 글(403 ``PART_ACCOUNT_USE_CARDS``).
PART_ACCOUNT_STEPS_MESSAGE = "공정은 도면에서 작업해요"
PART_ACCOUNT_STEPS_CODE = "PART_ACCOUNT_USE_CARDS"

#: 파트도 반장도 아닌 생산팀 계정이 공정 칸을 쓰려 할 때의 글(403 ``LEAD_REQUIRED``).
LEAD_ONLY_STEPS_MESSAGE = "반장으로 지정된 계정만 작업할 수 있어요."
LEAD_ONLY_STEPS_CODE = "LEAD_REQUIRED"

#: 반장도 관리자도 아닌 사람이 [완료 취소]나 [수정 제작]을 누를 때의 글(403 ``LEAD_REQUIRED``).
UNCOMPLETE_LEAD_ONLY_MESSAGE = "[완료 취소]는 반장이나 관리자만 할 수 있어요."
REWORK_LEAD_ONLY_MESSAGE = "[수정 제작]은 반장이나 관리자만 할 수 있어요."

#: 작업 시트의 주문 전체 단추를 반장도 관리자도 아닌 사람이 누를 때의 글(403 ``LEAD_REQUIRED``).
START_LEAD_ONLY_MESSAGE = "[제작 시작]은 반장이나 관리자만 할 수 있어요."
CANCEL_LEAD_ONLY_MESSAGE = "[제작 시작 취소]는 반장이나 관리자만 할 수 있어요."
HOLD_LEAD_ONLY_MESSAGE = "[보류]는 반장이나 관리자만 할 수 있어요."
RELEASE_LEAD_ONLY_MESSAGE = "[보류 해제]는 반장이나 관리자만 할 수 있어요."

#: [제작 완료]는 검수 담당도 할 수 있다. 마지막 도면을 검수한 뒤 바로 제작 완료로 이어 가기 때문이다(:func:`can_complete_order`).
COMPLETE_LEAD_ONLY_MESSAGE = "[제작 완료]는 반장이나 관리자, 검수 담당만 할 수 있어요."


@dataclass(frozen=True)
class StepsLock:
    """공정 칸을 직접 쓰지 못하게 막는 까닭 — 403 코드와 화면 글."""

    code: str
    message: str


def _is_live_staff(user: Any) -> bool:
    """활성 계정이고 협력사가 아닌지."""
    if user is None or getattr(user, "is_active", None) is False:
        return False
    return getattr(user, "partner_org_id", None) is None


def is_part_admin(user: Any) -> bool:
    """모든 공정을 쓸 수 있는 관리자(활성, 협력사 아님)인지."""
    return _is_live_staff(user) and getattr(user, "role", None) == "ADMIN"


def part_account_parts(user: Any) -> tuple[str, ...]:
    """파트 계정이면 맡은 공정들(공정 순서), 아니면 빈 tuple. 활성 생산팀이고 협력사도 VIEWER 도 아니어야 한다."""
    if not _is_live_staff(user):
        return ()
    if str(getattr(user, "role", None) or "").strip().upper() == "VIEWER":
        return ()
    return account_production_parts(user)


def is_production_lead(user: Any) -> bool:
    """반장인지 — 생산 화면에서 쓸 수 있는 생산팀이고 계정의 반장 칸이 켜져 있다. 관리자는 :func:`is_part_admin` 으로 따로 본다."""
    return _is_live_staff(user) and can_write_production(user) and account_production_lead(user)


def part_view_mode(user: Any) -> str:
    """생산 첫 화면 도면 카드의 보기 모드. 맡은 공정이 있어도 관리자 → 반장 → 파트 계정 차례로 먼저 맞는 것을 쓴다.

    파트도 반장도 아닌 생산팀은 읽기 전용이다. 프리랜서는 못 본다(``none``). 작업판은 회사 전체 주문을 싣고 카드 읽기 API 는 주문
    범위로 좁히지 않기 때문이다.
    """
    if not can_view_production_home(user) or not _is_live_staff(user):
        return VIEW_NONE
    if is_list_freelancer(user):
        return VIEW_NONE
    if is_part_admin(user):
        return VIEW_ADMIN
    if is_production_lead(user):
        return VIEW_SUB
    if part_account_parts(user):
        return VIEW_PART
    return VIEW_READONLY


def writable_parts(user: Any) -> tuple[str, ...]:
    """이 사람이 표시를 쓸 수 있는 공정들. 관리자와 반장은 모든 공정, 파트 계정은 맡은 공정, 그 밖은 빈 tuple.

    보기만 하는 엣지는 누구도 쓰지 않는다.
    """
    mode = part_view_mode(user)
    if mode in (VIEW_ADMIN, VIEW_SUB):
        return WORK_PART_KEYS
    if mode == VIEW_PART:
        return tuple(p for p in part_account_parts(user) if p in WORK_PART_KEYS)
    return ()


def own_parts(user: Any) -> tuple[str, ...]:
    """내가 맡은 공정들. 파트 계정만 있고 관리자 · 반장 · 읽기 전용은 빈 tuple."""
    return part_account_parts(user) if part_view_mode(user) == VIEW_PART else ()


def can_override_marks(user: Any) -> bool:
    """남이 맡거나 끝낸 도면을 대신 완료 · 완료 취소 · 시작 취소할 수 있는지. 관리자와 반장만."""
    return part_view_mode(user) in (VIEW_ADMIN, VIEW_SUB)


def can_revert_completed(user: Any) -> bool:
    """제작 완료한 주문을 되돌릴 수 있는지. 관리자와 반장만.

    [완료 취소] · [수정 제작] · [N공장 완료 취소]와 작업 시트의 주문 전체 단추가 화면과 API 모두 이 판정을 쓴다. 제작 완료만은
    검수 담당도 할 수 있다(:func:`can_complete_order`).
    """
    return can_override_marks(user)


def can_complete_order(user: Any) -> bool:
    """[제작 완료] · [N공장 제작 완료] API 를 부를 수 있는지. 반장 · 관리자와 검수 담당만.

    검수 담당에게는 작업 시트 단추가 없고, 도면 카드에서 마지막 검수를 끝냈을 때 뜨는 창이 이 API 를 부른다. 두 길은 요청이 같아
    요청으로는 가를 수 없으므로 사람으로 가른다.
    """
    return can_revert_completed(user) or (part_view_mode(user) == VIEW_PART and PART_INSPECT in part_account_parts(user))


def factory_complete_lead_only_message(factory: Any) -> str:
    """[N공장 제작 완료]를 거절하는 글(403 ``LEAD_REQUIRED``)."""
    return f"[{factory_label(factory)} 제작 완료]는 반장이나 관리자, 검수 담당만 할 수 있어요."


def factory_uncomplete_lead_only_message(factory: Any) -> str:
    """[N공장 완료 취소]를 거절하는 글(403 ``LEAD_REQUIRED``)."""
    return f"[{factory_label(factory)} 완료 취소]는 반장이나 관리자만 할 수 있어요."


def steps_lock(user: Any) -> Optional[StepsLock]:
    """주문의 공정 칸을 직접 못 쓰는 까닭. 쓸 수 있으면 None. 공정 API 와 작업 시트가 함께 쓴다.

    파트 계정의 공정 칸은 도면 카드에서 계산한 값만 바꾼다. 손으로도 쓰게 하면 두 값이 서로 덮고 남의 공정 칸도 켤 수 있다.
    생산 쓰기 권한이 없는 사람도 None 이다. 그 사람은 ``can_write_production`` 이 막는다.
    """
    if is_part_admin(user) or is_production_lead(user):
        return None
    if part_account_parts(user):
        return StepsLock(PART_ACCOUNT_STEPS_CODE, PART_ACCOUNT_STEPS_MESSAGE)
    if can_write_production(user):
        return StepsLock(LEAD_ONLY_STEPS_CODE, LEAD_ONLY_STEPS_MESSAGE)
    return None


def steps_locked_for(user: Any) -> bool:
    """주문의 공정 칸을 직접 못 쓰는 사람인지(:func:`steps_lock`)."""
    return steps_lock(user) is not None


def user_factory(user: Any) -> int:
    """처음 보여 줄 공장. 계정에 정한 공장이고, 비었으면 1공장이다."""
    return stored_production_factory(user)


def writable_factories(user: Any) -> tuple[int, ...]:
    """이 사람이 카드와 공정을 쓸 수 있는 공장들. 관리자는 두 공장, 파트 계정과 반장은 자기 공장, 그 밖은 빈 tuple."""
    mode = part_view_mode(user)
    if mode == VIEW_ADMIN:
        return FACTORIES
    if mode in (VIEW_PART, VIEW_SUB):
        return (account_production_factory(user) or DEFAULT_FACTORY,)
    return ()


def can_write_sheet(user: Any, factory: Any) -> bool:
    """그 공장 도면을 쓸 수 있는지. 도면의 공장이 비었으면 1공장으로 본다."""
    return (factory if factory in FACTORIES else DEFAULT_FACTORY) in writable_factories(user)


def can_finish_factory(user: Any, factory: Any) -> bool:
    """공장 제작 완료나 공장 완료 취소를 할 수 있는 공장인지. 생산 쓰기 권한이 있고, 관리자가 아니면 자기 공장이어야 한다.

    맡은 공정과 반장인지는 여기서 보지 않는다.
    """
    if factory not in FACTORIES or not can_write_production(user):
        return False
    if is_part_admin(user):
        return True
    return factory == (account_production_factory(user) or DEFAULT_FACTORY)
