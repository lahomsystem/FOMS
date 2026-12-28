"""채널톡 받기 견주기 시험이 함께 쓰는 준비."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from foms.persistence.main.models import ChannelInboundEventLog
from models import ChannelWebhookConflict, ChannelWebhookIntent, ChannelWebhookJob, ChannelWebhookReceipt
from tests.areas.channel_inbound import sides
from tests.support.scratch_db_session import session_for

#: 받기 코드가 쓰는 표. 받은 기록을 가리키는 것부터 지운다.
_USED = (ChannelWebhookConflict, ChannelWebhookIntent, ChannelWebhookJob, ChannelWebhookReceipt, ChannelInboundEventLog)


@pytest.fixture
def keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """지어낸 웹훅 열쇠를 넣고, 받기에 듣는 다른 설정은 모두 비운다."""
    for name in ("CHANNEL_INBOUND_ENABLED", "CHANNEL_REPLAY_WINDOW_SECONDS", "CHANNEL_ALLOWED_GROUP_IDS",
                 "CHANNEL_INBOUND_CREATE_ENABLED"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CHANNEL_WEBHOOK_ENVELOPE_KEY", sides.ENVELOPE_KEY)
    sides.set_signing_keys(monkeypatch)


@pytest.fixture(scope="module")
def _two_databases() -> Iterator[tuple[Any, Any]]:
    old, new = session_for("chold"), session_for("chnew")
    try:
        yield next(old), next(new)
    finally:
        old.close()
        new.close()


@pytest.fixture
def two_sessions(_two_databases: tuple[Any, Any]) -> tuple[Any, Any]:
    """옛 코드가 쓸 빈 DB 와 새 코드가 쓸 빈 DB. 만드는 데 오래 걸려 파일마다 한 번 만들고, 시험마다 비워서 준다."""
    for session in _two_databases:
        session.rollback()
        for table in _USED:
            session.query(table).delete()
        session.commit()
        session.expunge_all()
    return _two_databases
