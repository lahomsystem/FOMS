"""바깥 서비스의 가짜 답. 워커가 밖으로 부르려 하면 나가지 않고 여기서 답한다.

답은 요청 글에 든 낱말로 고른다. 준비물(`outbox_rows`)이 그 낱말을 심는다. 모르는 주소에는 답하지 않으므로 막이가 막는다.
"""
from __future__ import annotations

import io
import json
import urllib.parse
from typing import Any, Callable

from tools.qa.fixtures import outbox_rows as rows

Answer = tuple[int, Any]
#: 파일을 지우는 도중에 부를 일. 견주기 장면이 "지우는 동안 다른 워커가 돈다" 를 만들 때 끼운다.
meanwhile: list[Callable[[str], None]] = []


class Outside:
    """바깥 서비스 모두. 한 번만 실패하는 답이 있어 몇 번째 부름인지 센다."""

    def __init__(self) -> None:
        self.calls: dict[str, int] = {}

    def __call__(self, method: str, host: str, path: str, body: str) -> Answer | None:
        """[번호, 답 글]. 모르는 곳이면 None."""
        path = urllib.parse.unquote_plus(path)
        found = next((answer for name, answer in self.places.items() if host.endswith(name)), None)
        return found(self, path, body) if found else None

    def storage(self, path: str, _body: str) -> Answer:
        self.calls[path] = self.calls.get(path, 0) + 1
        for call in list(meanwhile):
            call(path)
        broken = rows.DOWN in path or (rows.FLAKY in path and self.calls[path] == 1)
        return (400, "<Error><Code>Broken</Code><Message>qa</Message></Error>") if broken else (204, "")

    def kakao(self, path: str, _body: str) -> Answer:
        if rows.BROKEN.split()[0] in path:
            return 500, {"message": "qa"}
        if rows.NOWHERE.split()[0] in path:
            return 200, {"documents": []}
        spot = {"x": "127.0365", "y": "37.5012", "region_1depth_name": "서울", "region_2depth_name": "강남구", "region_3depth_name": "역삼동"}
        return 200, {"documents": [{"address": spot, "road_address": None, "place_name": "qa", **spot}]}

    def solapi(self, _path: str, body: str) -> Answer:
        if "01000000400" in body:
            return 400, {"errorCode": "ValidationError", "errorMessage": "qa"}
        if "01000000500" in body:
            return 500, "qa"
        count = {name: 0 for name in ("total", "sentTotal", "sentSuccess", "sentPending", "sentReplacement", "refund",
                                      "registeredFailed", "registeredSuccess")}
        cash = {"requested": 0, "replacement": 0, "refund": 0, "sum": 0}
        return 200, {"groupInfo": {"count": {**count, "total": 1, "registeredSuccess": 1}, "groupId": "QA-GROUP", "status": "SENDING",
                                   "countForCharge": {}, "balance": cash, "point": cash, "app": {}, "log": [], "allowDuplicates": False,
                                   "isRefunded": False, "accountId": "qa", "masterAccountId": None, "apiVersion": "4", "price": {},
                                   "dateCreated": None, "dateUpdated": None},
                     "failedMessageList": [], "messageList": [{"messageId": "QA-MESSAGE", "statusCode": "2000", "statusMessage": "ok"}]}

    def channel(self, _path: str, body: str) -> Answer:
        if '"issueToken"' in body:
            return 200, {"result": {"accessToken": "qa", "refreshToken": "qa", "expiresIn": 1800}}
        return 200, {"result": {"message": {"id": "qa-message"}}}

    def push(self, path: str, _body: str) -> Answer:
        return int(path.split("/")[1]), ""

    def weather(self, _path: str, _body: str) -> Answer:
        return 500, "qa"

    places = {"r2.example.test": storage, "dapi.kakao.com": kakao, "api.solapi.com": solapi, "app-store-api.channel.io": channel,
              rows.PUSH_HOST: push, "apihub.kma.go.kr": weather}


def _text(body: Any) -> str:
    return body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else str(body or "")


def _raw(answer: Any) -> tuple[bytes, dict[str, str]]:
    if isinstance(answer, str):
        return answer.encode(), {"Content-Type": "text/plain; charset=utf-8", "Content-Length": str(len(answer.encode()))}
    made = json.dumps(answer, ensure_ascii=False).encode()
    return made, {"Content-Type": "application/json", "Content-Length": str(len(made))}


def answer_outside(outside: Outside) -> None:
    """requests · boto3(urllib3)와 httpx 가 보내는 자리를 가짜 답으로 바꾼다. 모르는 곳은 원래 길로 보내 막이에 걸리게 한다."""
    import httpx
    from urllib3 import HTTPResponse
    from urllib3.connectionpool import HTTPConnectionPool

    real_urlopen, real_httpx = HTTPConnectionPool.urlopen, httpx.HTTPTransport.handle_request

    def urlopen(self: Any, method: str, url: str, body: Any = None, *args: Any, **kw: Any) -> Any:
        got = outside(method, self.host, url, _text(body))
        if got is None:
            return real_urlopen(self, method, url, body, *args, **kw)
        made, heads = _raw(got[1])
        return HTTPResponse(body=io.BytesIO(made), headers=heads, status=got[0], preload_content=False, request_method=method)

    def handle_request(self: Any, request: Any) -> Any:
        got = outside(request.method, request.url.host, request.url.raw_path.decode(), _text(request.read()))
        if got is None:
            return real_httpx(self, request)
        made, heads = _raw(got[1])
        return httpx.Response(got[0], content=made, headers=heads, request=request)

    HTTPConnectionPool.urlopen, httpx.HTTPTransport.handle_request = urlopen, handle_request
