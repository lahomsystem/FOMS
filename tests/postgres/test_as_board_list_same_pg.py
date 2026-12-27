"""AS 목록의 조회를 나눈 새 함수가 PostgreSQL 에서도 옛 함수와 같은 SQL · 같은 답을 내는지 본다."""

from __future__ import annotations

import pytest

from foms.areas.as_board.queries import expr as new_expr, tabs as new_tabs
from foms.areas.as_board.service import rows as new_rows
from foms.services import (
    as_dashboard_display as old_rows,
    as_dashboard_helpers as old_expr,
    as_dashboard_read_model as old_tabs,
)
from models import Order
from tests.areas.as_board.list_samples import TODAY, seed_orders, sql_of
from tests.support.as_visits_paths import name_in


def _undoing(session, call):
    """부른 뒤 저장을 되돌려, 다음에 부르는 함수가 같은 자리에서 시작하게 한다."""
    session.expunge_all()
    point = session.begin_nested()
    with session.no_autoflush:  # 앱의 세션도 조회하면서 저장하지 않는다
        answer = sql_of(session.connection(), call)
    session.expunge_all()
    point.rollback()
    return answer


@pytest.mark.parametrize("use_regex", [True, False])
def test_as_text(pg_session, use_regex):
    """AS 내용과 기록 글을 꺼낸 값. 정규식을 쓰면 HTML 태그가 빠진다."""
    ids = seed_orders(pg_session)

    def read(module):
        options = {"dialect_name": "postgresql", "use_postgres_regex": use_regex}
        columns = [module._as_content_expr(**options), module._as_content_expr("as_content_2", **options),
                   module._as_log_text_expr(**options), getattr(module, name_in(module, "_combined_as_content_expr"))(**options)]
        found = pg_session.query(Order.id, *columns).filter(Order.id.in_(ids.values())).order_by(Order.id).all()
        return {row[0]: tuple(row[1:]) for row in found}

    after = _undoing(pg_session, lambda: read(new_expr))
    assert after == _undoing(pg_session, lambda: read(old_expr))
    content = after[0][ids["AS 내용 둘과 기록"]][0]
    assert ("<b>" in content) is not use_regex
    assert after[0][ids["AS 내용 둘과 기록"]][2]


@pytest.mark.parametrize(("tab", "bucket"), [("incomplete", "pending"), ("completed", None)])
def test_tab_counts(pg_session, tab, bucket):
    """탭과 묶음마다 센 건수."""
    ids = seed_orders(pg_session)

    def count(module):
        conditions = module.build_as_tab_query_conditions(dialect_name="postgresql")
        conditions.pop("billing_filters")
        query = pg_session.query(Order).filter(Order.id.in_(ids.values()))
        context = module.build_as_tab_count_context(query, tab=tab, bucket=bucket, **conditions)
        return {name: value for name, value in context.items() if name != "incomplete_buckets"}

    after = _undoing(pg_session, lambda: count(new_tabs))
    assert after == _undoing(pg_session, lambda: count(old_tabs))
    assert len(after[1]) == 1
    assert all(after[0]["as_incomplete_summary"].values())


@pytest.mark.parametrize("phone", [True, False])
def test_every_row_value(pg_session, monkeypatch, phone):
    """줄마다 붙은 값 · 띠 값 · SQL 의 글과 차례."""
    monkeypatch.setenv("FOMS_V3_AS_THUMB_ENABLED", "true")
    ids = seed_orders(pg_session)
    results = []
    for module in (old_rows, new_rows):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)

        def fill(module=module):
            found = pg_session.query(Order).filter(Order.id.in_(ids.values())).order_by(Order.id).all()
            banner = module.apply_as_dashboard_row_display_fields(found, pg_session, mobile_v2_active=phone)
            return banner, {order.id: {k: v for k, v in vars(order).items() if k != "_sa_instance_state"}
                            for order in found}

        results.append(_undoing(pg_session, fill))
    assert results[1] == results[0]
    assert results[1][0][0]["sales_delivery_summary"]["drift"] == 6
