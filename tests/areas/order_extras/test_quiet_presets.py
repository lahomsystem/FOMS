"""프리셋 저장이 거절되는 갈래. 새 기능이라 견줄 옛 코드가 없어 답과 남은 목록만 본다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from models import User
from tests.security.partner_fixtures import _client, world  # noqa: F401 — 불러오면 쓸 수 있다
from tests.support.policy_fixtures import policy_on  # noqa: F401 — 불러오면 쓸 수 있다

URL = "/api/order-extras/presets"
OLD_SCREEN = "화면을 새로 고친 뒤 다시 해 주세요."
BAD: list[tuple[Any, str]] = [
    ({"items": []}, OLD_SCREEN), ({"items": [], "version": "0"}, OLD_SCREEN),
    ({"items": [], "version": True}, OLD_SCREEN), (["목록"], OLD_SCREEN),
    ({"items": "글", "version": 0}, ""), ({"items": [{"label": "", "amount": 1}], "version": 0}, ""),
]


@pytest.mark.parametrize("body, words", BAD)
def test_bad_request_keeps_the_list(app, world, policy_on, body: Any, words: str) -> None:  # noqa: F811
    admin = _client(app, db_session.get(User, world["admin"]))
    answer = admin.post(URL, json=body)
    assert answer.status_code == 400, answer.get_json()
    said = answer.get_json()["error"]
    assert said, "왜 안 되는지 알려 준다"
    assert not words or said == words
    assert admin.get(URL).get_json()["data"]["items"] == []
