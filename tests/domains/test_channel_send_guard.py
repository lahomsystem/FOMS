"""스테이징 채널톡 막이 — 허용하지 않은 방 · 상담으로는 채널톡 요청이 나가지 않고, 운영은 그대로 보낸다."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
import requests

from foms.services import channel_client, channel_memo, channel_send
from foms.services.outbound_msg_guard import BLOCKED_ERROR_CODE

ROOM, CHAT = "room-1", "chat-1"
TEST_CHATS_ENV = "FOMS_CS_MEMO_TEST_CHAT_IDS"
STAGING = {"RAILWAY_PROJECT_NAME": "FOMS-DEV", "RAILWAY_ENVIRONMENT": "production"}


class _Answer:
    status_code = 200

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        message = {"message": {"id": "m-1"}}
        return {"result": {"accessToken": "token", **message}, **message}


@pytest.fixture
def sent(monkeypatch):
    """나간 요청의 주소. 토큰 받기도 센다."""
    urls: list[str] = []

    def _request(url, **_options):
        urls.append(url)
        return _Answer()

    for verb in ("put", "post", "patch"):
        monkeypatch.setattr(requests, verb, _request)
    monkeypatch.setattr(channel_client, "CHANNEL_APP_SECRET", "secret")
    monkeypatch.setattr(channel_client, "CHANNEL_ID", "1")
    monkeypatch.setattr(channel_client, "_token_cache", {})
    monkeypatch.setattr(channel_client.channel_token_cache, "shared_token", lambda *_a, **_k: None)
    monkeypatch.setenv("CHANNEL_OPENAPI_KEY_LAHOM", "key")
    monkeypatch.setenv("CHANNEL_OPENAPI_SECRET_LAHOM", "secret")
    for name in (channel_client.ALLOWLIST_ENV, TEST_CHATS_ENV, "RAILWAY_PROJECT_NAME", "RAILWAY_ENVIRONMENT", "FOMS_ENV"):
        monkeypatch.delenv(name, raising=False)
    return urls


def _env(monkeypatch, values: dict[str, str]) -> None:
    for name, value in values.items():
        monkeypatch.setenv(name, value)


def _memo(**more):
    return channel_memo.send_private_memo(CHAT, "글", brand="LAHOM", bot_name="FOMS", channel_id="1", private=True, **more)


WAYS = {
    "단체방 글": lambda: channel_client.send_group_message(ROOM, "글"),
    "단체방 파일": lambda: channel_client.send_group_message(ROOM, "", files=[{"url": "https://x.test/a", "fileName": "a"}]),
    "상담 글": lambda: channel_client.send_user_chat_message(CHAT, "글"),
    "상담 단추 글": lambda: channel_client.send_user_chat_buttons("LAHOM", CHAT, "글", [("보기", "https://x.test")]),
    "상담 이름표": lambda: channel_client.label_user_chat(
        "LAHOM", user_chat_id=CHAT, user_id="u-1", customer_name="손님", description="설명"),
    "상담 공개 글": lambda: channel_send.send_public_bot_message(CHAT, "글", channel_id="1", bot_name="FOMS", request_id="r-1"),
    "내부 메모": _memo,
    "단추 달린 내부 메모": lambda: _memo(buttons=[("보기", "https://x.test")]),
}
every_way = pytest.mark.parametrize("send", WAYS.values(), ids=WAYS.keys())


@every_way
@pytest.mark.parametrize("allowlist", [None, "", " , ", "room-10,chat-10"])
def test_staging_sends_nothing_outside_the_list(sent, monkeypatch, caplog, send, allowlist):
    _env(monkeypatch, STAGING)
    if allowlist is not None:
        monkeypatch.setenv(channel_client.ALLOWLIST_ENV, allowlist)

    result = send()

    assert (result["success"], result["error"]) == (False, BLOCKED_ERROR_CODE)
    assert sent == []  # 토큰도 받지 않는다
    assert "스테이징 발송 막음" in caplog.text


@every_way
def test_staging_sends_to_listed_targets(sent, monkeypatch, send):
    _env(monkeypatch, {**STAGING, channel_client.ALLOWLIST_ENV: f"other, {ROOM} ,{CHAT}"})

    assert send()["success"] is True
    assert sent


def test_test_chats_of_the_draft_memo_open_chats_but_not_rooms(sent, monkeypatch):
    _env(monkeypatch, {**STAGING, TEST_CHATS_ENV: f"{ROOM},{CHAT}"})

    assert channel_client.send_user_chat_message(CHAT, "글")["success"] is True
    assert channel_client.send_group_message(ROOM, "글")["success"] is False


@every_way
@pytest.mark.parametrize("env", [
    {"RAILWAY_PROJECT_NAME": "FOMS-PRODUCTION", "RAILWAY_ENVIRONMENT": "production"},
    {"RAILWAY_PROJECT_NAME": "FOMS-PRODUCTION", "FOMS_ENV": "staging"},
    {"RAILWAY_PROJECT_NAME": "FOMS-PRODUCTION", channel_client.ALLOWLIST_ENV: "other"},
    {"RAILWAY_ENVIRONMENT": "production"},
    {"RAILWAY_PROJECT_NAME": "이상한 이름", "RAILWAY_ENVIRONMENT": "production"},
    {},
])
def test_production_and_unclear_servers_send_as_before(sent, monkeypatch, send, env):
    _env(monkeypatch, env)

    assert send()["success"] is True
    assert sent


@pytest.mark.parametrize("env", [
    {"RAILWAY_PROJECT_NAME": "FOMS-DEV", "FOMS_ENV": "production"},
    {"RAILWAY_PROJECT_NAME": " foms-dev "},
    {"FOMS_ENV": "staging"},
])
def test_staging_is_recognised_by_project_name_first(sent, monkeypatch, env):
    _env(monkeypatch, env)

    assert channel_client.send_group_message(ROOM, "글")["error"] == BLOCKED_ERROR_CODE
    assert sent == []


def test_manual_push_is_told_it_was_not_sent(sent, monkeypatch):
    _env(monkeypatch, STAGING)

    with pytest.raises(channel_client.ChannelSendBlocked) as blocked:
        channel_client.send_group_message(ROOM, "글", raise_on_error=True)

    assert channel_client.may_have_been_sent(blocked.value) is False
    assert sent == []


def test_every_channeltalk_write_is_in_the_guarded_files():
    """채널톡 주소로 쓰는 요청을 새 파일에 만들면 여기서 걸린다. 만들 때 `ensure_target_allowed` 를 함께 부른다."""
    root = Path(__file__).resolve().parents[2]
    writers: dict[str, int] = {}
    for path in (root / "foms").rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        if not any(word in source for word in ("channel.io", "_OPEN_API_BASE", "OPEN_API_BASE", "_NATIVE_FUNCTIONS_URL")):
            continue
        count = sum(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in {"put", "post", "patch", "request"} and "requests" in ast.unparse(node.func)
                    for node in ast.walk(ast.parse(source)))
        if count:
            writers[path.relative_to(root).as_posix()] = count
    # channel_client 셋 = 토큰 받기 · 앱 함수 부르기 · 상담 이름표
    assert writers == {"foms/services/channel_client.py": 3, "foms/services/channel_memo.py": 1,
                       "foms/services/channel_send.py": 1}


def test_the_unguarded_request_is_called_only_inside_the_client():
    """앱 함수를 부르는 맨 안쪽 함수는 막음을 거치지 않는다. 밖에서는 `_call_native_function` 으로만 부른다."""
    root = Path(__file__).resolve().parents[2]
    users = {path.relative_to(root).as_posix() for path in (root / "foms").rglob("*.py")
             if "_put_native_function(" in path.read_text(encoding="utf-8")}
    assert users == {"foms/services/channel_client.py"}
