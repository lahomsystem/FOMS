"""보내기 한 번을 옛 코드와 새 코드로 차례로 돌려, 답과 나간 일과 남은 줄을 견주는 준비물."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest
from flask import Flask
from sqlalchemy import event, text

from db import db_session, engine, get_db
from foms.api.channel import channel_integration as old
from foms.areas.channel_push.service import manual_push, push_checks, push_record
from foms.services import channel_client, storage
from models import Base, Order, OrderAttachment, User

ORDER = 910_001
ROOMS = {"CHANNEL_GROUP_MEASUREMENT": "1001", "CHANNEL_GROUP_DRAWING": "1002", "CHANNEL_GROUP_AS": "1003",
         "CHANNEL_GROUP_MEASURE_ROOM": "1004", "CHANNEL_GROUP_DRAWING_ROOM": "1005"}
#: 이 글자가 든 파일은 저장소가 내려받을 주소를 내주지 않는다.
NO_URL, NO_NAMED_URL = "주소없음", "이름못바꿈"
_WHEN = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?(\+00:00)?|datetime\.datetime\([^)]*\)")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def plain(value: Any) -> str:
    """돌릴 때마다 달라지는 때와 임의 번호만 지운 글자."""
    return _WHEN.sub("<때>", _UUID.sub("<임의 번호>", repr(value)))


class _Storage:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def get_download_url(self, key: str, **options: Any) -> str | None:
        self.log.append(f"주소 {key} {options}")
        named = "response_content_disposition" in options
        return None if (NO_NAMED_URL if named else NO_URL) in key else f"https://files.example.com/{key}?named={named}"


class _Ear(logging.Handler):
    """채널톡 코드가 남긴 로그. 오류의 자취는 파일 이름과 줄이 달라 첫 줄만 적는다."""

    def __init__(self, log: list[str]) -> None:
        super().__init__(logging.INFO)
        self.log = log

    def emit(self, record: logging.LogRecord) -> None:
        if "channel" in record.name:
            self.log.append(f"로그 {record.name} {record.levelname} {record.getMessage().splitlines()[0]}")


@dataclass
class Desk:
    """빈 DB 에 자료를 심고 보내기를 누르는 자리. 가짜 채널톡과 가짜 저장소는 두 코드가 똑같이 쓴다.

    Attributes:
        answers: 채널톡이 차례로 돌려줄 답. 다 쓰면 ``msg-1`` 부터 번호를 붙여 받았다고 답한다. 예외를 넣으면 그 예외를 낸다.
        log: 채널톡에 보낸 본문 · 저장소에 물은 것 · SQL · 커밋 · 로그를 일어난 차례대로 적은 것.
    """

    app: Flask
    is_new: bool
    patch: pytest.MonkeyPatch
    answers: list[Any] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    sent: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.patch.setattr(channel_client, "CHANNEL_APP_SECRET", "made-up-secret")
        self.patch.setattr(channel_client, "CHANNEL_ID", "made-up-channel")
        self.patch.setattr(channel_client, "_call_native_function", self._channeltalk)
        for name, room in ROOMS.items():
            self.patch.setenv(name, room)
        for module in (old, storage):
            self.patch.setattr(module, "get_storage", lambda: _Storage(self.log))
        self.staff = self.user()

    def _channeltalk(self, payload: dict[str, Any], *_: Any) -> dict[str, Any]:
        self.log.append(f"채널톡 {payload}")
        self.sent.append(payload["params"])
        answer = self.answers.pop(0) if self.answers else {"result": {"message": {"id": f"msg-{len(self.sent)}"}}}
        if isinstance(answer, Exception):
            raise answer
        return answer

    def swap(self, name: str, value: Any) -> None:
        """옛 코드와 새 코드가 함께 쓰는 이름 하나를 바꿔 끼운다."""
        places = (push_checks, push_record, manual_push) if self.is_new else (old,)
        found = [place for place in places if hasattr(place, name)]
        assert found, name
        for place in found:
            self.patch.setattr(place, name, value)

    def user(self, name: str = "홍길동", room: str | None = None) -> int:
        user = User(username=f"{name}{room or ''}", password="-", role="STAFF", name=name, is_active=True,
                    channel_drawing_group_id=room)
        db_session.add(user)
        db_session.commit()
        return user.id

    def order(self, number: int = ORDER, saved: Any = None, files: list[dict[str, Any]] | None = None, **columns: Any) -> int:
        """주문과 첨부를 심는다. 첨부 번호는 심은 차례대로 1번부터다."""
        values = {"received_date": "2026-01-01", "customer_name": "김철수", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": "RECEIVED", "structured_data": saved, **columns}
        db_session.add(Order(id=number, **values))
        db_session.flush()
        for each in files or []:
            row = {"filename": each["storage_key"].rsplit("/", 1)[-1], "file_type": "image", "category": "measurement", **each}
            db_session.add(OrderAttachment(order_id=number, **row))
            db_session.flush()
        db_session.commit()
        return number

    def press(self, actor_id: int | None = None, by: str | None = None, **payload: Any) -> tuple[dict[str, Any], int]:
        """보내기를 한 번 누른다. 누른 사람을 안 적으면 홍길동이고, 0 이면 누구인지 모르는 요청이다."""
        push = manual_push.run_manual_push if self.is_new else old.run_manual_push
        with self.app.test_request_context("/api/channel/push-manual", method="POST"):
            db = get_db()
            actor = db.get(User, self.staff if actor_id is None else actor_id)
            answer = push(db, payload, actor, pushed_by_name=by)
        db_session.commit()
        db_session.remove()
        return answer

    def record(self, **values: Any) -> dict[str, Any]:
        """보낸 기록만 따로 적는다. 견적 그림이 부르는 길이다."""
        write = push_record._record_push_metadata if self.is_new else old._record_push_metadata
        with self.app.test_request_context("/"):
            order = db_session.get(Order, ORDER)
            given = {"history_key": "channeltalk_push", "push_kind": "measurement", "group_id": "1001", "is_resend": False,
                     "change_note": "", "pushed_by_name": "홍길동", "actor_user_id": self.staff, **values}
            outcome = write(db_session, order=order, **given)
            found = {"replayed": outcome.replayed, "body": outcome.body, "step": outcome.version_step()}
        db_session.remove()
        return found

    def saved(self, number: int = ORDER) -> dict[str, Any]:
        db_session.remove()
        return db_session.get(Order, number).structured_data

    def rows(self) -> dict[str, list[str]]:
        """모든 표의 모든 줄."""
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables}
        return {name: rows for name, rows in found.items() if rows}


def _empty_tables() -> None:
    """앞에서 심은 자료를 지워 다음 판이 같은 번호로 시작하게 한다(메모리 DB)."""
    assert str(engine.url).startswith("sqlite") and "memory" in str(engine.url)
    db_session.remove()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
        if conn.execute(text("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'")).first():
            conn.execute(text("DELETE FROM sqlite_sequence"))


def _run(app: Flask, is_new: bool, story: Callable[[Desk], Any]) -> tuple[Any, Desk, dict[str, list[str]]]:
    _empty_tables()
    root = logging.getLogger()
    with pytest.MonkeyPatch.context() as patch:
        desk = Desk(app, is_new, patch)
        ear = _Ear(desk.log)
        patch.setattr(root, "level", logging.INFO)
        root.manager._clear_cache()  # type: ignore[attr-defined]
        hooks = [
            ("after_cursor_execute", lambda _c, _cur, sql, values, _ctx, _many: desk.log.append(f"{sql} {plain(values)}")),
            ("commit", lambda _c: desk.log.append("커밋")),
            ("rollback", lambda _c: desk.log.append("되돌리기")),
        ]
        root.addHandler(ear)
        for name, hook in hooks:
            event.listen(engine, name, hook)
        try:
            answers = story(desk)
        finally:
            for name, hook in hooks:
                event.remove(engine, name, hook)
            root.removeHandler(ear)
    root.manager._clear_cache()  # type: ignore[attr-defined]
    rows = desk.rows()
    return answers, desk, rows


def both(app: Flask, story: Callable[[Desk], Any]) -> tuple[Any, Desk, dict[str, list[str]]]:
    """이야기를 두 코드로 돌려 답 · 보낸 글 · 저장소에 물은 것 · SQL 과 로그의 차례 · 모든 표의 줄이 같은지 본다.

    Returns:
        새 코드의 (답, 자리, 표에 남은 줄).
    """
    was_answers, was, was_rows = _run(app, False, story)
    answers, desk, rows = _run(app, True, story)
    _empty_tables()
    assert plain(answers) == plain(was_answers)
    assert [plain(line) for line in desk.log] == [plain(line) for line in was.log]
    assert rows == was_rows
    return answers, desk, rows
