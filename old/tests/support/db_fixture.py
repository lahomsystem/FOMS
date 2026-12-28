"""여러 시험이 똑같이 쓰는 `db` fixture(전역 db_session 을 돌려주고 끝에 rollback 한다).

각 시험 파일이 ``from tests.support.db_fixture import db  # noqa: F401`` 로 불러 쓴다.
"""

import pytest

from db import db_session


@pytest.fixture
def db(app):
    yield db_session
    db_session.rollback()
