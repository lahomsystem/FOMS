"""네이버 옛 함수와 새 함수를 견주는 fixture. 쓰는 법은 ``tests/support/naver_twin.py`` 맨 위에 있다."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy.orm import Session

from tests.postgres.conftest import (  # noqa: F401 - 이 폴더의 시험이 이름으로 가져다 쓴다
    _pg_module_data_reset,
    pg_admin_url,
    pg_engine,
    pg_test_database,
)
from tests.support.naver_twin import Twin


@pytest.fixture
def twin(app) -> Twin:
    """SQLite 에서 견준다. 자료는 ``db_session`` 에 심는다."""
    from db import db_session

    return Twin(db_session, app)


@pytest.fixture
def pg_twin(app, pg_engine) -> Iterator[Twin]:  # noqa: F811 - 위에서 가져온 fixture 를 인자로 받는다
    """PostgreSQL 에서 견준다. 자료는 ``pg_twin.session`` 에 심는다. 심은 줄은 시험이 끝나면 지운다."""
    from tests.postgres.conftest import _reset_pg_database_to_fresh

    with Session(pg_engine, autoflush=False) as session:
        yield Twin(session, app)
    _reset_pg_database_to_fresh(pg_engine)
