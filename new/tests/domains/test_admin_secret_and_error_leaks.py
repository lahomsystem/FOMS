"""관리자 스크립트의 기본 비밀번호와 네이버 화면의 DB 오류 원문이 되살아나지 않게 붙든다."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash

from foms.services.integrations.naver_commerce import accounts
from scripts.ops import db_admin

_STRONG = "Abcd1234!xyz"


def _db_error(*_args, **_kwargs):
    raise OperationalError("SELECT secret_sql", {"phone": "CUSTOMER-PHONE"}, Exception("boom"))


def _fake_session(monkeypatch, admin, typed: list[str]):
    """admin 한 명만 돌려주는 가짜 세션과 비밀번호 입력을 끼운다."""
    query = SimpleNamespace(filter_by=lambda **_kw: SimpleNamespace(first=lambda: admin))
    commits: list[int] = []
    session = SimpleNamespace(query=lambda _m: query, commit=lambda: commits.append(1), close=lambda: None)
    monkeypatch.setattr(db_admin, "db_session", lambda: session)
    answers = iter(typed)
    monkeypatch.setattr(db_admin.getpass, "getpass", lambda _prompt: next(answers))
    return commits


def test_reset_admin_uses_typed_password_and_never_prints_it(monkeypatch, capsys) -> None:
    """입력한 비밀번호로만 바뀌고 화면에는 찍히지 않는다."""
    admin = SimpleNamespace(password="old", password_policy_version=0, session_version=0)
    commits = _fake_session(monkeypatch, admin, [_STRONG, _STRONG])
    db_admin.reset_admin_password()
    assert check_password_hash(admin.password, _STRONG)
    assert commits == [1]
    assert _STRONG not in capsys.readouterr().out


@pytest.mark.parametrize("typed", [["1234", "1234"], [_STRONG, "다른 글자"]])
def test_reset_admin_refuses_weak_or_mismatched_password(monkeypatch, typed) -> None:
    """약하거나 두 번이 다르면 저장하지 않는다."""
    admin = SimpleNamespace(password="old", password_policy_version=0, session_version=0)
    commits = _fake_session(monkeypatch, admin, typed)
    with pytest.raises(SystemExit):
        db_admin.reset_admin_password()
    assert admin.password == "old"
    assert commits == []


@pytest.mark.parametrize("error, shown", [(_db_error, False), (None, True)])
def test_naver_create_order_hides_only_db_errors(client, monkeypatch, error, shown) -> None:
    """DB 오류 원문은 가리고, 사람이 읽을 사유는 그대로 보여 준다."""
    from db import db_session
    from models import User

    def _reason(*_args, **_kwargs):
        raise RuntimeError("수집 계정이 없습니다")

    user = User(username=f"leak_admin_{shown}", password="x", name="관리자", role="ADMIN", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["role"] = "ADMIN"
    monkeypatch.setattr(accounts, "resolve_ingest_account_ids", error or _reason)
    response = client.post("/admin/naver-ingest/1/create-order", json={})
    assert response.status_code == 400, response.get_data(as_text=True)[:200]
    text = response.get_json()["error"]
    assert "secret_sql" not in text and "CUSTOMER-PHONE" not in text
    assert ("수집 계정이 없습니다" in text) is shown


def test_naver_broad_handlers_all_use_the_masking_helper() -> None:
    """``except Exception`` 이 오류 원문을 바로 돌려주는 자리가 다시 생기지 않는다."""
    import ast
    import inspect

    from foms.web.admin import naver_ingest

    tree = ast.parse(inspect.getsource(naver_ingest))
    raw = [
        node.lineno
        for handler in ast.walk(tree)
        if isinstance(handler, ast.ExceptHandler) and ast.unparse(handler.type or ast.Constant("")) == "Exception"
        for node in ast.walk(handler)
        if isinstance(node, ast.Return) and node.value and f"str({handler.name})" in ast.unparse(node.value)
    ]
    assert raw == []
