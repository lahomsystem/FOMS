"""새 코드에서 난 오류를 누구 탓으로 세는지. 우리 잘못만, 끄면 낫는 구역의 것으로, 고장으로 답했을 때만 세어야 한다."""
from __future__ import annotations

import errno
import io
import logging
import re
from collections.abc import Iterator

import jinja2
import pytest
import redis
import requests
from flask import after_this_request, make_response
from PIL import Image
from sqlalchemy.exc import DataError, OperationalError, PendingRollbackError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from werkzeug.exceptions import Forbidden

from foms.areas.files.service.heic import heic_to_jpeg
from foms.areas.naver.service.client_base import NaverCommerceHTTPError
from foms.core.area import one_job
from foms.core.own_words import SpokenError
from foms.platform import area_blame, area_job, area_return, area_switch
from tests.support.area_return import LIST, ROOT, blow_up, break_list, failures, start_deaf, stored, switch_on


@pytest.fixture(autouse=True)
def deaf(monkeypatch) -> Iterator[None]:
    yield from start_deaf(monkeypatch)


@pytest.fixture()
def is_on(app, monkeypatch) -> None:
    switch_on(monkeypatch, {"completion": "all"})


def _database(kind: type = OperationalError, words: str = "끊김", **numbers: str) -> Exception:
    return kind("SELECT 1", {}, type("Raw", (Exception,), numbers)(words))


def _caused_by(cause: Exception) -> Exception:
    error = RuntimeError("could not load")
    error.__cause__ = cause
    return error


def _met_while_handling(first: Exception) -> Exception:
    error = RuntimeError("could not load")
    error.__context__ = first
    return error


def _hidden_cause() -> Exception:
    error = _met_while_handling(requests.ConnectionError("x"))
    error.__suppress_context__ = True
    return error


def _used_after(first: str) -> Exception:
    """저장하다 실패한 세션을 되돌리지 않고 더 쓴 오류. 처음 까닭은 글에만 남는다."""
    return PendingRollbackError(f"This Session's transaction has been rolled back. Original exception was: ({first}) x", code="7s2a")


class _LostAddress(requests.exceptions.InvalidURL):
    """이름을 물려받은 것은 우리 탓이 아닐 수 있다."""


OUTSIDE = [
    lambda: requests.ConnectionError("x"), lambda: requests.ReadTimeout("x"), lambda: redis.ConnectionError("x"),
    lambda: redis.exceptions.ReadOnlyError("x"), lambda: type("PoolTimeout", (Exception,), {"__module__": "httpx2"})("x"),
    lambda: type("ReadError", (Exception,), {"__module__": "httpcore2._exceptions"})("x"), lambda: _LostAddress("x"),
    lambda: ConnectionResetError("x"), lambda: TimeoutError("x"), lambda: PoolTimeout("x"), _database,
    lambda: _database(sqlstate="57P01"), lambda: PendingRollbackError("x", code="8s2b"),
    lambda: _used_after("psycopg.OperationalError"), lambda: _used_after("psycopg.InterfaceError"),
    lambda: NaverCommerceHTTPError(500, "x"), lambda: _caused_by(requests.ConnectionError("x")),
    lambda: _met_while_handling(redis.TimeoutError("x")), *[lambda n=n: OSError(n, "x") for n in (errno.ENOSPC, errno.EMFILE, errno.ENFILE)],
]
REFUSALS = [lambda: ValueError("이미 처리한 주문입니다."), lambda: SpokenError("x"), Forbidden]
#: 바깥 사람이 아이디 칸에 적기만 해도 나는 오류. 세면 로그인하지 않은 사람이 구역을 끌 수 있다.
BAD_INPUT = [
    lambda: _database(DataError, "PostgreSQL text fields cannot contain NUL (0x00) bytes"),
    lambda: ValueError("A string literal cannot contain NUL (0x00) characters."),
    *[lambda n=n: _database(DataError, sqlstate=n) for n in ("22021", "22P05", "22003")],
    lambda: _database(DataError, "Unicode low surrogate must follow a high surrogate.", sqlstate="22P02"),
    lambda: _database(DataError, "Unicode high surrogate must not follow a high surrogate.", sqlstate="22P02"),
    lambda: UnicodeEncodeError("utf-8", "\ud83d", 0, 1, "surrogates not allowed"),
    lambda: TypeError("comparing strings with non-ASCII characters is not supported"),
]


@pytest.mark.parametrize("make_error", OUTSIDE + REFUSALS + BAD_INPUT)
def test_what_the_old_code_would_fail_on_too_does_not_count(monkeypatch, auth_client, is_on, make_error) -> None:
    calls = break_list(monkeypatch, make_error)
    for _ in range(3):
        auth_client.get(LIST)
    assert len(calls) == 3
    assert stored(area_switch.SETTING_KEY) == {"completion": "all"} and not stored(area_switch.FAILURES_KEY)


@pytest.mark.parametrize("make_error", [
    lambda: jinja2.TemplateNotFound("x.html"), lambda: FileNotFoundError("x"), _hidden_cause, lambda: MemoryError("x"),
    lambda: _database(sqlstate="57014"), lambda: _database(sqlstate="40P01"),
    *[lambda n=n: _database(DataError, sqlstate=n) for n in ("22P02", "22001", "22007")],
    lambda: redis.DataError("x"), lambda: redis.ResponseError("x"), lambda: requests.exceptions.InvalidURL("x"),
    lambda: requests.exceptions.MissingSchema("x"), lambda: requests.exceptions.InvalidSchema("x"),
    lambda: PendingRollbackError("x", code="7s2a"), lambda: _used_after("psycopg.errors.NotNullViolation"),
    lambda: _caused_by(redis.ResponseError("x")),
])
def test_our_own_mistakes_count(monkeypatch, auth_client, is_on, make_error) -> None:
    break_list(monkeypatch, make_error)
    auth_client.get(LIST)
    assert len(failures()) == 1


@pytest.mark.parametrize("do, is_broken_picture", [
    (lambda: Image.open(io.BytesIO(b"abc" * 99)), True),
    (lambda: Image.open(io.BytesIO(_picture("JPEG")[:400])).load(), True),
    (lambda: heic_to_jpeg(b"\0\0\0\x18ftypheic" + b"x" * 300), True),
    (lambda: Image.new("RGBA", (9, 9)).save(io.BytesIO(), "JPEG"), False),
    (lambda: Image.new("없는 꼴", (9, 9)), False),
    (lambda: Image.open("없는 파일.png"), False),
])
def test_broken_picture_is_not_our_mistake_but_misuse_is(do, is_broken_picture) -> None:
    with pytest.raises(Exception) as caught:  # noqa: PT011 — 꾸러미가 내는 오류의 종류가 저마다 다르다
        do()
    assert area_blame.is_outside(caught.value) is is_broken_picture


def _picture(kind: str) -> bytes:
    out = io.BytesIO()
    Image.effect_noise((90, 90), 60).save(out, kind)
    return out.getvalue()


def test_our_names_for_outside_trouble_exist() -> None:
    """이름을 바꾸거나 지우면 그 오류가 다시 우리 탓으로 세어진다."""
    code = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "foms").rglob("*.py"))
    assert sorted(area_blame._OUR_NAMES - set(re.findall(r"^class (\w+)\(", code, re.M))) == []


@pytest.mark.parametrize("status, times", [(400, 0), (404, 0), (409, 0), (499, 0), (200, 1), (302, 1), (500, 1), (502, 1)])
def test_recorded_error_counts_unless_the_answer_is_a_refusal(monkeypatch, auth_client, is_on, status, times) -> None:
    """잘못 넣은 값을 거절하면서 오류로 기록한 것은 고장이 아니다."""
    def record(*_args: object, **_kwargs: object) -> list:
        after_this_request(lambda _answer: make_response("x", status))
        try:
            raise KeyError("x")
        except KeyError:
            logging.getLogger("x").exception("받지 못한다")
        return []

    monkeypatch.setattr("foms.areas.completion.routes.api.completion_rows", record)
    assert auth_client.get(LIST).status_code == status
    assert len(failures()) == times


@pytest.mark.parametrize("level, has_error, times", [("error", True, 1), ("error", False, 0), ("warning", True, 0)])
def test_error_line_without_its_exception_counts(monkeypatch, auth_client, is_on, level, has_error, times) -> None:
    """``except`` 안에서 글만 오류로 남겨도 그때 처리하던 예외를 센다. 경고는 오류가 아니다."""
    def record(*_args: object, **_kwargs: object) -> list:
        log = getattr(logging.getLogger("x"), level)
        try:
            raise KeyError("x")
        except KeyError:
            if has_error:
                log("저장하지 못했습니다")
        if not has_error:
            log("저장하지 못했습니다")
        return []

    monkeypatch.setattr("foms.areas.completion.routes.api.completion_rows", record)
    auth_client.get(LIST)
    assert len(failures()) == times


PLATFORM, COMPLETION, RULES = "foms/platform/area_switch.py", "foms/areas/completion/routes/api.py", "foms/areas/order_rules/service/x.py"
FLASK, NOTIFY = "/py/site-packages/flask/app.py", "foms/areas/notify/service/push.py"
FRAME = [PLATFORM, COMPLETION, FLASK, "templates/completion/page.html", "templates/layout.html", "templates/frame/head.html"]
OLD_SERVICE = [PLATFORM, COMPLETION, "foms/services/x.py", RULES]


@pytest.mark.parametrize("files, off, area", [
    ([PLATFORM, COMPLETION, "foms/areas/completion/queries.py"], "", "completion"),
    ([PLATFORM, COMPLETION, RULES], "", "completion"),  # 구역에서 구역으로 바로 간 곳은 안쪽을 꺼도 새 코드가 그대로 부른다
    (FRAME, "", "frame"),
    (FRAME, "frame", "completion"),
    ([PLATFORM, COMPLETION, "foms/core/files.py", RULES], "", "completion"),
    ([PLATFORM, COMPLETION, "/py/site-packages/sqlalchemy/orm/session.py", NOTIFY], "", "completion"),
    ([PLATFORM, COMPLETION, ".venv/lib/site-packages/x.py", NOTIFY], "", "completion"),
    (OLD_SERVICE, "", "order_rules"),
    (OLD_SERVICE, "order_rules", "completion"),
    (["foms/web/x.py", "templates/layout.html", "templates/orders/list.html"], "", None),
    (["tools/ops/run_rq_worker.py", "/py/site-packages/rq/worker.py", NOTIFY], "", "notify"),
    (["foms/services/x.py", "foms/areas/order_extras/service/x.py", RULES], "", None),
    ([PLATFORM, COMPLETION], "completion", None),
])
def test_innermost_entrance_into_new_code_is_to_blame(files, off, area) -> None:
    with one_job():
        area_job.sides(0).update(dict.fromkeys(["completion", "order_rules", "notify", "frame"], True) | {off: False})
        assert area_return._whose(blow_up(*files)) == area


def test_blame_follows_the_first_cause_only_when_it_is_written_down() -> None:
    """``raise … from`` 으로 적은 까닭은 따라간다. 처리하다 우연히 만난 앞 오류는 따라가지 않는다."""
    with one_job():
        area_job.sides(0).update(completion=True, order_rules=True)
        error, first = blow_up(PLATFORM, COMPLETION), blow_up(PLATFORM, RULES)
        error.__context__ = first
        assert area_return._whose(error) == "completion"
        error.__cause__ = first
        assert area_return._whose(error) == "order_rules"
        first.__cause__ = error  # 서로를 까닭으로 적어도 끝난다
        assert area_return._whose(error)


def test_broken_shared_frame_turns_off_only_the_frame(app, auth_client, monkeypatch) -> None:
    """모든 화면이 쓰는 틀이 망가졌을 때 그 틀만 꺼져야, 나머지 새 화면이 차례로 꺼지지 않는다."""
    switch_on(monkeypatch, dict.fromkeys(["completion", "history", "frame"], "all"))
    read = app.jinja_env.loader.get_source

    def broken(env: object, name: str) -> tuple:
        code, file, is_fresh = read(env, name)
        return ("{{ {}['없는 칸']['또 없는 칸'] }}" + code, file, lambda: False) if name == "frame/head.html" else (code, file, is_fresh)

    monkeypatch.setattr(app.jinja_env.loader, "get_source", broken)
    app.jinja_env.cache.clear()
    try:
        answers = [auth_client.get(url).status_code for url in ["/erp/completion", "/erp/history/"] * 3]
    finally:
        app.jinja_env.cache.clear()
    assert answers == [500, 500, 500, 200, 200, 200]
    assert stored(area_switch.SETTING_KEY) == {"completion": "all", "history": "all", "frame": "old"}
