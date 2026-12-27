"""기사님 폰에서 시공비 막기(사장님 12-22 "기사들 시공비 못보게 막아") — 설정 ⑥ 에서 '안 보임'을 고른 때.

처음 값은 '일 마감한 날만'이라(사장님 12-27) 일 마감을 하기 전에는 금액이 보이지 않는다. 마감한 뒤는
``test_installer_pay_day_close.py`` 가 본다.

막아 두면 화면 · 홈 칸 · 서랍 · 문의 · 답 알림이 모두 닫히고, 회계 정산 화면은 그대로다. 이름은 지어낸 값이다.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.installer_pay import home_card, live_cache
from foms.services.installer_pay.phone_daily import MSG_NO_DAY
from foms.services.installer_pay.settings import SETTINGS_KEY
from foms.services.installer_pay.settings_phone import MSG_PHONE_HIDDEN, phone_is_hidden
from foms.services.notifications.installer_pay_inquiry_notice import notify_inquiry_answered
from foms.web.installer_pay import reset_linked_cache_for_tests
from models import InstallerPayInquiry, Notification, SystemSetting, User
from tests.domains.test_auth_finance import _make_user
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes 는 픽스처
    MONTH,
    RATE,
    _order,
    fakes,
    settings_payload,
)
from tests.support.client_helpers import client_logged_in_by_id

PAY = f"{RATE * 10:,}"   # 폭 3000 = 10자
PAGE, API = "/erp/my-installer-pay", "/api/installer-pay"
ASK = {"month": MONTH, "line_ref": {"day": f"{MONTH}-05", "kind": "item"}, "reason": "UNITS", "message": "확인 부탁"}

#: 일 마감한 날만 보여야 하는 저장 값 — 새 칸 없음 · 옛 칸만 '전부' · 옛 처음 값(운영에 저장된 꼴) · 엉뚱한 값
DAILY = [{}, {"phone_visibility": "all"}, {"phone_level": "hidden"}, {"phone_level": "엉뚱"}, {"phone_level": "daily"}]


@pytest.fixture(autouse=True)
def _fresh():
    live_cache.drop()
    reset_linked_cache_for_tests()
    yield
    live_cache.drop()
    reset_linked_cache_for_tests()


def _world(app, phone: dict):
    crew = int(_make_user("STAFF", "CONSTRUCTION").id)
    value = settings_payload(user_id=crew)
    value.pop("phone_level")
    db_session.add(SystemSetting(setting_key=SETTINGS_KEY, setting_value={**value, **phone}, version=1))
    _order()
    db_session.commit()
    return client_logged_in_by_id(app, crew), crew


def _drawer_has_link(app, uid: int) -> bool:
    from flask import g

    from foms.web.installer_pay import is_linked_installer
    with app.test_request_context("/"):
        g.current_user = db_session.get(User, uid)
        return is_linked_installer()


def _answered(uid: int) -> int:
    row = SimpleNamespace(id=1, month=MONTH, worker_key="가가", user_id=uid, line_ref={}, answered_by=None)
    return notify_inquiry_answered(db_session, row)


@pytest.mark.parametrize("phone", DAILY)
def test_일_마감_전에는_금액이_하나도_보이지_않는다(app, fakes, phone) -> None:  # noqa: F811
    client, uid = _world(app, phone)
    html = client.get(f"{PAGE}?month={MONTH}").get_data(as_text=True)
    assert MSG_NO_DAY in html and MSG_PHONE_HIDDEN not in html
    assert PAY not in html and "받으실 돈" not in html
    assert home_card.home_pay_card(db_session, db_session.get(User, uid)) is None


def test_막아_두면_기사님_폰의_모든_길이_닫힌다(app, fakes) -> None:  # noqa: F811
    client, uid = _world(app, {"phone_level": "off"})
    page = client.get(f"{PAGE}?month={MONTH}")
    html = page.get_data(as_text=True)
    assert page.status_code == 200 and MSG_PHONE_HIDDEN in html
    assert PAY not in html and "받으실 돈" not in html and "foms-ip__month" not in html
    assert home_card.home_pay_card(db_session, db_session.get(User, uid)) is None
    assert _drawer_has_link(app, uid) is False
    assert client.get(f"{API}/my/inquiries?month={MONTH}").status_code == 403
    denied = client.post(f"{API}/my/inquiries", json=ASK)
    assert denied.status_code == 403 and denied.get_json()["error"] == MSG_PHONE_HIDDEN
    assert db_session.query(InstallerPayInquiry).count() == 0
    assert _answered(uid) == 0 and db_session.query(Notification).count() == 0


@pytest.mark.parametrize("level", ["basic", "all"])
def test_다시_켜면_기사님_폰에_보인다(app, fakes, level) -> None:  # noqa: F811
    client, uid = _world(app, {"phone_level": level})
    html = client.get(f"{PAGE}?month={MONTH}").get_data(as_text=True)
    assert MSG_PHONE_HIDDEN not in html and PAY in html
    assert home_card.home_pay_card(db_session, db_session.get(User, uid)) is not None
    assert _drawer_has_link(app, uid) is True
    assert client.get(f"{API}/my/inquiries?month={MONTH}").status_code == 200
    assert _answered(uid) == 1


def test_막아_두어도_회계_정산_화면은_그대로다(app, fakes) -> None:  # noqa: F811
    _world(app, {})
    desk = client_logged_in_by_id(app, int(_make_user("STAFF", "ACCOUNTING").id))
    resp = desk.get(f"{API}/month?month={MONTH}")
    assert resp.status_code == 200
    assert "가가" in str(resp.get_json()["data"]) and str(RATE * 10) in str(resp.get_json()["data"])


def test_안_보임을_골랐을_때만_막힌_것으로_본다() -> None:
    assert not phone_is_hidden(None) and phone_is_hidden({"phone_level": "off"})
    assert not phone_is_hidden({"phone_level": "basic"})
