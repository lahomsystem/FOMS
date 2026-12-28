"""채널톡 보내기의 옛 코드와 새 코드를 견줄 때 쓰는 가짜 바깥. 아무것도 밖으로 나가지 않는다.

옛것과 새것을 한 번씩 돌리면 바깥으로 나간 일이 ``events`` 에 차례대로 쌓인다. ``split`` 이 그 앞 반과 뒤 반이
같은지 보고 한쪽 것을 준다. DB 와 답은 ``Twin`` 이 견준다.
"""

from __future__ import annotations

import copy
from typing import Any

from tests.support.naver_twin import Seen, Twin

CLIENT = "foms.services.channel_client"


class Storage:
    """파일 보관함인 척한다. 무엇을 시켰는지 적고, 칸을 바꾸면 실패도 흉내 낸다."""

    def __init__(self, events: list) -> None:
        self.events = events
        #: 올리기의 답. None 이면 잘 올라간 것으로 답한다.
        self.upload_answer: Any = None
        self.has_url = True
        self.delete_error: Exception | None = None
        self.missing: set[str] = set()

    def upload_file(self, file: Any, filename: str, folder: str = "uploads") -> Any:
        self.events.append(("올림", filename, folder, file.read()))
        if self.upload_answer is not None:
            return copy.deepcopy(self.upload_answer)
        return {"success": True, "key": f"{folder}/{filename}", "filename": f"담긴-{filename}"}

    def get_download_url(self, key: str, expires_in: int = 3600) -> str | None:
        self.events.append(("주소", key, expires_in))
        return f"https://files.example.com/{key}?e={expires_in}" if self.has_url else None

    def delete_file(self, key: str) -> None:
        self.events.append(("지움", key))
        if self.delete_error:
            raise self.delete_error

    def object_exists(self, key: str) -> bool:
        self.events.append(("있나", key))
        return key not in self.missing

    def get_file_type(self, filename: str) -> str:
        ending = filename.rpartition(".")[2].lower()
        return {"png": "image", "jpg": "image", "heic": "image", "mp4": "video"}.get(ending, "file")


class Outside:
    """가짜 채널톡과 보관함."""

    def __init__(self, twin: Twin) -> None:
        self.twin = twin
        self.events: list[tuple] = []
        self.storage = Storage(self.events)
        #: 채널톡의 답. 예외를 넣으면 그 예외를 낸다.
        self.reply: Any = {"success": True, "message_id": "m-1"}
        self.configured = True
        twin.swap(f"{CLIENT}:send_group_message", self._send)
        twin.swap(f"{CLIENT}:is_configured", lambda: self.configured)
        twin.swap("foms.services.storage:get_storage", self._open_storage)

    def _open_storage(self) -> Storage:
        self.events.append(("보관함 엶",))
        return self.storage

    def _send(self, **message: Any) -> Any:
        self.events.append(("보냄", copy.deepcopy(message)))
        if isinstance(self.reply, Exception):
            raise self.reply
        return copy.deepcopy(self.reply)

    def same(self, *args: Any, **options: Any) -> tuple[Seen, list[tuple]]:
        """옛것과 새것이 한 일이 같은지 보고, 새것이 한 일과 바깥으로 나간 일을 준다."""
        self.events.clear()
        seen = self.twin.same(*args, **options)
        half = len(self.events) // 2
        assert self.events[:half] == self.events[half:]
        return seen, self.events[half:]

    def sent(self) -> list[dict]:
        """새것이 방으로 보낸 글."""
        half = len(self.events) // 2
        return [event[1] for event in self.events[half:] if event[0] == "보냄"]


def same_logs(caplog: Any) -> list[tuple]:
    """옛것과 새것이 같은 로그를 같은 차례로 남겼는지 보고 한쪽 것을 준다. 오류 자취는 파일 이름이 달라 첫 줄만 본다."""
    said = [(one.name, one.levelname, one.getMessage().split("\n")[0], bool(one.exc_info))
            for one in caplog.records if ".channel" in one.name]
    half = len(said) // 2
    assert said[:half] == said[half:]
    return said[half:]


def open_outside(app: Any) -> Outside:
    """시험 DB 를 쓰는 가짜 바깥을 연다."""
    from db import db_session

    return Outside(Twin(db_session, app))


def seed_order(document: Any = None, **flat: Any) -> int:
    """주문 하나를 심고 번호를 준다."""
    from db import db_session
    from models import Order

    order = Order(**{"received_date": "2026-09-01", "customer_name": "홍길동", "phone": "010-0000-0000",
                     "address": "서울시 강남구", "product": "붙박이장", "is_erp_order": True, "structured_data": document, **flat})
    db_session.add(order)
    db_session.commit()
    return order.id


def seed_user(role: str = "STAFF", name: str = "김철수", **more: Any) -> int:
    """직원 하나를 심고 번호를 준다."""
    from db import db_session
    from models import User

    user = User(username=f"u-{role}-{name}", password="x", role=role, name=name, is_active=True, **more)
    db_session.add(user)
    db_session.commit()
    return user.id
