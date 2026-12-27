"""작업판과 옆 창의 옛 함수 · 새 함수를 같은 자료 위에서 돌려 답과 SQL 을 견준다."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from flask import make_response, render_template
from sqlalchemy import event

import app as _app  # noqa: F401 — 구역 코드를 혼자 불러오면 서로 물고 도니 앱을 먼저 불러온다
from db import db_session
from models import Order, OrderAttachment, User
from tests.areas.drawing_workbench.drawer_world import order
from tests.areas.drawing_workbench.moved_html import without_moved
from tests.support.session_login import login_user

#: 머리글에 적히는 걸린 시간.
_TOOK = re.compile(r"\d+\.\d+|(?<==)\d+(?=;|$)")
#: 요청마다 새로 뽑는 보안 글자.
_NEW_EACH_TIME = re.compile(r'(nonce|name="csrf-token" content|name="csrf_token" value)="[^"]*"')

#: 새 화면이 부르는 템플릿 → 옛 화면이 부르던 템플릿. 이름만 다르고 그린 글자는 같아야 한다.
OLD_TEMPLATES = {
    "drawing_workbench/tablet_sheet_body.html": "drawing/partials/tablet_sheet_body.html",
    "drawing_workbench/workbench_dashboard.html": "drawing/workbench_dashboard.html",
    "drawing_workbench/workbench_dashboard_fragment.html": "drawing/partials/workbench_dashboard_fragment.html",
    "drawing_detail/workbench_detail.html": "drawing/workbench_detail.html",
    "drawing_detail/workbench_detail_fragment.html": "drawing/workbench_detail_fragment.html",
}


def text(value: Any) -> str:
    """키 차례까지 견주려고 글자로 바꾼다."""
    return json.dumps(value, ensure_ascii=False, default=repr)


def with_sql(run: Callable[[], Any]) -> tuple[Any, list[tuple[str, str]]]:
    """부른 답과 그동안 나간 SQL · 값."""
    steps: list[tuple[str, str]] = []

    def note(_conn: Any, _cursor: Any, sql: str, values: Any, *_rest: Any) -> None:
        steps.append((sql, repr(values)))

    bind = db_session.get_bind()
    event.listen(bind, "before_cursor_execute", note)
    try:
        return run(), steps
    finally:
        event.remove(bind, "before_cursor_execute", note)


def same(old: Callable[[], Any], new: Callable[[], Any]) -> tuple[Any, list[tuple[str, str]]]:
    """옛것과 새것의 답과 SQL 이 같은지 보고 새것을 준다."""
    seen = []
    for run in (old, new):
        db_session.rollback()
        db_session.expire_all()
        seen.append(with_sql(run))
    assert text(seen[1][0]) == text(seen[0][0])
    assert seen[1][1] == seen[0][1]
    return seen[1]


def _as_is(value: Any) -> Any:
    return value


def _without_size(headers: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """글에서 셈하는 머리글은 있는지만 본다. 싣는 파일 이름이 바뀌면 값도 달라진다."""
    return [(name, "<글에서 셈함>" if name in ("ETag", "Content-Length") else value) for name, value in headers]


#: 일부러 바꾼 자리를 걷어 내고 견줄 것.
_EXPECTED: dict[str, Callable[[Any], Any]] = {"page": without_moved, "headers": _without_size}


class Screen:
    """주소 하나를 옛 함수와 새 함수로 열어 답 · 템플릿에 넘긴 값 · SQL 을 견준다. 화면은 일부러 바꾼 자리만 걷어 내고 견준다."""

    def __init__(self, client: Any, monkeypatch: Any, endpoint: str, codes: tuple[Any, Any]) -> None:
        self.client, self.patch, self.endpoint = client, monkeypatch, endpoint
        self.name = endpoint.rsplit(".", 1)[-1]
        self.codes = codes
        self.given: dict[str, Any] = {}
        #: 마지막으로 연 옛 화면과 새 화면의 ETag.
        self.tags: list[str] = []
        #: 마지막에 그린 템플릿의 진짜 이름.
        self.drawn = ""
        #: False 면 템플릿을 그리지 않는다. 넘긴 값만 볼 때 빨라진다.
        self.draw = True
        #: 템플릿에 넘기는 값 가운데 바꿔서 그릴 것.
        self.instead: dict[str, Any] = {}
        #: 견주기 전에 일부러 바꾼 자리를 걷어 내는 함수들.
        self.expected = dict(_EXPECTED)

    def open(self, url: str, who: Any, headers: dict[str, str] | None = None) -> dict[str, Any]:
        """화면을 연다. 새 함수가 템플릿에 넘긴 값 · 글자 · 머리글 · SQL 을 준다."""
        if who is not None:
            login_user(self.client, db_session.get(User, who.id))
        # 첫 번째는 처음 부를 때만 하는 일을 미리 시켜 두는 것이라 견주지 않는다.
        old, new = self.codes
        _, was, now = (self._once(code, url, headers) for code in (old, old, new))
        self.tags = [tag for seen in (was, now) if (tag := dict(seen.get("headers", ())).get("ETag"))]
        for key, value in was.items():
            as_expected = self.expected.get(key, _as_is)
            assert as_expected(now[key]) == as_expected(value), key
        return now

    def _once(self, code: Any, url: str, headers: dict[str, str] | None) -> dict[str, Any]:
        self.given = {}

        def view(**kwargs: Any) -> Any:
            self.given["called"] = kwargs
            answer, steps = with_sql(lambda: make_response(getattr(code, self.name)(**kwargs)))
            self.given["sql"] = steps
            self.given["headers"] = [(name, _TOOK.sub("<시간>", value)) for name, value in answer.headers]
            return answer

        def shown(name: str, **passed: Any) -> str:
            self.drawn = name
            name_was = OLD_TEMPLATES.get(name, name)
            self.given.update(template=name_was, passed={key: text(value) for key, value in passed.items()})
            return render_template(name, **{**passed, **self.instead}) if self.draw else name_was

        self.patch.setitem(self.client.application.view_functions, self.endpoint, view)
        self.patch.setattr(code, "render_template", shown)
        db_session.remove()
        answer = self.client.get(url, headers=headers)
        db_session.remove()
        return {**self.given, "status": answer.status_code, "where": answer.headers.get("Location"),
                "page": _NEW_EACH_TIME.sub(r'\1=""', answer.get_data(as_text=True))}


def changed_order(due_in: int | None = 5, holder: Any = None, *, columns: dict[str, Any] | None = None,
                  stage: str = "DRAWING", deleted: bool = False, **pieces: Any) -> int:
    """지어낸 주문을 만들고 ``columns`` 의 칸을 고친다."""
    number = order(due_in, holder, stage=stage, deleted=deleted, **pieces)
    if columns:
        row = db_session.get(Order, number)
        for name, value in columns.items():
            setattr(row, name, value)
        db_session.commit()
    return number


def attach(order_id: int, key: str, *, thumb: str | None = None, **more: Any) -> int:
    """주문에 도면 파일 한 줄을 붙인다."""
    values = {"filename": key.rsplit("/", 1)[-1] or "이름없음", "file_type": "image", "category": "drawing", "file_size": 1, **more}
    row = OrderAttachment(order_id=order_id, storage_key=key, thumbnail_key=thumb, **values)
    db_session.add(row)
    db_session.commit()
    return row.id
