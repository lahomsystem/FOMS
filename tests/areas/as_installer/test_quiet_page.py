"""AS 기사 상세 화면에서 아직 지나가지 않던 거절을 옛 코드와 견준다."""
from __future__ import annotations

import pytest

from db import db_session
from models import User
from tests.areas._as_installer_support import DETAIL, twice


@pytest.mark.parametrize("missing", [False, True], ids=["남의_AS", "없는_주문"])
def test_worker_without_own_as_is_refused(client, monkeypatch, missing):
    def story(scene):
        oid = scene.open_as(worker="홍길동")
        # 팀 글자가 소문자면 앞단 문지기는 지나치고 화면이 직접 가린다.
        db_session.get(User, scene.ids["김철수"]).team = "construction"
        db_session.commit()
        scene.login("김철수")
        assert scene.ask("GET", DETAIL.format(99_999 if missing else oid)) == 403

    twice(client, monkeypatch, story)
