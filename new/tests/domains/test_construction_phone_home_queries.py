"""폰 시공 탭 새 첫 화면 · 현장 상세 — 쿼리 수 · 완료 창이 읽는 카드 값 · 시공 단계가 아닌 주문의 상세.

* 첫 화면 쿼리 수는 카드 수와 상관없이 같다(AS 접수 여부를 카드마다 다시 읽지 않는다).
* 나눠 시공 카드는 옛 목록 카드와 같은 이름으로 "남은 시공" 한 줄(``remaining_construction_note``)과
  완료 창이 고를 날(``item_done_visit_date``)을 싣는다 — 완료 준비 시트가 카드 뿌리에서 읽는다.
* 포장이 공장마다 나뉜 주문이면 카드에 ``packing_split``, 첫 화면에 ``has_packing_split``.
* 접수 · 도면 같은 시공 전 단계 주문을 ``?focus_order=`` 로 열면 현장 상세를 그리지 않는다.
"""
from __future__ import annotations

import pytest

from db import db_session
from tests.support import construction_home_paths as home_code
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.item_construction_view import visit_day
from models import Order
from tests.domains.test_construction_phone_home import TODAY, UID_A, UID_B, _admin, _d
from tests.domains.test_construction_phone_home import _order as _cons_order
from tests.domains.test_packing_factory_screens import SHELL, _checked_f1, _login
from tests.domains.test_packing_factory_screens import _order as _pf_order
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture
from tests.support.query_count import count_queries

URL = "/erp/construction/dashboard"
#: 폰 첫 화면 한 번에 드는 쿼리 상한(2026-12-09 실측 7번) — 로그인 · 셸 판정 · 숫자판 · 주간 수 · 그날 줄 · 다음 일정 몫.
#: 카드 수에 따라 늘면(N+1) 아래 4장 · 12장 비교가 먼저 깨진다.
#: 2026-12-22 한 번 더함 — 오늘 [시공 불가]로 다른 날에 옮긴 집(취소 단추 자리, ``failed_today``).
PHONE_HOME_MAX_QUERIES = 10  # 9 + 공장 검수 사진(2026-12-23 — 그날 집 번호를 모아 한 번)


@pytest.fixture()
def db(app):
    yield db_session


def _card_count(html: str) -> int:
    return html.count('<article class="fld-card')


def _measure(client) -> tuple[str, int]:
    client.get(URL, headers=SHELL)  # 데우기 — 숫자판 캐시 · 요청마다 한 번 읽는 몫을 맞춘다
    resp, n = count_queries(lambda: client.get(URL, headers=SHELL))
    assert resp.status_code == 200
    return resp.get_data(as_text=True), n


def test_phone_home_query_count_is_flat_over_card_count(client, monkeypatch) -> None:
    """카드 4장과 12장이 같은 쿼리 수 — AS 접수 여부 · 날짜 글은 그날 줄을 읽은 행에서 꺼낸다."""
    _login(client, monkeypatch)
    today = get_today_kst().isoformat()
    for i in range(4):
        _cons_order(f"넷{i}", days=[today])
    four_html, four = _measure(client)
    assert _card_count(four_html) == 4, "새 첫 화면 카드가 아니다"
    for i in range(8):
        _cons_order(f"열둘{i}", days=[today])
    twelve_html, twelve = _measure(client)
    assert _card_count(twelve_html) == 12
    assert four == twelve, (four, twelve)
    assert twelve <= PHONE_HOME_MAX_QUERIES, twelve


def test_split_card_carries_remaining_note_and_visit_day(db) -> None:
    """나눠 시공 카드 — 옛 목록 카드와 같은 키 이름으로 남은 시공 한 줄 · 완료 창이 고를 날. 대조군(한 날 집)은 빈 글."""
    items = [{"uid": UID_A, "product_name": "부엌가구", "construction_date": _d(0)},
             {"uid": UID_B, "product_name": "화장대", "construction_date": _d(2)}]
    split = _cons_order("나눠", days=[_d(0), _d(2)], items=items,
                        history=[{"note": "시공 시작", "stage": "CONSTRUCTION"}])
    plain = _cons_order("보통", days=[_d(0)])
    db_session.get(Order, plain).as_received_date = "2026-12-01"
    db_session.commit()
    result = home_code.build_phone_home(db_session, user=_admin(), mine_only=False, today=TODAY)
    cards = {c["id"]: c for c in result["cards"]}
    assert cards[split]["remaining_construction_note"].endswith("시공이 남아 있어요"), cards[split]
    assert cards[split]["item_done_visit_date"] == visit_day(_d(0))
    assert cards[plain]["remaining_construction_note"] == "" and "item_done_visit_date" not in cards[plain]
    assert cards[split]["day_label"] == "12월 9일(수)" and cards[split]["as_received_done"] is False
    assert cards[plain]["as_received_done"] is True  # 그날 줄을 읽은 행에서 꺼낸 값(쿼리를 더 내지 않는다)
    assert "structured_data" not in cards[split]
    assert cards[plain]["packing_split"] is False and result["has_packing_split"] is False


def test_factory_packing_card_flags_packing_split(db) -> None:
    """공장 꼴 포장(2공장 장이 섞임) 카드만 ``packing_split`` — 첫 화면은 하나라도 있으면 ``has_packing_split``."""
    f2 = _pf_order("pc", f2=True, packing=_checked_f1("pc"))
    plain = _pf_order("plain", f2=False)
    result = home_code.build_phone_home(db_session, user=_admin(), mine_only=False)
    cards = {c["id"]: c for c in result["cards"]}
    assert cards[f2]["packing_split"] is True and cards[plain]["packing_split"] is False
    assert result["has_packing_split"] is True


def test_focus_order_before_production_draws_site_as_drawing_wait_without_start(client, monkeypatch) -> None:
    """접수 단계 주문(시공일 있음)을 ?focus_order= 로 열면 '도면 대기' 현장 상세가 뜨고 [시공 시작] 은 없다(2026-12-17 —
    출고팀이 시공일을 잡으면 단계와 상관없이 보인다). 대조군(시공 단계)은 [시공 시작] 이 있다."""
    _login(client, monkeypatch)
    today = get_today_kst().isoformat()
    received = _cons_order("접수", days=[today], stage="RECEIVED")
    cons = _cons_order("시공", days=[today])
    html = client.get(f"{URL}?focus_order={received}", headers=SHELL).get_data(as_text=True)
    assert f'data-fld-detail data-order-id="{received}"' in html and 'data-action="startConstruction"' not in html
    assert "실측 대기" in html  # 접수 = 실측 전
    control = client.get(f"{URL}?focus_order={cons}", headers=SHELL).get_data(as_text=True)
    assert f'data-fld-detail data-order-id="{cons}"' in control


def test_phone_site_before_production_is_drawing_wait_card(db) -> None:
    """라우트 도우미 단위 — 접수 단계도 '도면 대기' 카드(시작 막힘), 시공 단계면 시공대기 카드(날짜 글 · AS 접수 여부를 카드가 든다)."""
    from tests.support.construction_home_paths import _phone_site

    received = db_session.get(Order, _cons_order("접수", days=[_d(0)], stage="RECEIVED"))
    cons = db_session.get(Order, _cons_order("시공", days=[_d(0)]))
    wait = _phone_site(db_session, received, _d(0))
    assert wait and wait["stage"] == "실측 대기" and wait["start_blocked"] is True
    site = _phone_site(db_session, cons, _d(0))
    assert site and site["id"] == cons.id and site["day_label"] == "12월 9일(수)" and site["as_received_done"] is False
