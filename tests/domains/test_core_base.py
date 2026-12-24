"""foms/core 의 문이 옛 함수와 같은 답을 내는지 확인한다."""

from __future__ import annotations

import datetime
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import gevent
import pytest
from flask import g, get_flashed_messages, session

import db as old_db
from foms.api.files import routes as old_files
from foms.core import answers, auth, clock, company, files, jobs, money, order_doc, settings
from foms.core import db as core_db
from foms.services import (
    datetime_kst,
    erp_display,
    estimate_service,
    security_log_writer,
    settlement_aggregation,
    settlement_channel_access,
)
from foms.services.jobs import queue
from foms.services.orders import revision
from foms.web.auth import routes as old_auth
from foms.web.cs import completion_dashboard
from models import Order, SystemSetting


# --- company ---------------------------------------------------------------

def test_company_defaults_to_first_company_with_old_brand_words():
    now = company.current_company()

    assert now.id == 1
    assert now.brand_keyword == settlement_aggregation._LAHOM_ORDERER_KEYWORD
    assert (now.other_label, now.brand_label) == tuple(
        label for _key, label in settlement_aggregation.BRAND_CHANNELS
    )


def test_company_series_table_keeps_the_old_order():
    codes = [code for code, _label, _words in company.current_company().series_rules]

    assert codes == [
        "LORA", "BOTTEGA", "LUNA", "HABAN", "MONTA", "IRIS", "MONET", "LIRA", "HAUD", "MOCHA", "JENA",
        "MAGAZINE", "SWANY", "VANILLA", "ARA", "PRIMO", "CONVERTIBLE", "LUMI", "WINDOW", "ROUND", "LED",
    ]
    for code, label, words in company.current_company().series_rules:
        assert words == (("리라", "린다") if code == "LIRA" else ("윈도우",) if code == "WINDOW" else (label,))


def test_company_names_the_models_that_mean_sliding_when_a_digit_follows():
    assert company.current_company().sliding_model_names == ("스와니", "루나", "모카")


def test_unknown_company_stops_instead_of_using_another_one():
    token = company.company_id.set(999)
    try:
        with pytest.raises(LookupError):
            company.current_company()
    finally:
        company.company_id.reset(token)


def test_company_does_not_leak_between_threads():
    both_set = threading.Barrier(2, timeout=5)

    def request(number: int) -> int:
        company.company_id.set(number)
        both_set.wait()
        return company.company_id.get()

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(request, [1, 2])) == [1, 2]
    assert company.company_id.get() == 1


def test_company_does_not_leak_between_greenlets():
    def request(number: int) -> int:
        company.company_id.set(number)
        gevent.sleep(0)
        return company.company_id.get()

    jobs = [gevent.spawn(request, number) for number in (1, 2, 3)]
    gevent.joinall(jobs, timeout=5, raise_error=True)

    assert [job.value for job in jobs] == [1, 2, 3]
    assert company.company_id.get() == 1


# --- db --------------------------------------------------------------------

def test_db_is_the_session_the_old_code_uses(app):
    with app.test_request_context("/"):
        assert core_db.get_db() is old_db.get_db()
        assert g.db is old_db.db_session


def test_db_refuses_unknown_company(app):
    token = company.company_id.set(999)
    try:
        with app.test_request_context("/"), pytest.raises(LookupError):
            core_db.get_db()
    finally:
        company.company_id.reset(token)


# --- clock -----------------------------------------------------------------

@pytest.mark.parametrize(
    "name",
    ["format_datetime_kst", "get_today_kst", "now_kst", "now_utc_naive", "to_utc_naive"],
)
def test_clock_hands_out_the_old_functions(name):
    assert getattr(clock, name) is getattr(datetime_kst, name)


def test_server_now_is_the_plain_server_time():
    before = datetime.datetime.now()
    now = clock.server_now()

    assert now.tzinfo is None
    assert before <= now <= datetime.datetime.now()


# --- money -----------------------------------------------------------------

@pytest.mark.parametrize(
    ("total", "deposit", "discount", "left", "extra"),
    [
        (1_000_000, 300_000, 0, 700_000, 0),
        (1_000_000, 300_000, 200_000, 500_000, 0),
        (1_000_000, 1_000_000, 0, 0, 0),
        (1_000_000, 900_000, 200_000, 0, 100_000),
        (0, 300_000, 0, 0, 0),
        (None, None, None, 0, 0),
    ],
)
def test_balance_and_overpaid_match_the_old_sums(total, deposit, discount, left, extra):
    given = (total, deposit, discount)

    assert money.balance(*given) == estimate_service._balance_after_payments(*given) == left
    assert money.overpaid(*given) == estimate_service._overpaid_after_payments(*given) == extra


def test_discount_can_be_left_out():
    assert money.balance(1_000, 1_500) == 0
    assert money.overpaid(1_000, 1_500) == 500


@pytest.mark.parametrize("value", [None, 0, 999, 1_000, 12_345_678, -5_000])
def test_won_looks_like_the_old_screen(value):
    assert money.won(value) == completion_dashboard._format_krw(value)


# --- order_doc -------------------------------------------------------------

@pytest.mark.parametrize(
    ("name", "old"),
    [
        ("read_doc", erp_display._ensure_dict),
        ("item_price", erp_display._erp_coerce_item_price_krw),
        ("deposit_amount", erp_display.erp_deposit_amount_from_structured),
        ("shipping_price", erp_display.erp_shipping_price_from_structured),
        ("lock_order_row", revision.lock_order_row),
        ("execute_order_mutation", revision.execute_order_mutation),
        ("RevisionError", revision.RevisionError),
    ],
)
def test_order_doc_hands_out_the_old_functions(name, old):
    assert getattr(order_doc, name) is old


def _saved_order() -> Order:
    order = Order(
        received_date="2026-04-07",
        customer_name="시험손님가",
        phone="010-0000-0000",
        address="서울 어딘가 1",
        product="붙박이장",
        status="COMPLETED",
        is_erp_order=True,
        structured_data={"settlement": {"deductions": []}},
    )
    old_db.db_session.add(order)
    old_db.db_session.commit()
    return order


def test_editing_inside_the_locked_write_saves_and_raises_the_version(app):
    order = _saved_order()
    order_id, version = order.id, order.mutation_version

    def add_deduction(_session, locked):
        with order_doc.editing(locked[0]) as doc:
            doc["settlement"]["deductions"].append({"amount": 5_000})
        return {order_id: [f"ORDER_DETAIL:{order_id}"]}

    order_doc.execute_order_mutation(
        old_db.db_session, actor_user_id=1, policy_id="CORE_BASE_TEST", order_ids=[order_id],
        scope_hash="0" * 64, request_hash="1" * 64, mutation=add_deduction,
    )
    old_db.db_session.commit()
    old_db.db_session.expire_all()

    saved = old_db.db_session.get(Order, order_id)
    assert saved.structured_data == {"settlement": {"deductions": [{"amount": 5_000}]}}
    assert saved.mutation_version == version + 1


@pytest.mark.parametrize("stored", [None, "", "{깨진 글"])
def test_editing_starts_from_an_empty_document_when_nothing_readable_is_stored(app, stored):
    order = _saved_order()
    order.structured_data = stored

    with order_doc.editing(order) as doc:
        doc["memo"] = "새 글"

    assert order.structured_data == {"memo": "새 글"}


def test_editing_leaves_the_order_alone_when_it_fails(app):
    order = _saved_order()

    with pytest.raises(ValueError), order_doc.editing(order) as doc:
        doc["settlement"]["deductions"].append({"amount": 5_000})
        raise ValueError

    assert order.structured_data == {"settlement": {"deductions": []}}
    assert order not in old_db.db_session.dirty


# --- auth ------------------------------------------------------------------

def _person(role="STAFF", team=None, is_active=True) -> SimpleNamespace:
    return SimpleNamespace(role=role, team=team, is_active=is_active)


def _visit(app, guard, path, user_id, user):
    """`guard` 를 씌운 화면을 열어 보고 (답, 갈 주소, 알림 글, 남은 세션)을 돌려준다."""
    with app.test_request_context(path):
        if user_id is not None:
            session["user_id"] = user_id
        g.current_user = user
        answer = guard(lambda number: f"화면 {number}")(7)
        place = getattr(answer, "location", None)
        body = answer if place is None else answer.status_code
        return body, place, get_flashed_messages(with_categories=True), dict(session)


@pytest.mark.parametrize(
    "path", ["/", "/settlement?month=2026-04&q=%ED%95%9C%EA%B8%80", "/a?x=%FF"]
)
@pytest.mark.parametrize(
    ("user_id", "user", "gets_in"),
    [
        (None, None, False),
        (1, None, False),
        (1, _person(is_active=False), False),
        (1, _person(), True),
    ],
)
def test_login_required_does_what_the_old_one_does(app, path, user_id, user, gets_in):
    new = _visit(app, auth.login_required, path, user_id, user)

    assert new == _visit(app, old_auth.login_required, path, user_id, user)
    assert (new[0] == "화면 7") is gets_in


def test_login_required_drops_broken_letters_from_the_address(app):
    with app.test_request_context(environ_overrides={"QUERY_STRING": "q=가".encode()[:-1].decode("latin-1")}):
        answer = auth.login_required(lambda: "화면")()

    assert answer.location.endswith("next=/?q%3D")


def test_login_required_keeps_the_view_name():
    def settlement_page():
        """정산 화면."""

    assert auth.login_required(settlement_page).__name__ == "settlement_page"


def test_current_user_is_the_person_the_request_loaded(app):
    person = _person()
    with app.test_request_context("/"):
        assert auth.current_user() is None
        g.current_user = person
        assert auth.current_user() is person


@pytest.mark.parametrize(
    ("user", "allowed"),
    [
        (None, False),
        (_person("ADMIN"), True),
        (_person(" admin ", "CS"), True),
        (_person("ADMIN", is_active=False), False),
        (_person("STAFF", "ACCOUNTING"), True),
        (_person("MANAGER", "accounting"), True),
        (_person("MANAGER", "CS"), False),
        (_person("STAFF"), False),
        (_person("VIEWER", "ACCOUNTING"), False),
        (_person("SALES", "ACCOUNTING"), False),
        (_person("DRAWING", "ACCOUNTING"), False),
        (_person(None, "ACCOUNTING"), False),
        (SimpleNamespace(role="STAFF", team="ACCOUNTING"), True),
    ],
)
def test_who_may_see_settlement(user, allowed):
    assert auth.is_accounting_or_admin(user) is allowed


def test_old_names_still_point_here():
    assert settlement_channel_access.is_accounting_or_admin is auth.is_accounting_or_admin
    assert settlement_channel_access.ACCOUNTING_TEAM == auth.ACCOUNTING_TEAM == "ACCOUNTING"
    assert auth.log_access is security_log_writer.record_security_log


# --- jobs ------------------------------------------------------------------

def test_jobs_hands_out_the_old_functions():
    assert jobs.enqueue_naver_settle_sync is queue.enqueue_naver_settle_sync
    assert jobs.SETTLE_ENQUEUE_QUEUED == queue.SETTLE_ENQUEUE_QUEUED
    assert jobs.NAVER_SETTLE_JOB_ID == queue._SETTLE_SYNC_JOB_ID


# --- files -----------------------------------------------------------------

@pytest.mark.parametrize("key", ["orders/1/photo.jpg", "orders/1/한글 이름.pdf", ""])
def test_file_addresses_match_the_old_ones(key):
    assert files.file_view_url(key) == old_files.build_file_view_url(key)
    assert files.file_download_url(key) == old_files.build_file_download_url(key)


# --- settings --------------------------------------------------------------

@pytest.mark.parametrize(("stored", "read"), [({"state": "ok"}, {"state": "ok"}), ([1, 2], {}), (None, {})])
def test_read_setting_gives_the_saved_value_or_nothing(app, stored, read):
    old_db.db_session.add(SystemSetting(setting_key="core_base_test", setting_value=stored))
    old_db.db_session.commit()

    assert settings.read_setting(old_db.db_session, "core_base_test") == read
    assert settings.read_setting(old_db.db_session, "없는 이름") == {}


# --- answers ---------------------------------------------------------------

def test_answers_have_the_same_three_boxes(app):
    with app.test_request_context():
        assert answers.done({"id": 1}).get_json() == {"success": True, "data": {"id": 1}, "error": None}
        assert answers.done().get_json() == {"success": True, "data": None, "error": None}
        answer, status = answers.refused("권한이 없습니다.", 403)
        assert answer.get_json() == {"success": False, "data": None, "error": "권한이 없습니다."}
        assert status == 403
