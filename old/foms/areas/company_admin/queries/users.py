"""사용자 관리에 쓸 사용자 · 재설정 요청 · 작업 중인 장을 읽는다."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import case, or_
from sqlalchemy.orm import Session, scoped_session

from foms.services.security.account_requests import RESET_PENDING
from models import PasswordResetRequest, ProductionPartMark, User

__all__ = [
    "count_admins",
    "find_reset_request",
    "find_user",
    "find_user_by_username",
    "list_active_users",
    "list_marks_to_do",
    "list_users",
    "list_waiting_resets",
]


def list_users(db: Session | scoped_session, team_keys: Sequence[str]) -> list[User]:
    """모든 사용자를 팀 차례 · 이름 · 아이디 순으로 읽는다. 팀이 없거나 모르는 팀이면 맨 뒤에 온다."""
    team_order = case(
        {team: index for index, team in enumerate(team_keys)}, value=User.team, else_=len(team_keys)
    )
    return db.query(User).order_by(team_order, User.name, User.username).all()


def list_active_users(db: Session | scoped_session) -> list[User]:
    """꺼지지 않은 계정을 모두 읽는다. 가입 승인을 기다리는 사람도 들어 있다."""
    return db.query(User).filter(User.is_active.is_(True)).all()


def find_user(db: Session | scoped_session, user_id: int) -> User | None:
    """번호로 사용자 한 명을 찾는다."""
    return db.query(User).filter(User.id == user_id).first()


def find_user_by_username(db: Session | scoped_session, username: str) -> User | None:
    """로그인 아이디로 사용자 한 명을 찾는다."""
    return db.query(User).filter(User.username == username).first()


def count_admins(db: Session | scoped_session) -> int:
    """관리자가 몇 명인지 센다. 꺼진 계정도 센다."""
    return db.query(User).filter(User.role == "ADMIN").count()


def list_waiting_resets(db: Session | scoped_session) -> list[PasswordResetRequest]:
    """아직 처리하지 않은 비밀번호 재설정 요청을 새것부터 읽는다."""
    return (
        db.query(PasswordResetRequest)
        .filter(PasswordResetRequest.status == RESET_PENDING)
        .order_by(PasswordResetRequest.created_at.desc())
        .all()
    )


def find_reset_request(
    db: Session | scoped_session, request_id: int
) -> PasswordResetRequest | None:
    """번호로 비밀번호 재설정 요청 한 건을 찾는다."""
    return db.query(PasswordResetRequest).filter(PasswordResetRequest.id == request_id).first()


def list_marks_to_do(db: Session | scoped_session, user_id: int) -> list[ProductionPartMark]:
    """이 사람이 맡았을 수 있는 작업 필요 장을 읽는다.

    함께 작업하는 사람은 JSON 목록에 있어 DB 에서 거르지 못한다. 목록이 있는 장은 모두 읽으니 부른 쪽에서 추린다.
    """
    maybe_mine = or_(
        ProductionPartMark.picked_by_user_id == user_id, ProductionPartMark.holders.isnot(None)
    )
    return db.query(ProductionPartMark).filter(ProductionPartMark.state == "NEED", maybe_mine).all()
