"""도면 상세 화면을 견줄 때 쓰는 지어낸 주문들."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from db import db_session
from models import Order
from tests.areas.drawing_workbench.board_sides import attach
from tests.areas.drawing_workbench.drawer_world import as_round, cancel, factory, order, remake, revision, text_at

Document = dict[str, Any]


def file(number: int, name: str, **more: Any) -> Document:
    """이 주문 폴더에 있는 도면 한 장."""
    return {"key": f"orders/{number}/drawing/{name}", "filename": name, "sheet_id": f"s-{name[0]}", **more}


def sent(by: Any, sec: float, files: list[Any] | None, **more: Any) -> Document:
    """도면을 전달한 기록."""
    return {"action": "TRANSFER", "transferred_at": text_at(sec), "by_user_id": by.id, "by_user_name": by.name, "files": files, **more}


def changed(sec: float, *changes: Document, **more: Any) -> Document:
    """주문이 바뀐 기록."""
    return {"action": "ERP_ORDER_CHANGED", "at": text_at(sec), "note": "주문이 바뀜", "changes": list(changes), **more}


COLOR = {"path": "items.0.color", "label": "항목1 색상", "from": "흰색", "to": "검정"}
SIZE = {"path": "items.0.spec", "label": "항목1 규격", "from": "1170", "to": "1165"}
PLACE = {"path": "site.address", "label": "주소", "from": "옛 주소", "to": "새 주소"}
ADDED = {"path": "items.1", "label": "항목2 추가", "from": "", "to": "신발장"}
FIRST_FILL = {"path": "items.0.color", "label": "항목1 색상", "from": "", "to": "흰색"}


def make(build: Callable[[int], Document], holder: Any = None, *, stage: str = "DRAWING", due_in: int | None = 5,
         columns: Document | None = None) -> int:
    """주문을 만들고, 번호를 넣어 만든 칸을 문서에 더한다."""
    number = order(due_in, holder, stage=stage)
    row = db_session.get(Order, number)
    row.structured_data = {**row.structured_data, "parties": {"customer": {"name": "CLAUDE-TEST-상세"}},
                           "items": [{"product_name": "붙박이장"}, {"product_name": "신발장"}], **build(number)}
    for name, value in {"customer_name": "CLAUDE-TEST-상세", **(columns or {})}.items():
        setattr(row, name, value)
    db_session.commit()
    return number


def full(staff: Any, status: str = "TRANSFERRED") -> Callable[[int], Document]:
    """기록이 종류마다 하나씩 있는 주문의 문서."""
    me, other, sales = staff.me, staff.other, staff.sales

    def build(number: int) -> Document:
        old, one, two = file(number, "0옛것.png"), file(number, "1장롱.png"), file(number, "2신발장.pdf")
        far = {"key": "orders/999999/drawing/3남의것.png", "filename": "3남의것.png"}
        photo = {"key": f"orders/{number}/drawing_gateway/a.png", "filename": "a.png"}
        asked = revision(sales, 40, target_drawing_numbers=[1], target_drawing_keys=[old["key"]], files=[photo, far])
        return {
            "drawing_status": status, "drawing_current_files": [one, two, far, "꼴이 다른 줄", {"filename": "이름만.jpg"}],
            "drawing_wizard": {"sheets": [{"id": "s-1"}, {"id": "s-2"}], "pending": {
                "s-2": {"key": f"orders/{number}/drawing/p.png", "sheet_name": "둘째"}, "s-9": {"key": "지운 시트.png"}}},
            "drawing_factory": {"sheets": {"s-2": 2}},
            "drawing_transfer_history": [
                changed(1, ADDED), changed(2, FIRST_FILL),
                sent(me, 10, [old, two], note="첫 전달", target_drawing_numbers=["1", "글자", 0, 2]),
                changed(20, COLOR, SIZE, acked=True, acked_by_name=" 홍길동 ", acked_at=text_at(25)),
                asked, "꼴이 다른 줄",
                revision(sales, 41, target_drawing_numbers=[], target_drawing_number="2", source="customer", received_via="kakao"),
                revision(other, 42, review_check={"checked": True, "checked_by_name": "김철수", "checked_at": text_at(43)}),
                revision(sales, 44, by_user_id="이상한 번호", by_user_name=None, review_check="글자", target_drawing_number=1),
                cancel(sales, 45, asked), {"action": "CANCEL_TRANSFER", "at": text_at(46), "by_user_id": me.id},
                {"action": "REMOVE", "at": text_at(47)}, {"action": "처음 보는 일"}, {}, {"action": "confirm_receipt", "at": "읽을 수 없는 때"},
                sent(other, 60, [one, "글자", two], previous_current_files=[old, two], replace_target_keys=[two["key"]],
                     replace_target_number=2),
                changed(70, COLOR), changed(71, ADDED, SIZE, PLACE, "글자"), changed(72, FIRST_FILL),
            ],
        }

    return build


def scenes(staff: Any) -> dict[str, tuple[Callable[[int], Document], dict[str, Any]]]:
    """이름 → (문서를 만드는 함수, 주문을 만드는 값)."""
    me, sales = staff.me, staff.sales
    final = {"drawing_status": "CONFIRMED"}
    ask = {"drawing_fix": {"requests": [factory("r1", staff.maker, 10), factory("r2", staff.maker, 20, state="done")]}}
    two_days = [{"product_name": "붙박이장", "uid": "u1", "construction_date": "2026-03-20"},
                {"product_name": "신발장", "uid": "u2", "construction_date": "2026-03-25"}]
    return {
        "가득": (full(staff), {"holder": me}),
        "가득 · 수정 요청": (full(staff, "RETURNED"), {"holder": me}),
        "가득 · 확정": (full(staff, "CONFIRMED"), {"holder": me, "stage": "PRODUCTION"}),
        "도면 한 장": (lambda n: {"drawing_status": "TRANSFERRED", "drawing_current_files": [file(n, "1장롱.png")],
                              "drawing_transfer_history": [sent(me, 1, [file(n, "1장롱.png")])]}, {"holder": me}),
        "요청이 더 나중": (lambda n: {"drawing_status": "RETURNED", "drawing_current_files": [file(n, "1장롱.png"), file(n, "2신발장.png")],
                                "drawing_transfer_history": [sent(me, 1, [file(n, "1장롱.png")], by_user_id="글자"),
                                                             revision(sales, 5, target_drawing_numbers=[2], target_drawing_number=2)]}, {"holder": me}),
        "번호가 글자": (lambda n: {"drawing_status": "TRANSFERRED", "drawing_current_files": [file(n, "1장롱.png"), {"filename": "이름만.jpg"}],
                              "drawing_transfer_history": [
                                  revision(staff.maker, 1, source="customer", received_via="kakao"), revision(sales, 2, by_user_id=str(sales.id)),
                                  revision(staff.other, 3, target_drawing_numbers=[]), sent(me, 9, [file(n, "1장롱.png"), {"filename": "이름만.jpg"}])]}, {"holder": me, "columns": {"manager_name": ""}}),
        "파일 없는 전달": (lambda n: {"drawing_status": "TRANSFERRED", "drawing_current_files": [file(n, "1장롱.png")],
                               "drawing_transfer_history": [revision(sales, 1), sent(me, 9, None)]}, {"holder": me, "columns": {"manager_name": "이영희"}}),
        "바뀐 것을 모두 봄": (lambda n: {"drawing_transfer_history": [sent(me, 1, []), changed(2, COLOR, acked=True, acked_by_name="김철수"),
                                                             changed(3, SIZE, acked=True)], "drawing": {"order_change_pending": True}}, {"holder": me}),
        "전달 기록이 없음": (lambda n: {"drawing_status": "TRANSFERRED", "drawing_current_files": [file(n, "1장롱.png")]}, {"holder": me}),
        "공장 요청": (lambda n: {"drawing_status": "RETURNED", "drawing_current_files": [file(n, "1장롱.png")], **ask}, {"holder": me, "stage": "PRODUCTION"}),
        "공장과 영업 요청": (lambda n: {"drawing_status": "RETURNED", "drawing_current_files": [file(n, "1장롱.png")], **ask,
                                 "drawing_transfer_history": [revision(sales, 1), revision(sales, 2, review_check={"checked": True})]}, {"holder": me}),
        "다른 시트를 기다림": (lambda n: {**final, "drawing_current_files": [file(n, "1장롱.png")], "drawing_wizard": {
            "sheets": [{"id": "s-1"}, {"id": "s-2"}], "pending": {"s-2": {"key": "p.png"}}}}, {"holder": me, "stage": "PRODUCTION"}),
        **{f"다른 시트를 기다림 · {status} · {stage}": (lambda n, status=status: {
            "drawing_status": status, "drawing_current_files": [file(n, "1장롱.png")], "drawing_wizard": {
                "sheets": [{"id": "s-1"}, {"id": "s-2"}], "pending": {"s-2": {"key": "p.png"}}}}, {"holder": me, "stage": stage})
           for status, stage in (("RETURNED", "PRODUCTION"), ("TRANSFERRED", "PRODUCTION"), ("CONFIRMED", "CONFIRM"))},
        "펜으로 저장하기 전 대기 도면": (lambda n: {**final, "drawing_current_files": [
            {**file(n, "20261227_233807_a_drawing1_final_pen.png"), "sheet_id": "s-1"}, file(n, "2신발장.png")], "drawing_wizard": {
                "sheets": [{"id": "s-1"}, {"id": "s-2"}], "pending": {
                    sheet: {"key": f"orders/{n}/drawing_wizard/exports/20261223_053941_{sheet}.png"} for sheet in ("s-1", "s-2")}}},
            {"holder": me, "stage": "CONFIRM"}),
        "시공 대기": (lambda n: {**final, "drawing_current_files": [file(n, "1장롱.png"), file(n, "2신발장.png")]}, {"holder": me, "stage": "CONSTRUCTION"}),
        "날이 갈림": (lambda n: {**final, "items": two_days, "drawing_current_files": [file(n, "1장롱.png", item_uids=["u1"])]}, {"holder": me, "stage": "PRODUCTION"}),
        "취소한 제품": (lambda n: {"items": [{"product_name": " 붙박이장 ", "cancelled": True, "status": "CANCELLED"}, {"product_name": ""}, {"product_name": "신발장"}]}, {}),
        "AS": (lambda n: {**final, "as_drawing_status": "WAITING", "as_drawing": {"current_round_id": "a1", "rounds": [as_round("a1", "WAITING", sales, 20)]}},
               {"stage": "COMPLETED", "columns": {"as_axis_status": "OPEN"}}),
        "재시공": (lambda n: {**final, "remake": remake("RECEIVED"), "drawing_current_files": [file(n, "1장롱.png")]}, {"holder": me, "stage": "COMPLETED"}),
        "아무것도 없음": (lambda n: {"parties": None, "items": None}, {"due_in": None}),
        "담당이 여럿": (lambda n: {"assignments": {"drawing_assignee_user_ids": [me.id, 999999, staff.other.id]},
                             "parties": {"customer": {"name": ""}, "manager": {"name": "이영희"}}}, {}),
    }


def made(staff: Any, name: str) -> int:
    """이름에 맞는 주문 하나. 사진과 따로 올라온 도면 파일도 붙인다."""
    build, how = scenes(staff)[name]
    number = make(build, **how)
    for extra, more in (("m1.png", {"category": "measurement"}), ("m2.png", {"category": "photo", "item_index": 0}),
                        ("m3.png", {"category": "measure_photo", "item_index": 7}), ("따로.png", {"category": "drawing"}),
                        ("m4.png", {"category": "measurement", "item_index": -1})):
        attach(number, f"orders/{number}/drawing/{extra}", **more)
    return number
