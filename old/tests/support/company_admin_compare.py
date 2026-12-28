"""같은 요청을 옛 코드와 새 코드에 한 번씩 보내, 답과 DB 에 남은 줄을 나란히 돌려준다.

두 번째 요청을 보내기 전에 모든 표를 처음 모습으로 되돌린다. 그래서 두 코드는 똑같은 자료에서 시작한다.
"""
from __future__ import annotations

import datetime as dt
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, NamedTuple

from bs4 import BeautifulSoup
from sqlalchemy import text
from werkzeug.security import check_password_hash

from db import Base, db_session, engine
from models import User
from tests.support.session_pin_login import login_pinned

AREA = "company_admin"
Rows = dict[str, list[dict[str, Any]]]

#: 지금 시각으로 보는 폭. 두 요청은 몇 초 안에 끝난다.
_NOW = dt.timedelta(minutes=10)


class Answer(NamedTuple):
    """요청 하나가 남긴 것."""

    status: int
    location: str | None
    notices: list[tuple[str, str]]
    session_username: str | None
    page: dict[str, Any] | None
    rows: Rows


class Both(NamedTuple):
    """같은 요청을 받은 두 코드의 답."""

    old: Answer
    new: Answer


@contextmanager
def code(monkeypatch: Any, name: str) -> Iterator[None]:
    """``old`` 나 ``new`` 코드가 주소를 받게 한다."""
    with monkeypatch.context() as patch:
        if name == "new":
            patch.setenv("FOMS_NEW_AREAS", AREA)
            patch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
        else:
            patch.delenv("FOMS_NEW_AREAS", raising=False)
        yield


def read_rows() -> Rows:
    """모든 표의 모든 줄."""
    db_session.remove()
    with engine.connect() as conn:
        return {
            table.name: [dict(row) for row in conn.execute(table.select()).mappings()]
            for table in Base.metadata.sorted_tables
        }


def restore_rows(rows: Rows) -> None:
    """모든 표를 ``rows`` 모습으로 되돌린다."""
    db_session.remove()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
        if conn.execute(text("SELECT name FROM sqlite_master WHERE name='sqlite_sequence'")).first():
            conn.execute(text("DELETE FROM sqlite_sequence"))
        for table in Base.metadata.sorted_tables:
            if rows[table.name]:
                conn.execute(table.insert(), rows[table.name])


def ask_both(app: Any, monkeypatch: Any, admin_id: int, method: str, url: str, form: dict[str, Any] | None = None,
             **sent: Any) -> Both:
    """옛 코드에 요청하고, 표를 되돌린 뒤 새 코드에 같은 요청을 한다. ``sent`` 는 시험 클라이언트에 그대로 넘긴다(예: ``json``)."""
    before = read_rows()
    answers = []
    for name in ("old", "new"):
        restore_rows(before)
        with code(monkeypatch, name):
            answers.append(_ask(app, admin_id, method, url, form or {}, **sent))
    return Both(*answers)


def _ask(app: Any, admin_id: int, method: str, url: str, form: dict[str, Any], **sent: Any) -> Answer:
    for limiter in app.extensions.get("limiter", set()):
        limiter.reset()
    client = app.test_client()
    login_pinned(client, db_session.get(User, admin_id))
    response = client.open(url, method=method, data=form or None, follow_redirects=False, **sent)
    with client.session_transaction() as session:
        flashes = [tuple(one) for one in session.get("_flashes", [])]
        username = session.get("username")
    page = None
    if response.is_json:
        page = response.get_json()
    elif response.status_code != 302:
        page = _read_page(response.get_data(as_text=True))
    passwords = [form[key] for key in ("password", "new_password") if form.get(key)]
    return Answer(response.status_code, response.headers.get("Location"), flashes, username, page,
                  _steady(read_rows(), passwords))


def _steady(rows: Rows, passwords: list[str]) -> Rows:
    """요청할 때마다 달라지는 값(지금 시각 · 비밀번호 해시)을 견줄 수 있는 글로 바꾼다."""
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)

    def steady(key: str, value: Any) -> Any:
        if isinstance(value, dt.datetime):
            naive = value.replace(tzinfo=None)
            # UTC 로 적는 칸과 한국 시각으로 적는 칸이 섞여 있다.
            is_now = any(abs(naive - now - dt.timedelta(hours=hours)) < _NOW for hours in (0, 9))
            return "지금" if is_now else value
        if key == "password":
            return next((f"해시({one})" for one in passwords if check_password_hash(value, one)), "그 밖의 해시")
        return value

    return {name: [{key: steady(key, value) for key, value in row.items()} for row in found] for name, found in rows.items()}


def _read_page(html: str) -> dict[str, Any]:
    """화면에서 사람이 보는 글과 보낼 수 있는 값을 뽑는다."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()
    controls = [
        (tag.name, tag.get("name"), tag.get("value"), *(tag.has_attr(one) for one in ("checked", "selected", "disabled", "readonly", "required")))
        for tag in soup.find_all(["input", "select", "option", "textarea", "button"])
        if tag.get("name") != "csrf_token"
    ]
    return {
        "text": " ".join(soup.get_text(" ").split()),
        "controls": controls,
        "forms": [(tag.get("action"), (tag.get("method") or "get").lower()) for tag in soup.find_all("form")],
        "links": [tag.get("href") for tag in soup.find_all("a")],
    }
