"""바깥으로 나가는 문을 한 자리에서 가짜로 바꾼다 — 보낸 것을 차례로 적고, 정해 둔 답이 없는 주소면 그 자리에서 실패한다.

모듈 이름이 아니라 네트워크 문에 끼우므로 옛 코드와 새 코드에 똑같이 먹는다."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

import httpx2
import pytest
import requests

from db import db_session
from tests.support.cs_agent_fakes import LAHOM_CHANNEL, api_message, at

CHANNEL_HOST, APP_HOST = "api.channel.io", "app-store-api.channel.io"
FILE_HOST, AI_HOST = "files.example", "api.anthropic.com"
#: 끼우는 문 이름 → monkeypatch 자리. 시험이 하나씩 풀어 보며 저마다 막고 있는지 본다.
DOORS = {
    "requests": "requests.adapters.HTTPAdapter.send",
    "ai": "httpx2.HTTPTransport.handle_request",
    "alimtalk": "httpx.HTTPTransport.handle_request",  # 알림톡 꾸러미가 쓰는 길. AI 가 쓰는 httpx2 와 다른 꾸러미다
    "push": "pywebpush.webpush",
    "queue": "foms.services.jobs.queue._rq_queue",
    "queue_status": "foms.services.jobs.queue.get_rq_runtime_status",
}


class Doors:
    """가짜 바깥. ``sent`` 에 보낸 것이 차례로 남고, ``chats`` 는 가짜 채널톡의 상담 글이다."""

    def __init__(self) -> None:
        self.sent: list[tuple[Any, ...]] = []
        self.unknown: list[str] = []  # 코드가 실패를 삼켜도 남는다
        self.messages: dict[str, list[dict[str, Any]]] = {}
        self.media: dict[str, str | None] = {}
        self.files: dict[str, bytes] = {}
        self.answers: Any = {}  # AI 답의 칸 이름 → 값(또는 물은 것을 받아 그것을 돌려주는 함수)
        self.broken: dict[str, int] = {}  # 고장 낼 곳(ai · read · memo · app) → HTTP 상태
        self.during_ai: Callable[[], None] | None = None  # AI 가 답을 쓰는 사이에 한 번 일어날 일

    def install(self, monkeypatch: pytest.MonkeyPatch, *, leave_open: str | None = None) -> Doors:
        """문을 모두 끼운다. ``leave_open`` 은 일부러 열어 둘 문 이름."""
        fakes = {
            "requests": lambda _adapter, request, **_kwargs: self._requests(request),
            "ai": lambda _transport, request: self._ai(request),
            "alimtalk": lambda _transport, request: self._refuse(f"{request.method} {request.url.host}{request.url.path}"),
            "push": self._push,
            "queue": self,  # 이미 붙은 큐처럼 — 함수를 먼저 가져간 모듈도 이것을 받는다
            "queue_status": lambda: {"state": "reachable", "worker_count": 1, "worker_count_known": True},
        }
        for name in DOORS.keys() - {leave_open}:
            monkeypatch.setattr(DOORS[name], fakes[name])
        return self

    def chat(self, chat_id: str, *messages: dict[str, Any], medium: str | None = "native") -> None:
        """가짜 채널톡에 상담을 둔다(``tests.domains.test_cs_drafting.customer`` 가 부르는 꼴)."""
        self.media[chat_id], self.messages[chat_id] = medium, list(messages)

    def count(self, kind: str) -> int:
        return sum(1 for row in self.sent if row[0] == kind)

    def _requests(self, request: requests.PreparedRequest) -> requests.Response:
        url = urlsplit(request.url or "")
        body = json.loads(request.body) if request.body else None
        query = sorted(parse_qsl(url.query))
        key = request.headers.get("x-access-key")
        self.sent.append(("requests", request.method, url.netloc + url.path, query, key, copy.deepcopy(body)))
        status, answer = self._answer(request.method or "", url.netloc, unquote(url.path), dict(query), body)
        response = requests.Response()
        response.status_code, response.url, response.request = status, request.url or "", request
        response._content = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
        response._content_consumed = True  # 이미 받은 글처럼 iter_content 도 잘라 준다
        return response

    def _answer(self, method: str, host: str, path: str, query: dict[str, str], body: Any) -> tuple[int, Any]:
        if (method, host) == ("PUT", APP_HOST):
            return self._app_function(body)
        if (method, host) == ("GET", FILE_HOST):
            return 200, self.files[path.rsplit("/", 1)[1]]
        parts = path.strip("/").split("/")
        if host == CHANNEL_HOST and parts[:2] == ["open", "user-chats"]:
            if method == "GET":
                return self._read(parts[2:], query)
            if method == "POST" and parts[3:] == ["messages"]:
                if "memo" in self.broken:
                    return self.broken["memo"], {}
                return 200, {"message": self._write(parts[2], body["plainText"], options=["private"])}
        self._refuse(f"{method} {host}{path}")

    def _read(self, rest: list[str], query: dict[str, str]) -> tuple[int, Any]:
        if "read" in self.broken and rest:
            return self.broken["read"], {}
        if not rest:
            rows = [{"id": chat, "channelId": LAHOM_CHANNEL, "state": "opened", "updatedAt": max(m["createdAt"] for m in told)}
                    for chat, told in self.messages.items() if told]
            return 200, {"userChats": rows if query.get("state") == "opened" else [], "hasNext": False}
        if rest[0] not in self.messages:
            return 404, {}
        if rest[1:] == ["messages", "file"]:
            return 200, {"result": f"https://{FILE_HOST}/signed/{query['key']}"}
        if rest[1:] == ["messages"]:
            return 200, {"messages": sorted(self.messages[rest[0]], key=lambda row: row["createdAt"], reverse=True)}
        source = {"source": {"medium": {"mediumType": self.media[rest[0]]}}} if self.media[rest[0]] else {}
        return 200, {"userChat": {"id": rest[0], "state": "opened", **source}}

    def _app_function(self, body: dict[str, Any]) -> tuple[int, Any]:
        if body["method"] == "issueToken":
            return 200, {"result": {"accessToken": "synthetic-token", "expiresIn": 1800}}
        if body["method"] != "writeUserChatMessage":
            self._refuse(f"앱 함수 {body['method']}")
        if "app" in self.broken:
            return self.broken["app"], {}
        dto = body["params"]["dto"]
        extra = {name: dto[name] for name in ("requestId",) if dto.get(name)}
        extra |= {"options": ["private"]} if "MESSAGE_OPTION_PRIVATE" in dto.get("options", ()) else {}
        return 200, {"result": {"message": self._write(body["params"]["userChatId"], dto["plainText"], **extra)}}

    def _write(self, chat_id: str, text: str, **extra: Any) -> dict[str, Any]:
        number = 1 + sum(row["id"].startswith("written-") for told in self.messages.values() for row in told)
        self.messages[chat_id].append(api_message(f"written-{number}", at(2, 9, 58), "bot", text, **extra))
        return self.messages[chat_id][-1]

    def _ai(self, request: httpx2.Request) -> httpx2.Response:
        url = urlsplit(str(request.url))
        if (request.method, url.netloc, url.path) != ("POST", AI_HOST, "/v1/messages"):
            self._refuse(f"{request.method} {url.netloc}{url.path}")
        asked = json.loads(request.read())
        self.sent.append(("ai", asked))
        happening, self.during_ai = self.during_ai, None
        if happening:
            happening()
        if "ai" in self.broken:
            error = {"type": "error", "error": {"type": "api_error", "message": "합성 고장"}}
            return httpx2.Response(self.broken["ai"], request=request, json=error)
        names = asked["output_config"]["format"]["schema"]["properties"]
        answers = self.answers(asked) if callable(self.answers) else self.answers
        if missing := [name for name in names if name not in answers]:
            self._refuse(f"AI 답 칸 {missing}")
        text = json.dumps({name: answers[name] for name in names}, ensure_ascii=False)
        usage = {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
        return httpx2.Response(200, request=request, json={
            "id": "msg_synthetic", "type": "message", "role": "assistant", "model": asked["model"], "usage": usage,
            "content": [{"type": "text", "text": text}], "stop_reason": "end_turn", "stop_sequence": None, "stop_details": None})

    def enqueue(self, task: str, *args: Any, **_kwargs: Any) -> None:
        """뒤로 미룬 일 — 적어 두고, 알림 보내기면 그 자리에서 돌려 푸시 문까지 간다."""
        self.sent.append(("queue", task, args))
        if task.endswith("send_push_for_notification_task"):
            from foms.services.notifications.push_sender import send_push_for_notification
            send_push_for_notification(args[0], db=db_session)

    def _push(self, subscription: dict[str, Any], payload: str, **kwargs: Any) -> None:
        self.sent.append(("push", subscription["endpoint"], json.loads(payload), kwargs["headers"]))

    def _refuse(self, what: str) -> Any:
        self.unknown.append(what)
        pytest.fail(f"정해 둔 답이 없는 바깥 요청: {what}")
