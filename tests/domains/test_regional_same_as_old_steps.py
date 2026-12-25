"""체크 칸 · 메모 · 공유 보내기가 저장을 마치고 되돌리는 차례와, 저장 함수에 넘기는 것이 옛 함수와 같은지 본다.

답과 저장한 칸은 ``test_regional_same_as_old_saves.py`` 가 견준다.
"""
from __future__ import annotations

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from foms.api.orders import regional as old_status
from foms.areas.regional.routes import status as new_status
from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from foms.services.orders import regional_auto_share as ras
from foms.services.orders import share_bundle_send as bundle_send
from tests.domains.test_regional_same_as_old_saves import (  # noqa: F401 — sent 는 이름으로 부르는 준비물
    DISMISS, RESULTS, SAVES, SEND, VIEWS, WAITING, _order, _state, sent)
from tests.support.session_login import login_new_user


@pytest.fixture
def steps(monkeypatch) -> list:
    """DB 에 저장을 마친 일과 되돌린 일을 일어난 차례로 적는다.

    시험은 화면과 같은 세션으로 읽어서, 마치지 않은 저장도 남은 것처럼 보인다. 그래서 부른 차례를 따로 본다.
    """
    calls: list = []
    for name in ("commit", "rollback"):
        real = getattr(Session, name)

        def _told(self, _real=real, _name=name):
            calls.append(_name)
            return _real(self)

        monkeypatch.setattr(Session, name, _told)
    return calls


@pytest.fixture
def same_steps(client, monkeypatch, steps):
    """옛 view 와 새 view 가 저장을 마치고 되돌린 차례가 같은지 보고 그 차례와 답 번호를 돌려준다."""

    def _run(endpoint, url, body, *, headers=None, order=None, prepare=lambda order_id: None):
        results = []
        for number, view in enumerate(VIEWS[endpoint]):
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            order_id = _order(**(order or {}))
            prepare(order_id)
            steps.clear()
            sent_headers = {key: value.format(number=number) for key, value in (headers or {}).items()}
            response = client.post(url.format(id=order_id), json={"order_id": order_id, **body}, headers=sent_headers)
            results.append((response.status_code, list(steps)))
        assert results[1] == results[0]
        return results[0]

    return _run


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_saving_is_finished_and_undone_in_the_same_order(client, same_steps, endpoint, url, body):
    login_new_user(client, "qa_save", "STAFF")
    status, done = same_steps(endpoint, url, body)
    assert status == 200 and "commit" in done
    status, undone = same_steps(endpoint, url, body, headers={"If-Match": "99"})
    assert status == 409 and undone[0] == "rollback"


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_trouble_is_undone_in_the_same_order(client, same_steps, monkeypatch, endpoint, url, body):
    login_new_user(client, "qa_save", "STAFF")

    def _broken(*_args, **_kwargs):
        raise RuntimeError("시험")

    for module in (old_status, new_status):
        monkeypatch.setattr(module, "execute_order_mutation", _broken)
    status, undone = same_steps(endpoint, url, body)
    assert status == 500 and undone[0] == "rollback"


@pytest.mark.parametrize(("state", "asked", "columns"), [
    (None, False, {}), ("in_flight", True, {}), ("failed", False, {}), (None, True, {}),
    (None, True, {"is_regional": False}), (None, True, {"structured_data": {"source": PARTNER_SOURCE_MARKER}}),
    (None, True, WAITING)])
@pytest.mark.parametrize("trouble", ["", "answer", "database"])
def test_send_is_finished_and_undone_in_the_same_order(
        client, same_steps, monkeypatch, sent, state, asked, columns, trouble):
    login_new_user(client, "qa_save", "ADMIN")

    def _send(*_args, **_kwargs):
        if trouble == "database":
            raise SQLAlchemyError("시험")
        return RESULTS[1] if trouble else RESULTS[0]

    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", _send)
    same_steps(SEND, "/api/regional-share/{id}/send", {}, order=columns,
               prepare=lambda order_id: _state(order_id, state, asked))


def test_dismiss_trouble_is_undone_in_the_same_order(client, same_steps, monkeypatch, sent):
    login_new_user(client, "qa_save", "ADMIN")

    def _broken(*_args, **_kwargs):
        raise SQLAlchemyError("시험")

    monkeypatch.setattr(ras, "close_ask", _broken)
    status, undone = same_steps(DISMISS, "/api/regional-share/{id}/dismiss", {})
    assert status == 500 and undone[0] == "rollback"


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_what_is_handed_to_the_saver_is_the_same(client, monkeypatch, endpoint, url, body):
    """저장 함수에 넘기는 요청 이름(앞뒤 빈칸을 뗀 것)과, 바뀌었다고 알릴 화면 이름을 본다."""
    login_new_user(client, "qa_save", "STAFF")
    results = []
    for module, view in zip((old_status, new_status), VIEWS[endpoint], strict=True):
        real, handed = module.execute_order_mutation, []

        def _spy(db, *, mutation, _real=real, _handed=handed, _name=module.__name__, **more):
            _key = more["idempotency_key"]

            def _mutation(sess, orders):
                told = mutation(sess, orders)
                _handed.append([name.replace(str(orders[0].id), "주문") for name in told[orders[0].id]])
                return told

            _handed.append((_key and _key.replace(_name, "옛것이나 새것"), more["policy_id"], more["actor_user_id"]))
            return _real(db, mutation=_mutation, **more)

        monkeypatch.setattr(module, "execute_order_mutation", _spy)
        monkeypatch.setitem(client.application.view_functions, endpoint, view)
        for key in (f"  qa-key-{module.__name__}  ", "   "):  # 같은 이름을 두 번 쓰면 두 번째는 저장하지 않는다
            client.post(url, json={"order_id": _order(), **body}, headers={"Idempotency-Key": key})
        results.append(handed)
    assert results[1] == results[0]
    assert results[0][0][0] == "qa-key-옛것이나 새것" and results[0][2][0] is None
    assert results[0][1] == ["ORDER_DETAIL:주문", "ORDERS_INDEX"]
