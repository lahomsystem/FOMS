"""'다시 시작' 카드에 '시공일 바뀜'은 남기기(사장님 2026-12-02 답 219, 글자 그대로 "[다시 시작] 카드에 '시공일 바뀜'은 남기기").

답 197 에서 '내 공정' 다시 시작 카드(``c.restart``)의 빨간 바뀜 표를 통째로 뺐다 — 단추 글 "도면이 바뀌었어요 — 다시 시작"과 같은 말 두 번.
그런데 시공일도 함께 바뀐 장은 "시공일 · 도면 바뀜"이 통째로 빠져 시공일이 바뀐 것을 카드에서 알 수 없었다 → 이 카드에서는 '도면'만 빼고
"시공일 바뀜"을 남긴다. 공장 바뀜 같은 다른 종류도 같은 규칙('도면'만 뺀다). 도면만 바뀐 장은 지금처럼 표 없음.
표 글은 서버가 짓는다(``change_tag.restart_tag`` → 카드 값 ``restart_chg``) — 템플릿은 글자를 자르지 않는다.

대조군: 같은 장 날짜 판 카드(다시 시작 아님)는 바뀐 것 이름 그대로 · 도면만 바뀐 다시 시작 카드는 표 없음
(``test_production_restart_card_no_tag_1202``). 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from models import OrderEvent
from tests.domains.test_production_restart_card_1201 import HOME, MINE, RESTART, _html, cohort  # noqa: F401
from tests.domains.test_production_restart_card_no_tag_1202 import _card, _seed, _tag
from tests.support import production_words_factory as factory_words
from tests.support.drawing_fix_transfer_seed import quiet, team  # noqa: F401  quiet · team = 준비물


def _date_moved(oid: int) -> None:
    """영업이 시공일을 내일 → 모레로 옮김(도면 재전달 뒤) — 시공일 줄은 주문 전체 장에 붙는다."""
    today = get_today_kst()
    payload = {"from": (today + datetime.timedelta(days=1)).isoformat(), "to": (today + datetime.timedelta(days=2)).isoformat()}
    db_session.add(OrderEvent(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED", created_at=now_utc_naive(), payload=payload))
    db_session.commit()


def test_restart_tag_drops_only_the_drawing_word():
    """표 글 = 바뀐 것 이름에서 '도면'만 뺀 것 — 도면 줄만이면 빈 글(표 없음)."""
    from foms.services.production.change_tag import restart_tag  # noqa: PLC0415  고치기 전에는 없는 함수(대조군 시험은 그대로 돈다)

    date, drawing, factory = {"kind": "construction_date"}, {"kind": "drawing"}, {"kind": "factory"}
    assert restart_tag([date, drawing]) == factory_words.INSTALL_DAY_CHANGED and restart_tag([drawing, date]) == factory_words.INSTALL_DAY_CHANGED
    assert restart_tag([drawing, factory, date]) == "공장 · 시공일 바뀜"  # 다른 종류도 '도면'만 뺀다
    assert restart_tag([drawing]) == "" and restart_tag([{"kind": "drawing", "label": "도면 수정 요청"}]) == ""
    assert restart_tag([]) == "" and restart_tag(None) == ""


def test_restart_card_keeps_build_date_tag(client, cohort, quiet, team):
    oh, oid, new = _seed(client, team)
    _date_moved(oid)
    card = _card(_html(client, oh, MINE), new)
    assert f'data-pp-act="take">{RESTART}</button>' in card  # 단추 글 그대로
    assert _tag(card) == [factory_words.INSTALL_DAY_CHANGED]  # 옛: [] (답 197 — 통째로 빠짐)
    board = _card(_html(client, oh, HOME + "?tab=parts"), new)  # 대조군: 같은 장 날짜 판 카드는 바뀐 것 이름 그대로
    assert _tag(board) == ["시공일 · 도면 바뀜"] and RESTART not in board


def test_control_drawing_only_restart_card_still_has_no_tag(client, cohort, quiet, team):
    oh, oid, new = _seed(client, team)
    card = _card(_html(client, oh, MINE), new)
    assert RESTART in card and _tag(card) == []
