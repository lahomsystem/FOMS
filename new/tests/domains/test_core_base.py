"""foms/core 의 문이 옛 함수와 같은 답을 내는지 확인한다."""

from __future__ import annotations

import datetime
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import gevent
import pytest
from flask import g, request_finished, session
from sqlalchemy.exc import OperationalError

import db as old_db
import wdcalculator_db
from foms.api.files import routes as old_files
from foms.core import answers, auth, clock, company, files, money, order_doc
from foms.core import db as core_db
from foms.platform import db_lock_timeout
from foms.services import (
    datetime_kst,
    erp_display,
    estimate_service,
    order_date_sync,
    settlement_aggregation,
)
from foms.services.brain import display as brain_display
from foms.services.cs_agent import image_preread, loop, realtime
from foms.services.integrations.naver_commerce import settle_sync_lock
from foms.services.orders import revision
from foms.web.cs import completion_dashboard
from models import Order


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


def test_company_has_its_korean_and_english_names():
    now = company.current_company()

    assert brain_display.BRAND_LABELS[now.english_name] == now.name == "하우드"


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


def test_requests_without_login_and_background_work_run_as_the_first_company(app):
    seen = []

    def remember(_app, response):
        seen.append((response.status_code, company.current_company().id))

    with request_finished.connected_to(remember, app), app.test_client() as visitor:
        visitor.post("/api/channel/webhooks", json={})
        visitor.get("/s/no-such-token")
    with ThreadPoolExecutor(1) as worker:
        background = worker.submit(company.current_company).result(timeout=5)

    assert seen == [(401, 1), (404, 1)]
    assert background.id == 1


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
        with app.test_request_context("/"):
            for hand_out in (core_db.get_db, core_db.get_estimate_db):
                with pytest.raises(LookupError):
                    hand_out()
    finally:
        company.company_id.reset(token)


def test_db_hands_out_the_old_names(app):
    assert (core_db.db_session, core_db.engine, core_db.Base) == (old_db.db_session, old_db.engine, old_db.Base)
    with app.test_request_context("/"):
        assert core_db.get_estimate_db() is wdcalculator_db.get_wdcalculator_db()


def test_only_one_place_holds_a_named_lock_at_a_time():
    db = old_db.db_session

    with core_db.hold_lock(db, "core_base_test") as first, core_db.hold_lock(db, "core_base_test") as second:
        with core_db.hold_lock(db, "core_base_other") as other:
            assert (first, second, other) == (True, False, True)
    with pytest.raises(ValueError), core_db.hold_lock(db, "core_base_test"):
        raise ValueError
    with core_db.hold_lock(db, "core_base_test") as again:
        assert again is True


def test_waiting_too_long_for_a_lock_is_told_like_the_old_way():
    assert core_db.is_lock_wait_timeout is db_lock_timeout.is_lock_wait_timeout
    assert core_db.lock_wait_timeout_payload is db_lock_timeout.lock_wait_timeout_payload


def _postgres(got: bool, unlock: object) -> mock.MagicMock:
    """잠금을 묻는 말에 `got`, 푸는 말에 `unlock` 을 답하는 가짜 PostgreSQL."""
    bind = mock.MagicMock()
    bind.dialect.name = "postgresql"
    answers_in_turn = [mock.DEFAULT, mock.Mock(**{"scalar.return_value": got})]
    failed = isinstance(unlock, Exception)
    answers_in_turn.append(unlock if failed else mock.Mock(**{"scalar.return_value": unlock}))
    bind.connect.return_value.__enter__.return_value.execute.side_effect = answers_in_turn
    return bind


def _said(bind: mock.MagicMock) -> list[tuple]:
    conn = bind.connect.return_value.__enter__.return_value
    return [(name, *map(str, args)) for name, args, _kwargs in conn.method_calls]


@pytest.mark.parametrize(
    ("name", "old_key"),
    [
        ("cs_agent_loop", loop.LEADER_LOCK_KEY),
        ("cs_agent_realtime", realtime.REALTIME_LOCK_KEY),
        ("cs_agent_image_read", image_preread.PREREAD_LOCK_KEY),
        ("naver_settle_sync", settle_sync_lock.SETTLE_SYNC_LOCK_KEY),
    ],
)
@pytest.mark.parametrize(
    ("got", "unlock"),
    [(True, True), (True, False), (False, None), (True, OperationalError("unlock", {}, Exception()))],
)
def test_named_lock_tells_postgres_the_same_words_as_the_old_lock(name, old_key, got, unlock):
    old, new = _postgres(got, unlock), _postgres(got, unlock)

    with loop.leader_lock(old, old_key) as old_held:
        pass
    with core_db.hold_lock(mock.Mock(**{"get_bind.return_value": new}), name) as new_held:
        pass

    assert new_held is old_held is got
    assert _said(new) == _said(old)
    assert (("invalidate",) in _said(new)) is (got and unlock is not True)


# --- auth ------------------------------------------------------------------

#: 옛 함수를 그대로 옮긴 것이라, 같은 요청에서 둘의 답이 같아야 한다.
BOTH_ACTORS = (auth.event_actor_and_source, order_date_sync._resolve_event_actor_and_source)


def test_event_actor_outside_a_request_is_the_system():
    assert [ask() for ask in BOTH_ACTORS] == [(None, "system")] * 2


@pytest.mark.parametrize(("user_id", "actor"), [(7, 7), ("12", 12), (" 5 ", 5), ("abc", None), (-3, None), (0, None), (None, None)])
def test_event_actor_reads_the_signed_in_user_like_the_old_one(app, user_id, actor):
    with app.test_request_context("/nowhere"):
        session["user_id"] = user_id

        assert [ask() for ask in BOTH_ACTORS] == [(actor, "/nowhere")] * 2


@pytest.mark.parametrize(("path", "source"), [("/login", "auth.login"), ("/" + "a" * 200, "/" + "a" * 79)])
def test_event_source_is_the_route_name_or_a_shortened_address(app, path, source):
    with app.test_request_context(path):
        assert [ask() for ask in BOTH_ACTORS] == [(None, source)] * 2


def test_event_actor_failure_is_logged_under_the_old_name_and_not_raised(app, caplog):
    old_name = "foms.services.order_date_sync"
    with app.test_request_context("/"), caplog.at_level(logging.DEBUG):
        session["user_id"] = "²"  # 숫자로 보이지만 int 로 바꿀 수 없는 글자
        answers_given = [ask() for ask in BOTH_ACTORS] + [ask("[PaymentSync]", logging.getLogger("payment")) for ask in BOTH_ACTORS]

    logged = [(r.name, r.getMessage().split()[0]) for r in caplog.records if "actor resolve skipped" in r.getMessage()]
    assert answers_given == [(None, "system")] * 4
    assert logged == [(old_name, "[DateSync]")] * 2 + [("payment", "[PaymentSync]")] * 2


# --- clock -----------------------------------------------------------------

@pytest.mark.parametrize(
    "name",
    [
        "coerce_date", "format_datetime_kst", "get_today_kst", "md_hm", "now_kst", "now_utc_naive",
        "parse_datetime_utc", "parse_iso_as_utc", "to_utc_naive",
    ],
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


# --- files -----------------------------------------------------------------

@pytest.mark.parametrize("key", ["orders/1/photo.jpg", "orders/1/한글 이름.pdf", ""])
def test_file_addresses_match_the_old_ones(key):
    assert files.file_view_url(key) == old_files.build_file_view_url(key)
    assert files.file_download_url(key) == old_files.build_file_download_url(key)


# --- answers ---------------------------------------------------------------

def test_answers_have_the_same_three_boxes(app):
    with app.test_request_context():
        assert answers.done({"id": 1}).get_json() == {"success": True, "data": {"id": 1}, "error": None}
        assert answers.done().get_json() == {"success": True, "data": None, "error": None}
        answer, status = answers.refused("권한이 없습니다.", 403)
        assert answer.get_json() == {"success": False, "data": None, "error": "권한이 없습니다."}
        assert status == 403
