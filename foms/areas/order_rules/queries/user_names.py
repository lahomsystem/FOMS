"""담당자 번호로 직원 줄을 읽는다 — DB 를 읽는 곳."""

from foms.core.db import db_session
from models import User


def find_user(user_id):
    """번호가 같은 직원 한 명. 없으면 None."""
    return db_session.query(User).filter(User.id == user_id).first()
