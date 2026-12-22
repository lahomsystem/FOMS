"""채널톡 접수가 '처리 중'에서 영영 멈추는 문제를 막는 시험.

배포로 RQ 작업이 잘리면 접수 행이 ``worker_processing`` 으로 남는다. 예전에는 같은 웹훅이 다시 와도 끝난
것으로 보고 무시해 그 접수가 영원히 멈췄다. 이 시험이 고정하는 것:

* 제한 시간(``WORKER_PROCESSING_STALE_MINUTES``)을 넘긴 '처리 중' 은 같은 웹훅이 다시 오면 되살려 다시 큐에 넣는다.
* 제한 시간 안이거나 다른 끝난 상태는 그대로 무시한다.
* 처리 시작 시각이 비어 있는 옛 행은 받은 시각으로 잰다.
* 처리를 시작하면 시작 시각이 적힌다.
"""

from datetime import datetime, timedelta
from unittest.mock import patch

from db import db_session
from foms.services.channel_inbound import (
    WORKER_PROCESSING_STALE_MINUTES,
    process_inbound_job,
    receive_webhook,
)
from models import ChannelInboundEventLog

_OVER = timedelta(minutes=WORKER_PROCESSING_STALE_MINUTES + 1)
_UNDER = timedelta(minutes=WORKER_PROCESSING_STALE_MINUTES - 1)


def _seed(event_id, *, status, received_ago, processed_ago=None):
    """접수 행을 만든다. ``*_ago`` 는 지금으로부터 얼마 전인지."""
    now = datetime.now()
    log = ChannelInboundEventLog(
        provider_event_id=event_id,
        dedupe_key=f"evt_{event_id}",
        creation_key=f"crt-{event_id}",
        payload_hash="hash",
        status=status,
        raw_payload={"eventId": event_id, "type": "userChat"},
        received_at=now - received_ago,
        processed_at=(now - processed_ago) if processed_ago is not None else None,
    )
    db_session.add(log)
    db_session.commit()
    return log.id


def _payload(event_id):
    return {"eventId": event_id, "type": "userChat"}


def _status(log_id):
    db_session.expire_all()
    return db_session.get(ChannelInboundEventLog, log_id).status


@patch("foms.services.channel_inbound.enqueue_channeltalk_inbound")
def test_stale_processing_is_requeued_on_redelivery(mock_enqueue, app):
    mock_enqueue.return_value = True
    with app.app_context():
        log_id = _seed("stale-1", status="worker_processing", received_ago=_OVER, processed_ago=_OVER)

        code, body = receive_webhook(_payload("stale-1"))

        assert (code, body["status"]) == (200, "re_enqueued")
        mock_enqueue.assert_called_once_with(log_id)
        assert _status(log_id) == "received"


@patch("foms.services.channel_inbound.enqueue_channeltalk_inbound")
def test_recent_processing_is_still_ignored(mock_enqueue, app):
    with app.app_context():
        log_id = _seed("fresh-1", status="worker_processing", received_ago=_UNDER, processed_ago=_UNDER)

        code, body = receive_webhook(_payload("fresh-1"))

        assert (code, body["status"]) == (200, "duplicate_ignored")
        mock_enqueue.assert_not_called()
        assert _status(log_id) == "worker_processing"


@patch("foms.services.channel_inbound.enqueue_channeltalk_inbound")
def test_old_row_without_processed_at_uses_received_at(mock_enqueue, app):
    """시작 시각이 없는 옛 행은 받은 시각으로 재서, 오래 묵었으면 되살린다."""
    mock_enqueue.return_value = True
    with app.app_context():
        log_id = _seed("legacy-1", status="worker_processing", received_ago=_OVER)

        code, body = receive_webhook(_payload("legacy-1"))

        assert (code, body["status"]) == (200, "re_enqueued")
        assert _status(log_id) == "received"


@patch("foms.services.channel_inbound.enqueue_channeltalk_inbound")
def test_queue_wait_does_not_count_as_stuck(mock_enqueue, app):
    """받은 지 오래여도 처리를 막 시작했으면(시작 시각이 최근) 되살리지 않는다."""
    with app.app_context():
        log_id = _seed("slowq-1", status="worker_processing", received_ago=_OVER, processed_ago=_UNDER)

        code, body = receive_webhook(_payload("slowq-1"))

        assert (code, body["status"]) == (200, "duplicate_ignored")
        mock_enqueue.assert_not_called()
        assert _status(log_id) == "worker_processing"


@patch("foms.services.channel_inbound.enqueue_channeltalk_inbound")
def test_other_terminal_statuses_stay_ignored_even_when_old(mock_enqueue, app):
    with app.app_context():
        ids = {
            status: _seed(f"term-{status}", status=status, received_ago=_OVER, processed_ago=_OVER)
            for status in ("created", "parse_failed", "user_chat_handled")
        }

        for status, log_id in ids.items():
            code, body = receive_webhook(_payload(f"term-{status}"))
            assert (code, body["status"]) == (200, "duplicate_ignored"), status
            assert _status(log_id) == status

        mock_enqueue.assert_not_called()


@patch("foms.services.channel_inbound.enqueue_channeltalk_inbound")
def test_stale_processing_with_queue_down_returns_503_and_keeps_retryable(mock_enqueue, app):
    """큐가 죽어 있으면 503 으로 돌려 채널톡이 다시 보내게 한다. 되살린 행은 다음 재수신 때 다시 시도된다."""
    mock_enqueue.return_value = False
    with app.app_context():
        log_id = _seed("down-1", status="worker_processing", received_ago=_OVER, processed_ago=_OVER)

        code, body = receive_webhook(_payload("down-1"))
        assert (code, body["error"]) == (503, "queue_unavailable")
        assert _status(log_id) == "received"

        mock_enqueue.return_value = True
        code, body = receive_webhook(_payload("down-1"))
        assert (code, body["status"]) == (200, "re_enqueued")


@patch("foms.services.channel_inbound.enqueue_channeltalk_inbound")
def test_process_inbound_job_stamps_start_time(mock_enqueue, app, monkeypatch):
    """처리를 시작할 때 시작 시각이 적힌다 — 끝나면 끝난 시각으로 덮인다."""
    monkeypatch.setenv("CHANNEL_INBOUND_CREATE_ENABLED", "false")
    with app.app_context():
        log_id = _seed("stamp-1", status="received", received_ago=_OVER)
        log = db_session.get(ChannelInboundEventLog, log_id)
        log.raw_payload = {
            "entity": {"plainText": "고객명: 테스트\n연락처: 010-1111-2222\n주소: 서울시\n수주제품: 소파"}
        }
        db_session.commit()
        before = datetime.now()

        process_inbound_job(log_id)

        db_session.expire_all()
        log = db_session.get(ChannelInboundEventLog, log_id)
        assert log.status == "dry_run_completed"
        assert log.processed_at is not None and log.processed_at >= before
