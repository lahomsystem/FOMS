"""상담 AI(관리 판 · 보내기 화면 · 작은 창)를 견줄 때 쓰는 준비물.

지어낸 상담 열 개를 차례표와 가짜 채널톡에 함께 심는다. 가짜 채널톡은 이 프로그램 안에서만 답하고, 받은 요청은
견주는 도구의 장부(`effects.jsonl`)에 그대로 남는다. 손님 · 직원의 글과 이름은 모두 꾸민 것이다.

보내기 열쇠는 사람과 차례마다 다르다. 주소 목록에는 `"token": "@열쇠"` 로 적고, 여기서 그 사람의 진짜 열쇠로 바꿔 준다.
실행: python -m tools.qa.fixtures.assistant --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
import io
import json
import re
import urllib.parse
from collections.abc import Callable
from typing import Any

from tools.qa.fixtures import serve

LOGINS = {
    "cs": {"username": "qa_cs", "role": "STAFF", "team": "CS", "name": "상담 직원"},
    "manager": {"username": "qa_manager", "role": "MANAGER", "team": "DRAWING", "name": "도면 팀장"},
    "staff": {"username": "qa_staff", "role": "STAFF", "team": "PRODUCTION", "name": "생산 직원"},
}
#: 채널톡 · AI 열쇠는 모두 지어낸 글이다. AI 는 가짜를 두지 않아서 부르면 바깥 막기에 걸린다.
ENV = {
    "CHANNEL_APP_SECRET": "synthetic-app-secret", "CHANNEL_ID": "201824",
    "CHANNEL_OPENAPI_KEY_LAHOM": "synthetic-key", "CHANNEL_OPENAPI_SECRET_LAHOM": "synthetic-secret",
    "CHANNEL_OPENAPI_KEY_HAUD": "synthetic-key", "CHANNEL_OPENAPI_SECRET_HAUD": "synthetic-secret",
    "ANTHROPIC_API_KEY": "synthetic-placeholder", "FOMS_CS_BRAIN_DAILY_USD": "5", "CS_WAM_APP_ID": "synthetic-app",
    "FOMS_CS_PC_SWITCH_TOKEN": "synthetic-token-synthetic-token-synthetic",
    "FOMS_CS_MEMO_TEST_CHAT_IDS": ",".join(f"uc-{n}" for n in range(1, 14) if n != 7),
}
OPEN_API = "/open/user-chats"
DRAFT = "안녕하세요 고객님, 합성 초안입니다.\n담당자가 곧 확인합니다."
NOTE = "규격만 확인해 주세요"
TOKEN_MARK = "@열쇠"
Message = dict[str, Any]


class PretendChannel:
    """상담 글을 들고 있다가 채널톡처럼 답한다. 보낸 글은 그 상담에 붙어 다음 읽기부터 보인다."""

    def __init__(self) -> None:
        self.messages: dict[str, list[Message]] = {}

    def answer(self, method: str, url: str, body: Any) -> tuple[int, Any]:
        """요청 하나에 줄 (상태 번호, 본문)."""
        path = urllib.parse.urlsplit(url).path
        if OPEN_API not in path:
            return 200, self._run(json.loads(body or "{}"))
        parts = [urllib.parse.unquote(part) for part in path.split(OPEN_API, 1)[1].split("/") if part]
        if not parts:
            return 200, {"userChats": [], "hasNext": False}
        chat = self.messages.get(parts[0])
        if chat is None:
            return 404, {}
        if method == "POST":
            return 200, {"message": self._add(parts[0], json.loads(body), options=["private"])}
        if parts[1:] == ["messages"]:
            return 200, {"messages": sorted(chat, key=lambda one: one["createdAt"], reverse=True)}
        source = {"medium": {"mediumType": "native"}}
        return 200, {"userChat": {"id": parts[0], "state": "opened", "source": source}}

    def _run(self, call: dict[str, Any]) -> dict[str, Any]:
        """앱 함수: 토큰 내주기와 손님께 보내는 글 쓰기."""
        params = call.get("params") or {}
        if call.get("method") == "issueToken":
            return {"result": {"accessToken": "synthetic-token", "refreshToken": "synthetic-token", "expiresIn": 1800}}
        if params.get("userChatId") not in self.messages:
            return {"error": {"message": "모르는 상담"}}
        return {"result": {"message": self._add(params["userChatId"], params.get("dto") or {})}}

    def _add(self, chat: str, dto: dict[str, Any], **extra: Any) -> Message:
        kept = {"requestId": dto["requestId"]} if dto.get("requestId") else {}
        now = datetime.datetime.now(datetime.timezone.utc)
        added = message(f"sent-{chat}-{len(self.messages[chat])}", now, "bot", dto.get("plainText") or "", **kept, **extra)
        self.messages[chat].append(added)
        return added


CHANNEL = PretendChannel()


def message(name: str, when: datetime.datetime, person: str, text: str, **extra: Any) -> Message:
    """채널톡이 돌려주는 글 한 줄의 꼴."""
    stamp = when.astimezone(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return {"id": name, "personType": person, "createdAt": stamp, "plainText": text, **extra}


def pretend_to_be_channeltalk() -> None:
    """채널톡으로 가는 요청만 가짜가 답하게 한다. 기록하는 도구보다 먼저 불러야 요청이 장부에 남는다."""
    from urllib3.connectionpool import HTTPConnectionPool
    from urllib3.response import HTTPResponse

    real = HTTPConnectionPool.urlopen

    def urlopen(self: Any, method: str, url: str, body: Any = None, *args: Any, **kw: Any) -> Any:
        if not self.host.endswith("channel.io"):
            return real(self, method, url, body, *args, **kw)
        status, answer = CHANNEL.answer(method, url, body)
        return HTTPResponse(body=io.BytesIO(json.dumps(answer).encode()), status=status, preload_content=False,
                            headers={"Content-Type": "application/json"})

    HTTPConnectionPool.urlopen = urlopen


def fill_in_tokens(ctx: Any) -> None:
    """본문의 `@열쇠` 를 로그인한 사람의 보내기 열쇠로 바꾸고, 화면에 실린 맞는 열쇠는 `@열쇠` 로 바꿔 내보낸다.

    열쇠에는 부를 때마다 달라지는 글자가 들어 있어 그대로 두면 두 서버의 화면이 늘 다르다. 틀린 열쇠는 바꾸지 않으니
    그대로 '다름'으로 드러난다.
    """
    from flask import request, session

    from foms.services.cs_agent.send_auth import SendTokenError, check_send_token, issue_send_token
    from models import CsAgentTurn

    def hide(response: Any) -> Any:
        if not request.path.startswith("/cs-agent/turns/") or response.mimetype != "text/html" or response.status_code != 200:
            return response
        turn = ctx.db_session.get(CsAgentTurn, (request.view_args or {}).get("turn_id"))
        page = response.get_data(as_text=True)
        found = re.search(r'data-token="([^"]+)"', page)
        if turn is None or found is None:
            return response
        try:
            check_send_token(ctx.flask_app.secret_key, found[1], turn_id=turn.id, user_id=session.get("user_id"),
                             memo_id=turn.memo_message_id)
        except SendTokenError:
            return response
        response.set_data(page.replace(found[1], TOKEN_MARK))
        return response

    def swap() -> None:
        body = request.get_json(silent=True) if request.path.startswith("/api/cs-agent/turns/") else None
        if not isinstance(body, dict) or body.get("token") != TOKEN_MARK:
            return
        turn = ctx.db_session.get(CsAgentTurn, (request.view_args or {}).get("turn_id"))
        if turn is not None:
            body["token"] = issue_send_token(ctx.flask_app.secret_key, turn_id=turn.id, user_id=session.get("user_id"),
                                             memo_id=turn.memo_message_id)

    ctx.flask_app.before_request(swap)
    ctx.flask_app.after_request(hide)


def _turn_rows(now: datetime.datetime) -> list[dict[str, Any]]:
    """차례마다 저마다 다른 칸. 번호가 곧 차례 번호이고 상담은 `uc-번호` 다."""
    late = now - datetime.timedelta(minutes=30)
    return [
        {},
        {"masked_question": "손님이 그 뒤에 더 쓴 상담"},
        {"masked_question": "직원이 먼저 답한 상담"},
        {"send_state": "sent", "outcome": "as_is", "edit_ratio": 0, "sent_message_id": "sent-old", "sent_at": now,
         "staff_reply_masked": DRAFT},
        {"send_state": "unknown", "send_started_at": late},
        {"rewrite_state": "done", "rewrite_note_masked": "더 짧게", "rewrite_count": 1, "rewrite_requested_at": late},
        {"brand": "HAUD"},
        {"state": "superseded", "memo_message_id": None},
        {"state": "failed", "error_code": "brain_error", "memo_message_id": None, "masked_draft": None},
        {"send_state": "sent", "outcome": "edited", "edit_ratio": 0.4, "edit_reason": "tone", "sent_message_id": "sent-old",
         "sent_at": now, "staff_reply_masked": "고쳐 보낸 글입니다.", "edit_detail_masked": "말투를 부드럽게", "edit_detail_at": now},
        {}, {}, {},  # 누르는 견주기(tools/qa/behave/assistant.py)가 쓰는 갓 쓴 초안
    ]


def _seed_turns(ctx: Any, now: datetime.datetime, memo: str) -> None:
    from models import CsAgentTurn

    asked, placed = now - datetime.timedelta(minutes=10), now - datetime.timedelta(minutes=8)
    for number, special in enumerate(_turn_rows(now), start=1):
        chat = f"uc-{number}"
        row = {"brand": "LAHOM", "chat_id": chat, "last_user_message_id": f"m-{chat}", "state": "posted", "attempts": 1,
               "memo_message_id": f"memo-{chat}", "masked_draft": DRAFT, "masked_question": "선반 깊이가 궁금해요",
               "intent": "hours", "model": "synthetic", "input_tokens": 900, "output_tokens": 200, "cost_usd": 0.01,
               "placed_at": placed, "waiting_since": asked, "created_at": asked, "updated_at": placed, **special}
        if special.get("send_state") == "sent":
            row["sent_by_user_id"] = ctx.users["cs"].id
        ctx.db_session.add(CsAgentTurn(**row))
        ctx.db_session.flush()
        CHANNEL.messages[chat] = [
            message(f"m-{chat}", _utc(asked), "user", "선반 깊이가 궁금해요"),
            message(f"memo-{chat}", _utc(placed), "bot", memo, options=["private"])]
    CHANNEL.messages["uc-2"].append(message("m-more", _utc(now), "user", "참, 색도 고를 수 있나요?"))
    CHANNEL.messages["uc-3"].append(message("m-staff", _utc(now), "manager", "직원이 먼저 답했습니다."))


def _utc(when: datetime.datetime) -> datetime.datetime:
    return when.replace(tzinfo=datetime.timezone.utc)


def _seed_settings(db: Any) -> None:
    """AI 를 켜고 메모까지 올리는 상태, 보내기 단추와 '자세히' 칸도 켠 상태."""
    from foms.services.cs_agent import settings, turns
    from models import SystemSetting

    chosen = {**settings.DEFAULTS, "send_buttons_enabled": True, "realtime_enabled": True, "edit_detail_enabled": True,
              "edit_photos_enabled": True}
    db.merge(SystemSetting(setting_key=turns.SWITCH_KEY, setting_value={"loop": "on", "draft": "memo"}))
    db.merge(SystemSetting(setting_key=settings.SETTINGS_KEY, setting_value=chosen))


def _seed_calculator() -> None:
    """계산기 제품 설정을 한 번 저장한 상태로 만든다."""
    from sqlalchemy.orm import Session

    from foms.services.wdcalculator.catalog import read_catalog
    import wdcalculator_db
    import wdcalculator_models

    if wdcalculator_db.wd_calculator_engine.dialect.name != "sqlite":
        wdcalculator_db.ensure_wdcalculator_schema()
    wdcalculator_models.WDCalculatorBase.metadata.create_all(bind=wdcalculator_db.wd_calculator_engine)
    first, saved = read_catalog(), datetime.datetime(2026, 12, 1)
    with Session(bind=wdcalculator_db.wd_calculator_engine) as db:
        db.merge(wdcalculator_models.WDCalculatorProductSettings(id=1, products=list(first.products),
                                                                 additional_options=list(first.option_categories),
                                                                 created_at=saved, updated_at=saved))
        db.commit()


def seed(ctx: Any) -> None:
    """상담 열셋과 설정을 심는다."""
    from foms.services.cs_agent.drafting_read import memo_text

    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    _seed_calculator()
    _seed_settings(ctx.db_session)
    _seed_turns(ctx, now, memo_text(DRAFT, NOTE))
    ctx.db_session.commit()
    fill_in_tokens(ctx)


def main(seed_with: Callable[[Any], None] = seed) -> None:
    """가짜 채널톡을 끼우고 서버를 띄운다."""
    pretend_to_be_channeltalk()
    serve(seed_with, logins=LOGINS)


if __name__ == "__main__":
    main()
