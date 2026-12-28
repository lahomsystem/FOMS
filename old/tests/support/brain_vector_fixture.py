"""'의미 찾기' 시험 fixture — 켠 설정과 SQLite 벡터 표(복사본을 모았다).

`admin` fixture 는 쓰는 파일이 이미 가져와 둔 것을 pytest 가 이름으로 찾는다.
"""

import pytest

from db import db_session
from foms.persistence.brain.vectors import vector_metadata
from foms.services.brain.chat_settings import EMBED_FIELD
from tests.support.brain_chat_support import chat_on


@pytest.fixture
def vec(admin):
    """'의미 찾기' 켬 + SQLite 벡터 표(시험 끝에 지운다)."""
    engine = db_session.get_bind()
    vector_metadata.create_all(engine)
    chat_on(db_session, **{EMBED_FIELD: True, "embed_daily_cap_usd": "1.00"})
    yield admin
    db_session.remove()
    vector_metadata.drop_all(engine)
