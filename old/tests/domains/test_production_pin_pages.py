"""생산 화면의 주소와 처음 여는 날을 손으로 적어 못 박는다.

다른 생산 시험은 주소와 날을 도우미에서 가져다 쓴다. 그래서 앱이 바뀌면 도우미도 따라 움직여 아무도 알아채지 못할 수 있다.
일부러 바꾼 것인지 여기 한 곳에서 확인한다. 이 파일에서는 값을 도우미에서 가져오지 말고 글자 그대로 적는다.
"""
from __future__ import annotations

import datetime
import re

import pytest

from foms.services.datetime_kst import get_today_kst
from tests.support import production_words_home as home
from tests.support.production_find import buttons, card_of, day_button, has_card, has_pane, has_row, pane_of, row_of
from tests.support.production_open_home import HOME, PC, PHONE, TABLET, cohort, get_home, open_home  # noqa: F401
from tests.support.production_open_sheet import SHEET, get_sheet, open_sheet
from tests.support.production_orders import first_open_day, lead, plain_order, worker

ROUTES = [
    ("GET", "/erp/production/home"),
    ("GET", "/erp/production/sheet/<int:order_id>"),
    ("GET", "/erp/production/parts/thumb/<int:order_id>"),
    ("GET", "/erp/production/materials"),
    ("GET", "/erp/production/materials/stats"),
    ("GET", "/api/production/part-marks"),
    ("POST", "/api/production/part-marks"),
    ("POST", "/api/production/part-marks/basic"),
    ("GET", "/api/production/part-marks/cancel-preview"),
    ("GET", "/api/production/part-marks/receivers"),
    ("GET", "/api/production/part-history"),
    ("GET", "/api/production/part-sheet"),
    ("GET", "/api/production/drawing-notes"),
    ("PUT", "/api/production/drawing-notes"),
    ("DELETE", "/api/production/drawing-notes"),
    ("GET", "/api/production/inspect-photos"),
    ("POST", "/api/production/inspect-photos"),
    ("DELETE", "/api/production/inspect-photos/<int:photo_id>"),
    ("GET", "/api/production/alarms/pending"),
    ("POST", "/api/production/lang"),
    ("POST", "/api/orders/<int:order_id>/production/start"),
    ("POST", "/api/orders/<int:order_id>/production/complete"),
    ("POST", "/api/orders/<int:order_id>/production/steps"),
    ("POST", "/api/orders/<int:order_id>/production/hold"),
    ("POST", "/api/orders/<int:order_id>/production/cancel"),
    ("POST", "/api/orders/<int:order_id>/production/uncomplete"),
    ("POST", "/api/orders/<int:order_id>/production/rework"),
    ("POST", "/api/orders/<int:order_id>/production/defect"),
    ("POST", "/api/orders/<int:order_id>/production/change-ack"),
    ("POST", "/api/orders/<int:order_id>/production/factory-done"),
    ("POST", "/api/orders/<int:order_id>/production/date-done"),
    ("POST", "/api/orders/<int:order_id>/production/as-done"),
    ("POST", "/api/orders/<int:order_id>/production/drawing-request"),
    ("POST", "/api/orders/<int:order_id>/transfer-drawing"),
]


def _missing(app, routes: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """앱에 없는 (방식, 주소)만 골라 준다."""
    served = {(method, rule.rule) for rule in app.url_map.iter_rules() for method in rule.methods}
    return [route for route in routes if route not in served]


def _opened_day(html: str) -> str:
    """날짜 탭에서 지금 펼쳐진 날."""
    return re.search(r'data-foms-home-daypane="([^"]*)"', html).group(1)


def _opened_tab(html: str) -> str:
    """지금 열린 탭 이름."""
    return re.search(r'data-foms-home-tab="([^"]*)"', html).group(1)


def test_production_addresses_are_served(app):
    """생산 화면과 버튼이 부르는 주소가 모두 살아 있다."""
    assert _missing(app, ROUTES) == [], "앱에 없는 주소입니다. 일부러 바꿨다면 이 표와 화면 여는 도우미를 함께 고치십시오."


def test_wrong_address_or_method_is_caught(app):
    """주소가 한 글자라도 다르거나 방식이 다르면 위 시험이 잡는다."""
    wrong = [("GET", "/erp/production/hom"), ("POST", "/erp/production/home")]
    assert _missing(app, wrong) == wrong


@pytest.mark.parametrize("device", [TABLET, PC], ids=["tablet", "pc"])
def test_first_page_opens_on_tomorrow(client, cohort, device):  # noqa: F811
    """오늘 일이 있어도, 날을 고르지 않고 열면 내일이 펼쳐진다. 준비물이 셈한 '처음 여는 날'도 내일이다."""
    tomorrow = get_today_kst() + datetime.timedelta(days=1)
    plain_order(day=0)
    order = plain_order(day=1)
    html = open_home(client, lead(), tab=None, device=device)
    assert _opened_day(html) == tomorrow.isoformat()
    assert has_row(html, order)
    assert first_open_day() == tomorrow


def test_who_sees_which_tab(client, cohort):  # noqa: F811
    """사람과 기기마다 열리는 탭. 열 수 없는 탭을 부르면 날짜 탭이 나온다(화면 여는 도우미의 설명과 같은 표)."""
    everyone = {"date", "changes", "all"}

    def extra(who, device) -> set[str]:
        """누구나 여는 탭 말고 더 열리는 탭."""
        opened = {_opened_tab(open_home(client, who, tab=tab, device=device))
                  for tab in ("date", "changes", "all", "parts", "mine", "steps", "crew")}
        assert everyone <= opened
        return opened - everyone

    who = worker()
    assert [extra(who, device) for device in (TABLET, PHONE, PC)] == [{"parts", "mine"}, set(), set()]
    for who in (lead(), worker(None)):
        assert [extra(who, device) for device in (TABLET, PHONE, PC)] == [
            {"parts", "steps", "crew"}, {"parts", "steps"}, {"steps"}]


def test_find_cuts_exactly_one_order(client, cohort):  # noqa: F811
    """줄과 카드를 자르면 그 주문 것만 나온다."""
    one, other = plain_order(sheets=2), plain_order()
    boss = lead()
    row = row_of(open_home(client, boss, tab="date"), one)
    assert one.name in row and other.name not in row

    who = worker()
    html = open_home(client, who)
    card = card_of(html, one, sheet=1)
    assert card.startswith("<article") and card.endswith("</article>") and card.count("<article") == 1
    assert one.keys[1] in card and one.keys[0] not in card
    assert buttons(card)
    assert has_card(html, other) and not has_card(open_home(client, who, day="none"), other)

    assert one.name in open_sheet(client, boss, one)


def test_missing_things_say_what_is_there(client, cohort):  # noqa: F811
    """못 찾으면 무엇을 찾았고 화면에 무엇이 있었는지 알려 준다."""
    shown, away = plain_order(), plain_order(day=5)
    who = worker()
    with pytest.raises(AssertionError, match=rf"주문 {away.id}번 줄이 화면에 없습니다\. 화면에 있는 주문: {shown.id}번"):
        row_of(open_home(client, who, tab="date"), away)
    with pytest.raises(AssertionError, match=rf"주문 {away.id}번의 1번째 도면 카드가 화면에 없습니다.*주문 {shown.id}번 1/1"):
        card_of(open_home(client, who), away)
    with pytest.raises(AssertionError, match="도면이 1장이라"):
        card_of("", shown, sheet=1)
    with client.session_transaction() as session:
        session.clear()
    with pytest.raises(AssertionError, match=rf"주소 {re.escape(HOME)}\?tab=parts · 상태 302"):
        open_home(client, None)


def test_buttons_reads_only_what_staff_see():
    """숨긴 단추 · 아이콘 · 글 없는 단추는 빼고, 막아 둔 단추는 넣는다."""
    html = """<div><button><svg><title>그림</title></svg> 완료 <span aria-hidden="true">›</span></button>
      <button hidden>숨김</button><button><img src="x.png"></button>
      <button aria-disabled="true"><b>맡기</b><small>3장</small></button><a href="#">링크</a></div>"""
    assert buttons(html) == ["완료", "맡기 3장"]


def test_shell_gives_only_the_middle(client, cohort):  # noqa: F811
    """``shell=True`` 는 메뉴에서 넘어올 때처럼 화면 조각만 받는다."""
    boss, order = lead(), plain_order()
    piece = open_home(client, boss, tab="date", shell=True)
    assert "<!doctype" not in piece.lower() and has_row(piece, order)
    assert "<!doctype" in open_home(client, None, tab="date").lower()
    assert get_home(client, None, tab="date", device=PHONE).status_code == 200


def test_blocked_sheet_gives_the_response_or_says_why(client, cohort):  # noqa: F811
    """시트가 막히면 ``get_sheet`` 는 응답을 그대로 주고, ``open_sheet`` 는 주소와 상태를 알려 주며 실패한다."""
    order, missing = plain_order(), 999999
    assert get_sheet(client, None, order).status_code == 302
    with pytest.raises(AssertionError, match=rf"주소 {SHEET}/{order.id} · 상태 302"):
        open_sheet(client, None, order)
    assert get_sheet(client, lead(), order).status_code == 200
    gone = get_sheet(client, None, missing).status_code
    assert gone != 200
    with pytest.raises(AssertionError, match=rf"주소 {SHEET}/{missing} · 상태 {gone}"):
        open_sheet(client, None, missing)


def test_pane_and_day_button_are_cut_alone():
    """날짜 장과 날짜 단추는 그 날 것 하나만 자른다. 뒤에 붙은 다른 날의 글은 들어오지 않는다."""
    html = ('<nav><a data-foms-home-daybtn="2026-01-02"><b>첫째 단추</b></a><a data-foms-home-daybtn="none">둘째 단추</a></nav>'
            '<div data-foms-home-daypane="2026-01-02"><div><p>첫째 날</p></div></div>'
            '<div data-foms-home-daypane="none"><p>날 없음</p></div><footer>바닥 글</footer>')
    day = datetime.date(2026, 1, 2)
    assert pane_of(html, day) == pane_of(html, "2026-01-02")
    assert pane_of(html, day) == '<div data-foms-home-daypane="2026-01-02"><div><p>첫째 날</p></div></div>'
    assert pane_of(html, "none") == '<div data-foms-home-daypane="none"><p>날 없음</p></div>'
    assert day_button(html, day) == '<a data-foms-home-daybtn="2026-01-02"><b>첫째 단추</b></a>'
    assert has_pane(html, day) and not has_pane(html, "recent")
    with pytest.raises(AssertionError, match=r"recent 날짜 장이 화면에 없습니다\. 화면에 있는 날: 2026-01-02, none$"):
        pane_of(html, "recent")
    with pytest.raises(AssertionError, match=r"recent 날짜 단추가 화면에 없습니다\. 화면에 있는 날: 2026-01-02, none$"):
        day_button(html, "recent")


def test_order_without_a_day_is_in_its_own_pane(client, cohort):  # noqa: F811
    """시공일이 없는 주문은 첫 화면이 처음 펴는 장에는 없고, 날 없는 장(머리 글 '출고일 없음')에 선다."""
    dated, undated = plain_order(), plain_order(day="none")
    boss = lead()
    first = open_home(client, boss, tab="date")
    assert has_row(first, dated) and not has_row(first, undated) and not has_pane(first, "none")
    assert has_pane(first, first_open_day()) and day_button(first, "none")
    pane = pane_of(open_home(client, boss, tab="date", day="none"), "none")
    assert has_row(pane, undated) and not has_row(pane, dated)
    assert home.NO_SHIP_DAY in pane and dated.name not in pane
