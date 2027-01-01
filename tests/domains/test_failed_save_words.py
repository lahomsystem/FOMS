"""저장하지 못했을 때와 로그인하지 못했을 때 화면에 사람이 읽을 글만 뜨는지 본다.

컴퓨터가 낸 오류 글은 화면에 보이지 않고 서버 기록에만 남는다. 사람의 계정을 저장하다 난 오류는 종류만 남긴다.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from typing import Any

import pytest
from flask import has_request_context, request
from sqlalchemy import event
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

from db import db_session
from foms.web.orders import edit as order_edit
from models import Order, User
from tests.support.session_login import login_form, login_new_user

PASSWORD = "Abcdef12"
RAW = "가짜 오류 글"
WRONG_LOGIN = "아이디 또는 비밀번호가 일치하지 않습니다."
RESTING = "비활성화된 계정입니다. 관리자에게 문의하세요."

ORDER = {"received_date": "2026-01-01", "customer_name": "홍길동", "phone": "010-0000-0000", "address": "가상구 시험로 1",
         "product": "붙박이장", "status": "RECEIVED"}


@pytest.fixture(autouse=True)
def _old_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_NEW_AREAS", "")


@pytest.fixture
def commits_fail() -> Iterator[None]:
    """저장 단추를 누른 요청에서 저장이 모두 실패한다."""
    def stop(_session: Session) -> None:
        if has_request_context() and request.method == "POST":
            raise RuntimeError(RAW)

    event.listen(Session, "before_commit", stop)
    yield
    event.remove(Session, "before_commit", stop)


def _staff(username: str, **columns: Any) -> int:
    values = {"name": "김철수", "role": "STAFF", "team": "CS", "is_active": True, **columns}
    user = User(username=username, password=generate_password_hash(PASSWORD), **values)
    db_session.add(user)
    db_session.commit()
    return user.id


def _order(erp: bool) -> int:
    order = Order(is_erp_order=erp, structured_data={} if erp else None, **ORDER)
    db_session.add(order)
    db_session.commit()
    return order.id


def _press(client: Any, path: str, form: dict[str, str]) -> str:
    return client.post(path, data=form, follow_redirects=True).get_data(as_text=True)


USER_SAVES = {
    "사용자 추가": ("/admin/users/add", "사용자를 추가하지 못했습니다. 잠시 뒤 다시 해 주세요.",
                {"username": "fresh", "password": PASSWORD, "name": "이영희", "role": "STAFF", "team": "SALES"}),
    "사용자 수정": ("/admin/users/edit/{staff}", "사용자 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.",
                {"username": "maker", "name": "이영희", "role": "STAFF", "team": "CS", "is_active": "on"}),
    "내 정보 저장": ("/profile", "내 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.", {"name": "이영희"}),
}


@pytest.mark.parametrize("name", USER_SAVES)
def test_user_save_says_it_plainly_and_records_only_the_kind(
    client: Any, commits_fail: None, caplog: pytest.LogCaptureFixture, name: str
) -> None:
    path, words, form = USER_SAVES[name]
    login_new_user(client, "boss", name="홍길동")
    staff_id = _staff("maker")
    with caplog.at_level(logging.WARNING):
        page = _press(client, path.format(staff=staff_id), form)
    assert words in page and RAW not in page
    left = [one for one in caplog.records if one.name == "foms.web.auth.routes"]
    assert [(one.getMessage(), one.exc_info) for one in left] == [(f"{name} 실패: RuntimeError", None)]
    db_session.remove()
    assert db_session.query(User).filter(User.name == "이영희").count() == 0


def test_menu_save_says_it_plainly(client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def stop(*_args: Any, **_kwargs: Any) -> None:
        raise OSError(RAW)

    login_new_user(client, "boss", name="홍길동")
    with monkeypatch.context() as patch, caplog.at_level(logging.ERROR):
        patch.setattr(os, "makedirs", stop)
        page = _press(client, "/admin/update_menu", {"menu_config": "{}"})
    assert "메뉴를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요." in page and RAW not in page
    assert _stacks(caplog) == [OSError]


def _stacks(caplog: pytest.LogCaptureFixture) -> list[type[BaseException]]:
    """서버 기록에 까닭까지 남은 오류의 종류."""
    return [one.exc_info[0] for one in caplog.records if one.name == "foms.error" and one.exc_info]


@pytest.mark.parametrize("erp", [True, False], ids=["ERP 주문", "옛 주문"])
@pytest.mark.parametrize("by_script", [False, True], ids=["화면", "스크립트"])
def test_order_save_says_it_plainly(
    client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, by_script: bool, erp: bool
) -> None:
    def stop(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError(RAW)

    monkeypatch.setattr(order_edit, "record_field_changes", stop)
    login_new_user(client, "boss", name="홍길동")
    order_id = _order(erp)
    headers = {"X-Requested-With": "XMLHttpRequest"} if by_script else None
    with caplog.at_level(logging.ERROR):
        answer = client.post(f"/edit/{order_id}", data={**ORDER, "product": "문"}, headers=headers)
    if by_script:
        assert answer.get_json() == {"status": "error", "message": "시스템 오류가 발생했습니다."}
    page = client.get("/profile").get_data(as_text=True) if by_script else answer.get_data(as_text=True)
    assert "주문을 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요." in page and RAW not in page
    assert by_script or 'id="erpEditShell"' in page, "수정 화면이 다시 열리지 않았다"
    assert _stacks(caplog) == [RuntimeError]
    db_session.remove()
    assert db_session.get(Order, order_id).product == "붙박이장"


@pytest.mark.parametrize(("password", "words"), [(PASSWORD, RESTING), ("Wrongpw99", WRONG_LOGIN)])
def test_resting_account_is_told_so_only_with_its_own_password(client: Any, password: str, words: str) -> None:
    """승인을 기다리는 계정과 똑같이, 쓰지 않는 계정이라는 안내는 비밀번호가 맞을 때만 뜬다."""
    _staff("resting", is_active=False)
    page = login_form(client, "resting", password).get_data(as_text=True)
    assert words in page and ({RESTING, WRONG_LOGIN} - {words}).pop() not in page
    with client.session_transaction() as login:
        assert "user_id" not in login
