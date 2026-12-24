"""품목 취소 표(사장님 2026-12-02 답 204)가 같은 날 들어간 다른 고침과 같은 자리에서 만날 때 — 두 고침이 다 산다.

- '내 공정' 다시 시작 카드(답 197): 빨간 "도면 바뀜" 표는 없고(단추 글과 같은 말) 품목 취소 표 "화장대 취소"는 붙는다.
  같은 장 날짜 판 카드는 "도면 바뀜" · "화장대 취소" 둘 다.
- 희망일로 놓인 협력사 주문(답 200): 날짜 줄 · 남은 공정 줄에 "희망 12/3"과 품목 취소 표가 같이 선다.
- PC 날짜 줄 '수정 제작' 표(답 201): 그 줄 품목 칸에 '수정 제작' · '화장대 취소' 두 표(답 218 "PC 날짜 줄" — 바뀐 글에서는 품목 취소 줄을
  뺀다). 태블릿 줄도 두 표.

되돌리면 실패: 다시 시작 카드에 "도면 바뀜"이 돌아옴 · 품목 취소 표가 빠짐 · 희망 글이 '시공일 없음'으로 · PC '수정 제작' 표나 바뀐 글이
빠짐. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import datetime

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order, OrderEvent, PartnerOrg
from tests.domains.test_production_item_cancel_tag_1202 import (
    HOME, TAG, UIDS, _cancel, _day_row, _get, _iso, _order, _pr, _qrow, _user,
)
from tests.domains.test_production_restart_card_1201 import MINE, RESTART, _html, cohort  # noqa: F401  cohort = 준비물
from tests.domains.test_production_restart_card_no_tag_1202 import _card, _seed, _tag
from tests.support import production_words_factory as factory_words
from tests.support.drawing_fix_transfer_seed import patch, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_factory_seed import PC

_CANCELLED = {"uid": UIDS[2], "product_name": "화장대", "spec_width": "1200",
              "cancel": {"at": "2026-12-02T01:00:00", "by_user_id": None, "reason": "customer_change", "note": None,
                         "source": "after_confirm"}}


def _md(off: int) -> str:
    day = get_today_kst() + datetime.timedelta(days=off)
    return f"{day.month}/{day.day}"


def _edit(oid: int, fn) -> None:
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    fn(order, sd)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def test_다시_시작_카드는_도면_바뀜_없이_품목_취소_표만(client, cohort, quiet, team) -> None:
    oh, oid, new = _seed(client, team)  # 오재단이 하던 장(s1)을 도면팀이 고쳐 보냄 → '내 공정' 다시 시작 카드
    patch(oid, items=[{"product_name": "붙박이장", "spec_width": "2400"}, _CANCELLED])
    card = _card(_html(client, oh, MINE), new)
    assert RESTART in card and _tag(card) == ["화장대 취소"]  # 답 197 — "도면 바뀜" 없음, 답 204 — 품목 취소 표는 붙는다
    board = _card(_html(client, oh, HOME + "?tab=parts"), new)
    assert RESTART not in board and _tag(board) == [factory_words.DRAWING_CHANGED, "화장대 취소"]  # 같은 장 날짜 판 카드는 둘 다


def test_희망일_주문_줄에_희망_글과_품목_취소_표(client) -> None:
    lead, sales = _user("반장가짜", lead=True), _user("영업서가짜", team="SALES", role="MANAGER")
    oid, _keys = _order("희망가짜")
    org = PartnerOrg(name="가짜협력가구")
    db_session.add(org)
    db_session.commit()

    def _wish(order, sd):
        sd.pop("schedule", None)
        sd["partner_intake"] = {"requested_construction": {"date": _iso(3), "time": "오후"}}
        order.erp_construction_date, order.partner_org_id = None, org.id

    _edit(oid, _wish)
    # 준비하며 시공일을 지운 줄(시공일 동기화가 남김 '12/4 → 미정')은 지운다 — 이 시험은 희망 글과 품목 취소 표만 본다
    db_session.query(OrderEvent).filter_by(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED").delete()
    db_session.commit()
    _cancel(client, sales, oid)
    row = _day_row(_get(client, lead, HOME + f"?day={_iso(3)}&view=day"), oid)
    assert f'<span class="fph-due is-none" data-foms-home-due><i>희망</i><b>{_md(3)}</b></span>' in row  # 답 200
    assert _pr(row).startswith(TAG + " 붙박이장, 드레스룸")  # 답 204
    steps = _get(client, lead, HOME + "?tab=steps")
    whole = steps.split(f'data-foms-home-qrow="{oid}"', 1)[1].split("data-foms-home-qrow=", 1)[0]  # 줄 하나(시공 칸 포함)
    assert f'<span class="fph-qr__due">희망<b>{_md(3)}</b></span>' in whole  # 답 200
    assert f"<span>{TAG} 붙박이장, 드레스룸 · 화이트 오크</span>" in _qrow(steps, oid)  # 답 204


def test_PC_줄_수정_제작_표와_품목_취소_표(client) -> None:
    lead, sales = _user("반장가짜", lead=True), _user("영업서가짜", team="SALES", role="MANAGER")
    oid, _keys = _order("수정취소가짜")
    _edit(oid, lambda _o, sd: sd["production"].update(rework={"active": True, "count": 1, "reason": "문짝 흠", "by_name": "반장가짜"}))
    _cancel(client, sales, oid)
    pc = _get(client, lead, HOME + f"?day={_iso(2)}&view=day", PC)
    row = pc.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert ('<span class="fpc-pr"><em class="fph-rwk">수정 제작</em> <em class="fph-rwk">화장대 취소</em> 붙박이장, 드레스룸'
            in row)  # 답 201 · 답 218
    head = pc.split(f'" data-foms-home-dayrow="{oid}"', 1)[0].rsplit('<div class="fpc-r', 1)[1]
    assert "is-chg" in head and "품목 취소" not in row  # 확인 전 빨간 줄 그대로 · 같은 말은 한 번
    tablet = _pr(_day_row(_get(client, lead, HOME + f"?day={_iso(2)}&view=day"), oid))
    assert tablet.startswith('<em class="fph-rwk">수정 제작</em> ' + TAG + " 붙박이장, 드레스룸")  # 태블릿 · 폰은 두 표
