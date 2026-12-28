"""'다시 시작' 카드에 '시공일 바뀜'은 남기기(사장님 2026-12-02 답 219, 글자 그대로 "[다시 시작] 카드에 '시공일 바뀜'은 남기기").

답 197 에서 '내 공정' 다시 시작 카드(``c.restart``)의 빨간 바뀜 표를 통째로 뺐다 — 단추 글 "도면이 바뀌었어요 — 다시 시작"과 같은 말 두 번.
그런데 시공일도 함께 바뀐 장은 "시공일 · 도면 바뀜"이 통째로 빠져 시공일이 바뀐 것을 카드에서 알 수 없었다 → 이 카드에서는 '도면'만 빼고
"시공일 바뀜"을 남긴다. 공장 바뀜 같은 다른 종류도 같은 규칙('도면'만 뺀다). 도면만 바뀐 장은 지금처럼 표 없음.
표 글은 서버가 짓는다(``change_tag.restart_tag`` → 카드 값 ``restart_chg``) — 템플릿은 글자를 자르지 않는다.

대조군: 같은 장 날짜 판 카드(다시 시작 아님)는 바뀐 것 이름 그대로 · 도면만 바뀐 다시 시작 카드는 표 없음
(``test_production_restart_card_no_tag_1202``). 이름은 모두 지어낸 값이다.
표가 카드의 어느 줄에 어떤 차례로 서는지도 여기서 본다(맨 아래 시험).
"""
from __future__ import annotations

import datetime
import re

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.part_constants import PART_CUT
from models import OrderEvent
from tests.domains.test_production_restart_card_1201 import HOME, MINE, RESTART, _html, cohort  # noqa: F401
from tests.domains.test_production_restart_card_no_tag_1202 import _card, _seed, _tag
from tests.support import production_words_factory as factory_words
from tests.support.drawing_fix_transfer_seed import quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_factory_seed import mixed_order
from tests.support.production_find import card_of
from tests.support.production_open_home import open_home
from tests.support.production_orders import worker
from tests.support.production_part_claim_seed import patch_sd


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


def _day_tags(html, order, sheet):
    """이 카드 시공일 줄에 선 표 글을 나온 차례대로. 표가 다른 줄에도 있으면 실패한다."""
    card = card_of(html, order, sheet)
    (line,) = re.findall(r'<div class="pp-duerow">(.*?)</div>', card, re.S)
    tags = re.findall(r'<em class="pp-chg">([^<]*)</em>', line)
    assert card.count("pp-chg") == len(tags), "표가 시공일 줄 밖에도 있습니다"
    return tags


def test_change_tags_sit_on_the_install_day_line(client, cohort):
    """바뀜 표는 시공일 줄에 한 번만 선다. 이름 줄에 두면 긴 표가 손님 이름을 한 글자로 밀어냈다(실화면 2026-11-26).

    수정 제작이면 그 자리에 "수정 제작"이 서고, 품목 취소 표는 바뀜 표 뒤에 선다. 남의 공장 카드에는 바뀜 표만 선다.
    막힌 칸이 같은 말을 할 때 표를 빼는 것은 test_production_part_card_one_revising_1202 가 본다.
    """
    cancelled = {"at": "2026-12-01T01:00:00", "by_user_id": None, "reason": "customer_change", "note": None, "source": "after_confirm"}
    vanity = {"items": [{"uid": "u1", "product_name": "붙박이장"}, {"uid": "u2", "product_name": "화장대", "cancel": cancelled}]}
    same, moved, remade = (mixed_order(2, f2=(1,), extra=extra) for extra in (None, vanity, None))  # 둘째 도면은 2공장
    patch_sd(remade.id, rework={"active": True, "count": 1, "reason": "치수", "keys": list(remade.keys)})
    now, today = now_utc_naive(), get_today_kst()
    tomorrow, later = ((today + datetime.timedelta(days=n)).isoformat() for n in (1, 2))
    for order in (moved, remade):  # 한 시간 전에 생산에 들어왔고, 방금 시공일이 하루 밀렸다
        for kind, at, was, to in (("STAGE_CHANGED", now - datetime.timedelta(hours=1), "CONFIRM", "PRODUCTION"),
                                  ("CONSTRUCTION_DATE_CHANGED", now, tomorrow, later)):
            db_session.add(OrderEvent(order_id=order.id, event_type=kind, created_at=at, payload={"from": was, "to": to}))
    db_session.commit()
    html = open_home(client, worker(PART_CUT), day="none")
    assert [_day_tags(html, order, 0) for order in (same, moved, remade)] == [
        [], [factory_words.INSTALL_DAY_CHANGED, "화장대 취소"], ["수정 제작"]]
    assert [_day_tags(html, order, 1) for order in (same, moved, remade)] == [
        [], [factory_words.INSTALL_DAY_CHANGED], [factory_words.INSTALL_DAY_CHANGED]]
