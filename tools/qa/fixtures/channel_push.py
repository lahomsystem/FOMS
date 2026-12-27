"""채널톡 보내기 구역(글 · 도면 · AS · 도면방 · 견적 그림 보내기, 미리 보기, 연결 상태)을 견줄 때 쓰는 준비물.

주문 번호는 `ORDERS` 의 차례 그대로 1번부터다. 주소 목록(`tools/qa/urls/channel_push_*.txt`)이 번호를 적어 쓰니 새
주문은 맨 뒤에만 더한다. 이름 · 전화 · 주소 · 열쇠 · 방 번호는 모두 지어낸 것이고, 채널톡과 저장소는 이 프로그램
안의 가짜(`channeltalk_stub.py`)가 답한다.

`?qa=` 낱말에 이 준비물이 더하는 것:
    workers.1 · workers.unknown · workers.broken   대기열 일꾼을 1대로 셈 · 못 셈 · 세다가 오류
    busy.measurement.1         그 주문의 그 종류를 다른 사람이 보내는 중(PostgreSQL 에서만 막힌다)
    long_note                  본문의 `"@긴 글"` 을 4001자짜리 글로 바꾼다
    broken                     본문을 깨진 JSON 으로 바꾼다
    as_jpeg · not_png · empty_image · big_image    견적 그림을 다른 꼴로 바꿔 보낸다
더하는 주소: `POST /__qa__/no_rooms` 는 개인 도면방을 아무도 등록하지 않은 상태로 만든다.
실행: python -m tools.qa.fixtures.channel_push --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import sys
from collections.abc import Iterator
from typing import Any
from unittest import mock

from tools.qa.before_after import PNG
from tools.qa.fixtures import channeltalk_stub as stub
from tools.qa.fixtures import serve

LOGINS = {
    "sales": {"username": "qa_sales", "role": "STAFF", "team": "SALES", "name": "홍길동"},
    "drawing": {"username": "qa_drawing", "role": "MANAGER", "team": "DRAWING", "name": "김철수"},
    "roomless": {"username": "qa_roomless", "role": "STAFF", "team": "SALES", "name": "이영희"},
    "twin": {"username": "qa_twin", "role": "STAFF", "team": "SALES", "name": "시험겸직"},
    "twin_again": {"username": "qa_twin_again", "role": "STAFF", "team": "CS", "name": "시험겸직"},
    "viewer": {"username": "qa_viewer", "role": "VIEWER", "team": None, "name": "시험보기"},
    #: 로그인하지 않은 요청을 보낼 손님. 답이 새 쿠키를 주면 로그인이 풀려서 다른 계정과 섞지 않는다.
    "guest": {"username": "qa_guest", "role": "STAFF", "team": "SALES", "name": "시험손님"},
}
#: 개인 도면방. 겸직 계정 둘은 서로 다른 방을 가리킨다.
ROOMS = {"sales": "900101", "drawing": "900102", "twin": "900103", "twin_again": "900104"}
ENV = {**stub.ENV, "CHANNEL_PUSH_ENABLED": "false", "CHANNEL_SIGNING_KEY": "fixture-signing-key"}

ADDRESS, PHONE = "서울 어딘가 1", "010-0000-0000"
TOO_LONG = "가" * 4001
Data = dict[str, Any]


def file_key(order: int, category: str, number: int) -> str:
    """첨부가 저장된 자리."""
    return f"orders/{order}/{category}/{number}.png"


def order_data(name: str, **more: Any) -> Data:
    """주문의 구조화 자료. `more` 는 맨 위 칸을 통째로 바꾼다."""
    return {"workflow": {"stage": "DRAWING"}, "parties": {"customer": {"name": name, "phone": PHONE}},
            "site": {"address_full": ADDRESS}, "items": [{"product_name": "붙박이장", "price": 1_000_000}], **more}


def full_measure() -> Data:
    """실측 글에 실리는 칸을 모두 채운 주문."""
    return order_data(
        "홍길동",
        parties={"customer": {"name": "홍길동", "phone": PHONE}, "orderer": {"name": "하우드"},
                 "manager": {"name": "홍길동", "names": ["홍길동", "김철수"]}},
        flags={"factory2": True},
        schedule={"measurement": {"date": "2026-12-20,2026-12-21", "time": "오전 10시"},
                  "construction": {"date": "2027-01-05", "time": "오후"}},
        notes={"measurement_note": "엘리베이터 없음\n주차 어려움", "construction_note": "천장 낮음", "address_note": "뒷문으로",
               "phone_note": "문자 먼저"},
        items=[{"product_name": "붙박이장", "spec_rows": [{"spec_width": "2400", "spec_depth": "600", "spec_height": "2300"},
                                                    {"spec_width": "900"}, "잘못 든 줄", {}],
                "internal": "선반 둘", "color": "흰색", "option_detail": "거울 <문>", "handle": "검정", "misc": "없음",
                "price": "1,200,000원", "extra_input": "코너장 추가\n\n서랍 셋"},
               {"product_name": "신발장", "spec": "1200*350*2300", "price": {"amount": 300_000}}, {}],
        payment={"free_input": "배송비:50000\n현장 협의\n30000\n할인 : 10,000원\n별도 5,000원\n\n", "deposit": 200_000,
                 "balance_note": "시공 뒤 입금", "cash_receipt": PHONE, "balance_confirmed": True, "balance_method": "transfer"},
        totals={"shipping_price": 1_550_000, "deposit_amount": 200_000, "final_amount": 1_350_000})


def bare_measure() -> Data:
    """옛 주문처럼 글로 적은 특이사항과 빈 칸뿐인 주문."""
    return {"notes": "글로만 적은 특이사항", "flags": {"factory2": "yes"}, "items": [],
            "schedule": {"construction": {"date": "미정"}}}


def record(number: int, kind: str, text: str, day: int, **more: Any) -> Data:
    """AS 기록 한 줄."""
    return {"id": f"log-{number}", "type": kind, "text": text, "ts": f"2026-12-{day:02}T01:00:00+00:00", "by": "홍길동", **more}


def cycles(*opened: str, **last: Any) -> Data:
    """AS 건 목록. 마지막 것이 지금 건이다."""
    rows = [{"cycle_id": f"asc_{n}", "opened_at": when, "status": "RECEIVED"} for n, when in enumerate(opened, 1)]
    rows[-1].update(last)
    return {"current_cycle_id": rows[-1]["cycle_id"], "cycles": rows}


def second_round() -> Data:
    """첫 방문에서 풀지 못해 2차가 열린 AS. 지금 회차의 기록만 글에 실린다."""
    log = [record(1, "reception", "<p>문이 <b>안</b> 닫혀요</p><p>아래쪽</p>", 1, cycle_id="asc_1"),
           record(2, "memo", "지난 회차 메모", 2, round=1), record(3, "verdict", "", 3, round=1, verdict="unresolved"),
           record(4, "plan", "<p>경첩 교체</p>", 4, round=2), record(5, "call", "손님과 통화\n오후가 좋다고 하심", 5, round=2),
           record(6, "material", "경첩 " * 90, 5, round=2), record(7, "memo", "지운 글", 6, round=2, deleted=True),
           record(8, "memo", "옛 글", 6, round=2, legacy=True), record(9, "system", "자동 기록", 6, round=2),
           record(10, "memo", "", 7, round=2), "잘못 든 줄"]
    return order_data("홍길동", as_lifecycle=cycles("2026-12-01T00:00:00+00:00"), schedule={"construction": {"date": "2026-11-20"}},
                      shipment={"as_content": "접수 때 글", "as_log": log, "construction_workers": ["김철수", {"name": "이영희"}, "김철수", ""],
                                "as_billing": {"type": "paid", "amount": 50_000}})


def many_records() -> Data:
    """기록이 열 줄을 넘고 글자도 상한을 넘는 AS. 오래된 것부터 빠진다."""
    log = [record(1, "reception", "서랍이 빠져요", 1, cycle_id="asc_1"),
           *(record(n, "memo", f"{n}번째 기록 " + "나" * 150, n) for n in range(2, 16))]
    return order_data("김철수", as_lifecycle=cycles("2026-12-01T00:00:00+00:00"),
                      shipment={"as_log": log, "construction_workers": "김철수\n이영희", "as_billing": {"type": "paid"}})


def sent(day: int, **more: Any) -> Data:
    """이미 보낸 기록."""
    return {"pushed": True, "message_id": f"msg-old-{day}", "sent_at": f"2026-12-{day:02}T03:00:00+00:00", "is_modified": False, **more}


def new_case(history: Data, *opened: str, **last: Any) -> Data:
    """AS 건이 여럿이고 앞서 보낸 기록이 있는 주문."""
    current = f"asc_{len(opened)}"
    log = [record(1, "reception", "새로 접수한 내용", 11, cycle_id=current)]
    return order_data("이영희", as_lifecycle=cycles(*opened, **last), channeltalk_push_as=history, shipment={"as_log": log})


def drawings(order: int, count: int) -> list[Data]:
    """도면팀이 전달한 지금 도면."""
    return [{"key": file_key(order, "drawing", n), "filename": f"도면{n}.png"} for n in range(count, 0, -1)]


def as_round(number: int, status: str, files: int, memo: str = "") -> Data:
    """AS 도면 한 차수."""
    return {"round_id": f"asd_{number:012}", "no": number, "status": status, "memo": memo, "source": "AS_REQUEST",
            "files": [{"key": f"orders/as/{number}/{n}.png", "filename": f"AS도면{n}.png"} for n in range(1, files + 1)]}


def as_drawing(*rounds: Data, now: int | None = None) -> Data:
    """AS 도면 차수를 단 주문."""
    current = f"asd_{now:012}" if now else None
    return order_data("홍길동", as_drawing={"rounds": list(rounds), "current_round_id": current})


def _several(name: str, *names: str) -> Data:
    return order_data(name, parties={"customer": {"name": name}, "manager": {"name": names[0], "names": list(names)}},
                      drawing_current_files=[])


#: 주문 번호 차례. (구조화 자료, 표의 칸, {첨부 분류: 장수})
ORDERS: tuple[tuple[Data, Data, dict[str, int]], ...] = (
    (full_measure(), {}, {"measurement": 3}),  # 1 다 채운 실측
    (bare_measure(), {}, {}),  # 2 첨부 없는 옛 주문
    (order_data("홍길동", drawing_current_files=drawings(3, 2), drawing_transfer_history=[
        {"action": "TRANSFER", "files": [{"key": file} for file in ("orders/3/drawing/3.png",)]}]), {}, {"drawing": 24}),  # 3 발주
    (second_round(), {}, {"as": 5}),  # 4 AS 2차
    (many_records(), {}, {"as": 23}),  # 5 기록 · 첨부가 많은 AS
    (order_data("이영희", shipment={"as_content": "  "}), {}, {}),  # 6 접수 내용이 없는 AS
    (order_data("이영희", shipment={"as_content": TOO_LONG}), {}, {}),  # 7 너무 긴 AS
    (new_case(sent(5, as_cycle_id="asc_1", max_attachment_id=56), "2026-12-01T00:00:00+00:00", "2026-12-10T00:00:00+00:00"),
     {}, {"as": 2}),  # 8 둘째 AS 건의 첫 보내기. 첨부 56 · 57번 가운데 56번은 이미 보냄
    (new_case(sent(5), "2026-12-01T00:00:00+00:00", "2026-12-10T00:00:00+00:00"), {}, {}),  # 9 건 번호가 없는 옛 기록
    (new_case(sent(12, as_cycle_id="asc_9"), "2026-12-01T00:00:00+00:00", "2026-12-10T00:00:00+00:00"), {}, {}),  # 10 빠진 건에서 보냄
    (new_case(sent(5, attachment_ids=[58, 1]), "2026-12-10T00:00:00+00:00", origin="LEGACY_BRIDGE"),
     {}, {"as": 2}),  # 11 끌어올린 옛 건. 첨부 58 · 59번 가운데 58번은 이미 보냄
    (order_data("홍길동", drawing_current_files=[*drawings(12, 2), *drawings(12, 1), "잘못 든 줄", {"key": ""}]),
     {"manager_name": "홍길동"}, {"drawing": 3}),  # 12 도면방 · 담당자 한 명
    (order_data("홍길동", drawing_current_files=drawings(13, 1)), {"manager_name": ""}, {"drawing": 1}),  # 13 담당자 없음
    (order_data("홍길동", drawing_current_files=drawings(14, 1)), {"manager_name": "없는사람"}, {"drawing": 1}),  # 14 계정 없음
    (order_data("홍길동", drawing_current_files=drawings(15, 1)), {"manager_name": "이영희"}, {"drawing": 1}),  # 15 방 없음
    (order_data("홍길동", drawing_current_files=drawings(16, 1)), {"manager_name": "시험겸직"}, {"drawing": 1}),  # 16 방이 둘
    ({**_several("홍길동", "홍길동", "김철수"), "drawing_current_files": drawings(17, 22)},
     {"manager_name": "홍길동"}, {"drawing": 22}),  # 17 담당자 둘 · 도면 22장
    (order_data("홍길동", drawing_current_files=drawings(18, 1)),
     {"manager_name": "홍길동(1번) / 이영희, 시험겸직"}, {"drawing": 1}),  # 18 일부만 방이 있음
    (order_data("홍길동", drawing_current_files=drawings(19, 1)),
     {"manager_name": "이영희, 없는사람"}, {"drawing": 1}),  # 19 아무도 방이 없음
    (order_data("홍길동"), {"manager_name": "홍길동"}, {"drawing": 1}),  # 20 전달한 도면이 없음
    (order_data("홍길동", drawing_current_files=[{"key": "orders/gone.png"}]), {"manager_name": "홍길동"}, {"drawing": 1}),  # 21 첨부 줄이 없음
    (order_data("", drawing_current_files=drawings(22, 1)),
     {"manager_name": "홍길동", "customer_name": " "}, {"drawing": 1}),  # 22 고객 이름이 빈 주문
    (as_drawing(as_round(1, "CONFIRMED", 1), as_round(2, "CANCELLED", 1), as_round(3, "TRANSFERRED", 22, "문짝만 다시"), now=3),
     {"manager_name": "홍길동"}, {}),  # 23 보낸 AS 도면
    (as_drawing(as_round(1, "CONFIRMED", 2), as_round(2, "WAITING", 0), now=2), {"manager_name": "홍길동"}, {}),  # 24 앞 차수로 보냄
    (as_drawing(as_round(1, "WAITING", 0), now=1), {"manager_name": "홍길동"}, {}),  # 25 AS 도면이 아직 없음
    (order_data("홍길동"), {"deleted_at": "2026-12-01 10:00:00", "status": "DELETED"}, {}),  # 26 지운 주문
    (order_data("홍길동", channeltalk_push=sent(1, is_modified=True, change_log=[
        {"at": f"2026-12-01T{n:02}:00:00+00:00", "by": "홍길동", "note": f"{n}번째 수정", "message_id": f"m{n}"} for n in range(20)])),
     {}, {}),  # 27 스무 번 고쳐 보낸 주문
    (order_data("홍길동", payments={"free_input": "옛 칸 70000"}, payment={"deposit": "100,000"}, notes=None),
     {"is_regional": True, "construction_type": "협력사 시공", "shipping_scheduled_date": "2026-12-28"}, {}),  # 28 지방 주문
    (order_data("홍길동", items=[{"product_name": "긴 글", "misc": TOO_LONG}]), {}, {}),  # 29 너무 긴 실측 글
    (order_data("홍길동"), {}, {}),  # 30 견적 그림
    (order_data("홍길동"), {}, {"measurement": 21}),  # 31 한도를 넘는 실측 첨부
    (order_data("홍길동", shipment={"as_content": "옛 접수 글", "as_log": "잘못 든 기록"}), {}, {"as": 45}),  # 32 첨부 45장인 옛 AS
    (order_data("홍길동"), {}, {}),  # 33 채널톡이 이상하게 답할 때
    (order_data("홍길동", drawing_current_files=drawings(34, 1)), {"manager_name": "김철수(라운즈)"}, {"drawing": 1}),  # 34 이름 뒤 메모
)


def _attachments(order: int, category: str, count: int) -> Iterator[Data]:
    """첨부 줄. 차례가 뒤섞인 것 · 그림이 아닌 것 · 작은 그림이 있는 것 · 협력사 초안이 섞여 있다."""
    kinds = {2: ("현장.mp4", "video"), 3: ("견적.pdf", "file")}
    for number in range(1, count + 1):
        filename, file_type = kinds.get(number, (f"사진 {number}.png", "image")) if category != "drawing" else (f"도면{number}.png", "image")
        key = file_key(order, category, number)
        row: Data = {"order_id": order, "filename": filename, "file_type": file_type, "category": category, "storage_key": key}
        if number == 1:
            row["thumbnail_key"] = key.replace(".png", "_thumb.png")
        if category == "drawing" and number == 4:
            row["storage_key"] = f"orders/{order}/partner_draft/{number}.png"
        if category == "as" and number > 2:
            row.update(sort_order=100 - number, as_log_id={3: "log-4", 4: "log-5", 5: "log-2"}.get(number))
        yield row


def _deliveries(now: datetime.datetime) -> Iterator[Data]:
    """보낸 기록 표. 새로 적는 코드는 없지만 화면은 옛 줄을 센다."""
    states = ("sent", "sent", "ignored_duplicate", "pending", "queue_enqueue_failed", "queue_unavailable", "api_failed")
    for number, state in enumerate(states, 1):
        yield {"event_key": f"event-{number}", "source_type": "order", "source_id": number, "target_type": "group",
               "target_id": "900001", "status": state, "retry_count": number % 3, "created_at": now - datetime.timedelta(hours=number * 5),
               "last_error": "시간 초과" if state == "api_failed" else None, "parent_delivery_id": 1 if number == 2 else None}


def _seed_rows(ctx: Any) -> None:
    from models import ChannelDeliveryLog, ChannelInboundEventLog, Order, OrderAttachment

    db, now = ctx.db_session, datetime.datetime.now()
    for label, room in ROOMS.items():
        ctx.users[label].channel_drawing_group_id = room
    for number, (data, columns, files) in enumerate(ORDERS, 1):
        db.add(Order(**{"id": number, "received_date": "2026-12-01", "customer_name": "홍길동", "phone": PHONE, "address": ADDRESS,
                        "product": "붙박이장", "status": "DRAWING", "manager_name": "홍길동", "is_erp_order": True,
                        "structured_data": data, **columns}))
        db.flush()
        db.add_all(OrderAttachment(**row) for category, count in files.items() for row in _attachments(number, category, count))
        db.flush()
    for row in _deliveries(now):
        db.add(ChannelDeliveryLog(**row))
        db.flush()
    for number, state in enumerate(("completed", "parsed_and_enqueued", "received"), 1):
        db.add(ChannelInboundEventLog(dedupe_key=f"event-{number}", payload_hash=str(number) * 64, status=state,
                                      received_at=now - datetime.timedelta(hours=number)))
    db.commit()


def _workers(environ: stub.Environ) -> Any:
    """대기열 일꾼 수를 정한다. 옛 코드는 함수를 제 모듈로 가져다 써서 두 자리를 함께 바꾼다."""
    from foms.api.channel import channel_integration
    from foms.services.jobs import queue

    def status() -> Data:
        if environ["qa.option"] == "broken":
            raise RuntimeError("대기열을 세지 못함")
        known = environ["qa.option"].isdigit()
        return {"state": "ready", "worker_count": int(environ["qa.option"]) if known else 0, "worker_count_known": known}

    @contextlib.contextmanager
    def both() -> Iterator[None]:
        with mock.patch.object(queue, "get_rq_runtime_status", status), mock.patch.object(channel_integration, "get_rq_runtime_status", status):
            yield

    return both()


@contextlib.contextmanager
def _busy(environ: stub.Environ) -> Iterator[None]:
    """다른 연결이 그 주문 · 그 종류의 자리를 먼저 잡고 있게 한다."""
    from sqlalchemy import text

    import db

    kind, order = environ["qa.option"].split(".")
    place = {"o": int(order), "k": int.from_bytes(hashlib.blake2s(kind.encode(), digest_size=4).digest(), "big", signed=True)}
    with db.engine.connect() as other:
        other.execute(text("select pg_advisory_xact_lock(:o, :k)"), place)
        yield
        other.rollback()


def _swap(old: bytes, new: bytes) -> stub.Scene:
    """요청 본문의 한 곳을 바꾼다."""
    def scene(environ: stub.Environ) -> None:
        stub.write_body(environ, stub.read_body(environ).replace(old, new))
    return scene


SCENES: dict[str, stub.Scene] = {
    "workers": _workers, "busy": _busy,
    "long_note": _swap("@긴 글".encode(), TOO_LONG.encode()), "broken": _swap(b"}", b""),
    "as_jpeg": _swap(b"image/png", b"image/jpeg"), "not_png": _swap(PNG[:4], b"JUNK"), "empty_image": _swap(PNG, b""),
    "big_image": _swap(PNG, PNG + b"0" * (15 * 1024 * 1024)),
}


def seed(ctx: Any) -> None:
    """주문과 보낸 기록을 심고 껍데기를 씌운다."""
    from models import User

    _seed_rows(ctx)
    stub.number_uploads()
    shell = stub.Shell(ctx.flask_app, SCENES, stub.egress_log_of(sys.argv))

    def no_rooms(_environ: stub.Environ) -> Data:
        changed = ctx.db_session.query(User).update({"channel_drawing_group_id": None})
        ctx.db_session.commit()
        ctx.db_session.remove()
        return {"방을 지운 계정": changed}

    shell.pages["/__qa__/no_rooms"] = no_rooms


if __name__ == "__main__":
    stub.pretend_to_be_channeltalk()
    serve(seed, logins=LOGINS)
