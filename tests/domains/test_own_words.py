"""실패했을 때 화면에는 직원 말이 나가고, 컴퓨터가 쓴 글은 기록에만 남는다(옛 코드)."""

from __future__ import annotations

import io

import pytest
from sqlalchemy.exc import OperationalError

import foms.api.channel.channel_integration as channel
import foms.api.cs.as_close_no_visit_route as close_as
import foms.api.erp_map as erp_map
import foms.web.orders.listing as listing_page
from foms.core.own_words import SpokenError, own_words
from foms.services.common.address_converter import ROUTE_FAILURE_NO_ROUTE, FOMSAddressConverter
from foms.services.orders import quest_transition_service as quests
from foms.services.orders.revision import IdempotencyKeyExpiredError, RevisionConflictError
from foms.services.production.lang_en import WORDS as IN_ENGLISH
from foms.services.storage import StorageAdapter
from tests.domains.test_as_close_no_visit import _login, _order
from tests.support.session_login import login_new_user

OTHERWISE = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."
RAW = "connection refused (10.0.0.1)"

#: 글을 종류에 정해 두지 않고, 던지는 자리에서 늘 한글로 적는 오류.
SAYS_WHEN_RAISED = {"RevisionError", "HoldStop", "DraftNotPromotedError", "ConfirmedItemRemovedError",
                    "TransitionError", "DrawingGateBlockedError", "ItemsConstructionOpenError"}
#: 공장 화면에서는 나지 않는 오류라 영어가 없어도 된다.
ONLY_IN_KOREAN = {quests.StandaloneStageAdvanceError, quests.QuestIncompleteError}


@pytest.fixture(autouse=True)
def _old_code(monkeypatch):
    monkeypatch.setenv("FOMS_NEW_AREAS", "")


def _raise(error: BaseException):
    def boom(*_args, **_more):
        raise error
    return boom


@pytest.mark.parametrize("text", [
    "종료 사유를 적어 주세요.", "'홍길동' 기사님은 이미 배정되었습니다.", "#12: 주문이 없습니다.", "AS 접수가 없습니다.", "3개까지 올릴 수 있습니다.",
    "HEIC 사진을 열지 못했습니다.", "date_from 이 date_to 보다 뒤입니다: 2026-12-31 > 2026-12-01", "[네이버] 답을 읽지 못했습니다."])
def test_our_own_sentence_is_shown(text):
    assert own_words(ValueError(text), OTHERWISE) == text


@pytest.mark.parametrize("error", [
    ValueError("invalid literal for int() with base 10: '가'"), AttributeError("'NoneType' object has no attribute 'get'"),
    KeyError("고객 이름"), OperationalError("저장 실패", {"name": "홍길동"}, Exception("끊김")), RuntimeError(""), RuntimeError(RAW),
    TypeError("unsupported operand: '홍길동'"), ValueError("'홍길동' is not in list"), ValueError("could not convert string to float: '가'"),
    OSError("[WinError 10061] 대상 컴퓨터에서 연결을 거부했습니다"),
], ids=lambda error: str(error)[:24] or type(error).__name__)
def test_a_computer_text_is_not_shown(error):
    assert own_words(error, OTHERWISE) == OTHERWISE


def _kinds(parent=SpokenError) -> set[type]:
    return {kind for child in parent.__subclasses__() for kind in {child, *_kinds(child)} if kind.__module__.startswith("foms.")}


def test_every_kind_has_a_sentence(app):
    """주소들은 이 오류의 글을 그대로 보여 준다. 글이 없으면 던질 때 적은 영어가 화면에 나간다."""
    kinds = _kinds()
    assert {kind.__name__ for kind in kinds if not kind.words} <= SAYS_WHEN_RAISED
    spoken = {kind for kind in kinds if kind.words}
    assert len(spoken) >= 10
    for kind in spoken:
        assert own_words(SpokenError(kind.words), "") == kind.words
        assert kind in ONLY_IN_KOREAN or kind.words in IN_ENGLISH, f"공장 화면의 영어가 없다: {kind.__name__}"


def test_the_detail_stays_in_the_record():
    error = IdempotencyKeyExpiredError("idempotency key expired at 2026-01-01")
    assert "expired" not in str(error) and error.__notes__ == ["idempotency key expired at 2026-01-01"]
    assert str(RevisionConflictError({7: 3})) == RevisionConflictError.words


def test_bulk_work_on_the_order_list(client, monkeypatch):
    login_new_user(client, "boss", name="홍길동")
    monkeypatch.setattr(listing_page, "get_db", _raise(RuntimeError(RAW)))
    form = {"action": "delete", "selected_order": "1"}
    client.post("/bulk_action", data=form)
    with client.session_transaction() as sess:
        assert sess["_flashes"] == [("error", "주문을 한꺼번에 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.")]


@pytest.mark.parametrize("error, status, words", [
    (RevisionConflictError({7: 3}), 409, RevisionConflictError.words),
    (ValueError("이미 닫힌 AS입니다."), 409, "이미 닫힌 AS입니다."),
    (ValueError(RAW), 409, "AS를 종료하지 못했습니다. 잠시 뒤 다시 해 주세요."),
], ids=["둘이 함께 누름", "우리가 쓴 글", "컴퓨터가 쓴 글"])
def test_refused_as_command(client, monkeypatch, error, status, words):
    _login(client)
    order_id = _order()
    monkeypatch.setattr(close_as, "close_as_without_visit", _raise(error))
    answer = client.post(f"/api/orders/{order_id}/as/close-no-visit", json={"reason": "전화로 해결"})
    assert (answer.status_code, answer.get_json()["error"]) == (status, words)


def test_channel_readiness(client, monkeypatch):
    login_new_user(client, "boss", name="홍길동")
    monkeypatch.setattr(channel, "get_db", _raise(RuntimeError(RAW)))
    answer = client.get("/api/channel/health")
    assert answer.status_code == 503 and answer.get_json()["error"] == "상태를 확인하지 못했습니다. 잠시 뒤 다시 해 주세요."


@pytest.mark.parametrize("error, delivered, status, words, unsure", [
    (RuntimeError("없는 방"), False, 502, "채널톡 API 오류: 없는 방", None),
    (ValueError(RAW), False, 500, channel._PUSH_FAILED, None),
    (ValueError(RAW), True, 502, channel._PUSH_UNSURE, True),
    (RuntimeError(RAW), True, 502, channel._PUSH_UNSURE, True),
], ids=["채널톡이 거절", "보내기 전에 멈춤", "보낸 뒤 멈춤", "보낸 뒤 거절"])
def test_failed_channel_push(error, delivered, status, words, unsure):
    """보낸 뒤에 멈췄으면 방부터 보라고 한다. 500 으로 답하면 공통 처리가 이 글을 지워 버린다."""
    body, got = channel._push_failure(error, delivered=delivered)
    assert (got, body["message"], body.get("maybe_sent")) == (status, words, unsure)


def test_file_that_cannot_be_stored(monkeypatch, tmp_path):
    storage = StorageAdapter()
    monkeypatch.setattr(storage, "storage_type", "local")
    monkeypatch.setattr(storage, "upload_folder", str(tmp_path), raising=False)
    monkeypatch.setattr("foms.services.storage.os.makedirs", _raise(OSError(RAW)))
    result = storage.upload_file(io.BytesIO(b"a"), "a.png", "orders/1")
    assert result["success"] is False and result["message"] == StorageAdapter._UPLOAD_FAILED


@pytest.mark.parametrize("kind, words", [
    (ROUTE_FAILURE_NO_ROUTE, "경로를 찾을 수 없습니다."), ("TRANSIENT", "경로를 계산하지 못했습니다. 잠시 뒤 다시 해 주세요.")])
def test_route_on_the_map(client, monkeypatch, kind, words):
    login_new_user(client, "boss", name="홍길동")
    monkeypatch.setattr(FOMSAddressConverter, "calculate_route",
                        lambda *_args, **_more: {"status": "error", "message": RAW, "failure_kind": kind})
    rule = next(rule.rule for rule in client.application.url_map.iter_rules() if rule.endpoint.endswith("api_calculate_route"))
    answer = client.get(rule, query_string={"start_lat": 37.5, "start_lng": 127.0, "end_lat": 37.6, "end_lng": 127.1})
    assert (answer.status_code, answer.get_json()["error"]) == (400, words)
    assert erp_map._ROUTE_FAILED.startswith("경로를 계산하지")
