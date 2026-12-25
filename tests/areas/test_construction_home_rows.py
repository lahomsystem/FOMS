"""시공 화면의 줄 · 미리 보기 · 목록 조회가 옛 코드와 새 코드에서 똑같은지 나란히 불러 견준다."""
from __future__ import annotations

import copy
import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.areas.construction_home.queries import orders as new_orders
from foms.areas.construction_home.queries import previews as new_previews
from foms.areas.construction_home.service import drawing_glance
from foms.areas.construction_home.service import rows as new_rows
from foms.areas.construction_home.service import workmode_fields as new_fields
from foms.services import construction_dashboard_display as old_rows
from foms.services import construction_read_model as old_read
from foms.services import construction_workmode_fields as old_fields
from foms.services.construction import pc_list_wait as old_wait
from foms.services.estimate_service import build_measurement_manager_phone_map
from models import Order, OrderAttachment
from tests.support.query_count import count_queries

_TODAY = dt.date(2026, 6, 10)
#: 문서가 비었거나 모양이 이상한 집.
_ODD = ("empty", "none", "text", "list", "blank_parts")
_CREATED = dt.datetime(2026, 6, 1, 9, 0)
#: 시공 단계가 아니지만 PC 목록에 더해 보일 집.
_WAITING = ("production", "drawing", "measure", "received", *_ODD)
_DRAWING = {"key": "orders/1/drawing/a.png", "filename": "도면.png", "view_url": "/files/orders/1/drawing/a.png"}


def _doc(stage: str, **more: Any) -> dict[str, Any]:
    """품목과 연락처가 다 있는 보통 주문의 문서."""
    return {
        "workflow": {"stage": stage},
        "parties": {
            "customer": {"name": "홍길동", "phone": "010-0000-0001"},
            "orderer": {"name": " 김철수 "},
            "manager": {"name": "이영희"},
        },
        "site": {"address_main": "서울시 중구 1", "address_full": "서울시 중구 1 101호"},
        "schedule": {"measurement": {"date": "2026-06-02"}, "construction": {"date": "2026-06-11"}},
        "items": [{"product_name": "붙박이장", "spec_width": "2400", "spec_depth": "600", "spec_height": "2300"}],
        **more,
    }


def _built_on(day: str) -> dict[str, Any]:
    """시공일만 다른 일정."""
    return {"schedule": {"construction": {"date": day}}}


def _order(stage: str, doc: Any, **more: Any) -> int:
    """주문 하나를 넣고 번호를 준다."""
    order = Order(
        received_date="2026-06-01", customer_name="홍길동", phone="010-0000-0001", address="서울시 중구 1",
        product="붙박이장", status="RECEIVED", is_erp_order=True, erp_stage_code=stage, structured_data=doc,
        created_at=_CREATED, **more,
    )
    db_session.add(order)
    db_session.flush()
    return order.id


def _attach(order_id: int, name: str, category: str, minute: int = 0, **more: Any) -> None:
    """주문에 첨부 하나를 붙인다."""
    db_session.add(OrderAttachment(
        order_id=order_id, filename=name, file_type="image", category=category, file_size=10,
        storage_key=f"orders/{order_id}/{category}/{name}",
        created_at=_CREATED + dt.timedelta(minutes=minute), **more,
    ))


@pytest.fixture
def ids(app: Any) -> dict[str, int]:
    """단계 · 도면 · 문서 모양이 서로 다른 주문 묶음."""
    many = [{**_DRAWING, "key": f"orders/1/drawing/{n}.png", "view_url": f"/files/{n}.png"} for n in range(60)]
    made = {
        "wait": _order("CONSTRUCTION", _doc("CONSTRUCTION")),
        "working": _order("CONSTRUCTION", _doc("CONSTRUCTING", construction_started_at="2026-06-10T09:00:00")),
        "done": _order("COMPLETED", _doc("COMPLETED")),
        "absent": _order("CONSTRUCTION", _doc("CONSTRUCTION", workflow={"stage": "CONSTRUCTION", "history": [
            {"stage": "CONSTRUCTING", "note": "시공 시작"}, {"stage": "CONSTRUCTION", "note": "시공 불가 → 부재"},
        ]})),
        "as": _order("AS", _doc("AS", as_info={"status": "OPEN"}), as_received_date="2026-06-05"),
        "production": _order("PRODUCTION", _doc("PRODUCTION")),
        "drawing": _order("DRAWING", _doc("DRAWING", **_built_on("2026-06-10"))),
        "measure": _order("MEASURE", _doc("MEASURE", **_built_on("2026-06-09"))),
        "received": _order("RECEIVED", _doc("RECEIVED", **_built_on(""))),
        "many": _order("CONSTRUCTION", _doc("CONSTRUCTION", drawing_current_files=many)),
        "mixed": _order("CONSTRUCTION", _doc("CONSTRUCTION", drawing_current_files=[
            _DRAWING, _DRAWING, {"key": "orders/1/attachments/m.jpg"}, {}, {"filename": "이름만.png"},
        ])),
        "deleted": _order("CONSTRUCTION", _doc("CONSTRUCTION")),
        "self": _order("CONSTRUCTION", _doc("CONSTRUCTION"), is_self_measurement=True),
        "empty": _order("PRODUCTION", {}),
        "none": _order("PRODUCTION", None),
        "text": _order("PRODUCTION", '{"site": {"address_main": "서울시 중구 2"}}'),
        "list": _order("PRODUCTION", ["이상한", "문서"]),
        "bad_items": _order("CONSTRUCTION", _doc("CONSTRUCTION", items="글자", drawing_current_files=None)),
        "blank_parts": _order("PRODUCTION", {"parties": None, "site": None, "schedule": {"construction": None}}),
    }
    for name in ("wait", "mixed", "many", "deleted"):
        for minute, category in enumerate(("photo", "measurement", "drawing", "construction")):
            _attach(made[name], f"{category}.jpg", category, minute)
    _attach(made["deleted"], "지운도면.png", "drawing", 9, deleted_at=_CREATED)
    db_session.commit()
    build_measurement_manager_phone_map()  # 처음 부를 때만 설정 줄을 만든다. 쿼리 수를 견주기 전에 미리 만든다.
    return made


def _orders() -> list[Order]:
    """넣은 주문을 번호 차례로 읽는다."""
    return db_session.query(Order).order_by(Order.id).all()


def _same(old: Callable[[], Any], new: Callable[[], Any]) -> Any:
    """두 함수의 답과 쿼리 수가 같은지 보고, 답을 돌려준다. 앞에서 읽어 둔 것은 매번 잊는다."""
    db_session.expire_all()
    old_answer, old_count = count_queries(old)
    db_session.expire_all()
    new_answer, new_count = count_queries(new)
    assert new_answer == old_answer
    assert new_count == old_count
    return new_answer


_ROW_CASES = [
    {"f_stage": ""},
    {"f_stage": "시공대기"},
    {"f_stage": "시공중"},
    {"f_stage": "시공완료"},
    {"f_stage": "", "keep_production": True},
    {"f_stage": "", "wait": _WAITING},
    {"f_stage": "시공대기", "wait": ("production", "drawing")},
]


@pytest.mark.parametrize("case", _ROW_CASES)
def test_rows_are_the_same(ids: dict[str, int], case: dict[str, Any]) -> None:
    """단계 · 남길 집을 어떻게 골라도 같은 줄이 같은 차례로 나온다."""
    orders = _orders()
    counts = {ids["wait"]: 4, ids["done"]: 1}
    more = {"keep_production": case.get("keep_production", False), "wait_ids": [ids[k] for k in case.get("wait", ())]}
    rows = _same(
        lambda: old_rows.build_construction_row_dtos(orders, counts, case["f_stage"], **more),
        lambda: new_rows.build_construction_row_dtos(orders, counts, case["f_stage"], **more),
    )
    assert [list(row) for row in rows] == [
        list(row) for row in old_rows.build_construction_row_dtos(orders, counts, case["f_stage"], **more)
    ]


def test_rows_cover_every_kind_of_stage(ids: dict[str, int]) -> None:
    """견준 묶음에 시공 전 · 끝남 · 생산중 · 도면 대기 · 실측 대기 · AS 방문이 정말 들어 있다."""
    orders = _orders()
    waiting = [ids[k] for k in _WAITING]
    stages = {r["id"]: r["stage"] for r in new_rows.build_construction_row_dtos(orders, {}, "", wait_ids=waiting)}
    assert stages[ids["done"]] == "시공완료"
    assert stages[ids["production"]] == "생산중"
    assert stages[ids["drawing"]] == "도면 대기"
    assert stages[ids["measure"]] == "실측 대기"
    assert ids["self"] not in stages
    assert {*_ODD, "bad_items"} <= {k for k, v in ids.items() if v in stages}
    assert {"시공대기", "시공중"} <= set(stages.values())


def test_split_and_as_rows_are_the_same(ids: dict[str, int], monkeypatch: pytest.MonkeyPatch) -> None:
    """나눠 시공하는 생산 단계 집은 '생산중', 그날 AS 방문으로 든 집은 'AS 방문'이다."""
    for module in (old_rows, new_rows):
        monkeypatch.setattr(module, "production_split_listed", lambda order, _sd: order.id == ids["production"])
        monkeypatch.setattr(module, "row_is_as", lambda order: order.id == ids["wait"])
    orders = _orders()
    for keep in (False, True):
        rows = _same(
            lambda keep=keep: old_rows.build_construction_row_dtos(orders, {}, "", keep_production=keep),
            lambda keep=keep: new_rows.build_construction_row_dtos(orders, {}, "", keep_production=keep),
        )
        stages = {row["id"]: row["stage"] for row in rows}
        assert stages[ids["production"]] == "생산중"
        assert (stages[ids["wait"]] == "AS 방문") is keep


@pytest.mark.parametrize("part", ["parties", "site", "schedule"])
def test_broken_parts_fail_the_same_way(app: Any, part: str) -> None:
    """문서 안의 묶음이 글자로 깨져 있으면 두 코드가 같은 오류를 낸다."""
    order = Order(id=1, erp_stage_code="CONSTRUCTION", structured_data=_doc("CONSTRUCTION", **{part: "깨진 글자"}))
    seen = []
    for module in (old_rows, new_rows):
        with pytest.raises(Exception) as caught:
            module.build_construction_row_dtos([order], {}, "")
        seen.append((caught.type, str(caught.value)))
    assert seen[0] == seen[1]


@pytest.mark.parametrize("mobile", [True, False])
@pytest.mark.parametrize("drawing_only", [True, False])
def test_enriched_rows_are_the_same(ids: dict[str, int], mobile: bool, drawing_only: bool) -> None:
    """작은 그림 · 크게 볼 그림 · 첨부 수가 같고 DB 를 읽는 횟수도 같다."""
    rows = old_rows.build_construction_row_dtos(_orders(), {}, "")

    def fill(module: Any) -> Callable[[], Any]:
        """줄을 복사해 그림을 채우고 돌려주는 함수."""
        mine = copy.deepcopy(rows)

        def run() -> list[dict[str, Any]]:
            """그림을 채운 줄."""
            module.enrich_construction_mobile_rows(
                mine, db_session, mobile_v2_active=mobile, drawing_only=drawing_only)
            return mine
        return run

    filled = {row["id"]: row for row in _same(fill(old_rows), fill(new_rows))}
    assert bool(filled[ids["mixed"]]["attachment_preview_items"]) is mobile
    if mobile:
        assert "지운도면.png" not in str(filled[ids["deleted"]]["attachment_preview_items"])


@pytest.mark.parametrize("drawing_only", [True, False])
def test_previews_of_one_row_are_the_same(ids: dict[str, int], drawing_only: bool) -> None:
    """첨부를 미리 읽어 주지 않아도 같은 그림이 같은 차례로 나오고 쿼리 수가 같다."""
    rows = old_rows.build_construction_row_dtos(_orders(), {}, "")
    for row in [*rows, {"id": None, "structured_data": _doc("X", drawing_current_files=[_DRAWING])}, {}]:
        _same(
            lambda row=row: old_rows._collect_preview_items(row, db_session, drawing_only=drawing_only),
            lambda row=row: new_previews.collect_preview_items(row, db_session, drawing_only=drawing_only),
        )
        _same(
            lambda row=row: old_rows.count_preview_attachments(row, db_session, drawing_only=drawing_only),
            lambda row=row: new_previews.count_preview_attachments(row, db_session, drawing_only=drawing_only),
        )


def test_full_drawings_do_not_read_attachments(ids: dict[str, int]) -> None:
    """확정 도면만으로 자리가 다 차면 첨부를 DB 에서 읽지 않는다."""
    row = next(r for r in old_rows.build_construction_row_dtos(_orders(), {}, "") if r["id"] == ids["many"])
    items, count = count_queries(lambda: new_previews.collect_preview_items(row, db_session))
    assert (len(items), count) == (new_previews.MAX_PREVIEW_COUNT, 0)
    _same(
        lambda: old_rows._collect_preview_items(row, db_session),
        lambda: new_previews.collect_preview_items(row, db_session),
    )


def test_summary_numbers_are_the_same(ids: dict[str, int]) -> None:
    """단계마다의 집 수와 위쪽 숫자가 같다. 나눠 시공하는 집을 더해도 같다."""
    query = db_session.query(Order)
    for split in ((), (ids["production"],)):
        blob = _same(
            lambda split=split: old_read.compute_construction_summary_blob(query, split),
            lambda split=split: new_rows.compute_construction_summary_blob(query, split),
        )
        assert blob["step_stats"]["시공완료"]["count"] >= 1


@pytest.mark.parametrize("stage", ["", "시공대기", "시공중", "시공완료", "모르는 단계"])
@pytest.mark.parametrize("sort", [("", "asc"), ("measure_date", "desc"), ("construction_date", "asc")])
def test_listed_orders_are_the_same(ids: dict[str, int], stage: str, sort: tuple[str, str]) -> None:
    """단계 · 정렬 · 쪽을 어떻게 골라도 같은 주문이 같은 차례로 나온다."""
    def read(module: Any, page: int, word: str) -> Callable[[], Any]:
        """한 쪽을 읽는 함수."""
        def run() -> Any:
            """(쪽, 모두 몇 쪽, 모두 몇 집, 주문 번호들)."""
            query = module.apply_construction_list_scope_filter(
                db_session.query(Order), stage, [ids["production"]])
            query = module.apply_construction_search_filter(query, word)
            *numbers, found = module.paginate_construction_orders(
                query, page=page, per_page=3, total_cap=300, sort=sort[0], sort_dir=sort[1])
            return numbers, [order.id for order in found]
        return run

    for page, word in ((1, ""), (2, ""), (99, ""), (0, "홍길동"), (1, "없는이름")):
        _same(read(old_read, page, word), read(new_orders, page, word))


def test_waiting_ids_are_the_same(ids: dict[str, int]) -> None:
    """오늘 이후 시공일이 잡힌 집만 고른다. 어제 날짜는 빠진다."""
    query = db_session.query(Order)
    found = _same(
        lambda: old_wait.scheduled_wait_ids(query, _TODAY),
        lambda: new_orders.scheduled_wait_ids(query, _TODAY),
    )
    assert found == sorted([ids["production"], ids["drawing"]])


def test_attachment_counts_are_the_same(ids: dict[str, int]) -> None:
    """첨부 수가 같고, 세지 못하는 DB 에서도 두 코드 모두 멈추지 않는다."""
    orders = _orders()
    _same(
        lambda: old_read.fetch_construction_attachment_counts(db_session, orders),
        lambda: new_orders.fetch_construction_attachment_counts(db_session, orders),
    )
    assert new_orders.fetch_construction_attachment_counts(db_session, []) == {}


def test_drawing_check_is_open_to_other_areas() -> None:
    """도면인지 가리는 함수를 다른 구역도 service 에서 부를 수 있고, 옛 함수와 판단이 같다."""
    assert "is_drawing_file_entry" in drawing_glance.__all__
    entries = (_DRAWING, {"key": "orders/1/attachments/m.jpg"}, {"key": "orders/1/photo/p.jpg"}, {}, {"key": None})
    for entry in entries:
        assert drawing_glance.is_drawing_file_entry(entry) == old_rows._is_drawing_file_entry(entry)


def _break(*_args: Any) -> None:
    raise ValueError("이상한 품목")


@pytest.mark.parametrize("broken", [(), ("product_subtitle_from_sd",), ("_production_first_item",)])
def test_workmode_fields_are_the_same(broken: tuple[str, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    """작업 화면 줄의 이름과 규격이 같고, 만들다 터져도 터진 칸만 똑같이 비운다."""
    for name in broken:
        monkeypatch.setattr(old_fields, name, _break)
        monkeypatch.setattr(new_fields, name, _break)
    old = old_fields._workmode_display_fields(_doc("CONSTRUCTION"))
    assert new_fields.workmode_display_fields(_doc("CONSTRUCTION")) == old
    assert old.count("") == len(broken)
