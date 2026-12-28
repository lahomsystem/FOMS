"""폰 출고 '내 주문' — 오늘 상차 순서 카드 · 상차지 바뀜 한 줄(상차지 정하기, 2026-12-07).

시공 담당이 오늘 들를 공장 순서(1공장 먼저)와 곳마다 실을 집 · 개수를 맨 위 카드로 본다.
오늘 주문이 없으면 카드도 바뀜 줄도 내지 않는다. 길찾기 단추는 공장 주소가 없어 넣지 않았다.
틀(주문 만들기 · 로그인 · 화면 자르기)은 test_shipment_phone_mine.py 것을 그대로 쓴다. 이름은 지어낸 값.
"""
from __future__ import annotations

from db import db_session
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import Order, SystemSetting
from tests.domains.test_shipment_phone_mine import SETTINGS, URL, _d, _get, _login, _order, _row, _section
from tests.domains.test_shipment_phone_mine import _mode
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture


def _set_shipment(oid: int, **extra) -> None:
    import copy
    from sqlalchemy.orm.attributes import flag_modified
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"].update(extra)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _two_items() -> list:
    return [{"product_name": "가짜붙박이", "quantity": 1}, {"product_name": "가짜아일랜드", "quantity": 1}]


def _card(sec: str) -> str:
    if "data-ship-load-plan" not in sec:
        return ""
    part = sec[sec.index("data-ship-load-plan"):]
    return part[:part.index("</section>")]


def test_상차_순서_카드_두_곳(app, client, monkeypatch):
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()
    a = _order("가짜김", items=_two_items(), time="오전 8시")
    _order("가짜이", items=[{"product_name": "가짜장", "quantity": 1}])
    _set_shipment(a, item_load={"idx:1": 2})
    _login(client, monkeypatch)
    sec = _section(_get(client, URL))
    card = _card(sec)
    assert _mode(sec) == "mine", sec[:600]
    assert sec.index("data-ship-load-plan") < sec.index("ship-ph-list is-mine")  # 맨 위
    assert "먼저 싣는 곳" in card and "들렀다 가는 곳" in card and "두 곳 들러요" in card
    assert "가짜김 1개 · 가짜이 1개" in card
    assert card.index("가짜김 1개") < card.index("들렀다 가는 곳") < card.rindex("가짜김 1개")
    assert "길찾기" not in sec
    assert "data-ship-load-notice" not in sec
    # 줄 칩은 줄마다 한 묶음(카드가 줄 칩을 더하지 않는다)
    assert _row(sec, a, _d(0)).count("data-ship-row-load") == 1


def test_상차_순서_카드_한_곳이면_들렀다_가는_곳_없음(app, client, monkeypatch):
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()
    _order("가짜김", items=_two_items())
    _login(client, monkeypatch)
    card = _card(_section(_get(client, URL)))
    assert "먼저 싣는 곳" in card and "가짜김 2개" in card
    assert "들렀다 가는 곳" not in card and "두 곳 들러요" not in card


def test_상차_순서_카드_오늘_주문이_없으면_안_낸다(app, client, monkeypatch):
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()
    _order("가짜내일", days=(_d(1),))
    _login(client, monkeypatch)
    sec = _section(_get(client, URL))
    assert "가짜내일" in sec and "data-ship-load-plan" not in sec


def test_상차_바뀜_한_줄(app, client, monkeypatch):
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()
    a = _order("가짜김", items=_two_items())
    _set_shipment(a, item_load={"idx:1": 2},
                  load_changed={"at": "2026-12-06T18:00:00", "by_name": "가짜출고", "items": {"idx:1": [1, 2]}})
    _login(client, monkeypatch)
    sec = _section(_get(client, URL))
    assert "가짜김 가짜아일랜드가 2공장으로 바뀌었어요" in sec
