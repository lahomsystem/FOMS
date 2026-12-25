"""담당 이름 · 날짜 · 표시 칸 · 칸 하나 고치기를 옮긴 새 코드가 옛 코드와 같은 답을 내는지 견준다."""

from __future__ import annotations

import copy
import dataclasses
import datetime
import itertools
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

from foms.areas.order_rules.queries import product_items as new_items
from foms.areas.order_rules.queries import user_names
from foms.areas.order_rules.schemas import document
from foms.areas.order_rules.service import display_fields as new_fields
from foms.areas.order_rules.service import display_names as new_names
from foms.areas.order_rules.service import inline_patch as new_patch
from foms.areas.order_rules.service import measure_progress as new_measure
from foms.services import erp_display as old
from foms.services import erp_inline_patch as old_patch
from foms.services.orders import measure_progress as old_measure
from models import Order, User
from tests.postgres._helpers import pg_session

NUMBERS = itertools.count(760_001)
TODAY = datetime.datetime(2026, 12, 16, 9, 0)


def tried(call: Any, *args: Any) -> Any:
    """답이나 오류를 견줄 수 있는 모양으로 돌려준다."""
    try:
        return call(*args)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)


def assert_same(before: Any, after: Any, *args: Any) -> None:
    assert tried(after, *copy.deepcopy(args)) == tried(before, *copy.deepcopy(args)), args


@pytest.fixture
def staff(pg_engine: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """직원 둘(하나는 이름이 빈 직원)을 넣고, 옛 코드와 새 코드가 같은 세션을 읽게 한다."""
    db = pg_session(pg_engine)
    people = []
    for name in ("담당", ""):
        number = next(NUMBERS)
        people.append(User(id=number, username=f"w{number}", password="x", role="STAFF",
                           name=f" {name}{number} " if name else ""))
    db.add_all(people)
    db.commit()
    monkeypatch.setattr("foms.persistence.main.db.db_session", db)
    monkeypatch.setattr(user_names, "db_session", db)
    try:
        yield [one.id for one in people]
    finally:
        db.close()


def sql_of(engine: Any, call: Any, *args: Any) -> tuple[Any, list[str]]:
    sent: list[str] = []

    def keep(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        sent.append(f"{statement} {parameters}")

    event.listen(engine, "before_cursor_execute", keep)
    try:
        return tried(call, *args), sent
    finally:
        event.remove(engine, "before_cursor_execute", keep)


def manager_values(found: int, nameless: int) -> list[Any]:
    return [None, "", "  ", "홍 담당", str(found), found, str(nameless), "99999999", "²", 0,
            {"name": "이름"}, {"name": "", "user_id": found}, {"id": "99999999"}, {},
            "{'name': '글자 속 이름'}", "{'name': 깨진", f"{{'name': '', 'id': {found}}}", ["목록"]]


def test_manager_names(staff: list[int], pg_engine: Any) -> None:
    values = manager_values(*staff)
    for value in values:
        for name in ("_extract_name_candidate", "_manager_candidates", "clean_dict_like_name"):
            assert_same(getattr(old, name), getattr(new_names, name), value)
        assert sql_of(pg_engine, new_names._lookup_user_name_from_candidate, value) == sql_of(
            pg_engine, old._lookup_user_name_from_candidate, value)
    for value, fallback in itertools.product(values, ("", "뒤 담당", str(staff[0]), "99999999")):
        assert sql_of(pg_engine, new_names.normalize_manager_name, value, fallback) == sql_of(
            pg_engine, old.normalize_manager_name, value, fallback), (value, fallback)
    assert new_names.normalize_manager_name(str(staff[0])) == f"담당{staff[0]}"


def test_name_lookup_failure_is_quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: Any) -> None:
        raise RuntimeError("끊김")

    for target in ("foms.persistence.main.db.db_session", "foms.areas.order_rules.queries.user_names.db_session"):
        monkeypatch.setattr(target, SimpleNamespace(query=broken))
    assert new_names._lookup_user_name_from_candidate("5") == old._lookup_user_name_from_candidate("5") == ""


DATES: tuple[Any, ...] = (
    None, "", "  ", "2026-12-16", " 2026-12-16T10:11:12 ", "2026-13-40", "2026-1-5", "2026-1-5T01:02:03",
    "2026-12-16 오후", "20261216", "미정", datetime.date(2026, 1, 2), datetime.datetime(2026, 1, 2, 3, 4),
    {"year": "2026", "month": 2, "day": "3"}, {"year": 2026, "month": 13, "day": 1}, {"year": "x", "month": 1, "day": 1},
    {"year": 2026}, {}, 20261216, ["2026-12-16"],
)
MONEY: tuple[Any, ...] = (
    None, False, True, -1, -0.5, 0, 7, 7.0, 7.9, float("nan"), float("inf"), "", " 1,200 ", "1200원", "-5", "12.7",
    "없음", [], {}, {"amount": "3,000"}, {"raw": 40}, {"amount": None, "raw": 1}, {"other": 1},
)


def test_dates_and_documents() -> None:
    for value in DATES:
        assert_same(old._normalize_date_to_yyyymmdd, new_names._normalize_date_to_yyyymmdd, value)
    for value in (None, "", 0, [], {}, {"a": 1}, '{"a": 1}', "[1]", "깨진{", 5, [1]):
        assert_same(old._ensure_dict, document._ensure_dict, value)
        assert (tried(document._ensure_dict, value) is value) == (tried(old._ensure_dict, value) is value), value
    order = SimpleNamespace(id=1, structured_data='{"items": [{"product_name": "글자 장"}]}')
    assert new_items.product_item_rows(order)[0]["product_name"] == "글자 장"


def test_money() -> None:
    for value in MONEY:
        for name in ("_erp_coerce_item_price_krw", "_erp_coerce_items_total_krw", "_erp_coerce_payment_deposit_krw"):
            argument = {"price": value} if name == "_erp_coerce_item_price_krw" else value
            assert_same(getattr(old, name), getattr(new_fields, name), argument)
        for sd in ({"payment": {"deposit": value}}, {"payments": {"deposit": value}},
                   {"totals": {"items_total": value}, "items": [{"price": "5"}]}, {"items": [{"price": value}, 3]}):
            for name in ("erp_deposit_amount_from_structured", "erp_payment_amount_from_structured",
                         "erp_shipping_price_from_structured"):
                assert_same(getattr(old, name), getattr(new_fields, name), sd)


class Written(SimpleNamespace):
    """칸에 적은 차례를 남기는 가짜 주문."""

    def __setattr__(self, name: str, value: Any) -> None:
        self.__dict__.setdefault("log", []).append((name, value))
        super().__setattr__(name, value)


def documents(found: int) -> list[Any]:
    full = {
        "parties": {"customer": {"name": "새 손님", "phone": "010-1111-2222"}, "manager": {"name": "새 담당"},
                    "orderer": {"name": "발주사"}},
        "site": {"address_full": "서울 전체", "address_main": "서울", "address_detail": "101호"},
        "items": [{"product_name": " 장 A "}, {"product_name": ""}, {"product_name": 3}, "글자",
                  {"product_name": "취소 장", "cancelled": True}, {"product_name": "장 B"}],
        "schedule": {"measurement": {"date": "2026-12-20", "time": "10:00"}, "construction": {"date": "2026-12-28T00:00:00"},
                     "as_visit": {"date": "2027-01-02"}},
        "payment": {"deposit": "150,000"},
    }
    return [
        None, {}, "글", [1], full,
        {"parties": {"manager": str(found)}, "site": {"address_main": "서울", "address_detail": "2층"}},
        {"parties": {}, "site": {"address_main": "부산"}, "items": {"product_name": "하나"}},
        {"items": [{"product_name": " "}], "schedule": {"measurement": {"date": "미정"}, "construction": {}}},
        {"schedule": {"measurement": {"date": "2026-12-20"}}, "payment": {"deposit": None}},
        {"parties": {"customer": {"name": "앞만"}}, "site": "주소 글"},
        {"parties": "글"},
        {"schedule": {"measurement": {"time": "9시"}, "construction": "글"}},
    ]


@pytest.mark.parametrize("is_erp", [True, False])
def test_display_fields(staff: list[int], is_erp: bool) -> None:
    managers = ("", "옛 담당", "{'name': '묵은 이름'}", str(staff[0]), None)
    for sd, manager, legacy in itertools.product(documents(staff[0]), managers, (None, "2026-1-5", "미정")):
        sides = []
        for code in (old, new_fields):
            order = Written(id=1, is_erp_order=is_erp, structured_data=copy.deepcopy(sd), manager_name=manager,
                            measurement_date=legacy, payment_amount=5, product="옛 장", address="옛 주소")
            sides.append((tried(code.apply_erp_display_fields, order), order.__dict__))
        assert sides[0] == sides[1], (sd, manager, legacy)
        assert list(sides[0][1]) == list(sides[1][1])
        rows = []
        for code in (old, new_fields):
            order = Order(id=next(NUMBERS), is_erp_order=is_erp, structured_data=copy.deepcopy(sd),
                          manager_name=manager, measurement_date=legacy)
            tried(code.apply_erp_display_fields, order)
            rows.append([(key, value) for key, value in order.__dict__.items() if key not in ("_sa_instance_state", "id")])
        assert rows[0] == rows[1]
    assert_same(old.apply_erp_display_fields, new_fields.apply_erp_display_fields, None)


def test_stage_alerts_and_sales(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old, new_fields):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY.date())
        monkeypatch.setattr(module, "now_utc_naive", lambda: TODAY)
    stages: list[Any] = [None, "", 7, ["x"], "없는 단계", "(CS)", "실", *old.STAGE_LABELS, *old.STAGE_LABELS.values(),
                         *old.STAGE_NAME_TO_CODE, *(f"{label} 중" for label in old.STAGE_LABELS.values())]
    documents_: list[Any] = [None, {}, "글", {"flags": "글"}, {"flags": {"urgent": 1}}, {"workflow": "글"}]
    documents_ += [{"workflow": {"stage": stage}} for stage in stages]
    for stage, updated in itertools.product(("DRAWING", "CONFIRM", "CONSTRUCTION", "MEASURE"),
                                            (None, "2026-12-10T00:00:00", "2026-12-16T08:00:00", "깨진", 5)):
        documents_.append({"workflow": {"stage": stage, "stage_updated_at": updated},
                           "schedule": {"construction": {"date": "2026-12-17"}, "measurement": {"date": "2026-12-18"}}})
    for sd in documents_:
        assert_same(old._erp_get_urgent_flag, new_fields._erp_get_urgent_flag, sd)
        assert_same(old._erp_get_stage, new_fields._erp_get_stage, None, sd)
        assert_same(old._erp_alerts, new_fields._erp_alerts, None, sd, 0)
    user = SimpleNamespace(id=1, name="영업 담당", username="sales", role="STAFF", team="SALES", is_active=True)
    cases: list[Any] = [{}, {"parties": {"manager": "영업 담당"}}, {"workflow": {"current_quest": {"owner_person": "SALES"}}},
                        {"assignments": {"sales_assignee_user_ids": [9]}, "parties": {"manager": "sales"}}, "글"]
    for sd, column in itertools.product(cases, (None, "영업 담당", "남")):
        order = SimpleNamespace(structured_data=sd, manager_name=column)
        for who in (user, None):
            assert_same(old._sales_domain_fallback_match, new_fields._sales_domain_fallback_match, who, order, sd)
            assert_same(old._can_modify_sales_domain, new_fields._can_modify_sales_domain, who, order, sd)


def test_field_patch() -> None:
    paths = ("", "  ", None, "items.0.price", "items.2.spec_rows", "items.0.spec_rows", "parties.customer.phone",
             "parties.customer.name", " parties.customer.name ", "parties.customer.age", "site.address_full",
             "schedule.measurement.date", "schedule.measurement", "schedule.a.b.c", "notes", "nothing")
    bases: tuple[Any, ...] = (None, [], {}, {"items": "글", "parties": "글", "site": 1, "schedule": []},
                              {"items": [3], "parties": {"customer": {"name": "옛", "phone": "1"}}})
    for base, path, value in itertools.product(bases, paths, (None, "값", 12, ["줄"])):
        assert_same(old_patch.apply_field_patch, new_patch.apply_field_patch, base, path, value)


def test_measure_progress() -> None:
    days = (None, "2026-12-10", "2026-12-16", "2026-12-30")
    for day, done, status in itertools.product(days, (False, True), ("RECEIVED", "MEASURE", "DRAWING", "AS", "이상")):
        order = SimpleNamespace(structured_data={"schedule": {"measurement": {"date": day}}}, schedule_dates=[],
                                measurement_completed=done, status=status, measurement_date=None, is_erp_order=True)
        before = old_measure.judge_measure_progress(order, today=TODAY.date())
        after = new_measure.judge_measure_progress(order, today=TODAY.date())
        assert dataclasses.asdict(after) == dataclasses.asdict(before)
