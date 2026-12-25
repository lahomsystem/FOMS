"""web DB 연결 상한 — env 가 PostgreSQL 연결 ``options`` 글자로 바뀌는지 (설계서 2026-12-21 3.1).

``db.apply_session_limits`` 는 env 를 인자로 받는 순수 함수라 실제 연결 없이 잰다. 실제로 끊기는지는
PG 레인 ``tests/postgres/test_db_connect_timeouts_pg.py`` 가 잰다.
"""

from __future__ import annotations

import pytest

from db import apply_session_limits
from foms.services.db_url_resolver import postgresql_connect_kwargs_from_url

BASE = {"host": "h", "dbname": "d", "user": "u"}
BOTH = "-c statement_timeout=60000 -c idle_in_transaction_session_timeout=300000"


def test_db_connect_env_becomes_options() -> None:
    env = {"FOMS_DB_STATEMENT_TIMEOUT_MS": "60000", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "300000"}
    assert apply_session_limits(BASE, env)["options"] == BOTH


def test_db_connect_only_one_limit() -> None:
    env = {"FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "300000"}
    assert apply_session_limits(BASE, env)["options"] == "-c idle_in_transaction_session_timeout=300000"


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"FOMS_DB_STATEMENT_TIMEOUT_MS": "0", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "0"},
        {"FOMS_DB_STATEMENT_TIMEOUT_MS": "", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "  "},
        {"FOMS_DB_STATEMENT_TIMEOUT_MS": "60s", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "-1"},
    ],
    ids=["없음", "0", "빈 값", "숫자 아님"],
)
def test_db_connect_no_limit_keeps_kwargs_unchanged(env) -> None:
    """음성 대조군: 상한이 없으면 지금과 똑같은 연결 인자 — ``options`` 칸 자체가 없다."""
    assert apply_session_limits(BASE, env) == BASE


def test_db_connect_no_limit_keeps_url_options_untouched() -> None:
    kw = {**BASE, "options": "-c search_path=x"}
    assert apply_session_limits(kw, {}) == kw


def test_db_connect_merges_with_url_options_url_last() -> None:
    """주소 쪽 ``options`` 는 뒤에 와서, 같은 설정이 겹치면 주소 값이 이긴다(PostgreSQL 은 뒤의 -c 를 쓴다)."""
    url = "postgresql://u:p@h:5432/d?options=-c%20statement_timeout%3D5000"
    kw = postgresql_connect_kwargs_from_url(url)
    assert kw["options"] == "-c statement_timeout=5000"
    env = {"FOMS_DB_STATEMENT_TIMEOUT_MS": "60000", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "300000"}
    out = apply_session_limits(kw, env)
    assert out["options"] == f"{BOTH} -c statement_timeout=5000"
    assert out["options"].rindex("statement_timeout=5000") > out["options"].rindex("statement_timeout=60000")


def test_db_connect_does_not_mutate_input() -> None:
    kw = dict(BASE)
    apply_session_limits(kw, {"FOMS_DB_STATEMENT_TIMEOUT_MS": "1000", "RAILWAY_SERVICE_NAME": "web"})
    assert kw == BASE


def test_db_connect_application_name_from_railway_service() -> None:
    out = apply_session_limits(BASE, {"RAILWAY_SERVICE_NAME": "web"})
    assert out == {**BASE, "application_name": "web"}


def test_db_connect_application_name_url_wins() -> None:
    kw = {**BASE, "application_name": "from-url"}
    assert apply_session_limits(kw, {"RAILWAY_SERVICE_NAME": "web"})["application_name"] == "from-url"


def test_db_connect_default_env_is_process_env(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_DB_STATEMENT_TIMEOUT_MS", "1234")
    monkeypatch.delenv("FOMS_DB_IDLE_IN_TX_TIMEOUT_MS", raising=False)
    monkeypatch.delenv("RAILWAY_SERVICE_NAME", raising=False)
    assert apply_session_limits(BASE)["options"] == "-c statement_timeout=1234"


def test_db_connect_engine_creator_uses_limits() -> None:
    """``db.py`` 의 PostgreSQL 엔진이 실제로 이 함수를 거쳐 연결 인자를 만든다."""
    import inspect

    import db

    src = inspect.getsource(db)
    assert "apply_session_limits(postgresql_connect_kwargs_from_url(" in src


def test_db_connect_relax_statement_timeout_noop_on_sqlite() -> None:
    """SQLite(일반 시험)에서는 SET LOCAL 을 보내지 않는다 — 보냈다면 문법 오류가 났을 것."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from db import relax_statement_timeout

    with Session(create_engine("sqlite://")) as session:
        relax_statement_timeout(session)
        assert not session.in_transaction()


def test_db_connect_drift_audit_relaxes_before_scanning() -> None:
    """drift-audit 손잡이는 주문을 훑기 전에 이 트랜잭션의 실행 상한을 푼다."""
    import inspect

    from tests.support import operations_paths as operations

    src = inspect.getsource(operations.drift_audit)
    as_axis = f"{operations.as_axis_summary.__name__}(session)"
    erp_flat = f"{operations.erp_flat_summary.__name__}(session)"
    assert src.index("relax_statement_timeout(session)") < src.index(as_axis)
    assert src.index(erp_flat) < src.index("session.rollback()")
