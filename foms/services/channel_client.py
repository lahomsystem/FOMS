"""ChannelTalk Native Functions API client."""

from __future__ import annotations

import logging
import os
import re
import time
from threading import Lock
from typing import Any

import requests
from urllib3.exceptions import NewConnectionError

from foms.platform.base_url import get_base_url
from foms.platform.sentry_setup import resolve_environment
from foms.services import channel_token_cache
from foms.services.outbound_msg_guard import BLOCKED_ERROR_CODE

logger = logging.getLogger(__name__)

_NATIVE_FUNCTIONS_URL = "https://app-store-api.channel.io/general/v1/native/functions"
_TOKEN_TTL_SECONDS = 29 * 60  # 29-minute cache (30-minute expiry minus one-minute buffer)
_TOKEN_EXPIRY_BUFFER_SECONDS = 60  # issueToken 이 준 expiresIn 에서 뺄 안전 버퍼

CHANNEL_APP_SECRET = os.environ.get("CHANNEL_APP_SECRET", "")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "")
CHANNEL_GROUP_MEASUREMENT = os.environ.get("CHANNEL_GROUP_MEASUREMENT", "")
CHANNEL_GROUP_CONSTRUCTION = os.environ.get("CHANNEL_GROUP_CONSTRUCTION", "")
CHANNEL_GROUP_GENERAL = os.environ.get("CHANNEL_GROUP_GENERAL", "")
FOMS_BASE_URL = get_base_url()  # 기본값 없음 — 없으면 None (옛 이름 호환용, 새 코드는 get_base_url())

__all__ = [
    "CHANNEL_APP_SECRET", "CHANNEL_ID", "CHANNEL_GROUP_MEASUREMENT", "CHANNEL_GROUP_CONSTRUCTION", "CHANNEL_GROUP_GENERAL",
    "FOMS_BASE_URL", "is_configured",
    "build_channel_bot_name", "send_group_message", "send_user_chat_message", "send_user_chat_buttons", "label_user_chat",
]

_BOT_NAME_PREFIX = "FOMS"
_BOT_NAME_MAX_LEN = 40

# Token cache: {channel_id: (access_token, expires_at_unix_ts)}
_token_lock = Lock()
_token_cache: dict[str, tuple[str, float]] = {}

#: 스테이징에서 글을 받아도 되는 시험용 방 · 상담 번호(쉼표로 나눔). 실제 번호는 Railway 변수에만 넣는다(저장소는 PUBLIC).
ALLOWLIST_ENV = "FOMS_CHANNEL_SEND_ALLOWLIST"
#: AI 초안 메모가 이미 쓰는 시험 상담 번호(:mod:`foms.services.cs_agent.memo`) — 상담 글은 이 번호로도 보낸다.
_TEST_CHATS_ENV = "FOMS_CS_MEMO_TEST_CHAT_IDS"


class ChannelSendBlocked(RuntimeError):
    """스테이징에서 허용하지 않은 방 · 상담이라 보내지 않았다(채널톡을 부르기 전). 다시 보낼 일이 아니다."""


def _is_test_server() -> bool:
    """스테이징인가. 확실하지 않으면 아니라고 답한다 — 운영 알림이 끊기면 안 된다.

    Railway 환경 이름은 스테이징도 ``production`` 이라 프로젝트 이름으로 가른다. 운영 프로젝트에 ``FOMS_ENV=staging`` 이
    잘못 들어가도 운영이고, 스테이징 프로젝트에 ``FOMS_ENV=production`` 이 들어가도 스테이징이다.
    """
    project = (os.environ.get("RAILWAY_PROJECT_NAME") or "").strip().upper()
    if project.endswith("-PRODUCTION"):
        return False
    return project.endswith("-DEV") or resolve_environment().lower() == "staging"


def ensure_target_allowed(group_id: Any = "", *, user_chat_id: Any = "") -> None:
    """채널톡에 쓰는 모든 길이 요청 바로 앞에 부른다. 스테이징이면 허용 목록에 적은 방 · 상담만 지나간다.

    Raises:
        ChannelSendBlocked: 스테이징인데 허용 목록에 없다(목록이 없거나 비어 있으면 모두 막는다).
    """
    if not _is_test_server():
        return
    names = (ALLOWLIST_ENV, _TEST_CHATS_ENV) if user_chat_id else (ALLOWLIST_ENV,)
    allowed = {part.strip() for name in names for part in os.environ.get(name, "").split(",")} - {""}
    target = str(user_chat_id or group_id or "").strip()
    if target in allowed:
        return
    logger.warning("[채널톡] 스테이징 발송 막음: 허용 목록에 없는 곳이라 보내지 않았습니다 (%s=%s)",
                   "chat" if user_chat_id else "group", target or "-")
    raise ChannelSendBlocked("스테이징에서는 허용한 시험용 방으로만 보냅니다. 이 글은 보내지 않았습니다.")


def is_configured() -> bool:
    """Return whether the required ChannelTalk env vars are configured."""
    return bool(CHANNEL_APP_SECRET and CHANNEL_ID)


def build_channel_bot_name(pushed_by_name: str | None = None) -> str:
    """
    Build the ChannelTalk bot display name for manual ERP push.

    Args:
        pushed_by_name: FOMS login user display name (``User.name``).

    Returns:
        ``FOMS{name}`` when name is present, otherwise ``FOMS``.
    """
    name = re.sub(r"[\x00-\x1f\x7f]", "", (pushed_by_name or "").strip())
    if not name:
        return _BOT_NAME_PREFIX
    bot_name = f"{_BOT_NAME_PREFIX}{name}"
    return bot_name[:_BOT_NAME_MAX_LEN]


def _issue_token(channel_id: str = "") -> tuple[str, float]:
    """Issue a ChannelTalk access token and return it with its local expiry timestamp.

    ``channel_id`` 를 주면 그 채널 토큰을 받는다(라홈·하우드는 채널톡 채널이 따로다 —
    앱이 그 채널에도 설치돼 있어야 한다). 비우면 기본 ``CHANNEL_ID``.
    """
    payload = {
        "method": "issueToken",
        "params": {
            "secret": CHANNEL_APP_SECRET,
            "channelId": channel_id or CHANNEL_ID,
        },
    }
    resp = requests.put(
        _NATIVE_FUNCTIONS_URL,
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    err = data.get("error") or {}
    if err.get("message"):
        raise RuntimeError(f"채널톡 issueToken 오류: {err['message']}")
    result = data["result"]
    access_token = result["accessToken"]
    try:
        ttl = int(result["expiresIn"]) - _TOKEN_EXPIRY_BUFFER_SECONDS
    except (KeyError, TypeError, ValueError):
        ttl = _TOKEN_TTL_SECONDS
    return access_token, time.time() + max(ttl, 60)


def _get_access_token(channel_id: str = "") -> str:
    """Return a cached valid access token (per channel) or issue a new one.

    프로세스 캐시 → Redis 공유 캐시(프로세스 여럿이 토큰 하나 — :mod:`foms.services.channel_token_cache`, 원장 R10-17) →
    발급 순서다. Redis 가 없거나 실패하면 예전처럼 이 프로세스가 발급한다.
    """
    if not is_configured():
        raise RuntimeError("CHANNEL_APP_SECRET, CHANNEL_ID 환경변수 미설정")

    cid = channel_id or CHANNEL_ID
    with _token_lock:
        cached = _token_cache.get(cid)
        if cached and time.time() < cached[1]:
            return cached[0]
    # 공유 캐시는 프로세스 잠금 밖에서 — Redis 잠금을 기다리는 동안 이 프로세스의 다른 채널톡 호출을 막지 않는다(R15-6).
    shared = channel_token_cache.shared_token(cid, lambda: _issue_token(cid), secret=CHANNEL_APP_SECRET)
    with _token_lock:
        cached = _token_cache.get(cid)
        if shared is None and cached and time.time() < cached[1]:
            return cached[0]  # Redis 없음 — 그사이 다른 스레드가 발급했다
        access_token, expires_at = shared if shared is not None else _issue_token(cid)
        _token_cache[cid] = (access_token, expires_at)
        return access_token


def _invalidate_token(stale_token: str, channel_id: str = "") -> None:
    """
    Drop the cached access token when ChannelTalk rejected it.

    다른 스레드 · 프로세스가 이미 새 토큰을 캐시했으면 그대로 둔다(방금 실패한 토큰만 버린다 — 공유 캐시도 같은 규칙).

    Args:
        stale_token: 401 을 받은 토큰 값.
    """
    cid = channel_id or CHANNEL_ID
    with _token_lock:
        cached = _token_cache.get(cid)
        if cached and cached[0] == stale_token:
            _token_cache.pop(cid, None)
    channel_token_cache.drop_shared_token(cid, stale_token, secret=CHANNEL_APP_SECRET)  # 공유 값도 그 토큰일 때만


def _is_unauthenticated_error(err: dict[str, Any]) -> bool:
    """
    Return whether a native-functions error means the access token is no longer valid.

    ChannelTalk 은 토큰이 죽으면 ``{"type":"unauthenticatedError","status":401,...}`` 을
    ``error.data`` 로 주거나 ``error.message`` 문자열 안에 그대로 실어 보낸다.

    Args:
        err: 응답 JSON 의 ``error`` 객체.

    Returns:
        토큰 재발급이 필요한 인증 오류면 True.
    """
    data = err.get("data") or {}
    if str(data.get("type") or "").lower() == "unauthenticatederror":
        return True
    message = str(err.get("message") or "").lower()
    return "unauthenticatederror" in message


def _put_native_function(payload: dict[str, Any], access_token: str) -> dict[str, Any]:
    """
    Call the native-functions endpoint with an access token and return the parsed body.

    Args:
        payload: ``method``/``params`` 요청 본문.
        access_token: ``x-access-token`` 헤더 값.

    Returns:
        응답 JSON dict.
    """
    resp = requests.put(
        _NATIVE_FUNCTIONS_URL,
        json=payload,
        headers={
            "Content-Type": "application/json",
            "x-access-token": access_token,
        },
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def may_have_been_sent(exc: BaseException) -> bool:
    """글 보내기가 이 오류로 끝났을 때, 글은 들어갔을 수도 있는가. 참이면 저절로 다시 보내면 안 된다.

    채널톡이 까닭을 적어 거절했거나(RuntimeError · 4xx), 토큰을 받다 실패했거나, 연결조차 못 했으면 거짓이다.
    보낸 뒤 답을 못 받았거나(시간 초과 · 끊김) 5xx 면 알 수 없으니 참이다.
    """
    if not isinstance(exc, requests.RequestException) or isinstance(exc, requests.ConnectTimeout):
        return False
    sent = getattr(exc, "request", None)
    if sent is not None and "x-access-token" not in (sent.headers or {}):
        return False  # 토큰을 받는 요청이었다
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code >= 500
    reason = getattr(exc.args[0], "reason", None) if exc.args else None
    return not isinstance(reason, NewConnectionError)


def _call_native_function(payload: dict[str, Any], channel_id: str = "") -> dict[str, Any]:
    """
    Call a native function with the cached token, retrying once on a dead token.

    캐시된 토큰이 만료 전에 무효화되는 경우가 있다(채널톡이 세션을 끊음). 죽은 토큰을
    버리고 재발급해 1회 재시도한다.

    Args:
        payload: ``method``/``params`` 요청 본문.
        channel_id: 토큰을 받을 채널(비우면 기본 ``CHANNEL_ID``).

    Returns:
        응답 JSON dict(``result`` 또는 ``error``).

    Raises:
        ChannelSendBlocked: 스테이징에서 허용하지 않은 방 · 상담(토큰도 받지 않는다).
    """
    params = payload.get("params") or {}
    ensure_target_allowed(params.get("groupId"), user_chat_id=params.get("userChatId"))
    access_token = _get_access_token(channel_id)
    data = _put_native_function(payload, access_token)
    err = data.get("error") or {}
    if err.get("message") and _is_unauthenticated_error(err):
        logger.warning("[채널톡] 액세스 토큰 무효 - 재발급 후 1회 재시도")
        _invalidate_token(access_token, channel_id)
        data = _put_native_function(payload, _get_access_token(channel_id))
    return data


def send_user_chat_message(
    user_chat_id: str,
    plain_text: str,
    *,
    bot_name: str = "FOMS",
    private: bool = False,
    channel_id: str = "",
) -> dict[str, Any]:
    """
    Write a message into a customer user chat (``writeUserChatMessage``).

    고객 상담(userChat)에 쓰는 유일한 경로다. 카카오 상담톡 상담이면 고객 카톡 대화방으로
    전달된다. ``private`` 면 매니저에게만 보이는 내부 메모로 쓴다(고객에게 안 감).
    실패는 예외 대신 ``success=False`` 로 돌려준다 — 호출자가 발급한 링크를 회수하는 등
    뒷정리를 해야 하므로 결과를 꼭 확인해야 한다.

    Args:
        user_chat_id: 채널톡 userChat id.
        plain_text: 보낼 글(링크는 글 안에 그대로 넣는다 — 카카오에서도 눌린다).
        bot_name: 보낸 이로 보일 봇 이름.
        private: 내부 메모로 쓸지.
        channel_id: 상담이 있는 채널(웹훅이 알려 준 값). 라홈·하우드는 채널이 따로라
            반드시 넘긴다. 비우면 기본 ``CHANNEL_ID``.

    Returns:
        ``{'success': bool, 'message_id': str | None, 'error': str | None}``.
    """
    if not user_chat_id:
        return {"success": False, "message_id": None, "error": "no_user_chat"}
    dto: dict[str, Any] = {"plainText": plain_text, "botName": bot_name}
    if private:
        dto["options"] = ["MESSAGE_OPTION_PRIVATE"]
    payload = {
        "method": "writeUserChatMessage",
        "params": {"channelId": channel_id or CHANNEL_ID, "userChatId": user_chat_id, "dto": dto},
    }
    try:
        data = _call_native_function(payload, channel_id)
    except ChannelSendBlocked:
        return {"success": False, "message_id": None, "error": BLOCKED_ERROR_CODE}
    except Exception as exc:
        logger.error("[채널톡] writeUserChatMessage 실패 (chat=%s): %s", user_chat_id, exc)
        return {"success": False, "message_id": None, "error": "request_failed"}
    err = data.get("error") or {}
    if err.get("message"):
        logger.error("[채널톡] writeUserChatMessage 오류 (chat=%s): %s", user_chat_id, err["message"])
        return {"success": False, "message_id": None, "error": "provider_error"}
    message_id = ((data.get("result") or {}).get("message") or {}).get("id")
    return {"success": True, "message_id": message_id, "error": None}


#: 채널톡 Open API(앱 함수에는 고객·상담 이름을 바꾸는 기능이 없다). 키는 채널마다 따로다.
_OPEN_API_BASE = "https://api.channel.io"
_OPEN_API_VERSION = "2026-06-01"


def _open_api_headers(brand: str) -> dict[str, str] | None:
    """브랜드 채널의 Open API 인증 헤더. 키가 없으면 ``None``(이름표 기능 꺼짐)."""
    key = os.environ.get(f"CHANNEL_OPENAPI_KEY_{brand}", "").strip()
    secret = os.environ.get(f"CHANNEL_OPENAPI_SECRET_{brand}", "").strip()
    if not (key and secret):
        return None
    return {"x-access-key": key, "x-access-secret": secret,
            "Channel-Version": _OPEN_API_VERSION, "Content-Type": "application/json"}


def label_user_chat(
    brand: str,
    *,
    user_chat_id: str,
    user_id: str,
    customer_name: str,
    description: str,
) -> dict[str, Any]:
    """
    Name the customer and describe the user chat so the inbox shows who it is.

    카카오 상담톡 고객은 채널톡 받은편지함에 이름 없이 뜬다. 고객 프로필 이름을 주문의
    고객 이름으로, 상담 설명을 "주문 · 고객 · 담당"으로 적는다. 실패해도 링크 발송은 이미
    끝났으므로 예외 없이 결과만 돌려준다.

    Args:
        brand: ``LAHOM``/``HAUD`` — 어느 채널 키를 쓸지.
        user_chat_id: 채널톡 userChat id.
        user_id: 채널톡 user id(웹훅 ``entity.personId``).
        customer_name: 고객 이름.
        description: 상담 설명(1000자 이하).

    Returns:
        ``{'success': bool, 'error': str | None}``.
    """
    headers = _open_api_headers(brand)
    if headers is None:
        return {"success": False, "error": "not_configured"}
    try:
        ensure_target_allowed(user_chat_id=user_chat_id)
    except ChannelSendBlocked:
        return {"success": False, "error": BLOCKED_ERROR_CODE}
    calls = []
    if user_id and customer_name:
        calls.append((f"{_OPEN_API_BASE}/open/users/{user_id}", {"profile": {"name": customer_name}}))
    if user_chat_id and description:
        calls.append((f"{_OPEN_API_BASE}/open/user-chats/{user_chat_id}",
                      {"description": description[:1000]}))
    error = None
    for url, body in calls:
        try:
            resp = requests.patch(url, json=body, headers=headers, timeout=10)
            if resp.status_code >= 400:
                logger.warning("[채널톡] 이름표 실패 %s status=%s", url.rsplit("/", 2)[-2], resp.status_code)
                error = f"http_{resp.status_code}"
        except Exception as exc:
            logger.warning("[채널톡] 이름표 요청 실패: %s", exc)
            error = "request_failed"
    return {"success": error is None, "error": error}


def send_group_message(
    group_id: str,
    plain_text: str,
    blocks: list[dict[str, Any]] | None = None,
    files: list[dict[str, Any]] | None = None,
    bot_name: str = "FOMS",
    raise_on_error: bool = False,
) -> dict[str, Any]:
    """Send a message to a ChannelTalk group chat.

    스테이징에서 막힌 방이면 ``raise_on_error`` 일 때 :class:`ChannelSendBlocked` 를 올리고, 아니면 답에
    ``error`` = ``test_server_blocked`` 를 싣는다(다시 보낼 일이 아니라는 표지).
    """
    if not group_id:
        logger.warning("[채널톡] group_id 없음 - 전송 건너뜀")
        return {"success": False, "message_id": None}

    try:
        payload = {
            "method": "writeGroupMessage",
            "params": {
                "channelId": CHANNEL_ID,
                "groupId": group_id,
                "rootMessageId": "",
                "broadcast": False,
                "dto": {
                    "plainText": plain_text,
                    "blocks": blocks or [],
                    "botName": bot_name,
                    "files": files or [],
                },
            },
        }
        data = _call_native_function(payload)
        err = data.get("error") or {}
        if err.get("message"):
            logger.error("[채널톡] writeGroupMessage 오류: %s", err["message"])
            if raise_on_error:
                raise RuntimeError(err["message"])
            return {"success": False, "message_id": None}
        message_id = ((data.get("result") or {}).get("message") or {}).get("id")
        logger.info("[채널톡] 메시지 전송 완료 (group=%s, message_id=%s)", group_id, message_id)
        return {"success": True, "message_id": message_id}
    except ChannelSendBlocked:
        if raise_on_error:
            raise
        return {"success": False, "message_id": None, "error": BLOCKED_ERROR_CODE}
    except Exception as exc:
        logger.error("[채널톡] 메시지 전송 실패 (group=%s): %s", group_id, exc)
        if raise_on_error:
            raise
        return {"success": False, "message_id": None}


# 링크 버튼 글은 손님이 보는 Open API 글 쓰기와 한 곳(channel_send)으로 옮겼다 — 이 이름으로도 그대로 쓴다(검수 R15 단순화).
from foms.services.channel_send import send_user_chat_buttons  # noqa: E402 — channel_send 가 이 모듈을 쓴다(순서 고정)
