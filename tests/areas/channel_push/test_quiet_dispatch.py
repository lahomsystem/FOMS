"""채널톡에 넘기지 못하고 끝나는 갈래가 옛 코드와 새 코드에서 같은지 견준다. 아무것도 밖으로 나가지 않는다."""

from __future__ import annotations

import pytest

from foms.areas.channel_push.service import dispatch
from foms.services import channel_client, channel_dispatch

_DATA = {"group_id": "g-1", "text": "글", "order_id": 1, "customer_name": "홍길동", "pushed_by_name": "김철수"}


def _run(monkeypatch, caplog, module, event_type, raise_on_error, broken):
    sent = []

    def send(**message):
        sent.append(message)
        if broken:
            raise RuntimeError("채널톡이 멈춤")
        return {"success": True, "message_id": "m-1"}

    for place in (channel_client, channel_dispatch):
        monkeypatch.setattr(place, "send_group_message", send)
    caplog.clear()
    try:
        answer = module.dispatch_order_event(event_type, dict(_DATA), raise_on_error=raise_on_error)
    except RuntimeError as error:
        answer = ("RuntimeError", str(error))
    logs = [(record.name, record.levelname, record.getMessage(),
             record.exc_info[0].__name__ if record.exc_info else None) for record in caplog.records]
    return answer, sent, logs


@pytest.mark.parametrize("event_type", ["manual", "auto", "Manual", "", None])
@pytest.mark.parametrize("raise_on_error", [False, True])
@pytest.mark.parametrize("broken", [False, True])
def test_dispatch_answers_the_same(monkeypatch, caplog, event_type, raise_on_error, broken):
    old = _run(monkeypatch, caplog, channel_dispatch, event_type, raise_on_error, broken)
    new = _run(monkeypatch, caplog, dispatch, event_type, raise_on_error, broken)
    assert new == old
    answer, sent, _ = new
    assert len(sent) == (1 if event_type == "manual" else 0)
    if event_type != "manual":
        assert answer == {"success": False, "message_id": None}
    elif broken:
        assert answer == (("RuntimeError", "채널톡이 멈춤") if raise_on_error else {"success": False, "message_id": None})
