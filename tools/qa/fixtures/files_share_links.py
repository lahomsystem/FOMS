"""`files_share.py` 가 쓰는 공유 링크와, 바깥 저장소 · 문자 · 알림톡 · Redis 자리에 놓는 가짜.

가짜가 받은 문자와 알림톡은 비교 도구의 대기열 장부에 `가짜 문자` · `가짜 알림톡` 으로 남는다.
"""
from __future__ import annotations

import datetime
import importlib
import importlib.util
import io
import os
import urllib.parse
from collections.abc import Callable, Iterable
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any

STORAGE_PATH = "/qa-storage/"
HANDOFF_PATH = "/api/files/image-handoff"
BROKEN_SENDER, BROKEN_PHONE = "01000000202", "01000000999"  # 이 번호로 보내거나 이 번호가 받으면 실패한다
SETTINGS = {
    "R2_ENDPOINT": "http://127.0.0.1:9", "R2_ACCESS_KEY_ID": "qa", "R2_SECRET_ACCESS_KEY": "qa", "R2_BUCKET_NAME": "qa",
    "REDIS_URL": "redis://127.0.0.1:9/0",
    "SOLAPI_PF_ID_LAHOM": "qa-pf-1", "SOLAPI_PF_ID_HAUD": "qa-pf-2",
    "SOLAPI_TEMPLATE_SHARE_ID_LAHOM": "qa-share-1", "SOLAPI_TEMPLATE_SHARE_ID_HAUD": "qa-share-2",
    "SOLAPI_TEMPLATE_SHARE_BOTH_ID_HAUD": "qa-both-2", "SOLAPI_TEMPLATE_SHARE_CONSULT_ID_LAHOM": "qa-consult-1",
    "SOLAPI_SENDER_PHONE_LAHOM": "01000000201", "SOLAPI_SENDER_PHONE_HAUD": BROKEN_SENDER,
    "SOLAPI_SENDER_FALLBACK_HAUD": "01000000203",
}
#: 열쇠를 지어내는 모듈. 옛 코드와 새 코드에 하나씩 있다.
KEY_MAKERS = ("foms.services.order_share", "foms.services.image_handoff", "foms.services.share_consult",
              "foms.areas.share.service.token", "foms.areas.files.service.handoff", "foms.areas.share.service.consult")

#: 링크: 열쇠 뒷이름 · 주문 · 종류 · 끝나는 때(시작에서 몇 초 뒤) · 회수했나. 주소의 열쇠는 `qa-<뒷이름>` 이다.
#: 요청마다 시계가 1분씩 가므로, 읽기 목록의 첫 여섯 줄은 끝나기 1초 앞과 1초 뒤에 맞춰 두었다.
MONTH = 30 * 86400
KINDS = ("drawing", "estimate", "bundle")
LINKS: list[tuple[str, int, str, int, bool]] = [
    *((f"{kind}-1", 1, kind, MONTH, False) for kind in KINDS),                  # 1 · 2 · 3
    *((f"{kind}-before", 1, kind, 60 * (2 * n + 1) + 1, False) for n, kind in enumerate(KINDS)),  # 4 · 5 · 6
    *((f"{kind}-after", 1, kind, 60 * (2 * n + 2) - 1, False) for n, kind in enumerate(KINDS)),   # 7 · 8 · 9
    *((f"{kind}-over", 1, kind, -86400, False) for kind in KINDS),              # 10 · 11 · 12
    *((f"{kind}-back", 1, kind, MONTH, True) for kind in KINDS),                # 13 · 14 · 15
    *((f"{kind}-trash", 6, kind, MONTH, False) for kind in KINDS),              # 16 · 17 · 18
    *((f"{kind}-{order}", order, kind, MONTH, False) for order in (2, 3, 4, 5, 7) for kind in KINDS),  # 19 부터 셋씩
    ("bundle-4-over", 4, "bundle", -86400, False), ("bundle-4-back", 4, "bundle", MONTH, True),  # 34 · 35 직원 창에 끝난 것과 회수한 것도 보이게
]


class FolderStore:
    """임시 폴더를 읽고 쓰는 가짜 저장소 연결."""

    def _path(self, key: str) -> Path:
        return Path(os.environ["UPLOAD_FOLDER"], key)

    def _found(self, key: str) -> Path:
        from botocore.exceptions import ClientError

        path = self._path(key)
        if not path.is_file():
            raise ClientError({"Error": {"Code": "404", "Message": "Not Found"}}, "GetObject")
        return path

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        return {"ContentLength": self._found(Key).stat().st_size}

    def get_object(self, *, Bucket: str, Key: str, **_: Any) -> dict[str, Any]:
        data = self._found(Key).read_bytes()
        return {"Body": io.BytesIO(data), "ContentLength": len(data)}

    def upload_fileobj(self, body: Any, bucket: str, key: str, **_: Any) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body.read())

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self._path(Key).unlink(missing_ok=True)

    def generate_presigned_url(self, method: str, Params: dict[str, Any], ExpiresIn: int = 3600, **_: Any) -> str:
        """서명한 주소 대신 이 서버의 주소. 무엇을 얼마 동안 열게 했는지는 물음표 뒤에 남긴다."""
        asked = {"method": method, "expires": ExpiresIn, **{k: v for k, v in Params.items() if k not in ("Bucket", "Key")}}
        return f"{STORAGE_PATH}{urllib.parse.quote(Params['Key'])}?{urllib.parse.urlencode(asked)}"


class _Memory:
    """이미지 맡기기가 쓰는 만큼만 흉내 낸 Redis."""

    def __init__(self) -> None:
        self._values: dict[str, Any] = {}

    def set(self, name: str, value: Any, **_: Any) -> bool:
        self._values[name] = value
        return True

    def get(self, name: str) -> Any:
        return self._values.get(name)


def _serve_extras(inner: Callable[..., Iterable[bytes]]) -> Callable[..., Iterable[bytes]]:
    """서명한 주소의 파일을 내주고 받아 두며, 이미지 맡기기에는 폼에 든 그림만 꺼내 넘긴다(비교 도구는 폼으로만 그림을 보낸다)."""
    def wsgi(environ: dict[str, Any], start_response: Any) -> Iterable[bytes]:
        path = environ.get("PATH_INFO", "")
        if path.startswith(STORAGE_PATH):
            file = Path(os.environ["UPLOAD_FOLDER"], path[len(STORAGE_PATH):])
            if environ["REQUEST_METHOD"] == "PUT":
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(environ["wsgi.input"].read(int(environ["CONTENT_LENGTH"])))
            kind = "application/pdf" if file.suffix == ".pdf" else "image/png"
            start_response("200 OK" if file.is_file() else "404 Not Found", [("Content-Type", kind)])
            return [file.read_bytes() if file.is_file() else b""]
        if path == HANDOFF_PATH and environ.get("CONTENT_TYPE", "").startswith("multipart/"):
            body = environ["wsgi.input"].read(int(environ["CONTENT_LENGTH"]))
            data = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 2)[0]
            environ |= {"wsgi.input": io.BytesIO(data), "CONTENT_LENGTH": str(len(data)), "CONTENT_TYPE": "image/png"}
        return inner(environ, start_response)
    return wsgi


def keys_in_turn() -> None:
    """무작위로 짓는 열쇠 · 확인코드 · 저장 이름을 차례대로 짓는다. 비교 도구가 가리지 못하는 값이다. 부를 때마다 처음부터 센다."""
    from foms.services import storage

    keys, names = count(1), count(1)
    maker = SimpleNamespace(token_urlsafe=lambda size: f"qa-made-{next(keys):03}".ljust(size * 4 // 3 + (size % 3 > 0), "x"),
                            choice=lambda letters: letters[next(keys) % len(letters)])
    for name in KEY_MAKERS:
        if importlib.util.find_spec(name):
            importlib.import_module(name).secrets = maker
    storage.uuid = SimpleNamespace(uuid4=lambda: SimpleNamespace(hex=f"{next(names):032x}"[::-1]))


def _take_messages() -> None:
    """문자와 알림톡을 받아 장부에 적고 번호를 돌려준다. 밖으로 나가는 요청은 없다."""
    from foms.services import kakao_alimtalk as ka
    from foms.services.jobs import queue

    numbers = count(1)

    def take(kind: str, sent: dict[str, Any]) -> str:
        if queue._rq_queue is not None:
            queue._rq_queue.enqueue(kind, **sent)
        if sent["from_"] == BROKEN_SENDER or sent["to"] == BROKEN_PHONE:
            raise RuntimeError("시험: 보내지 못함")
        return f"qa-message-{next(numbers)}"

    ka._solapi_send = lambda **sent: take("가짜 알림톡", sent)
    ka._solapi_send_text = lambda **sent: take("가짜 문자", sent)


def _token_for_logged_out(app: Any) -> None:
    """로그인이 풀린 사람의 저장에도 보안 토큰을 준다. 없으면 모두 토큰 검사에서 막혀 로그인 검사를 견주지 못한다."""
    from flask import request, session
    from foms.services.request_write_guard import generate_csrf_token

    def give_token() -> None:
        if request.method != "GET" and request.path != "/login" and not session.get("user_id"):
            request.environ["HTTP_X_CSRF_TOKEN"] = generate_csrf_token()

    app.before_request_funcs.setdefault(None, []).insert(0, give_token)


def stand_in(app: Any, local: bool) -> None:
    """바깥 저장소 · 문자 · 알림톡 · Redis 자리에 가짜를 놓는다. 앱을 읽은 뒤, 자료를 심기 전에 부른다."""
    import redis
    from foms.services import storage

    os.environ.update(SETTINGS, STORAGE_TYPE="local" if local else "r2")
    memory = _Memory()
    redis.Redis.from_url = staticmethod(lambda *_, **__: memory)
    storage._storage_instance = storage.StorageAdapter()
    if not local:
        storage._storage_instance.client = FolderStore()
    keys_in_turn()
    _take_messages()
    _token_for_logged_out(app)
    app.wsgi_app = _serve_extras(app.wsgi_app)


def plan_removal(db: Any, row: Any, waiting: bool) -> None:
    """지운 첨부의 파일 지우기 예약. `waiting` 이 아니면 이미 지운 것으로 둔다."""
    import models

    event = models.OrderEvent(order_id=row.order_id, event_type="ATTACHMENT_DELETED", payload={"attachment_id": row.id})
    db.add(event)
    db.flush()
    db.add(models.DomainSideEffectOutbox(
        source_domain="ORDER_EVENT", order_event_id=event.id, effect_type="STORAGE_DELETE",
        payload={"object_key": row.storage_key, "order_id": row.order_id, "attachment_id": row.id},
        dedupe_key=f"attachment:{row.id}:{row.storage_key}", status="PENDING" if waiting else "DONE",
        available_at=row.deleted_at + datetime.timedelta(days=7)))


def add_links(ctx: Any) -> None:
    """링크를 만들고 열쇠를 정해진 값으로 바꾼다. 쓰기 목록의 첫 두 줄(1번 링크)은 방금 보낸 것으로 해 둔다."""
    import models
    from foms.services import order_share, order_share_history

    db = ctx.db_session
    start = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    for name, order_id, kind, seconds, taken_back in LINKS:
        order = db.get(models.Order, order_id)
        snapshot = order_share.build_estimate_snapshot(order) if kind in order_share.SNAPSHOT_KINDS else None
        row, _ = order_share.create_share_token(db, order_id, kind, ctx.user.id, snapshot)
        row.token_hash = order_share.hash_token(f"qa-{name}")
        row.expires_at = start + datetime.timedelta(seconds=seconds)
        row.revoked_at = start if taken_back else None
        if name == "bundle-4":  # 1번 열람 기록. 나란히 찍기가 이 링크를 열지 않아 본 횟수가 늘 1이다
            order_share_history.record_snapshot_view(db, row, snapshot)
    for step, effect in ((1, "SHARE_SMS"), (2, "SHARE_ALIMTALK")):
        event = models.OrderEvent(order_id=1, event_type=effect, payload={"share_id": 1, "status": "sent"})
        db.add(event)
        db.flush()
        at = int(start.replace(tzinfo=datetime.timezone.utc).timestamp()) + step * 60  # 요청마다 시계가 1분씩 간다
        db.add(models.DomainSideEffectOutbox(
            source_domain="ORDER_EVENT", order_event_id=event.id, effect_type=effect, payload={"share_id": 1, "order_id": 1},
            dedupe_key=f"{effect.lower()}:1:{at // 5}", status="DONE"))
    db.commit()
    keys_in_turn()  # 첫 요청이 짓는 열쇠가 `qa-made-001` 이 되게 한다
