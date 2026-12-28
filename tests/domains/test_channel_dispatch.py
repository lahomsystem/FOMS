from __future__ import annotations

from tests.support.channel_push_paths import dispatch as channel_dispatch


from tests.support.channel_push_paths import policy as channel_policy


def test_get_routing_group_id_branches_on_push_kind(monkeypatch) -> None:
    monkeypatch.setenv("CHANNEL_GROUP_MEASUREMENT", "measure-grp")
    monkeypatch.setenv("CHANNEL_GROUP_DRAWING", "draw-grp")

    assert channel_policy.get_routing_group_id("manual", {"push_kind": "measurement"}) == "measure-grp"
    assert channel_policy.get_routing_group_id("manual", {"push_kind": "drawing"}) == "draw-grp"
    # 기본값(미지정) = 실측 그룹
    assert channel_policy.get_routing_group_id("manual", {}) == "measure-grp"


def test_get_routing_group_id_blocks_retired_group(monkeypatch) -> None:
    monkeypatch.setenv("CHANNEL_GROUP_MEASUREMENT", "554075")

    try:
        channel_policy.get_routing_group_id("manual", {"push_kind": "measurement"})
    except channel_policy.ChannelGroupRetiredError as exc:
        assert exc.group_id == "554075"
    else:
        raise AssertionError("retired ChannelTalk group should be blocked")


def test_get_routing_group_id_has_no_default_groups(monkeypatch) -> None:
    monkeypatch.delenv("CHANNEL_GROUP_DRAWING", raising=False)
    monkeypatch.delenv("CHANNEL_GROUP_MEASUREMENT", raising=False)
    for kind in ("drawing", "measurement"):
        try:
            channel_policy.get_routing_group_id("manual", {"push_kind": kind})
        except channel_policy.ChannelGroupUnconfiguredError:
            continue
        raise AssertionError("방 번호가 없으면 오류여야 한다")


def test_get_routing_group_id_routes_measure_room_to_own_group(monkeypatch) -> None:
    """실측 PUSH(measure_room)는 영발 그룹이 아니라 실측방으로 간다."""
    monkeypatch.setenv("CHANNEL_GROUP_MEASUREMENT", "measure-grp")
    monkeypatch.setenv("CHANNEL_GROUP_MEASURE_ROOM", "room-grp")
    assert channel_policy.get_routing_group_id("manual", {"push_kind": "measure_room"}) == "room-grp"

    monkeypatch.delenv("CHANNEL_GROUP_MEASURE_ROOM", raising=False)
    try:
        channel_policy.get_routing_group_id("manual", {"push_kind": "measure_room"})
    except channel_policy.ChannelGroupUnconfiguredError:
        pass
    else:
        raise AssertionError("방 번호가 없으면 오류여야 한다")


def test_dispatch_order_event_returns_failure_when_group_missing(monkeypatch) -> None:
    monkeypatch.setattr(channel_dispatch, "get_routing_group_id", lambda event_type, data: "")

    result = channel_dispatch.dispatch_order_event("manual", {"text": "hello"})

    assert result == {"success": False, "message_id": None}


def test_dispatch_order_event_applies_attachment_policy_before_send(monkeypatch) -> None:
    captured = {}

    monkeypatch.setattr(channel_dispatch, "get_routing_group_id", lambda event_type, data: "group-1")
    monkeypatch.setattr(channel_dispatch, "build_message_template", lambda event_type, data: "body")
    monkeypatch.setattr(channel_dispatch, "build_message_blocks", lambda event_type, data: [])

    def _fake_send_group_message(**kwargs):
        captured.update(kwargs)
        return {"success": True, "message_id": "msg-1"}

    monkeypatch.setattr(channel_dispatch, "send_group_message", _fake_send_group_message)

    files = [{"fileName": f"file-{index}.jpg"} for index in range(25)]
    result = channel_dispatch.dispatch_order_event("manual", {"files": files}, raise_on_error=True)

    assert result == {"success": True, "message_id": "msg-1"}
    assert captured["group_id"] == "group-1"
    assert captured["files"] == files[:20]
    assert len(captured["files"]) == 20
    assert captured["bot_name"] == "FOMS"


def test_dispatch_order_event_uses_pushed_by_name_for_bot_name(monkeypatch) -> None:
    captured = {}

    monkeypatch.setattr(channel_dispatch, "get_routing_group_id", lambda event_type, data: "group-1")
    monkeypatch.setattr(channel_dispatch, "build_message_template", lambda event_type, data: "body")
    monkeypatch.setattr(channel_dispatch, "build_message_blocks", lambda event_type, data: [])

    def _fake_send_group_message(**kwargs):
        captured.update(kwargs)
        return {"success": True, "message_id": "msg-1"}

    monkeypatch.setattr(channel_dispatch, "send_group_message", _fake_send_group_message)

    result = channel_dispatch.dispatch_order_event(
        "manual",
        {"text": "hello", "pushed_by_name": "강민경"},
        raise_on_error=True,
    )

    assert result == {"success": True, "message_id": "msg-1"}
    assert captured["bot_name"] == "FOMS강민경"
