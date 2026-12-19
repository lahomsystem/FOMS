"""스모크: ERP 주문·출고 대시보드 공통 검색 서비스 정책 분리."""

from foms.services.erp_dashboard_search import (
    SHIPMENT_SEARCH_FOCUS_SCHEDULE_HALF_RANGE_DAYS,
    apply_legacy_dashboard_search_filter,
    erp_measurement_main_search_predicate,
    erp_order_dashboard_search_predicate,
)


def test_shipment_search_focus_half_range_is_stable_window() -> None:
    assert SHIPMENT_SEARCH_FOCUS_SCHEDULE_HALF_RANGE_DAYS == 730


def test_erp_order_dashboard_search_predicate_appends_blob_clause_when_enabled() -> None:
    narrow = erp_order_dashboard_search_predicate('%x%', include_structured_data_blob=False)
    wide = erp_order_dashboard_search_predicate('%x%', include_structured_data_blob=True)
    assert len(wide.clauses) == len(narrow.clauses) + 1


def test_erp_order_dashboard_search_predicate_customer_contact_only_omits_manager() -> None:
    full = erp_order_dashboard_search_predicate('%x%')
    narrow = erp_order_dashboard_search_predicate('%x%', customer_contact_only=True)
    assert len(narrow.clauses) < len(full.clauses)
    narrow_sql = str(narrow.compile(compile_kwargs={"literal_binds": True}))
    assert "manager_name" not in narrow_sql
    assert "customer_name" in narrow_sql


def test_erp_order_dashboard_search_predicate_uses_phone_digits_index_for_digit_query() -> None:
    pred = erp_order_dashboard_search_predicate(
        '%0101234%',
        customer_contact_only=True,
        raw_query='0101234',
    )
    sql = str(pred.compile(compile_kwargs={"literal_binds": True}))
    assert "erp_phone_digits" in sql


def test_erp_measurement_main_search_predicate_includes_manager_not_phone() -> None:
    pred = erp_measurement_main_search_predicate('%test%')
    sql = str(pred.compile(compile_kwargs={"literal_binds": True}))
    assert "manager_name" in sql
    assert "erp_phone_digits" not in sql
    assert "phone" not in sql.replace("manager_name", "")


def test_apply_legacy_dashboard_search_filter_adds_extra_columns() -> None:
    from models import Order

    class _Q:
        def __init__(self):
            self.filters = []

        def filter(self, *args):
            self.filters.append(args)
            return self

    q = _Q()
    apply_legacy_dashboard_search_filter(
        q,
        'abc',
        extra_columns=(Order.product,),
        include_phone=False,
        include_manager=True,
    )
    assert q.filters
    sql = str(q.filters[0][0].compile(compile_kwargs={"literal_binds": True}))
    assert "product" in sql
    assert "manager_name" in sql


def test_erp_order_dashboard_search_predicate_covers_buyer_axis() -> None:
    """ORDERER-AXIS-01: 주문한 사람(parties.buyer)도 검색 후보다.

    발주사 자리에서 갈라져 나온 값이라 여기 없으면 수집 주문을 주문자 이름·번호로 찾던
    동작이 조용히 사라진다.
    """
    sql = str(erp_order_dashboard_search_predicate('%x%').compile(
        compile_kwargs={"literal_binds": True}))
    assert "'buyer'" in sql and "'name'" in sql
    assert sql.count("'buyer'") >= 2  # name · phone


def test_short_term_pattern_rules() -> None:
    from foms.services.erp_search_text_column import short_term_pattern

    assert short_term_pattern('%김%') and short_term_pattern('%김민%') and short_term_pattern('%1%')
    assert not short_term_pattern('%김민준%') and not short_term_pattern('%abc%')
    for unsafe in ('%a\\%%', '%\n%', '%a_%', '%%%', '%%'):
        assert not short_term_pattern(unsafe), unsafe


def test_short_term_keeps_old_branches_on_sqlite() -> None:
    """SQLite 에는 칸이 없다 — 짧은 낱말도 지금 가지 그대로."""
    clause = erp_order_dashboard_search_predicate('%김%', raw_query='김')
    assert len(clause.clauses) > 10
    assert "erp_search_text" not in str(clause.compile(compile_kwargs={"literal_binds": True}))


def test_short_term_uses_one_column_when_available(monkeypatch) -> None:
    from foms.services import erp_search_text_column as column_mod

    monkeypatch.setattr(column_mod, "short_term_column_available", lambda: True)
    full = str(erp_order_dashboard_search_predicate('%김%', raw_query='김').compile(compile_kwargs={"literal_binds": True}))
    assert "lower(orders.erp_search_text) LIKE" in full and "erp_search_text_contact" not in full
    contact = str(
        erp_order_dashboard_search_predicate('%김%', customer_contact_only=True, raw_query='김').compile(
            compile_kwargs={"literal_binds": True}
        )
    )
    assert "lower(orders.erp_search_text_contact) LIKE" in contact
    long_clause = erp_order_dashboard_search_predicate('%김민준%', raw_query='김민준')
    assert len(long_clause.clauses) > 10
    wide = erp_order_dashboard_search_predicate('%김%', include_structured_data_blob=True, raw_query='김')
    assert "erp_search_text" not in str(wide.compile(compile_kwargs={"literal_binds": True}))


def test_short_term_env_flag_off_forces_old_path(monkeypatch) -> None:
    from types import SimpleNamespace

    from foms.services import erp_search_text_column as column_mod

    fake_engine = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
    column_mod.set_probe_engine(fake_engine)
    monkeypatch.setattr(column_mod, "_columns_ready", lambda engine, known_filled: (True, True))
    try:
        on = erp_order_dashboard_search_predicate('%김%', raw_query='김')
        assert "erp_search_text" in str(on.compile(compile_kwargs={"literal_binds": True}))
        monkeypatch.setenv(column_mod.ENV_FLAG, "0")
        off = erp_order_dashboard_search_predicate('%김%', raw_query='김')
        assert len(off.clauses) > 10
    finally:
        column_mod.set_probe_engine(None)
