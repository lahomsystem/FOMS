"""회사 지식 주소 파일 넷이 저마다 갖던 답 · 본문 · 권한 도우미를 한 벌로 모은 것이 옛것과 같은 일을 하는지 본다."""

from __future__ import annotations

import ast
import importlib
import inspect
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, g
from sqlalchemy.exc import IntegrityError

from foms.areas.knowledge.routes import replies
from foms.core.settings import SettingConflictError

HOMES = {"foms.api.brain": "read_api", "foms.api.brain_review": "review_api", "foms.api.brain_chat": "ask_api",
         "foms.api.brain_change_requests": "change_api"}
OLD = {name: importlib.import_module(name) for name in HOMES}
RENAMED = {"_reply": "reply", "_body": "body", "_viewer": "viewer_or_denied", "_read": "read",
           "body": "sent"}  # 받은 본문을 담던 이름 body 는 이제 도우미 이름이라 sent 로 부른다
GATHERED = {*RENAMED, "_ok", "_fail"}


class _OneHelper(ast.NodeTransformer):
    """옛 도우미 부르기를 모은 도우미 부르기로 바꾼다."""

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        nothing = ast.Constant(None)
        if isinstance(node.func, ast.Name) and node.func.id in ("_ok", "_fail"):
            args = [ast.Constant(200), *node.args, nothing] if node.func.id == "_ok" else [node.args[0], nothing, node.args[1]]
            return ast.Call(ast.Name("reply", ast.Load()), args, [])
        return node

    def visit_Name(self, node: ast.Name) -> ast.AST:
        return ast.Name(RENAMED.get(node.id, node.id), node.ctx)

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = RENAMED.get(node.arg, node.arg)
        return node


def _functions(module: Any, change: ast.NodeTransformer | None = None) -> dict[str, str]:
    found = {}
    for node in ast.parse(inspect.getsource(module)).body:
        if not isinstance(node, ast.FunctionDef) or node.name in GATHERED:
            continue
        node.decorator_list, node.returns = [], None
        if ast.get_docstring(node) is not None:
            node.body = node.body[1:]
        found[node.name] = ast.unparse(change.visit(node) if change else node)
    return found


#: 옛 화면을 보던 사람을 가르던 줄을 뺀 함수. 새 코드에서는 모두가 새 화면을 본다.
FOR_OLD_SCREEN = frozenset({"_graft_screen", "brain_chat_history", "brain_chat_question", "brain_chat_ask_team"})
#: 설정을 쓰는 문이 바뀌어 받는 오류가 하나 늘어난 함수. 답이 같은지는 아래 시험이 본다.
MORE_ERRORS = frozenset({"brain_chat_settings_save"})


@pytest.mark.parametrize("old", HOMES)
def test_only_the_helper_names_changed(old: str) -> None:
    new = _functions(importlib.import_module(f"foms.areas.knowledge.routes.{HOMES[old]}"))
    before = {name: body for name, body in _functions(OLD[old], _OneHelper()).items() if name not in FOR_OLD_SCREEN | MORE_ERRORS}
    assert before.keys() <= new.keys()
    assert {name: new[name] for name in before} == before


def _seen(answer: tuple[Any, int]) -> tuple[Any, ...]:
    response, status = answer
    return status, response.get_data(), sorted(response.headers.items())


@pytest.fixture
def app() -> Flask:
    return Flask(__name__)


@pytest.mark.parametrize("old", HOMES)
def test_an_answer_is_the_same(app: Flask, old: str) -> None:
    module = OLD[old]
    assert module.NOT_FOUND == replies.NOT_FOUND
    with app.test_request_context():
        if hasattr(module, "_reply"):
            for case in ((200, {"가": [1]}, None), (404, None, "없음"), (409, {"판": 2}, "겹침")):
                assert _seen(module._reply(*case)) == _seen(replies.reply(*case))
        else:
            assert _seen(module._ok({"가": 1})) == _seen(replies.reply(200, {"가": 1}, None))
            assert _seen(module._fail(400, "틀림")) == _seen(replies.reply(400, None, "틀림"))


@pytest.mark.parametrize("sent", ['{"a": 1}', "[1]", "null", "깨진 글", ""])
@pytest.mark.parametrize("old", [name for name in HOMES if hasattr(OLD[name], "_body")])
def test_a_body_is_read_the_same(app: Flask, old: str, sent: str) -> None:
    with app.test_request_context(method="POST", data=sent.encode(), content_type="application/json"):
        assert OLD[old]._body() == replies.body()


class _Db:
    def __init__(self) -> None:
        self.closed = 0

    def rollback(self) -> None:
        self.closed += 1


def _read(module: Any, read: Any, user: Any, viewer: Any, data: Any, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, ...]:
    db, asked = _Db(), []
    monkeypatch.setattr(module, "screen_viewer", lambda person: asked.append(person) or viewer)
    monkeypatch.setattr(module, "get_db", lambda: db)
    g.current_user = user
    return (*_seen(read(lambda session, who: asked.append((session is db, who)) or data)), asked, db.closed)


@pytest.mark.parametrize("user, viewer, data", [(None, "본다", 1), ("사람", None, 1), ("사람", "본다", {"가": 1}),
                                                ("사람", "본다", None), ("사람", "본다", [])])
@pytest.mark.parametrize("old", [name for name in HOMES if hasattr(OLD[name], "_read")])
def test_reading_asks_and_closes_the_same(app: Flask, old: str, user: Any, viewer: Any, data: Any,
                                          monkeypatch: pytest.MonkeyPatch) -> None:
    with app.test_request_context():
        was = _read(OLD[old], OLD[old]._read, user, viewer, data, monkeypatch)
        now = _read(replies, replies.read, user, viewer, data, monkeypatch)
    assert was == now


def _save_that_fails(module: Any, error: Exception, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, ...]:
    db = _Db()

    def fail(*_args: Any, **_kw: Any) -> None:
        raise error

    monkeypatch.setattr(module, "get_db", lambda: db)
    monkeypatch.setattr(module, "_opened", lambda _db: (None, SimpleNamespace(is_admin=True, user_id=1), None))
    monkeypatch.setattr(module, "save_chat_settings", fail)
    return (*_seen(module.brain_chat_settings_save()), db.closed)


def test_two_first_saves_at_once_get_the_same_answer(app: Flask, monkeypatch: pytest.MonkeyPatch) -> None:
    """설정 줄이 아직 없을 때 둘이 함께 저장하면, 옛 코드에서는 DB 가 막고 새 코드에서는 설정 문이 막는다. 화면이 받는 답은 같다."""
    from foms.areas.knowledge.routes import ask_api

    with app.test_request_context(method="POST", json={"changes": {}, "version": 0}):
        was = _save_that_fails(OLD["foms.api.brain_chat"], IntegrityError("", {}, Exception()), monkeypatch)
        now = _save_that_fails(ask_api, SettingConflictError(1), monkeypatch)
    assert was == now
