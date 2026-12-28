"""채널톡 받기 구역(웹훅 받기, `/foms` 명령 답하기, 짧은 링크)을 견줄 때 쓰는 준비물.

채널톡이 보내는 요청에는 서명 머리글이 있고, 주소 목록에는 머리글을 적을 자리가 없다. `?qa=` 낱말이 이 서버 안에서
본문의 시각을 채우고 서명을 단다. 낱말은 적힌 차례로 돈다. 본문을 바꾸는 낱말은 서명 앞에, 서명한 뒤에 바뀐 본문을
만들려면 서명 뒤에 적는다. 이름 · 전화 · 열쇠는 모두 지어낸 것이다.

`?qa=` 낱말에 이 준비물이 더하는 것:
    times                      본문의 `"@now"` · `"@now-299s"` 를 요청하는 시각의 밀리초로 바꾼다
    hook · hook.haud · hook.lahom · hook.wrong    times 를 하고 웹훅 서명을 단다. wrong 은 모르는 열쇠
    command · command.wrong    명령 서명을 단다
    broken · blank · list · filled_list    본문을 깨진 JSON · 빈 글 · `[]` · `[1]` 로 바꾼다
    no_queue · queue_broken    대기열이 없음 · 대기열이 받지 않음
    db_down.insert.<표>        그 표를 읽는(select) · 넣는(insert) SQL 이 실패한다
    wam_broken                 작은 창 함수가 오류를 낸다
    link.<꼴>                  `/w/` 뒤에 토큰을 만들어 넣는다. 꼴은 `LINKS` 에 있다
더하는 주소: `POST /__qa__/work {"key": "evt_a"}` 는 대기열 일꾼이 하듯 그 접수를 처리하고, 남은 줄을 돌려준다. 새 코드
스위치가 켜진 서버는 새 함수를, 꺼진 서버는 옛 함수를 부른다. `key` 를 비우면 맨 나중 접수다.

웹훅 주소는 옛 blueprint 의 문지기가 먼저 서명을 보고, 새 코드의 문지기는 그 뒤에 한 번 더 본다. 그래서 그냥 견주면 새
문지기가 틀려도 드러나지 않는다. `FOMS_FIXTURE_NEW_GATE_ALONE=1` 을 주면 새 코드 서버에서 옛 문지기를 떼어, 옛 코드를
지운 뒤의 모습으로 견준다.

봉투의 nonce 만 고정한다. 암호문은 열쇠 · 본문 · nonce 로 정해지므로 그대로 견줄 수 있다.
실행: python -m tools.qa.fixtures.channel_inbound --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import base64
import contextlib
import datetime
import hashlib
import hmac
import itertools
import json
import os
import re
import sys
import time
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any
from unittest import mock

from tools.qa.compare_server import CLOCK_ENV
from tools.qa.fixtures import channeltalk_stub as stub
from tools.qa.fixtures import serve

LOGINS = {
    "sales": {"username": "qa_sales", "role": "STAFF", "team": "SALES", "name": "홍길동"},
    "left": {"username": "qa_left", "role": "STAFF", "team": "SALES", "name": "김철수"},
}
#: 웹훅 열쇠. 라홈 · 하우드는 채널톡 채널이 따로라 열쇠도 따로다.
HOOK_KEYS = {"": "fixture-hook-key", "haud": "fixture-hook-key-haud", "lahom": "fixture-hook-key-lahom", "wrong": "fixture-unknown"}
COMMAND_KEY, ENVELOPE_KEY = "ab" * 32, "cd" * 32
COMMAND_CHANNEL = "100001"
CONSULT_CODE = "ABC234"
ENV = {
    **stub.ENV, "CHANNEL_PUSH_ENABLED": "false",
    "CHANNEL_INBOUND_ENABLED": "true", "CHANNEL_INBOUND_CREATE_ENABLED": "false", "CHANNEL_ALLOWED_GROUP_IDS": "",
    "CHANNEL_SIGNING_KEY": HOOK_KEYS[""], "CHANNEL_SIGNING_KEY_HAUD": HOOK_KEYS["haud"], "CHANNEL_SIGNING_KEY_LAHOM": HOOK_KEYS["lahom"],
    "CHANNEL_WEBHOOK_ENVELOPE_KEY": ENVELOPE_KEY,
    "CHANNEL_FUNCTION_ENABLED": "true", "CHANNEL_FUNCTION_SIGNING_KEY": COMMAND_KEY, "CHANNEL_FUNCTION_CHANNEL_ID": COMMAND_CHANNEL,
}
NEW_GATE_ALONE = "FOMS_FIXTURE_NEW_GATE_ALONE"
TIME_MARK = re.compile(rb'"@now(?:([+-]\d+)s)?"')
Data = dict[str, Any]

#: 짧은 링크의 꼴 → (토큰에 담을 값, 만든 지 며칠). 30일이 지나면 만료다.
LINKS: dict[str, tuple[Any, float]] = {
    "number": (1, 0), "text": ("1", 0), "word": ("주문", 0), "old": (1, 29.9), "expired": (1, 30.1),
    "short": ({"o": 1, "m": "m-sales", "s": ["page"], "a": "items", "t": "order", "u": "7"}, 0),
    "odd": ({"o": "2", "s": "page", "a": ["items", ""], "u": "번호"}, 0),
    "full": ({"order_id": "1", "nonce": 5, "scopes": ["page", ""]}, 0),
    "no_order": ({"o": None}, 0), "bad_order": ({"o": "번호"}, 0), "list": ([1], 0),
}

#: 주문 번호 차례. (구조화 자료, 표의 칸)
ORDERS: tuple[tuple[Data, Data], ...] = (
    ({"parties": {"customer": {"name": "홍길동"}, "manager": {"name": "홍길동", "names": ["홍길동", "김철수"]}},
      "schedule": {"measurement": {"date": "2026-12-20"}, "construction": {"date": "2027-01-05"}},
      "shipment": {"drawing_managers": ["김철수", "이영희"], "construction_workers": ["이영희"]}}, {"status": "MEASURE"}),  # 1 다 채움
    ({}, {"status": "모르는단계", "customer_name": "", "phone": "", "address": "", "product": "", "manager_name": "",
          "received_date": "", "measurement_date": "2026-12-22", "scheduled_date": "2027-01-07"}),  # 2 구조화 자료가 빔
    ({"schedule": None, "shipment": {"drawing_manager": "김철수"}}, {"status": "AS"}),  # 3 일정 칸이 비어 일정 답이 오류를 냄
    ({}, {"status": "DELETED", "deleted_at": "2026-12-01 10:00:00"}),  # 4 지운 주문
    ({"parties": {"customer": {"name": "이영희"}, "orderer": {"name": "하우드"}}}, {"is_regional": True}),  # 5 상담방이 이어진 지방 주문
    ({"parties": {"customer": {"name": "이영희"}, "orderer": {"name": "라홈"}}}, {}),  # 6 문서 받기 코드를 보낸 주문
)


def _logs(start: datetime.datetime) -> Iterator[Data]:
    """앞서 받은 접수. 이름이 곧 다시 온 웹훅의 `id` 다."""
    ended = ("created", "accepted", "parse_failed", "rejected_signature", "rejected_replay", "rejected_group", "ignored_duplicate",
             "user_chat_handled", "dry_run_completed", "worker_processing_failed", "received", "queue_enqueue_failed")
    yield from ({"name": state, "status": state} for state in ended)
    # 처리하다 멈춘 지 10분이 넘으면 되살린다. 주소 목록의 맨 앞 줄들이 10분 언저리에 닿는다.
    for name, minutes in (("stuck", 11), ("working", 5)):
        yield {"name": name, "status": "worker_processing", "processed_at": start - datetime.timedelta(minutes=minutes)}
    yield {"name": "stuck_untimed", "status": "worker_processing", "received_at": start - datetime.timedelta(minutes=11)}
    yield {"name": "odd_body", "status": "received", "raw_payload": {"entity": "글자"}}
    yield {"name": "no_body", "status": "received", "raw_payload": None}


def _seed_rows(ctx: Any) -> None:
    from foms.services.share_consult import build_consult_record
    from models import ChannelInboundEventLog, ChannelManagerLink, Order, OrderEvent

    db, now = ctx.db_session, datetime.datetime.now()
    ctx.users["left"].is_active = False
    sales, left = ctx.users["sales"].id, ctx.users["left"].id
    for manager, user, active in (("m-sales", sales, True), ("m-off", sales, False), ("m-left", left, True), ("m-nobody", None, True)):
        db.add(ChannelManagerLink(channel_manager_id=manager, user_id=user, is_active=active))
    for number, (data, columns) in enumerate(ORDERS, 1):
        db.add(Order(**{"id": number, "received_date": "2026-12-01", "customer_name": "홍길동", "phone": "010-0000-0000",
                        "address": "서울 어딘가 1", "product": "붙박이장", "status": "RECEIVED", "manager_name": "홍길동",
                        "is_erp_order": True, "structured_data": data, **columns}))
        db.flush()
    for row in _logs(now):
        name = row.pop("name")
        db.add(ChannelInboundEventLog(**{"provider_event_id": name, "dedupe_key": f"evt_{name}", "creation_key": f"crt_{name}",
                                         "payload_hash": "0" * 64, "raw_payload": {"id": name}, "received_at": now, **row}))
        db.flush()
    consult = build_consult_record(order_id=6, code=CONSULT_CODE, kind="bundle", split=False)
    db.add(OrderEvent(order_id=6, event_type="SHARE_ALIMTALK", payload={"status": "sent", "consult": consult}))
    db.add(OrderEvent(order_id=5, event_type="SHARE_CONSULT_DELIVERED", payload={"status": "sent", "user_chat_id": "chat-5"}))
    db.commit()


def _fill_times(environ: stub.Environ) -> None:
    """본문의 시각 자리를 채운다. 서버의 시계는 이 껍데기를 지난 뒤에 옮겨지므로 요청 차례로 셈한다."""
    start = os.environ.get(CLOCK_ENV)
    moment = datetime.datetime.fromisoformat(start).timestamp() + 60 * int(environ.get("HTTP_X_QA_STEP") or 0) if start else time.time()
    body = TIME_MARK.sub(lambda mark: str(int((moment + int(mark[1] or 0)) * 1000)).encode(), stub.read_body(environ))
    stub.write_body(environ, body)


def _hook(environ: stub.Environ) -> None:
    _fill_times(environ)
    key = HOOK_KEYS[environ["qa.option"]].encode()
    environ["HTTP_X_SIGNATURE"] = hmac.new(key, stub.read_body(environ), hashlib.sha256).hexdigest()


def _command(environ: stub.Environ) -> None:
    key = b"wrong" if environ["qa.option"] else bytes.fromhex(COMMAND_KEY)
    environ["HTTP_X_SIGNATURE"] = base64.b64encode(hmac.new(key, stub.read_body(environ), hashlib.sha256).digest()).decode()


def _body(text: str) -> stub.Scene:
    return lambda environ: stub.write_body(environ, text.encode())


def _link(environ: stub.Environ) -> None:
    """`/w/` 뒤에 토큰을 붙인다. 만든 때만 옛날로 적는다."""
    from itsdangerous import TimestampSigner, URLSafeTimedSerializer

    from foms.services.security.signing.signing_keys import resolve_legacy_secret, resolve_secret_key_list

    value, days = LINKS[environ["qa.option"]]
    made = int(time.time() - days * 24 * 3600)
    signer = type("PastSigner", (TimestampSigner,), {"get_timestamp": lambda _self: made})
    keys = resolve_secret_key_list("wam", "wam-short-link", legacy_secret=resolve_legacy_secret())
    environ["PATH_INFO"] = "/w/" + URLSafeTimedSerializer(keys, salt="wam-short-link", signer=signer).dumps(value)


def _queue(answer: Callable[[], Any]) -> stub.Scene:
    def scene(_environ: stub.Environ) -> Any:
        from foms.services.jobs import queue

        return mock.patch.object(queue, "get_rq_queue", answer)
    return scene


def _refuse(*_args: Any, **_kw: Any) -> None:
    raise RuntimeError("고장 낸 자리")


def _wam_broken(_environ: stub.Environ) -> Any:
    from foms.services.cs_agent import wam_functions

    return mock.patch.object(wam_functions, "handle", _refuse)


@contextlib.contextmanager
def _db_down(environ: stub.Environ) -> Iterator[None]:
    """고른 표를 고른 방법으로 다루는 SQL 만 실패하게 한다."""
    from sqlalchemy import event
    from sqlalchemy.exc import OperationalError

    import db

    verb, table = environ["qa.option"].split(".")
    wanted = re.compile(rf"\s*{verb}\b.*\b{table}\b", re.I | re.S)

    def fail(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        if wanted.match(statement):
            raise OperationalError(statement, {}, Exception("고장 낸 자리"))

    event.listen(db.engine, "before_cursor_execute", fail)
    try:
        yield
    finally:
        event.remove(db.engine, "before_cursor_execute", fail)


SCENES: dict[str, stub.Scene] = {
    "times": _fill_times, "hook": _hook, "command": _command, "link": _link, "db_down": _db_down, "wam_broken": _wam_broken,
    "broken": _body('{"entity": '), "blank": _body(""), "list": _body("[]"), "filled_list": _body("[1]"),
    "no_queue": _queue(lambda: None), "queue_broken": _queue(lambda: SimpleNamespace(enqueue=_refuse)),
}


def _is_new() -> bool:
    return "channel_inbound" in os.environ.get("FOMS_NEW_AREAS", "").split(",")


def _work(ctx: Any) -> Callable[[stub.Environ], Data]:
    """접수 한 건을 처리하고 남은 줄을 돌려주는 주소."""
    from models import ChannelInboundEventLog

    if _is_new():
        from foms.areas.channel_inbound.service.job import process_inbound_job
    else:
        from foms.services.channel_inbound import process_inbound_job

    def work(environ: stub.Environ) -> Data:
        key = json.loads(stub.read_body(environ))["key"]
        logs = ctx.db_session.query(ChannelInboundEventLog).order_by(ChannelInboundEventLog.id.desc())
        log = (logs.filter_by(dedupe_key=key) if key else logs).first()
        number = log.id if log else 9999
        ctx.db_session.remove()
        process_inbound_job(number)
        ctx.db_session.remove()
        log = ctx.db_session.get(ChannelInboundEventLog, number)
        left = {name: getattr(log, name) for name in ("id", "status", "error_reason", "parsed_result", "receipt_state")} if log else {}
        ctx.db_session.remove()
        return left

    return work


def _fix_random() -> None:
    """봉투의 nonce(12바이트)와 고객 링크의 토큰을 정해진 값으로 바꾼다. 다른 무작위 값은 그대로다."""
    from foms.services import order_share

    real, numbers = os.urandom, itertools.count(1)
    os.urandom = lambda size: b"fixture-once" if size == 12 else real(size)
    order_share.secrets = SimpleNamespace(token_urlsafe=lambda _size: f"fixture-share-{next(numbers)}")


def seed(ctx: Any) -> None:
    """직원 짝 · 주문 · 앞서 받은 접수를 심고 껍데기를 씌운다."""
    _seed_rows(ctx)
    _fix_random()
    if _is_new() and os.environ.get(NEW_GATE_ALONE):
        del ctx.flask_app.before_request_funcs["channel_webhooks"]
    shell = stub.Shell(ctx.flask_app, SCENES, stub.egress_log_of(sys.argv))
    shell.pages["/__qa__/work"] = _work(ctx)


if __name__ == "__main__":
    stub.pretend_to_be_channeltalk()
    serve(seed, logins=LOGINS)
