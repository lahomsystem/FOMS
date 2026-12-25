"""초안으로 알림톡 · 채널톡을 보내는 새 주소가 옛 주소와 같은지 나란히 돌려 본다. 바깥으로는 아무것도 보내지 않는다."""

from __future__ import annotations

import datetime
import logging
from collections.abc import Callable
from typing import Any

import pytest
from flask import Flask, g, make_response, session
from sqlalchemy import event

from db import db_session, engine
from foms.api import erp_order_draft_send as old
from foms.areas.order_new.routes import send as new
from foms.areas.order_new.service import send as new_send
from foms.core.area import one_job
from foms.services import channel_draft_push, kakao_alimtalk
from foms.services.order_draft_service import (
    SEND_KIND_ALIMTALK,
    SEND_KIND_CHANNEL_MEASURE,
)
from models import Base, OrderDraft, User
from tests.areas.order_quest.conftest import _empty_tables, _Watch, plain
from tests.support.solapi_fixtures import solapi_env

__all__ = ["solapi_env"]

ME, OTHER, WATCHER = 880_001, 880_002, 880_003
DRAFT = 980_001
KEY = "new-n2c"
NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
LOGGER = "foms.api.erp_order_draft_send"
SENDS = ("api_draft_alimtalk_send", "api_draft_channel_push_send")
PREVIEWS = ("api_draft_alimtalk_preview", "api_draft_channel_push_preview")
Answer = tuple[Any, int]
Rows = dict[str, list[str]]
Both = Callable[[Callable[["Desk"], Any]], tuple[Any, Rows, list[str]]]


def paper(**changed: Any) -> dict[str, Any]:
    """알림톡을 보낼 수 있게 다 채운 초안."""
    data = {"customer_name": "홍길동", "orderer": "라홈", "phone": "010-0000-0000", "address": "서울 어딘가",
            "items": [{"product_name": "붙박이장", "spec_rows": [{"spec_width": "3000"}]}],
            "schedule": {"measurement_date": "2026-09-10", "measurement_time": "오전"}, **changed}
    return {"schema_version": 1, "step": 4, "data": data}


def partner_paper() -> dict[str, Any]:
    """상차일이 글에 들어가는 협력사 시공 초안."""
    return paper(flags={"regional_order": True, "regional_construction_type": "협력사 시공"},
                 schedule={"measurement_date": "2026-09-10", "load_date": "2026-09-20"})


def ago(seconds: float) -> str:
    return (NOW - datetime.timedelta(seconds=seconds)).isoformat()


def never(*_args: Any, **_kwargs: Any) -> None:
    raise AssertionError("시험에서 바깥으로 보내려 했다")


class Desk:
    """빈 DB 에 초안을 심고 보내기 주소를 부르는 자리. 보내는 함수는 받은 값만 적는 가짜다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.patch = app, is_new, patch
        self.log: list[str] = []
        self.sent: list[str] = []
        self.alimtalk: dict[str, Any] = {"sent": True, "error": None, "message_id": "MSG-1"}
        self.push: dict[str, Any] = {"sent": True, "error": None, "message_id": "CH-1", "files_count": 1, "group_id": "room"}
        patch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "1")
        patch.setattr(kakao_alimtalk, "_solapi_send", never)
        patch.setattr(channel_draft_push, "send_group_message", never)
        self.swap("send_alimtalk_for_sd", lambda sd, **how: self._note("알림톡", (sd, how), self.alimtalk))
        self.swap("push_measure_room_for_draft", lambda **how: self._note("채널톡", how, self.push))
        self.swap("collect_draft_measure_files", lambda payload: [{"filename": "a.jpg", "url": f"/{len(str(payload))}", "type": "image"}])
        self.swap("alimtalk_is_configured", lambda: True)
        self.swap("channel_is_configured", lambda: True)
        self.swap("now_utc_naive", lambda: NOW)
        self.swap("build_draft_dedupe_key", lambda draft_key: f"열쇠 {draft_key} {len(self.sent)}")
        for number, name, role in ((ME, "홍길동", "STAFF"), (OTHER, "", "ADMIN"), (WATCHER, "김철수", "VIEWER")):
            db_session.add(User(id=number, username=f"n2c_{number}", password="x", name=name, role=role, team="CS", is_active=True))
        db_session.commit()

    def swap(self, name: str, fake: Any) -> None:
        """그 이름을 쓰는 옛 파일 · 새 파일에서 모두 가짜로 바꾼다."""
        homes = [module for module in ((new, new_send) if self.is_new else (old,)) if hasattr(module, name)]
        assert homes, name
        for module in homes:
            self.patch.setattr(module, name, fake)

    def _note(self, what: str, how: Any, answer: dict[str, Any]) -> dict[str, Any]:
        self.log.append(f"{what} 보냄")
        self.sent.append(f"{what} {how!r}")
        return dict(answer)

    def draft(self, payload: Any = None, history: Any = None, user: int = ME) -> None:
        db_session.add(OrderDraft(id=DRAFT, user_id=user, draft_key=KEY, step=4, schema_version=1, send_history=history,
                                  payload=paper() if payload is None else payload, expires_at=datetime.datetime(2099, 1, 1)))
        db_session.commit()

    def call(self, name: str, user: int | None = ME, **request: Any) -> Answer:
        """주소 함수를 한 번 부른다. 로그인하지 않은 사람은 로그인 문지기 안쪽을 바로 불러 본다."""
        db_session.remove()
        view: Any = getattr(new if self.is_new else old, name)
        with self.app.test_request_context("/", method="POST", **request), one_job(), _Watch(self.log):
            if user is not None:
                session["user_id"], g.current_user = user, db_session.get(User, user)
                answer = make_response(view())
            else:
                answer = make_response(view.__wrapped__.__wrapped__())
        self.log.append(f"끝나고 남은 것 {len(db_session.new)} {len(db_session.dirty)} {len(db_session.deleted)}")
        return answer.get_json(), answer.status_code

    def send(self, name: str, user: int | None = ME, **body: Any) -> Answer:
        return self.call(name, user, json={"draft_key": f" {KEY} ", **body})

    def look(self, name: str, user: int | None = ME, key: str = KEY) -> Answer:
        return self.call(name, user, query_string={"draft_key": key})

    def history(self) -> dict[str, Any]:
        db_session.expire_all()
        return db_session.get(OrderDraft, DRAFT).send_history

    def rows(self) -> Rows:
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


@pytest.fixture
def both(app: Flask, solapi_env: Any) -> Both:
    """옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · 보낸 값과 횟수 · SQL 과 보내기와 커밋의 차례가 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, Rows, list[str]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)

                def note_lock(state: Any, log: list[str] = desk.log) -> None:
                    # 메모리 DB 의 SQL 에는 줄 잠금이 나오지 않아 따로 적는다
                    if getattr(state.statement, "_for_update_arg", None) is not None:
                        log.append("줄 잠금")

                event.listen(db_session, "do_orm_execute", note_lock)
                try:
                    answers = story(desk)
                finally:
                    event.remove(db_session, "do_orm_execute", note_lock)
            seen.append((answers, desk.rows(), desk.sent, desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1], seen[1][2]

    return run


@pytest.mark.parametrize("name", [*SENDS, *PREVIEWS])
def test_who_may_send(both: Both, name: str) -> None:
    def story(desk: Desk) -> Any:
        desk.draft(user=OTHER)
        ask = {"json": {"draft_key": KEY}, "query_string": {"draft_key": KEY}}
        answers = [desk.call(name, None, **ask), desk.call(name, WATCHER, **ask), desk.call(name, **ask), desk.call(name)]
        desk.swap("wizard_new_order_enabled", lambda user_id: False)
        return [*answers, desk.call(name, None, **ask), desk.call(name, **ask)]

    (no_login, watcher, not_mine, no_key, off, off_too), rows, sent = both(story)
    assert no_login == ({"success": False, "data": None, "error": "unauthorized"}, 401)
    assert watcher[1] == 403 or watcher[1] == 302
    assert not_mine == no_key == ({"success": False, "data": None, "error": "draft_not_found"}, 404)
    assert off == off_too == ({"success": False, "data": None, "error": "WIZARD_DISABLED"}, 403)
    assert sent == [] and "DRAFT_SENT" not in str(rows["security_logs"])


@pytest.mark.parametrize("name", SENDS)
def test_not_configured_and_odd_body(both: Both, name: str) -> None:
    def story(desk: Desk) -> Any:
        desk.draft()
        with pytest.raises(AttributeError) as broken:
            desk.call(name, json=[1])
        answers = [str(broken.value), desk.call(name, data="{", content_type="application/json")]
        for configured in ("alimtalk_is_configured", "channel_is_configured"):
            desk.swap(configured, lambda: False)
        return [*answers, desk.send(name), desk.call(name, json=[1])]

    (_broken, unreadable, off, off_odd), _, sent = both(story)
    assert unreadable[1] == 404 and sent == []
    assert off == off_odd == ({"success": False, "data": None, "error": "not_configured"}, 503)


def test_previews(both: Both) -> None:
    last = {"error": None, "sent_at": ago(1)}

    def story(desk: Desk) -> Any:
        desk.draft(partner_paper(),
                   {SEND_KIND_ALIMTALK: last, SEND_KIND_CHANNEL_MEASURE: "깨진 이력"})
        full = [desk.look(name) for name in PREVIEWS]
        desk.swap("alimtalk_is_configured", lambda: False)
        desk.swap("channel_is_configured", lambda: False)
        row = db_session.get(OrderDraft, DRAFT)
        row.payload, row.send_history = paper(schedule={}), []
        db_session.commit()
        return [*full, *(desk.look(name) for name in PREVIEWS)]

    (alimtalk, push, empty, push_off), _, sent = both(story)
    assert alimtalk[0]["data"]["eligible"] is True and alimtalk[0]["data"]["last"] == last and "홍길동" in alimtalk[0]["data"]["text"]
    assert push[0]["data"]["files_count"] == 1 and push[0]["data"]["last"] is None and push[0]["data"]["configured"] is True
    assert "상차일 : 9월 20일" in push[0]["data"]["text"]
    assert empty[0]["success"] is True and empty[0]["data"]["ineligible_reason"] and empty[0]["data"]["configured"] is False
    assert push_off[0]["data"]["configured"] is False and sent == []


def test_alimtalk_is_sent_once(both: Both) -> None:
    def story(desk: Desk) -> Any:
        desk.draft()
        first = desk.send("api_draft_alimtalk_send")
        entry = desk.history()[SEND_KIND_ALIMTALK]
        row = db_session.get(OrderDraft, DRAFT)
        row.send_history = {SEND_KIND_ALIMTALK: {**entry, "sent_at": ago(9)}}
        db_session.commit()
        again = desk.send("api_draft_alimtalk_send")
        row = db_session.get(OrderDraft, DRAFT)
        row.send_history = {SEND_KIND_ALIMTALK: {**entry, "sent_at": ago(10)}}
        db_session.commit()
        return first, again, desk.send("api_draft_alimtalk_send"), entry

    (first, again, later, entry), rows, sent = both(story)
    assert first[1] == 200 and first[0]["data"] == {"sent": True, "error": None, "message_id": "MSG-1", "last": entry}
    assert entry["sent_by"] == ME and entry["sent_by_name"] == "홍길동"
    assert again == ({"success": False, "data": None, "error": "duplicate_request"}, 409) and later[1] == 200
    assert len(sent) == 2 and f"'sent_by': {ME}" in sent[0] and f"'dedupe_key': '열쇠 {KEY} 0'" in sent[0]
    assert len(rows["security_logs"]) == 2 and "ALIMTALK_DRAFT_SENT" in rows["security_logs"][0]


def test_alimtalk_not_eligible_or_failed(both: Both) -> None:
    before = {SEND_KIND_ALIMTALK: {"error": "예전 실패", "sent_at": ago(1)}}

    def story(desk: Desk) -> Any:
        desk.draft(paper(schedule={}), before)
        refused, kept = desk.send("api_draft_alimtalk_send"), desk.history()
        db_session.get(OrderDraft, DRAFT).payload = paper()
        db_session.commit()
        desk.alimtalk = {"sent": False, "error": "send_failed", "message_id": None}
        return refused, kept, desk.send("api_draft_alimtalk_send"), desk.history()

    (refused, kept, failed, written), rows, sent = both(story)
    reason = refused[0]["error"]
    assert reason and refused == ({"success": False, "error": reason, "data": {
        "sent": False, "error": reason, "message_id": None, "last": before[SEND_KIND_ALIMTALK]}}, 200)
    assert kept == before and len(sent) == 1
    assert failed[1] == 200 and failed[0]["error"] == "send_failed" and failed[0]["data"]["sent"] is False
    assert written[SEND_KIND_ALIMTALK]["error"] == "send_failed" and len(rows["security_logs"]) == 2


def test_push_and_push_again(both: Both) -> None:
    name = SENDS[1]

    def story(desk: Desk) -> Any:
        desk.draft(partner_paper())
        first = desk.send(name, change_note="처음에는 버리는 메모")
        entry = desk.history()[SEND_KIND_CHANNEL_MEASURE]
        early = [desk.send(name), desk.send(name, change_note="가" * 501), desk.send(name, change_note="일정 바뀜")]
        row = db_session.get(OrderDraft, DRAFT)
        row.send_history = {SEND_KIND_CHANNEL_MEASURE: {**entry, "sent_at": ago(60), "change_log": [{"note": str(n)} for n in range(20)]}}
        db_session.commit()
        return first, entry, early, desk.send(name, change_note=" 일정 바뀜 "), desk.history()[SEND_KIND_CHANNEL_MEASURE]

    (first, entry, early, again, last), rows, sent = both(story)
    assert first == ({"success": True, "error": None, "data": {"sent": True, "error": None, "files_count": 1, "last": entry}}, 200)
    assert [(body["error"], status) for body, status in early] == [
        ("change_note_required", 400), ("change_note_too_long", 400), ("duplicate_request", 409)]
    assert again[1] == 200 and len(last["change_log"]) == 20 and last["change_log"][-1]["note"] == "일정 바뀜"
    assert len(sent) == 2 and "'change_note': ''" in sent[0] and "'change_note': '일정 바뀜'" in sent[1]
    assert f"'user_id': {ME}, 'user_name': '홍길동'" in sent[0] and "2026-09-20" in sent[0].split("'load_date'")[1]
    assert len(rows["security_logs"]) == 2 and "'is_resend': True" in rows["security_logs"][1]


def test_push_failed(both: Both) -> None:
    errors = {"not_configured": 503, "group_missing": 503, "group_retired": 410, "send_failed": 502, "not_sent": 502, "처음 보는 까닭": 502, None: 502}

    def story(desk: Desk) -> Any:
        desk.draft(user=OTHER)
        answers = []
        for error in errors:
            desk.push = {"sent": False, "error": error}
            answers.append(desk.send(SENDS[1], OTHER))
        return answers, desk.history()

    (answers, history), rows, sent = both(story)
    assert [status for _, status in answers] == list(errors.values())
    assert answers[-1][0] == {"success": False, "error": "send_failed", "data": {"sent": False, "error": "send_failed", "files_count": 0}}
    assert not history and len(sent) == len(rows["security_logs"]) == len(errors) and "'user_name': None" in sent[0]


@pytest.mark.parametrize("name", SENDS)
def test_sent_but_history_not_written(both: Both, caplog: pytest.LogCaptureFixture, name: str) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise ValueError("못 적음")

    def story(desk: Desk) -> Any:
        broken_time = {"error": None, "sent_at": "때가 아닌 글"}
        desk.draft(history={SEND_KIND_ALIMTALK: broken_time, SEND_KIND_CHANNEL_MEASURE: broken_time})
        desk.swap("record_draft_send", broken)
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            answer = desk.send(name)
        return answer, [(line.name, line.levelname, line.getMessage()) for line in caplog.records]

    ((body, status), logged), rows, sent = both(story)
    assert status == 500 and body["error"] == "history_not_recorded" and body["data"]["history_recorded"] is False
    assert [(name_, level) for name_, level, _ in logged] == [(LOGGER, "WARNING"), (LOGGER, "ERROR")]
    assert len(sent) == 1 and "security_logs" not in rows
