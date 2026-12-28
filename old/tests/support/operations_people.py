"""운영 점검 시험이 쓰는 로그인. 관리자가 아닌 사람이 열어 볼 때 쓴다."""
from __future__ import annotations

from typing import Any

from werkzeug.security import generate_password_hash

from db import db_session
from models import PartnerOrg, User

#: 운영 점검을 열 수 없는 사람들. None 은 로그인하지 않은 사람이다.
OUTSIDERS = ("MANAGER", "STAFF", "VIEWER", "PARTNER", None)


def client_of(app: Any, role: str | None) -> Any:
    """그 역할로 로그인한 브라우저를 준다."""
    client = app.test_client()
    if role is None:
        return client
    org = PartnerOrg(name="점검 협력사")
    db_session.add(org)
    db_session.flush()
    db_session.add(User(username="someone", password=generate_password_hash("pw"), role=role, name="점검",
                        partner_org_id=org.id if role == "PARTNER" else None))
    db_session.commit()
    client.post("/login", data={"username": "someone", "password": "pw"})
    with client.session_transaction() as login:
        assert login.get("user_id")
    return client
