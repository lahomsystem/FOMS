"""AS 목록 시험이 함께 쓰는 주문 묶음과, 나간 SQL 을 모으는 도구."""

from __future__ import annotations

import datetime
from collections.abc import Callable
from typing import Any

from sqlalchemy import event

from models import Order, OrderAttachment, OrderScheduleDate

TODAY = datetime.date(2026, 12, 15)
CREATED = datetime.datetime(2026, 12, 1, 9, 0)
RECEIVED = [{"to": "RECEIVED"}]
COMPLETED = [{"to": "RECEIVED"}, {"to": "COMPLETED"}]
#: 기준 주문. 배정과 일정이 이 주문들을 가리킨다.
REFS = {
    "기준": {"scheduled_date": "2026-12-20"},
    "이름 빈 기준": {"customer_name": ""},
    "지운 기준": {"deleted_at": CREATED},
    "상태만 지움": {"status": "DELETED"},
    "실측일 없는 기준": {},
}
REF_DAYS = {
    "기준": ["2026-12-22", "2026-12-20", "2026-12-21", " "],
    "이름 빈 기준": ["2026-12-20"],
    "지운 기준": ["2026-12-20"],
    "상태만 지움": ["2026-12-20"],
}


def _cycles(*transitions: list, done_by: str = "") -> dict:
    cycles = [
        {"cycle_id": f"c{no}", "transitions": steps, "received_date": "2026-12-01"}
        for no, steps in enumerate(transitions, 1)
    ]
    if done_by:
        cycles[-1] |= {"completed_date": "2026-12-10", "installer_done_log_id": done_by}
    return {"current_cycle_id": cycles[-1]["cycle_id"], "cycles": cycles}


def _entry(name: str, kind: str, **more: Any) -> dict:
    return {"id": name, "type": kind, "ts": "2026-12-03T09:00:00", "text": f"글 {name}", "by": "홍길동", **more}


def _shipment(**values: Any) -> dict:
    return {"sd": {"shipment": values}}


def _visit(day: Any, **values: Any) -> dict:
    return {"sd": {"schedule": {"as_visit": {"date": day, **values}}}}


def _delivery(ref: Any, **values: Any) -> dict:
    link = {"ref_order_id": ref, "ref_date": "2026-12-20", "ref_manager": "이영희", "status": "assigned", **values}
    return _shipment(sales_delivery=True, sales_delivery_link=link)


UNRESOLVED = _entry("v", "verdict", verdict="unresolved", cycle_id="c1")
STALE_VISIT = {
    "shipment": {"as_log": [UNRESOLVED]},
    "schedule": {"as_visit": {"date": "2026-12-02"}},
    "as_lifecycle": _cycles(RECEIVED),
}
#: 목록 줄. ``sd`` 말고는 주문 칸 값이다.
ROWS: dict[str, dict] = {
    "문서 없음": {"sd": None},
    "글자로 저장된 문서": {"sd": '{"shipment": {"as_pending": true, "as_content": "<b>문</b> 처짐"}}'},
    "못 읽는 글자 문서": {"sd": "{깨짐"},
    "비용 유상 확정": _shipment(as_billing={"type": "paid", "confirmed": True, "amount": 30000}),
    "비용 유상 미확정": _shipment(as_billing={"type": "paid"}),
    "비용 종류 없음": _shipment(as_billing={"confirmed": True}),
    "비용이 글자": _shipment(as_billing="paid"),
    "비용 미정": _shipment(as_billing={"type": "undecided"}),
    "비용 종류가 숫자": _shipment(as_billing={"type": 7}),
    "미결": _shipment(as_pending=True, as_blueprint=True),
    "참이 아닌 표시": _shipment(as_pending="true", as_blueprint=1, sales_delivery="true"),
    "시공자 목록": _shipment(construction_workers=["홍길동", {"name": "김철수"}, {"text": "이영희"}, " 홍길동 ", None]),
    "시공자 글자": _shipment(construction_workers="홍길동, 김철수\n이영희,,홍길동", main_installers=["이영희"]),
    "AS 내용 둘과 기록": _shipment(
        as_content="<b>문</b> 처짐<script>x</script>", as_content_2="<i>비고</i> 글",
        as_log=[_entry("a", "reception"), _entry("b", "plan")]),
    "AS 내용 둘만": _shipment(as_content="<b>문</b> 처짐", as_content_2="<i>비고</i> 글<script>x</script>"),
    "기사님이 끝낸 건": {
        "sd": {"shipment": {"as_log": [_entry("d", "completion", by=" 김철수 ")]},
               "as_lifecycle": _cycles(COMPLETED, done_by="d")},
        "status": "AS_COMPLETED", "as_axis_status": "COMPLETED", "as_completed_date": "2026-12-10"},
    "재접수": {"sd": {"as_lifecycle": _cycles(COMPLETED, RECEIVED), "workflow": {"stage": "CS"}}},
    "미결 뒤 옛 방문일": {"sd": STALE_VISIT},
    "방문일 지남": _visit("2026-12-10", time=" 10:00 ", availability={"days": "주말", "note": "전화 먼저"}),
    "방문일 앞": _visit("2027-01-03", availability={}),
    "방문일 못 읽음": _visit("다음 주", availability="주말"),
    "방문 칸이 빔": {"sd": {"schedule": {"as_visit": None}}},
    "접수 오늘": {"as_received_date": "2026-12-15"},
    "접수 다른 해": {"as_received_date": "2025-12-03", "as_completed_date": "2025-12-05"},
    "접수 하나": {"sd": {"as_lifecycle": _cycles(RECEIVED)}},
    "배정": _delivery("기준"),
    "배정 이름 빈 기준": _delivery("이름 빈 기준", ref_manager=None),
    "배정 어긋남": _delivery("기준", ref_date="2026-12-19"),
    "배정 어긋남 확인함": _delivery("기준", ref_date="2026-12-19", ack_ref_date="2026-12-20"),
    "배정 되돌아옴": _delivery("기준", ack_ref_date="2026-12-23"),
    "배정 지운 기준": _delivery("지운 기준"),
    "배정 상태만 지움": _delivery("상태만 지움"),
    "배정 실측일 없음": _delivery("실측일 없는 기준"),
    "배정 없는 번호": _delivery(987654),
    "배정 글자 번호": _delivery("글자"),
    "전달 끝": _delivery("기준", status="delivered", delivered_by="홍길동", delivered_at="2026-12-11T10:00:00"),
    "전달 끝 어긋남": _delivery("기준", ref_date="2026-12-19", status="delivered"),
    "택배": _shipment(sales_delivery=True, sales_delivery_method="parcel"),
    "배정 전": _shipment(sales_delivery=True),
    "이은 일정 어긋남": _visit("2026-12-18", schedule_link={"ref_order_id": "기준", "ref_date": "2026-12-18"}),
}
#: 주문 이름 → (파일 이름, 종류, 원본 키, 작은 그림 키, 갈래, 올린 날).
FILES: dict[str, list[tuple]] = {
    "비용 유상 확정": [
        ("문서.pdf", "document", "as/a.pdf", None, "as", 1), ("빈 키.jpg", "image", " ", "", "as", 2),
        ("앞.jpg", "file", "as/b.jpg", None, "as", 3), ("뒤.jpg", "image", "as/c.jpg", "as/c_t.jpg", "as", 4)],
    "비용 유상 미확정": [("영상.mp4", "video", "as/d.mp4", "as/d_t.jpg", "as", 1)],
    "미결": [("도면.jpg", "image", "as/e.jpg", None, "drawing", 1)],
    "비용 미정": [("문서.pdf", "document", "as/i.pdf", None, "as", 1)],
    "기사님이 끝낸 건": [
        ("", "IMAGE", "as/f.heic", "as/f_t.jpg", "as", 9), ("당일.png", "", "as/g.png", None, "as", 10),
        ("다음 날.png", "image", "as/h", None, "as", 11)],
}


def _point_refs(value: Any, ref_ids: dict[str, int]) -> Any:
    """배정과 일정이 가리키는 기준 이름을 진짜 주문 번호로 바꾼 새 문서."""
    if not isinstance(value, dict):
        return value
    return {key: ref_ids.get(inner, inner) if key == "ref_order_id" else _point_refs(inner, ref_ids)
            for key, inner in value.items()}


def _order(name: str, values: dict) -> Order:
    basic = {
        "received_date": "2026-12-01", "customer_name": name, "phone": "010-0000-0000", "address": "서울",
        "product": "붙박이장", "status": "AS_RECEIVED", "is_erp_order": True, "as_axis_status": "RECEIVED",
        "as_received_date": "2026-12-01",
    }
    return Order(**{**basic, **values})


def seed_orders(db: Any, *, copies: int = 1) -> dict[str, int]:
    """기준 주문과 목록 줄, 사진을 넣는다. ``copies`` 는 같은 줄을 몇 벌 넣을지다.

    Returns:
        줄 이름마다 주문 번호. 둘째 벌부터는 이름 뒤에 번호가 붙는다.
    """
    refs = {name: _order(name, {"as_axis_status": None, "status": "RECEIVED", **more}) for name, more in REFS.items()}
    db.add_all(refs.values())
    db.flush()
    ref_ids = {name: order.id for name, order in refs.items()}
    for name, days in REF_DAYS.items():
        db.add_all(OrderScheduleDate(order_id=ref_ids[name], kind="measurement", date=day, source="beta_schedule")
                   for day in days)
        db.add(OrderScheduleDate(order_id=ref_ids[name], kind="construction", date="2026-01-01", source="beta_schedule"))
    made: dict[str, int] = {}
    for copy_no in range(copies):
        for name, values in ROWS.items():
            columns = {key: value for key, value in values.items() if key != "sd"}
            order = _order(name, {**columns, "structured_data": _point_refs(values.get("sd", {}), ref_ids)})
            db.add(order)
            db.flush()
            made[f"{name} {copy_no}" if copy_no else name] = order.id
            db.add_all(
                OrderAttachment(order_id=order.id, filename=file_name, file_type=kind, storage_key=key,
                                thumbnail_key=thumb, category=group, created_at=datetime.datetime(2026, 12, day, 9))
                for file_name, kind, key, thumb, group, day in FILES.get(name, []))
    db.flush()
    return made


def sql_of(bind: Any, call: Callable[[], Any]) -> tuple[Any, list[tuple[str, Any]]]:
    """``call()`` 의 답과 그동안 나간 SQL 글 · 넣은 값을 차례대로 돌려준다."""
    sent: list[tuple[str, Any]] = []

    def note(_conn: Any, _cursor: Any, statement: str, parameters: Any, _context: Any, _many: bool) -> None:
        sent.append((statement, parameters))

    event.listen(bind, "before_cursor_execute", note)
    try:
        return call(), sent
    finally:
        event.remove(bind, "before_cursor_execute", note)
