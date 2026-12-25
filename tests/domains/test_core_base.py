"""foms/core 의 문이 옛 함수와 같은 답을 내는지 확인한다."""

from __future__ import annotations

import datetime
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import gevent
import pytest
from flask import g, request_finished
from sqlalchemy.exc import OperationalError

import db as old_db
import wdcalculator_db
from foms.api.files import routes as old_files
from foms.core import answers, clock, company, files, jobs, money, order_doc, settings
from foms.core import db as core_db
from foms.platform import db_lock_timeout
from foms.services import (
    datetime_kst,
    erp_display,
    estimate_service,
    feature_flags,
    settlement_aggregation,
    shipment_reference,
)
from foms.services.brain import display as brain_display
from foms.services.common import business_calendar
from foms.services.cs_agent import image_preread, loop, memo, realtime
from foms.services.integrations.naver_commerce import settle_sync_lock
from foms.services.jobs import queue
from foms.services.orders import revision
from foms.web.cs import completion_dashboard
from models import Order, SystemSetting, User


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
        with app.test_request_context("/"), pytest.raises(LookupError):
            core_db.get_db()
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


def test_write_setting_keeps_its_own_copy_and_counts_versions(app):
    db = old_db.db_session
    value = {"목록": [1]}
    settings.write_setting(db, "core_base_test", value)
    value["목록"].append(2)
    assert db.get(SystemSetting, "core_base_test").version == 1
    db.commit()

    now = settings.locked_setting(db, "core_base_test")
    now["목록"].append(3)
    assert settings.locked_setting(db, "core_base_test") == {"목록": [1]}
    row = db.get(SystemSetting, "core_base_test")
    settings.write_setting(db, "core_base_test", now)
    now["목록"].append(4)
    assert row.setting_value == {"목록": [1, 3]}
    assert settings.locked_setting(db, "core_base_test") == {"목록": [1, 3]}
    db.commit()
    db.expire_all()

    saved = db.get(SystemSetting, "core_base_test")
    assert saved.setting_value == {"목록": [1, 3]}
    assert saved.version == 2


@pytest.mark.parametrize(("saved_times", "seen"), [(0, 0), (0, 1), (2, 2), (2, 1), (2, 3)])
def test_a_stale_version_is_refused_like_the_old_shipment_settings(app, saved_times, seen):
    db = old_db.db_session
    old_key = shipment_reference.SHIPMENT_REFERENCE_SETTING_KEY
    actor = User(username="core_base_actor", password="x", name="시험직원", role="ADMIN")
    db.add(actor)
    db.commit()

    def old(version):
        shipment_reference.update_shipment_reference_lists(
            db, actor_user_id=actor.id, payload={}, if_match_version=version)

    def new(version):
        settings.write_setting(db, "core_base_test", {"판": version}, expected_version=version)

    def answer(write, key):
        """`seen` 판을 읽은 화면이 저장할 때의 (답, 상태, 까닭, 지금 판)과 그 뒤 저장된 판."""
        for version in range(saved_times):
            write(version)
        db.commit()
        refused = None
        try:
            write(seen)
            db.commit()
        except (settings.SettingConflictError, shipment_reference.ShipmentReferenceConflictError) as error:
            db.rollback()
            refused = (str(error), error.status_code, error.error_code, error.current_version)
        return refused, getattr(db.get(SystemSetting, key, populate_existing=True), "version", 0)

    got = answer(new, "core_base_test")

    assert got == answer(old, old_key)
    assert (got[0] is None) is (seen == saved_times)
    if saved_times:
        assert settings.read_setting(db, "core_base_test") == {"판": seen if got[0] is None else 1}


def test_data_file_is_found_from_any_folder(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    assert settings.data_file("holidays_kr_2026.json") == business_calendar.DATA_DIR / "holidays_kr_2026.json"
    assert settings.data_file("products.json").is_file()


def test_setting_version_is_the_one_a_screen_sends_back(app):
    db = old_db.db_session
    assert settings.setting_version(db, "core_base_test") == 0

    for expected in (1, 2):
        settings.write_setting(db, "core_base_test", {}, expected_version=settings.setting_version(db, "core_base_test"))
        assert settings.setting_version(db, "core_base_test") == expected


def test_setting_changes_wait_for_the_caller_to_commit(app):
    db = old_db.db_session
    db.add(SystemSetting(setting_key="core_base_other"))
    db.flush()  # SQLite 는 먼저 쓴 것이 있어야 안쪽 저장까지 함께 되돌린다.
    assert settings.locked_setting(db, "core_base_test") == {}
    settings.write_setting(db, "core_base_test", {"state": "ok"})
    db.rollback()

    assert db.get(SystemSetting, "core_base_test") is None


def test_locked_setting_reads_what_someone_else_just_saved(app):
    db = old_db.db_session
    settings.write_setting(db, "core_base_test", {"state": "앞"})
    db.commit()
    assert settings.read_setting(db, "core_base_test") == {"state": "앞"}
    table = SystemSetting.__table__
    db.execute(table.update().where(table.c.setting_key == "core_base_test").values(setting_value={"state": "뒤"}))

    assert settings.locked_setting(db, "core_base_test") == {"state": "뒤"}


@pytest.mark.parametrize(("stored", "read"), [(None, "처음 값"), ("  ", "처음 값"), (" 값 ", "값")])
def test_env_text_trims_and_falls_back(monkeypatch, stored, read):
    monkeypatch.delenv("CORE_BASE_TEST", raising=False)
    if stored is not None:
        monkeypatch.setenv("CORE_BASE_TEST", stored)

    assert settings.env_text("CORE_BASE_TEST", "처음 값") == read
    assert settings.flag is settings.env_bool is feature_flags.env_bool


@pytest.mark.parametrize(
    ("project", "forced", "railway", "production"),
    [
        ("FOMS-PRODUCTION", "", "production", True),
        ("FOMS-DEV", "", "production", False),
        ("FOMS-DEV", "production", "production", False),
        ("FOMS-PRODUCTION", "staging", "production", False),
        ("foms-production", "", "production", False),
        ("", "", "production", False),
        ("", "", "", False),
    ],
)
def test_production_is_judged_like_the_old_way(monkeypatch, project, forced, railway, production):
    monkeypatch.setenv("RAILWAY_PROJECT_NAME", project)
    monkeypatch.setenv("FOMS_ENV", forced)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", railway)

    assert settings.is_production() is memo.is_production() is production


# --- answers ---------------------------------------------------------------

def test_answers_have_the_same_three_boxes(app):
    with app.test_request_context():
        assert answers.done({"id": 1}).get_json() == {"success": True, "data": {"id": 1}, "error": None}
        assert answers.done().get_json() == {"success": True, "data": None, "error": None}
        answer, status = answers.refused("권한이 없습니다.", 403)
        assert answer.get_json() == {"success": False, "data": None, "error": "권한이 없습니다."}
        assert status == 403
