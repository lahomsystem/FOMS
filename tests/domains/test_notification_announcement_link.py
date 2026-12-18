"""공지 · 상담 메모 알림의 누를 곳(설계서 2026-12-17 notification-text-and-link §12, 사장님 12-18 답).

주문 없는 공지는 대시보드를 열면서 종 목록을 펼쳐 그 공지를 짚고(``open_notif``), 상담 메모 안전장치 알림은 상담 AI 화면으로 간다.
"""

from __future__ import annotations

import pytest

from foms.services.notifications import link_target as lt
from tests.domains.test_notification_type_catalog import ORDER_ID, ORDER_SD, RECIPIENTS, _note, _route_ok


@pytest.mark.parametrize("ntype", ["ANNOUNCEMENT", "URGENT_ANNOUNCEMENT"])
def test_announcement_without_order_opens_dashboard_with_bell(app, ntype):
    """주문 없는 공지는 대시보드 + 종 목록 펼침(open_notif=알림 번호). 목록 주소 = 여는 길 주소(사장님 12-18)."""
    for who in ("영업", "생산", "관리자"):
        for phone in (True, False):
            note = _note(ntype, None)
            listed = lt.notification_target(note, None, RECIPIENTS[who], phone=phone).url
            assert listed == "/erp/dashboard?open_notif=1"
            assert lt.open_target(note, None, RECIPIENTS[who], phone=phone).url == listed
            assert _route_ok(app, listed)


@pytest.mark.parametrize("ntype", ["ANNOUNCEMENT", "URGENT_ANNOUNCEMENT"])
def test_announcement_with_order_opens_order_screen(ntype):
    url = lt.notification_target(_note(ntype, ORDER_ID), ORDER_SD, RECIPIENTS["영업"], phone=False).url
    assert "open_notif" not in url and str(ORDER_ID) in url


@pytest.mark.parametrize("ntype", ["CS_MEMO_PUBLIC", "CS_MEMO_UNVERIFIED"])
def test_cs_memo_alert_opens_cs_agent(ntype):
    assert lt.is_known_type(ntype)
    for oid in (None, ORDER_ID):
        assert lt.notification_target(_note(ntype, oid), None, RECIPIENTS["관리자"], phone=False).url == lt.CS_AGENT_URL
