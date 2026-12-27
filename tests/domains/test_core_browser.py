"""``foms.core.browser`` 가 세션 쿠키를 바뀐 때에만 다시 보내는지 본다."""

from __future__ import annotations

import pytest
from flask import Flask, jsonify, request, session

from foms.core.browser import recall, remember


@pytest.fixture()
def browser():
    app = Flask(__name__)
    app.secret_key = "browser-memory-test"

    @app.post("/remember")
    def write():
        remember("draft", request.get_json()["value"])
        return jsonify(draft=recall("draft"), written="draft" in session)

    @app.post("/raw")
    def raw():
        session["draft"] = request.get_json()["value"]
        return jsonify(written=True)

    return app.test_client()


def _send(browser, value, path="/remember"):
    answer = browser.post(path, json={"value": value})
    return answer.get_json(), "Set-Cookie" in answer.headers


@pytest.mark.parametrize("value", [7, [5, 4], "글자"])
def test_a_new_value_is_written_and_read_back(browser, value):
    assert _send(browser, value) == ({"draft": value, "written": True}, True)


@pytest.mark.parametrize("value", [7, [5, 4]])
def test_the_same_value_does_not_send_the_cookie_again(browser, value):
    _send(browser, value)
    assert _send(browser, value) == ({"draft": value, "written": True}, False)


@pytest.mark.parametrize("empty", [0, [], None, ""])
def test_an_empty_value_forgets(browser, empty):
    _send(browser, 7)
    assert _send(browser, empty) == ({"draft": None, "written": False}, True)


@pytest.mark.parametrize("empty", [0, [], None])
def test_forgetting_what_was_never_written_leaves_the_cookie_alone(browser, empty):
    assert _send(browser, empty) == ({"draft": None, "written": False}, False)


def test_an_empty_value_written_by_old_code_is_left_as_it_is(browser):
    _send(browser, 0, path="/raw")
    assert _send(browser, 0) == ({"draft": 0, "written": True}, False)
