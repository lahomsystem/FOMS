"""기사님 폰 '내 시공비' 두 가지(2026-12-19).

1. 분류가 안 된 시공 줄(분류 규칙에 안 걸려 금액을 못 정한 품목)도 폰에 '확인 중' 줄로 보인다 — 그날 자수에는 들어가니
   줄에서도 빠지면 날짜별 합과 안 맞는다. 돈 합계에는 안 든다. 그 줄만 있는 날도 날짜 칸이 선다.
2. 답을 받은 줄 문의에는 '다시 문의하기' 단추가 선다. 한 줄에 문의가 여럿이면 보낸 차례대로 모두 보이고,
   다시 보낸 뒤 마지막이 답 기다리는 중이면 단추 대신 '문의함' 상자만 남는다.
이름 · 금액은 지어낸 값이다.
"""
from __future__ import annotations

import re
from decimal import Decimal

import pytest

from db import db_session
from models import InstallerPayInquiry, Order
from tests.support import crew_pay_paths
from tests.support.crew_pay_paths import answer_inquiry
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes 는 픽스처로 쓴다
    DAY, MONTH, URL, _order, fakes,
)
from tests.domains.test_installer_pay_phone_view import (  # noqa: F401 — 준비 도구와 자동 픽스처
    PAGE, _fresh_live_cache, _lines, _setup, _view,
)

API = "/api/installer-pay/my/inquiries"
HOLD_DAY = "2031-03-06"
RE_ASK = "다시 문의하기"
FIRST_ASK = "이 줄 문의하기"


def _order_with(items: list[tuple[str, str]], *, day=DAY, worker="가가") -> int:
    sd = {"items": [{"product_name": n, "spec_width": w} for n, w in items],
          "schedule": {"construction": {"date": day}}, "shipment": {"construction_workers": [worker]}}
    order = Order(received_date="2031-02-01", customer_name="시험손님", phone="010-0000-0000", address="서울 어딘가 1",
                  product=items[0][0], status="COMPLETED", is_erp_order=True, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return int(order.id)


def _html(client) -> str:
    resp = client.get(f"{PAGE}?month={MONTH}")
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def _ask(client, ref, message="확인 부탁"):
    return client.post(API, json={"month": MONTH, "line_ref": ref, "reason": "UNITS", "message": message})


def _answer(inq_id: int, text: str) -> None:
    from types import SimpleNamespace
    answer_inquiry(db_session, inquiry_id=inq_id, actor=SimpleNamespace(id=1), answer=text)
    db_session.commit()


# --- 1. 분류 안 된 시공 줄 -----------------------------------------------------
def test_unclassified_item_shows_as_hold_line_and_day_numbers_agree(app, fakes):
    client, _ = _setup(app)
    both = _order_with([("붙박이장", "3000"), ("철거비", "1800")])
    only = _order_with([("철거비", "1800")], day=HOLD_DAY)
    view = _view(app, client)

    holds = [ln for ln in _lines(view) if ln["hold"] and ln["kind"] == "item"]
    assert sorted(ln["order_no"] for ln in holds) == sorted([f"주문 {both}", f"주문 {only}"])
    for ln in holds:
        assert ln["name"] == "철거비" and ln["won"] == "금액 정하는 중" and ln["meta"] == "사무실이 금액을 정하는 중입니다"
        assert ln["ref"]["amount"] is None and ln["ref"]["kind"] == "item" and ln["ref"]["item_name"] == "철거비"

    days = {d["key"]: d for d in view["days"]}
    assert set(days) == {DAY, HOLD_DAY}                       # 그 줄만 있는 날도 날짜 칸이 선다
    assert {"kind": "closed", "text": "확인 중 1"} in days[HOLD_DAY]["chips"] and days[HOLD_DAY]["won"] == "0원"
    assert {"kind": "closed", "text": "확인 중 1"} in days[DAY]["chips"]
    assert view["stats"]["days"] == 2
    # 돈 합계는 hold 줄을 빼고 센다 · 맨 위 안내 글에는 든다
    for d in days.values():
        paid = sum(ln["ref"]["amount"] for ln in d["lines"] if not ln["hold"])
        assert d["won"] == f"{paid:,}원"
    assert view["hold"]["count"] == 2 and view["hold"]["text"] == "시공 2건(3/5, 3/6)은 사무실이 금액을 정하면 더해집니다."


def test_day_units_equal_sum_of_its_line_units(app, fakes):
    """날짜 칸 자수 = 그 날 줄들의 자수 합(채움 줄 포함). hold 줄을 빼면 이 합이 어긋난다."""
    client, _ = _setup(app)
    _order_with([("붙박이장", "3000"), ("철거비", "1800")])
    _order_with([("철거비", "1800")], day=HOLD_DAY)
    view = _view(app, client)

    def num(text: str) -> Decimal:
        return Decimal(re.sub(r"[^0-9.]", "", text) or "0")

    for d in view["days"]:
        line_sum = sum((num(ln["units"]) for ln in d["lines"]), Decimal(0))
        assert num(d["units"]) == line_sum, (d["key"], d["units"], [ln["units"] for ln in d["lines"]])
    assert sum(num(d["units"]) for d in view["days"]) == num(view["stats"]["units"])   # 날짜 칸 합 = 달 자수


def test_hold_item_line_can_be_asked_about_and_server_knows_its_key(app, fakes):
    client, _ = _setup(app)
    _order_with([("철거비", "1800")])
    html = _html(client)
    assert FIRST_ASK in html and "금액 정하는 중" in html and 'class="foms-ip__ln is-hold"' in html
    ref = next(ln for ln in _lines(_view(app, client)) if ln["hold"])["ref"]
    resp = _ask(client, ref)
    assert resp.status_code == 201, resp.get_json()            # 문의 서버 검사가 이 줄 열쇠를 안다
    assert _ask(client, {**ref, "item_name": "없는 물건"}).status_code == 400
    assert _ask(client, ref).status_code == 400                # 답 기다리는 같은 줄


def test_not_install_line_stays_out_of_both_units_and_lines(app, fakes):
    """'시공비 아님'(철거비로 정한 줄)은 하루 자수에도 없으니 줄에도 없다 — 합이 서로 맞는다."""
    from tests.support.crew_pay_paths import _day_lines
    day = {"day": DAY, "lines": [
        {"item_name": "철거비", "order_id": 5, "units": "2", "amount": 0, "checks": ["시공비 아님"], "counts_for_day": False},
        {"item_name": "분류전", "order_id": 5, "units": "2", "amount": None, "checks": ["분류 없음"], "counts_for_day": True},
    ]}
    rows = _day_lines(day, True)
    assert [r["name"] for r in rows] == ["분류전"] and rows[0]["hold"] is True and rows[0]["units"] == "2.0자"


# --- 2. 답을 받은 줄 문의의 다시 문의하기 ------------------------------------------
def _item_ref(app, client) -> dict:
    return next(ln for ln in _lines(_view(app, client)) if ln["kind"] == "item" and not ln["hold"])["ref"]


def test_answered_line_inquiry_offers_ask_again_and_old_answers_stay(app, fakes):
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    ref = _item_ref(app, client)
    html = _html(client)
    assert FIRST_ASK in html and RE_ASK not in html

    first = _ask(client, ref, "처음 문의")
    assert first.status_code == 201, first.get_json()
    first_id = int(first.get_json()["data"]["inquiry"]["id"])
    html = _html(client)
    assert "처음 문의" in html and RE_ASK not in html and FIRST_ASK not in html     # 답 기다리는 동안은 단추 없음
    assert _ask(client, ref).status_code == 400

    _answer(first_id, "첫 번째 답입니다")
    html = _html(client)
    assert "첫 번째 답입니다" in html and RE_ASK in html and FIRST_ASK not in html
    assert html.index("첫 번째 답입니다") < html.index(RE_ASK)                         # 단추는 답 아래

    second = _ask(client, ref, "두 번째 문의")                                          # 서버는 OPEN 만 막으니 다시 보내진다
    assert second.status_code == 201, second.get_json()
    second_id = int(second.get_json()["data"]["inquiry"]["id"])
    html = _html(client)
    assert RE_ASK not in html and FIRST_ASK not in html                                # 마지막이 OPEN — 단추 대신 문의함 상자
    assert html.index("처음 문의") < html.index("첫 번째 답입니다") < html.index("두 번째 문의")   # 보낸 차례대로, 옛 답도 그대로
    assert html.count("foms-ip__rq") == 2 and html.count("foms-ip__ra") == 1
    assert f'data-inq-ids="{first_id} {second_id}"' in html and f'data-inq-id="{second_id}"' in html
    view = _view(app, client)
    line = next(ln for ln in _lines(view) if ln["inquiries"])
    assert [q["id"] for q in line["inquiries"]] == [first_id, second_id] and line["inquiry"]["id"] == second_id

    _answer(second_id, "두 번째 답입니다")
    html = _html(client)
    assert html.index("두 번째 답입니다") < html.index(RE_ASK) and html.count(RE_ASK) == 1
    assert db_session.query(InstallerPayInquiry).count() == 2


def test_ask_again_button_keeps_the_same_ask_markup(app, fakes):
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    ref = _item_ref(app, client)
    inq_id = int(_ask(client, ref).get_json()["data"]["inquiry"]["id"])
    _answer(inq_id, "답")
    html = _html(client)
    button = re.search(r"<button[^>]*data-ip-ask[^>]*>.*?</button>", html, re.S).group(0)
    assert 'class="foms-ip__ask"' in button and "data-ref=" in button and "data-what1=" in button
    assert 'data-reason="UNITS"' in button and RE_ASK in button


def test_ask_again_in_real_browser_puts_new_box_after_old_answer(app, fakes):
    import json
    from pathlib import Path
    sync_api = pytest.importorskip("playwright.sync_api")
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    ref = _item_ref(app, client)
    _answer(int(_ask(client, ref, "처음 문의").get_json()["data"]["inquiry"]["id"]), "첫 번째 답입니다")
    html = _html(client)
    script = (Path(__file__).resolve().parents[2] / "static" / crew_pay_paths.MY_SCRIPT).read_text(encoding="utf-8")
    sent: list[dict] = []
    reply = {"success": True, "data": {"inquiry": {"id": 88, "message": "두 번째 문의",
                                                      "created_at": "2031-04-02 09:30"}}, "error": None}
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # 브라우저가 깔리지 않은 곳(주 CI)
            pytest.skip(f"크롬 없음: {exc}")
        page = browser.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()

        def _serve(route):
            url = route.request.url
            if crew_pay_paths.MY_SCRIPT.rsplit("/", 1)[1] in url:
                return route.fulfill(body=script, content_type="application/javascript")
            if url.split("?")[0].endswith("/api/installer-pay/my/inquiries"):
                sent.append(json.loads(route.request.post_data or "{}"))
                return route.fulfill(status=201, body=json.dumps(reply), content_type="application/json")
            if url.split("?")[0].endswith("/erp/my-installer-pay"):
                return route.fulfill(body=re.sub(r"<script[^>]*src=[^>]*></script>", "", html)
                                     + f'<script src="/static/{crew_pay_paths.MY_SCRIPT}"></script>',
                                     content_type="text/html; charset=utf-8")
            return route.fulfill(status=404, body="")

        page.route("**/*", _serve)
        page.goto(f"http://foms.test{PAGE}?month={MONTH}")
        page.wait_for_selector(".foms-ip__ask")
        assert RE_ASK in page.inner_text(".foms-ip__ask")
        page.click(".foms-ip__ask")
        page.click('[data-ip-reason="UNITS"]')
        page.fill("[data-ip-message]", "두 번째 문의")
        page.click("[data-ip-send]")
        page.wait_for_function("() => document.querySelectorAll('.foms-ip__ln .foms-ip__rq').length === 2")
        assert sent and sent[0]["line_ref"] == ref and sent[0]["reason"] == "UNITS"
        assert page.locator(".foms-ip__ask").count() == 0                           # 단추는 문의함 상자로 바뀌었다
        text = page.inner_text(".foms-ip__ln:has(.foms-ip__ra)")
        assert text.index("첫 번째 답입니다") < text.index("두 번째 문의")
        browser.close()
