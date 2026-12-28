"""채널톡 보내기 · 받기를 견줄 때 쓰는 가짜 채널톡과, 주소 목록만으로는 못 만드는 장면을 만드는 껍데기.

가짜 채널톡은 이 프로그램 안에서만 답한다. 서버를 따로 띄우지 않아 포트가 없고, 그래서 두 서버의 기록이 포트 때문에
달라지는 일도 없다. 받은 요청은 차례대로 들고 있다가 `GET /__qa__/channeltalk` 로 돌려준다. 견주는 도구의 장부
(`effects.jsonl`)는 줄을 세워 견주므로 보낸 차례가 바뀐 것은 이 주소로만 드러난다.

주소 목록에는 요청 머리글과 깨진 본문을 적을 자리가 없다. 대신 주소 뒤에 `?qa=낱말,낱말` 을 붙이면 껍데기가 그 요청
동안만 장면을 만들고, `qa` 는 떼어 낸 뒤 앱에 넘긴다. 옛 코드 서버와 새 코드 서버에 똑같이 걸린다.
    qa=refused                    채널톡이 거절한다. 낱말은 `ANSWERS` 에 있다
    qa=only.900101                그 방으로 보내는 글만 거절한다
    qa=guest                      로그인하지 않은 요청
    qa=noguard                    위조 요청 막기(CSRF)를 지나 그다음 문지기까지 간다
    qa=no_secret                  채널톡 앱 열쇠가 없는 서버
    qa=CHANNEL_GROUP_AS:554075    환경변수를 그 값으로. 값을 비우면 환경변수를 지운다
준비물마다 더하는 낱말은 그 준비물의 설명글에 있다.
"""
from __future__ import annotations

import contextlib
import functools
import io
import itertools
import json
import os
import re
import urllib.parse
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

Environ = dict[str, Any]
#: 요청 하나를 고치고, 그 요청이 끝날 때까지 걸어 둘 것을 돌려준다. 걸어 둘 것이 없으면 None.
Scene = Callable[[Environ], Any]

CALLS_PATH = "/__qa__/channeltalk"
STORAGE_HOST = "storage.fixture.test"
ENV_WORD = re.compile(r"([A-Z][A-Z0-9_]+):(.*)", re.S)

#: 채널톡 · 저장소 열쇠는 모두 지어낸 글이다.
ENV = {
    "CHANNEL_APP_SECRET": "fixture-app-secret", "CHANNEL_ID": "100001",
    "CHANNEL_OPENAPI_KEY_LAHOM": "fixture-key", "CHANNEL_OPENAPI_SECRET_LAHOM": "fixture-secret",
    "CHANNEL_OPENAPI_KEY_HAUD": "fixture-key", "CHANNEL_OPENAPI_SECRET_HAUD": "fixture-secret",
    "CHANNEL_GROUP_MEASUREMENT": "900001", "CHANNEL_GROUP_MEASURE_ROOM": "900002", "CHANNEL_GROUP_GENERAL": "900003",
    "CHANNEL_GROUP_CONSTRUCTION": "900004", "CHANNEL_GROUP_DRAWING": "900005", "CHANNEL_GROUP_AS": "900006",
    "CHANNEL_GROUP_URGENT_MEASURE": "900007", "CHANNEL_GROUP_DRAWING_ROOM": "900008", "CHANNEL_GROUP_ESTIMATE": "900009",
    "FOMS_BASE_URL": "https://foms.fixture.test",
    # 파일 이름은 저장소의 서명 주소에만 드러난다. 이 컴퓨터에 저장하게 두면 이름이 틀려도 같다고 나온다.
    "STORAGE_TYPE": "r2", "R2_ENDPOINT": f"https://{STORAGE_HOST}", "R2_ACCOUNT_ID": "fixture", "STORAGE_PUBLIC": "false",
    "R2_ACCESS_KEY_ID": "fixture-key", "R2_SECRET_ACCESS_KEY": "fixture-secret", "R2_BUCKET_NAME": "fixture-bucket",
    "REDIS_URL": "", "FLASK_USE_RELOADER": "0",
    # 프록시가 이 컴퓨터 안에 있으면 바깥 막기를 지나간다. 곧바로 나가게 해서 막히게 한다.
    "NO_PROXY": "*", "no_proxy": "*",
}

#: 채널톡이 돌려주는 토큰 오류의 꼴. 이 오류를 받으면 앱은 토큰을 새로 받아 한 번 더 보낸다.
DEAD_TOKEN = {"error": {"message": "unauthenticatedError", "data": {"type": "unauthenticatedError", "status": 401}}}
REFUSAL = {"error": {"message": "가짜 채널톡이 거절함"}}


def _message(name: str | None) -> dict[str, Any]:
    return {"result": {"message": {"id": name} if name else {}}}


#: 낱말 → 글 쓰기 요청에 돌려줄 (상태 번호, 본문).
ANSWERS: dict[str, tuple[int, dict[str, Any]]] = {
    "refused": (200, REFUSAL),
    "http500": (500, {"error": {"message": "서버 오류"}}),
    "no_id": (200, _message(None)),
    "long_id": (200, _message("m" * 65)),
    "same_id": (200, _message("msg-same")),
}


class PretendChannelTalk:
    """채널톡과 파일 저장소 대신 답하고, 받은 요청을 차례대로 적어 둔다."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.answer_with = ""  # `ANSWERS` 의 낱말 · dead_token · no_token · no_storage · only.<방 번호>
        self._messages, self._tokens = itertools.count(1), itertools.count(1)
        self._dead = ""

    def answer(self, host: str, method: str, url: str, body: Any) -> tuple[int, Any]:
        """요청 하나를 적고, 줄 (상태 번호, 본문)을 고른다."""
        if host.endswith(STORAGE_HOST):
            self.calls.append({"저장소": method, "주소": urllib.parse.urlsplit(url).path})
            return (403, "") if self.answer_with == "no_storage" and method != "DELETE" else (200, "")
        sent = json.loads(body or "{}")
        self.calls.append({"채널톡": method, "주소": url, "본문": sent})
        if sent.get("method") == "issueToken":
            return self._token()
        room = str((sent.get("params") or {}).get("groupId") or "")
        if self.answer_with == f"only.{room}":
            return 200, REFUSAL
        if self.answer_with == "dead_token" and not self._dead:
            self._dead = "used"
            return 200, DEAD_TOKEN
        return ANSWERS.get(self.answer_with) or (200, _message(f"msg-{next(self._messages)}"))

    def _token(self) -> tuple[int, Any]:
        if self.answer_with == "no_token":
            return 200, REFUSAL
        number = next(self._tokens)
        return 200, {"result": {"accessToken": f"fixture-token-{number}", "refreshToken": "fixture", "expiresIn": 1800}}

    @contextlib.contextmanager
    def answering(self, word: str) -> Iterator[None]:
        """요청 하나 동안만 `word` 대로 답한다."""
        self.answer_with, self._dead = word, ""
        try:
            yield
        finally:
            self.answer_with = ""


CHANNEL = PretendChannelTalk()


def pretend_to_be_channeltalk() -> None:
    """채널톡 · 저장소로 가는 요청을 가짜가 답하게 한다. 기록하는 도구보다 먼저 불러야 요청이 장부에 남는다."""
    from urllib3.connectionpool import HTTPConnectionPool
    from urllib3.response import HTTPResponse

    real = HTTPConnectionPool.urlopen

    def urlopen(self: Any, method: str, url: str, body: Any = None, *args: Any, **kw: Any) -> Any:
        if not self.host.endswith(("channel.io", STORAGE_HOST)):
            return real(self, method, url, body, *args, **kw)
        status, answer = CHANNEL.answer(self.host, method, url, body)
        text = answer if isinstance(answer, str) else json.dumps(answer)
        return HTTPResponse(body=io.BytesIO(text.encode()), status=status, preload_content=False,
                            headers={"Content-Type": "application/json", "ETag": '"fixture"'})

    HTTPConnectionPool.urlopen = urlopen


def number_uploads() -> None:
    """올린 파일 이름의 무작위 번호를 차례 번호로 바꾼다. 저장소 주소의 서명이 이 이름으로 셈한 값이라 뒤에서 가릴 수 없다."""
    from foms.services import storage

    numbers = itertools.count(1)
    storage.uuid = SimpleNamespace(uuid4=lambda: SimpleNamespace(hex=f"{next(numbers):032x}"))


def read_body(environ: Environ) -> bytes:
    """요청 본문. 읽고 나서 앱이 다시 읽을 수 있게 되돌려 둔다."""
    data = environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH") or 0))
    write_body(environ, data)
    return data


def write_body(environ: Environ, data: bytes) -> None:
    """요청 본문을 바꿔 끼운다."""
    environ["wsgi.input"], environ["CONTENT_LENGTH"] = io.BytesIO(data), str(len(data))


def _guest(environ: Environ) -> None:
    environ.pop("HTTP_COOKIE", None)


def _no_secret(_environ: Environ) -> Any:
    from foms.services import channel_client

    return mock.patch.object(channel_client, "CHANNEL_APP_SECRET", "")


def _env(name: str, value: str) -> Any:
    kept = {key: old for key, old in os.environ.items() if key != name}
    return mock.patch.dict(os.environ, {**kept, name: value} if value else kept, clear=True)


class Shell:
    """앱을 감싸 `?qa=` 의 장면을 만드는 WSGI 앱."""

    def __init__(self, flask_app: Any, scenes: dict[str, Scene], egress_log: str) -> None:
        self._config, self._inner, self._egress_log = flask_app.config, flask_app.wsgi_app, egress_log
        self._scenes = {"guest": _guest, "noguard": self._no_guard, "no_secret": _no_secret, **scenes}
        #: 준비물이 더하는 주소: 주소 → 요청을 받아 돌려줄 값을 만드는 함수.
        self.pages: dict[str, Callable[[Environ], Any]] = {CALLS_PATH: self._calls}
        flask_app.wsgi_app = self

    def _no_guard(self, _environ: Environ) -> Any:
        return mock.patch.dict(self._config, {"WRITE_GUARD_ENABLED": False})

    def _calls(self, _environ: Environ) -> dict[str, Any]:
        """가짜가 받은 요청. 하나도 없거나 진짜 바깥으로 나가려던 요청이 있으면 멈춘다."""
        leaked = Path(self._egress_log).read_text(encoding="utf-8").split("\n")[:-1]
        if leaked or not CHANNEL.calls:
            raise RuntimeError(f"가짜가 받은 요청 {len(CHANNEL.calls)} · 막힌 바깥 요청 {leaked}")
        return {"받은 요청": len(CHANNEL.calls), "차례": CHANNEL.calls}

    def _open(self, word: str, environ: Environ) -> Any:
        """낱말 하나의 장면. 모르는 낱말이면 KeyError."""
        if found := ENV_WORD.fullmatch(word):
            return _env(*found.groups())
        if word in ANSWERS or word in ("dead_token", "no_token", "no_storage") or word.startswith("only."):
            return CHANNEL.answering(word)
        name, _, option = word.partition(".")
        environ["qa.option"] = option
        return self._scenes[name](environ)

    def __call__(self, environ: Environ, start_response: Any) -> Any:
        page = self.pages.get(environ["PATH_INFO"])
        app = self._inner if page is None else functools.partial(self._answer, page)
        query = urllib.parse.parse_qsl(environ.get("QUERY_STRING", ""), keep_blank_values=True)
        words = [word for name, value in query if name == "qa" for word in value.split(",")]
        if not words:
            return app(environ, start_response)
        environ["QUERY_STRING"] = urllib.parse.urlencode([pair for pair in query if pair[0] != "qa"])
        with contextlib.ExitStack() as stack:
            for word in words:
                held = self._open(word, environ)
                if held is not None:
                    stack.enter_context(held)
            return [b"".join(app(environ, start_response))]

    @staticmethod
    def _answer(page: Callable[[Environ], Any], environ: Environ, start_response: Any) -> list[bytes]:
        try:
            status, answer = "200 OK", page(environ)
        except Exception as err:  # noqa: BLE001 — 준비물이 멈춘 까닭을 견주기 결과에 그대로 보인다
            status, answer = "500 Internal Server Error", {"멈춤": f"{type(err).__name__}: {err}"}
        start_response(status, [("Content-Type", "application/json"), ("X-QA-Sql", "0")])
        return [json.dumps(answer, ensure_ascii=False, indent=1, sort_keys=True).encode()]


def egress_log_of(argv: list[str]) -> str:
    """명령줄에 적힌 바깥 요청 장부의 자리."""
    return argv[argv.index("--egress-log") + 1]
