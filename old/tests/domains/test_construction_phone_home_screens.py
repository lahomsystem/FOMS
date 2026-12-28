"""폰 새 첫 화면 — 나눠 시공하는 생산중 주문 카드 계약(test_item_construction_screens.py 에서 줄 수 래칫 때문에 갈라냄).

도우미와 자료 틀은 원래 파일 것을 그대로 가져다 쓴다.
"""
from __future__ import annotations

import re

from tests.domains.test_item_construction_screens import (  # noqa: F401 — _env 는 autouse fixture
    URL,
    _PHONE,
    _PHONE_UA,
    _cookies,
    _d,
    _env,
    _login,
    _order,
    _plain_sd,
    _split_sd,
)


def test_phone_home_card_starts_split_production(client, monkeypatch) -> None:
    """폰 새 첫 화면 — 나눠 시공하는 생산중 주문은 그날 카드에 [시공 시작] 이 있고, 대조군(그냥 생산중)은 없다.
    (새 카드는 '생산 · 부분 시공' 글 대신 그날 몫 기준 '시공대기' 배지로 말한다 — 옛 목록 글은 위 시험이 ?view=list 로 지킨다.)"""
    user = _login(client)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    _cookies(client, _PHONE)
    split = _order(_split_sd(done=False, first=_d(0), last=_d(5)), "PRODUCTION", [_d(0), _d(5)])
    plain = _order(_plain_sd(), "PRODUCTION", [_d(0), _d(2)])
    body = client.get(URL, headers=_PHONE_UA).get_data(as_text=True)
    assert '<article class="queue-card foms-queue-card-v2"' not in body  # 새 첫 화면이다(옛 목록 카드가 아니다)

    def _card(oid: int) -> str:
        start = re.search(rf'<article class="fld-card[^"]*" data-order-id="{oid}"', body).start()  # 카드 뿌리 class 에 단계 클래스가 붙는다
        return body[start:body.index("</article>", start)]

    assert 'data-action="startConstruction"' in _card(split)
    assert 'data-action="startConstruction"' not in _card(plain) and "생산중" in _card(plain)
