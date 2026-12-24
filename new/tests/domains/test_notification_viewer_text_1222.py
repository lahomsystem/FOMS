"""헷갈리던 알림 글 두 가지(사장님 12-22): 휴지통 안내는 열 수 있는 사람에게만, 상담은 번호 대신 '상담 열기'."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from foms.services.notifications.viewer_text import TRASH_HINT, viewer_message
from tests.support.drawing_customer_js_harness import run_js

NEW = "[협력사] 주문 #7 (홍길동)을 협력사가 지웠습니다. 이유: 고객 취소"
OLD = f"{NEW} — {TRASH_HINT}"


def _note(message, kind="PARTNER_ORDER_DELETED"):
    return SimpleNamespace(notification_type=kind, message=message)


@pytest.mark.parametrize("stored", [NEW, OLD])
@pytest.mark.parametrize("role,expected", [("ADMIN", OLD), ("MANAGER", OLD), ("STAFF", NEW), (None, NEW)])
def test_trash_hint_only_for_people_who_can_open_trash(stored, role, expected):
    assert viewer_message(_note(stored), SimpleNamespace(role=role)) == expected


def test_other_messages_are_untouched():
    staff = SimpleNamespace(role="STAFF")
    assert viewer_message(_note(OLD, "ANNOUNCEMENT"), staff) == OLD
    assert viewer_message(_note(None), staff) is None


URL = "https://desk.channel.io/#/channels/201824/user_chats/uc-1"
DRIVER = r"""
const list = makeEl({});
globalSel['[data-foms-notif-list]'] = list;
const sheet = makeEl({ id: 'erp-mobile-notification-sheet' });
sheet.dataset = {};
byId['erp-mobile-notification-sheet'] = sheet;
window.bootstrap.Offcanvas = { getOrCreateInstance: function () { return { show: function () {}, hide: function () {} }; } };
route('/erp/api/notifications', function () { return Resp(200, { success: true, unread_count: 0, notifications: [
  { id: 5, notification_type: '%s', title: 't', is_read: true, deep_link_url: '/erp/dashboard?open_notif=5', message: %s }] }); });
loadSources();
window.FOMSNotificationCenter.open();
await flush();
out({ html: list.innerHTML });
"""


def _html(kind, message):
    import json

    return run_js(["static/js/foms/mobile-notification.js"], DRIVER % (kind, json.dumps(message)))["html"]


@pytest.mark.parametrize("kind", ["CS_PROMISE_OVERDUE", "CS_MORNING_REPORT", "CS_INBOUND_MISSING"])
@pytest.mark.parametrize("label", ["열기", "uc-1"])
def test_consult_address_becomes_open_link(kind, label):
    html = _html(kind, f"첫 줄 <b>\n① 라홈 · 상담 {label} {URL}\n② 하우드 · 상담 {label} {URL}")
    assert html.count(">상담 열기</a>") == 2 and html.count(f'href="{URL}"') == 2
    assert "상담 uc-1" not in html and "&lt;b&gt;" in html
    assert '<div class="erp-mobile-notif-item__body"' in html  # 링크 안에 링크를 넣지 않는다
    assert 'data-foms-notif-href="/erp/dashboard?open_notif=5"' in html


def test_other_kinds_and_other_addresses_stay_plain_text():
    assert "상담 열기</a>" not in _html("ANNOUNCEMENT", f"상담 uc-1 {URL}")
    html = _html("CS_PROMISE_OVERDUE", "https://evil.example/#/channels/1/user_chats/2")
    assert "상담 열기</a>" not in html and '<a class="erp-mobile-notif-item__body"' in html
