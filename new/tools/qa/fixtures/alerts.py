"""종 알림 · 공지 · 알림톡 비교용 준비물. 심는 줄은 `alerts_rows.py` 에 있다(이름은 모두 지어낸 것).

번호: 관리자 1 · `people.LOGINS` 2~12 · 여기서 더한 사람 13~17(적힌 차례대로).

- 알림을 바꾸는 요청에는 막이 머리글이 있어야 하는데 주소 목록에는 머리글을 적을 수 없다. 주소에 `qa_write=1` 이 있으면
  서버가 받기 앞에 붙여 준다. 붙이지 않은 줄은 거절되는 것을 본다.
- 바깥에는 아무것도 보내지 않는다. 휴대폰 알림과 알림톡은 비교 장부에 적힌 뒤 여기서 답을 지어 준다.
- 휴대폰 알림의 본문은 암호로 바꿀 때마다 달라지므로 바꾸기 앞의 글을 그대로 둔다.
실행: python -m tools.qa.fixtures.alerts --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import base64
import json
import os
import tempfile
import uuid
from collections.abc import Callable
from io import BytesIO
from itertools import count
from types import SimpleNamespace
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from tools.qa.fixtures import alerts_rows as rows
from tools.qa.fixtures import people, serve

LOGINS = {
    **people.LOGINS,
    "drawing": {"username": "qa_drawing", "role": "STAFF", "team": "DRAWING", "name": "시험도면"},
    "shipment": {"username": "qa_shipment", "role": "STAFF", "team": "SHIPMENT", "name": "시험출고"},
    "all_off": {"username": "qa_all_off", "role": "STAFF", "team": "CS", "name": "시험끔"},
    "two_devices": {"username": "qa_two_devices", "role": "STAFF", "team": "SALES", "name": "시험두대"},
    "cut_off": {"username": "qa_cut_off", "role": "STAFF", "team": "SALES", "name": "시험끊김"},
}
#: 크기마다 누르기를 따로 하는 사람들. 한 사람이 다 하면 PC 에서 확인한 알림과 공지가 태블릿과 휴대폰에서는 뜨지 않는다.
TWINS = {"sales_tablet": "sales", "sales_phone": "sales", "drawing_tablet": "drawing", "drawing_phone": "drawing", "viewer_phone": "viewer"}
LOGINS |= {label: {**LOGINS[of], "username": f"qa_{label}", "name": LOGINS[of]["name"] + ("태블릿" if label.endswith("tablet") else "휴대폰")}
           for label, of in TWINS.items()}
WRITE = "qa_write=1"


def _server_key() -> tuple[str, str]:
    """서버의 휴대폰 알림 열쇠(공개 · 개인). 진짜로 쓰는 열쇠가 아니라 정해진 수에서 만든다."""
    key = ec.derive_private_key(20261216, ec.SECP256R1())
    point = key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    secret = key.private_numbers().private_value.to_bytes(32, "big")
    return tuple(base64.urlsafe_b64encode(raw).decode().rstrip("=") for raw in (point, secret))


_PUBLIC, _PRIVATE = _server_key()
ENV = {
    "ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1", "FOMS_SHELL_V3_COHORT": "all",
    "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local", "FOMS_WEB_PUSH_ENABLED": "1",
    "VAPID_PUBLIC_KEY": _PUBLIC, "VAPID_PRIVATE_KEY": _PRIVATE, "VAPID_CLAIMS_SUB": "mailto:test@example.com",
    "SOLAPI_API_KEY": "TESTKEY", "SOLAPI_API_SECRET": "TESTSECRET", "SOLAPI_SENDER_PHONE": "0200000000",
    **{f"SOLAPI_{name}_{brand}": f"TEST{name}{brand}" for brand in ("LAHOM", "HAUD")
       for name in ("PF_ID", "TEMPLATE_MEASURE_ID", "TEMPLATE_CONSTRUCTION_ID")},
}


def seed(ctx: Any) -> None:
    """사람 · 주문 · 알림 · 휴대폰 · 공지 · 못 보낸 알림톡을 넣는다."""
    from foms.services import storage

    os.environ["UPLOAD_FOLDER"] = tempfile.mkdtemp(prefix="foms-qa-alerts-")
    storage._storage_instance = None  # 먼저 만들어졌으면 새 폴더로 다시 만들게
    people.finish(ctx)
    db, users = ctx.db_session, {**ctx.users, "admin": ctx.user}
    _turn_off(users["all_off"])
    rows.seed_orders(db)
    rows.seed_alerts(db, users)
    rows.seed_devices(db, users)
    rows.seed_notices(db, users, ctx.user)
    for label, of in TWINS.items():
        rows.copy_seen(db, users[of], users[label])
    rows.seed_misses(db, users["cs_manager"])
    db.commit()
    ctx.flask_app.wsgi_app = _with_write_header(ctx.flask_app.wsgi_app)
    _answer_push()
    _answer_solapi()
    _number_uploads()


def _number_uploads() -> None:
    """올린 사진의 이름이 1번부터 차례로 나오게 한다. 주소 안에 든 이름은 비교 도구가 가리지 못한다."""
    numbers = count(1)
    uuid.os = SimpleNamespace(urandom=lambda size: next(numbers).to_bytes(size, "big"))


def _turn_off(user: Any) -> None:
    from foms.services.notifications.choice_catalog import ITEMS

    user.notification_off = [item.key for item in ITEMS]


def _with_write_header(app: Callable[..., Any]) -> Callable[..., Any]:
    def ask(environ: dict[str, Any], start_response: Any) -> Any:
        if WRITE in environ.get("QUERY_STRING", ""):
            environ["HTTP_X_FOMS_NOTIFICATION_WRITE"] = "1"
        return app(environ, start_response)

    return ask


def _answer_push() -> None:
    """휴대폰 알림을 받는 쪽. 기기 번호가 4면 끊긴 구독, 6이면 받는 쪽 고장, 나머지는 받았다고 답한다."""
    from pywebpush import WebPusher
    from urllib3 import HTTPResponse
    from urllib3.connectionpool import HTTPConnectionPool

    WebPusher.encode = lambda self, data, content_encoding="aes128gcm": {"body": data}
    real, answers = HTTPConnectionPool._make_request, {"4": 410, "6": 500}

    def make_request(self: Any, conn: Any, method: str, url: str, **kwargs: Any) -> Any:
        if self.host != rows.PUSH_HOST:
            return real(self, conn, method, url, **kwargs)
        return HTTPResponse(body=BytesIO(), status=answers.get(url[-1], 201), preload_content=False, request_method=method, request_url=url)

    HTTPConnectionPool._make_request = make_request


def _answer_solapi() -> None:
    """문자 회사. 끝자리가 1인 번호만 받아 주고, 다른 번호는 연결이 끊긴 것으로 친다."""
    import httpcore

    real = httpcore.ConnectionPool.handle_request

    def handle_request(self: Any, request: Any) -> Any:
        if request.url.host != b"api.solapi.com":
            return real(self, request)
        if request.method == b"GET":
            answer = _looked_up(request.url.target.decode())
        else:
            answer = _sent(b"".join(request.stream))
        return httpcore.Response(200, headers=[(b"content-type", b"application/json")], content=json.dumps(answer).encode())

    httpcore.ConnectionPool.handle_request = handle_request


def _looked_up(target: str) -> dict[str, Any]:
    """보낸 것을 찾아본 답. 번호 끝 세 글자가 종류(알림톡 ATA · 문자 LMS)다."""
    kind = target.partition("messageId=")[2][:10][-3:]
    found = {"1": {"to": "01000000001", "type": kind, "statusCode": "4000"}} if kind in ("ATA", "LMS") else {}
    return {"limit": 20, "messageList": found}


def _sent(body: bytes) -> dict[str, Any]:
    """보낸 답. 받아 주지 않는 번호면 연결 오류를 낸다."""
    import httpcore

    if not json.loads(body)["messages"][0]["to"].endswith("1"):
        raise httpcore.ConnectError("connect timeout: 준비물이 받아 주지 않는 번호")
    counts = ("total", "sentTotal", "sentSuccess", "sentPending", "sentReplacement", "refund", "registeredFailed", "registeredSuccess")
    money = {"requested": 0, "replacement": 0, "refund": 0, "sum": 0}
    group = {"count": {**dict.fromkeys(counts, 0), "total": 1, "registeredSuccess": 1}, "countForCharge": {}, "balance": money, "point": money,
             "app": {}, "log": [], "status": "SENDING", "allowDuplicates": False, "isRefunded": False, "accountId": "TEST",
             "masterAccountId": None, "apiVersion": "4", "groupId": "G4VTEST", "price": {}, "dateCreated": None, "dateUpdated": None}
    return {"failedMessageList": [], "groupInfo": group,
            "messageList": [{"messageId": "M4VTESTNEW", "statusCode": "2000", "statusMessage": "접수"}]}


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
