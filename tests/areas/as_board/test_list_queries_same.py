"""AS 목록의 조회를 나눈 새 함수가 옛 함수와 같은 SQL 을 보내고 같은 답을 내는지 본다."""

from __future__ import annotations

import datetime
import inspect
from types import SimpleNamespace

import pytest
from sqlalchemy.dialects import postgresql, sqlite

from db import db_session, engine
from foms.areas.as_board.queries import expr as new_expr, linked_orders as new_links, photos as new_photos, tabs as new_tabs
from foms.services import (
    as_dashboard_display as old_display,
    as_dashboard_helpers as old_expr,
    as_dashboard_read_model as old_tabs,
)
from models import Order, OrderAttachment
from tests.support.as_visits_paths import name_in
from tests.areas.as_board.list_samples import REFS, seed_orders, sql_of

DIALECTS = {"postgresql": postgresql.dialect(), "sqlite": sqlite.dialect(), "": sqlite.dialect()}
THUMB_SWITCH = "FOMS_V3_AS_THUMB_ENABLED"


@pytest.fixture
def ids(app):
    """시험 주문을 넣고 이름마다 번호를 준다."""
    made = seed_orders(db_session)
    db_session.commit()
    return made


def _both(old_call, new_call):
    """옛것과 새것을 차례로 불러 답과 SQL 이 같은지 보고 새 답을 돌려준다."""
    db_session.expunge_all()
    old_answer, old_sql = sql_of(engine, old_call)
    db_session.expunge_all()
    new_answer, new_sql = sql_of(engine, new_call)
    assert new_answer == old_answer
    assert new_sql == old_sql
    return new_answer, new_sql


def _sql_text(expression, dialect_name):
    built = expression.compile(dialect=DIALECTS[dialect_name])
    return str(built), built.params, str(expression.type)


@pytest.mark.parametrize("dialect_name", list(DIALECTS))
@pytest.mark.parametrize("use_regex", [False, True])
def test_text_expressions(dialect_name, use_regex):
    """AS 내용과 기록 글을 꺼내는 식이 DB 마다, 정규식을 쓰든 안 쓰든 같은 글이다."""
    options = {"dialect_name": dialect_name, "use_postgres_regex": use_regex}
    for name, args in [("_as_content_expr", ()), ("_as_content_expr", ("as_content_2",)),
                       ("_as_log_text_expr", ()), ("_combined_as_content_expr", ())]:
        old_text = _sql_text(getattr(old_expr, name)(*args, **options), dialect_name)
        new_text = _sql_text(getattr(new_expr, name_in(new_expr, name))(*args, **options), dialect_name)
        assert new_text == old_text, name
        assert ("regexp_replace" in new_text[0]) is (use_regex and dialect_name == "postgresql"), name


def test_text_expression_defaults():
    """인자를 안 넘기면 옛것과 같은 기본값을 쓴다."""
    for name in ("_as_content_expr", "_as_log_text_expr"):
        assert _sql_text(getattr(new_expr, name_in(new_expr, name))(), "") == _sql_text(getattr(old_expr, name)(), "")


@pytest.mark.parametrize("dialect_name", [None, *DIALECTS])
def test_tab_conditions(dialect_name):
    """탭과 비용 종류를 거르는 조건이 이름의 차례까지 같은 SQL 글이다."""
    options = {} if dialect_name is None else {"dialect_name": dialect_name}
    texts = []
    for module in (old_tabs, new_tabs):
        made = module.build_as_tab_query_conditions(**options)
        billing = made.pop("billing_filters")
        assert list(billing) == ["free", "paid", "undecided"]
        texts.append([(name, _sql_text(one, dialect_name or "")) for name, one in [*made.items(), *billing.items()]])
    assert texts[1] == texts[0]


def _counts(module, tab, bucket):
    conditions = module.build_as_tab_query_conditions(dialect_name="sqlite")
    conditions.pop("billing_filters")
    query = db_session.query(Order).filter(Order.is_erp_order.is_(True))
    return module.build_as_tab_count_context(query, tab=tab, bucket=bucket, **conditions)


def _plain(context):
    buckets = {name: _sql_text(condition, "sqlite") for name, condition in context["incomplete_buckets"].items()}
    parts = {name: list(value.items()) for name, value in context.items() if name.startswith("as_") and name != "as_bucket"}
    return list(context), list(buckets.items()), context["as_bucket"], parts


@pytest.mark.parametrize(("tab", "bucket", "picked"), [
    ("incomplete", "pending", "pending"), ("incomplete", " unassigned ", "unassigned"),
    ("incomplete", "total", ""), ("incomplete", "", ""), ("incomplete", None, ""),
    ("completed", "pending", ""), ("sales_delivery", "visit_confirmed", ""),
])
def test_tab_counts(ids, tab, bucket, picked):
    """탭 건수 · 미완료 요약 · 고른 묶음 · 키의 차례가 같고, 조회는 한 번이다."""
    answer, sent = _both(lambda: _plain(_counts(old_tabs, tab, bucket)), lambda: _plain(_counts(new_tabs, tab, bucket)))
    assert len(sent) == 1
    assert answer[2] == picked
    summary = dict(answer[3]["as_incomplete_summary"])
    assert summary["total"] == dict(answer[3]["as_tab_counts"])["incomplete"] > 0
    assert all(summary.values()), "묶음마다 센 것이 있어야 자리가 바뀐 것을 잡는다"


@pytest.mark.parametrize("names", [[], ["없는 주문"], ["기준"], list(REFS), ["지운 기준", "실측일 없는 기준"]])
def test_measurement_snapshot(ids, names):
    """기준 주문의 실측일 · 고객명 · 지워졌는지. 기준이 없으면 묻지 않고, 못 찾으면 실측일을 묻지 않는다."""
    numbers = dict(db_session.query(Order.customer_name, Order.id).filter(Order.id < min(ids.values())))
    numbers["이름 빈 기준"] = numbers.pop("")
    ref_ids = {numbers.get(name, 987654) for name in names}
    answer, sent = _both(
        lambda: old_display._batch_load_ref_measurement_snapshot(ref_ids, db_session),
        lambda: new_links.batch_load_ref_measurement_snapshot(ref_ids, db_session))
    assert len(sent) == (0 if not names else 1 if names == ["없는 주문"] else 2)
    if "기준" in names:
        assert answer[numbers["기준"]]["measurement_date"] == "2026-12-20"


@pytest.mark.parametrize("names", [[], ["없는 주문"], ["기준"], list(REFS)])
def test_schedule_snapshot(ids, names):
    """기준 주문의 시공일 · 고객명 · 지워졌는지를 한 번에 읽는다. 기준이 없으면 묻지 않는다."""
    numbers = dict(db_session.query(Order.customer_name, Order.id).filter(Order.id < min(ids.values())))
    numbers["이름 빈 기준"] = numbers.pop("")
    db_session.get(Order, numbers["이름 빈 기준"]).erp_construction_date = "2026-12-24"
    db_session.commit()
    ref_ids = {numbers.get(name, 987654) for name in names}
    answer, sent = _both(
        lambda: old_display._batch_load_ref_schedule_snapshot(ref_ids, db_session),
        lambda: new_links.batch_load_ref_schedule_snapshot(ref_ids, db_session))
    assert len(sent) == (1 if names else 0)
    if len(names) > 1:
        assert {name: answer[numbers[name]]["missing"] for name in names} == {
            name: name in ("지운 기준", "상태만 지움") for name in names}


def test_first_measurement_day_in_any_order():
    """DB 가 실측일을 어떤 차례로 돌려주든 가장 이른 날을 고른다."""
    def db():
        answers = [[(1, None, None, "홍길동"), (2, "DELETED", None, None)],
                   [(1, "2026-12-22"), (1, None), (1, "2026-12-20"), (1, "2026-12-21"), (2, " 2026-12-23 ")]]
        query = SimpleNamespace(all=lambda: answers.pop(0))
        query.filter = query.group_by = lambda *_: query
        return SimpleNamespace(query=lambda *_: query)

    answer = new_links.batch_load_ref_measurement_snapshot({1, 2}, db())
    assert answer == old_display._batch_load_ref_measurement_snapshot({1, 2}, db())
    assert [entry["measurement_date"] for entry in answer.values()] == ["2026-12-20", "2026-12-23"]


@pytest.mark.parametrize("kind", [None, "", " IMAGE ", "document"])
@pytest.mark.parametrize("name", [None, " ", "앞.jpg", "앞.JPEG ", "앞.png", "앞.webp", "앞.gif", "앞.bmp", "앞.pdf"])
def test_picture_or_not(kind, name):
    """종류나 파일 이름으로 사진인지 가려, 작은 그림 주소와 견주는 사진이 옛것과 같다."""
    for key, thumb in [("as/a.jpg", None), (" as/a.heic ", " as/a_t.jpg "), (None, None), (" ", "")]:
        file = OrderAttachment(order_id=1, filename=name, file_type=kind, storage_key=key, thumbnail_key=thumb)
        for call in ("_attachment_image_url", "_compare_photo_entry"):
            assert getattr(new_photos, call)(file) == getattr(old_display, call)(file), (call, key)
    picture = kind == " IMAGE " or (name or "").strip().lower()[-4:] in (".jpg", "jpeg", ".png", "webp", ".gif", ".bmp")
    shown = OrderAttachment(order_id=1, filename=name, file_type=kind, storage_key="as/a.jpg")
    assert bool(new_photos._attachment_image_url(shown)) is picture


@pytest.mark.parametrize("switch", ["true", "false", None])
def test_thumbnails(ids, monkeypatch, switch):
    """주문마다 첫 사진 주소. 설정이 꺼졌거나 주문이 없으면 묻지 않는다."""
    if switch is None:
        monkeypatch.delenv(THUMB_SWITCH, raising=False)
    else:
        monkeypatch.setenv(THUMB_SWITCH, switch)
    numbers = list(ids.values())
    answer, sent = _both(
        lambda: old_display.batch_resolve_as_thumbnail_urls(numbers, db_session),
        lambda: new_photos.batch_resolve_as_thumbnail_urls(numbers, db_session))
    assert len(sent) == (1 if switch == "true" else 0)
    if switch == "true":
        assert set(answer) == {ids["비용 유상 확정"], ids["비용 유상 미확정"], ids["기사님이 끝낸 건"]}
        assert answer[ids["비용 유상 확정"]].endswith("as/b.jpg")
    assert _both(lambda: old_display.batch_resolve_as_thumbnail_urls([], db_session),
                 lambda: new_photos.batch_resolve_as_thumbnail_urls([], db_session)) == ({}, [])


def test_compare_photos(ids):
    """접수 때 사진과 조치 뒤 사진. 완료일 당일에 올린 사진은 조치 뒤다."""
    def rows():
        return [SimpleNamespace(id=number, as_completed_date="2026-12-10" if name == "기사님이 끝낸 건" else None)
                for name, number in ids.items()]

    answer, sent = _both(
        lambda: old_display.batch_resolve_as_compare_photos(rows(), db_session),
        lambda: new_photos.batch_resolve_as_compare_photos(rows(), db_session))
    assert len(sent) == 1
    pair = answer[ids["기사님이 끝낸 건"]]
    assert (len(pair["before"]), [photo["name"] for photo in pair["after"]]) == (1, ["당일.png", "다음 날.png"])
    assert _both(lambda: old_display.batch_resolve_as_compare_photos([], db_session),
                 lambda: new_photos.batch_resolve_as_compare_photos([], db_session)) == ({}, [])


def test_compare_photos_with_odd_attachments():
    """올린 때가 없거나 줄에 없는 주문의 첨부도 옛것과 같게 다룬다."""
    def attachment(order_id, created):
        return OrderAttachment(order_id=order_id, filename="앞.jpg", file_type="image", storage_key="as/a.jpg",
                               category="as", created_at=created)

    found = [attachment(1, None), attachment(1, datetime.datetime(2026, 12, 10)), attachment(9, None)]
    query = SimpleNamespace(all=lambda: found)
    query.filter = query.order_by = lambda *_: query
    db = SimpleNamespace(query=lambda *_: query)
    rows = [SimpleNamespace(id=1, as_completed_date="2026-12-10")]
    answer = new_photos.batch_resolve_as_compare_photos(rows, db)
    assert answer == old_display.batch_resolve_as_compare_photos(rows, db)
    assert (list(answer), len(answer[1]["before"]), len(answer[1]["after"])) == ([1], 1, 1)


def test_orders_with_photos(ids):
    """AS 첨부가 있는 주문만 고르고, 물을 주문이 없으면 묻지 않는다."""
    answer, sent = sql_of(engine, lambda: new_photos.orders_with_as_photos(list(ids.values()), db_session))
    assert answer == {ids[name] for name in ("비용 유상 확정", "비용 유상 미확정", "비용 미정", "기사님이 끝낸 건")}
    assert len(sent) == 1
    assert sql_of(engine, lambda: new_photos.orders_with_as_photos([], db_session)) == (set(), [])


@pytest.mark.parametrize("dialect_name", list(DIALECTS))
@pytest.mark.parametrize("name", [
    "_sales_delivery_expr", "_display_customer_name_expr", "_display_manager_name_expr", "_display_phone_expr",
    "_display_address_expr", "_as_pending_expr", "_as_visit_date_expr", "_as_availability_days_expr",
    "_as_availability_time_expr", "_as_billing_type_expr", "_as_billing_confirmed_expr",
])
def test_field_expressions(name, dialect_name):
    """찾기와 거르기에 쓰는 칸마다 DB 별로 같은 SQL 을 만든다."""
    old_text = _sql_text(getattr(old_expr, name)(dialect_name=dialect_name), dialect_name)
    assert _sql_text(getattr(new_expr, name_in(new_expr, name))(dialect_name=dialect_name), dialect_name) == old_text


@pytest.mark.parametrize("options", [{}, {"use_postgres_regex": True}])
def test_compact_expression(options):
    """빈칸을 없애고 견주는 식이 정규식을 쓰든 안 쓰든 같다."""
    old_text = _sql_text(old_expr._sql_compact(Order.address, **options), "postgresql")
    assert _sql_text(new_expr.sql_compact(Order.address, **options), "postgresql") == old_text


@pytest.mark.parametrize("status", ["AS", "AS_RECEIVED", " AS_COMPLETED ", "DRAWING", "", None])
def test_status_filter(status):
    """AS 상태로 거르는 조건이 같고, AS 가 아닌 상태면 조건이 없다."""
    old_rule = old_expr.erp_as_status_filter_condition(status)
    new_rule = new_expr.erp_as_status_filter_condition(status)
    assert (new_rule is None) is (old_rule is None) is ("AS" not in (status or ""))
    if new_rule is not None:
        assert _sql_text(new_rule, "sqlite") == _sql_text(old_rule, "sqlite")


def test_counts(ids):
    """한 번에 세는 건수가 같고, 맞는 주문이 없으면 0 이다."""
    rules = [("all_orders", Order.id > 0), ("no_orders", Order.id < 0)]
    counts, _sql = _both(
        lambda: old_expr._count_cases(db_session.query(Order), *rules),
        lambda: new_expr.count_cases(db_session.query(Order), *rules),
    )
    assert counts == {"all_orders": db_session.query(Order).count(), "no_orders": 0}


def test_expression_defaults():
    """값을 안 넘겼을 때 쓰는 기본값이 식마다 옛것과 같다."""
    names = [name for name, value in vars(old_expr).items()
             if inspect.isfunction(value) and value.__module__ == old_expr.__name__ and name_in(new_expr, name)]
    assert len(names) > 20
    for name in names:
        old_values = [(p.name, p.default) for p in inspect.signature(getattr(old_expr, name)).parameters.values()]
        assert [(p.name, p.default) for p in inspect.signature(getattr(new_expr, name_in(new_expr, name))).parameters.values()] == old_values, name
