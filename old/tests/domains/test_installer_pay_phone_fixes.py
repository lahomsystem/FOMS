"""기사님 폰 '내 시공비' 화면 결함 다섯 가지(2026-12-19) — 설계서 2026-12-19-installer-pay-phone-dashboard §3.4 · §3.5.

1. 달 전체 문의(맨 아래 '금액이 이상하면 사무실에 문의하기')가 화면에 보이고 답도 읽힌다.
2. 답 기다리는 달 전체 문의가 있으면 같은 달에 또 보내지 못한다(서버 400 · 화면은 '답을 기다립니다').
3. 보낸 직후 그 자리에 '문의함' 상자가 선다(진짜 크롬 · 크롬이 없으면 건너뜀).
4. 아직 마감 안 한 지난 달은 큰 숫자 이름과 안내 글이 달라진다(이번 달은 그대로).
5. 돈을 드린 달은 '돈 드림' 아래 작은 글이 '매달 N일' 이 아니라 드린 날짜다.
이름 · 금액은 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

from db import db_session
from models import InstallerPayInquiry
from tests.support import crew_pay_paths
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes 는 픽스처로 쓴다
    DAY, MONTH, URL, _check_all, _close, _order, _statements, fakes,
)
from tests.domains.test_installer_pay_phone_view import (  # noqa: F401 — 준비 도구와 자동 픽스처
    PAGE, _fresh_live_cache, _setup, _view,
)

ROOT = Path(__file__).resolve().parents[2]
API = "/api/installer-pay/my/inquiries"
WAIT_TEXT = "문의함 · 답을 기다립니다"
BUTTON_TEXT = "금액이 이상하면 사무실에 문의하기"


def _html(client, query=f"?month={MONTH}") -> str:
    resp = client.get(PAGE + query)
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def _ask_month(client, message="빠진 날이 있어요", month=MONTH):
    return client.post(API, json={"month": month, "line_ref": {}, "reason": "MISSING_DAY", "message": message})


# --- 1 · 2. 달 전체 문의가 보이고, 답 기다리는 동안 또 못 보낸다 ------------------
def test_month_wide_inquiry_shows_then_answer_then_button_returns(app, fakes):
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    html = _html(client)
    assert BUTTON_TEXT in html and WAIT_TEXT not in html and _view(app, client)["month_asks"] == []

    created = _ask_month(client)
    assert created.status_code == 201, created.get_json()
    inq_id = int(created.get_json()["data"]["inquiry"]["id"])
    view = _view(app, client)
    assert view["month_waiting"] is True and len(view["month_asks"]) == 1
    ask = view["month_asks"][0]
    assert ask["id"] == inq_id and ask["message"] == "빠진 날이 있어요" and ask["status"] and not ask.get("answer")
    html = _html(client)
    assert "이 달 문의" in html and "빠진 날이 있어요" in html and WAIT_TEXT in html
    assert BUTTON_TEXT not in html and f'data-inq-id="{inq_id}"' in html and "빠진 날이 있습니다" in html   # 사유는 합니다체
    assert "item_ref" not in json.dumps(view, ensure_ascii=False)

    again = _ask_month(client, "또 보냄")                       # 서버도 막는다
    assert again.status_code == 400 and "이미 보내셨습니다" in again.get_json()["error"]

    answered, _ = _setup_admin_answer(app, inq_id, "그날을 더했습니다")
    assert answered.status_code == 200, answered.get_json()
    view = _view(app, client)
    assert view["month_waiting"] is False and view["month_asks"][0]["answer"] == "그날을 더했습니다"
    html = _html(client)
    assert "답 옴" in html and "그날을 더했습니다" in html and "— 회계팀" in html
    assert BUTTON_TEXT in html and WAIT_TEXT not in html    # 답이 오면 다시 문의할 수 있다


def _setup_admin_answer(app, inq_id, text):
    from tests.domains.test_installer_pay_closing import _client
    other, _ = _client(app)                                  # 회계 권한(관리자)의 다른 계정
    return other.put(f"{URL}/inquiries/{inq_id}", json={"answer": text}), other


def test_month_wide_inquiry_shows_even_when_the_month_has_no_data(app, fakes):
    """내역이 없는 달('빠진 날' 문의가 가장 많은 곳)에도 문의 목록과 단추 자리가 있다."""
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    empty = "2031-02"
    assert _ask_month(client, "이 달 일을 했는데 없습니다", month=empty).status_code == 201
    view = _view(app, client, f"?month={empty}")
    assert view["state"] == "empty" and view["month_waiting"] is True
    assert [q["message"] for q in view["month_asks"]] == ["이 달 일을 했는데 없습니다"]
    html = _html(client, f"?month={empty}")
    assert "이 달 문의" in html and "이 달 일을 했는데 없습니다" in html and WAIT_TEXT in html
    assert MONTH not in json.dumps(view["month_asks"])        # 다른 달 문의는 섞이지 않는다


def test_ask_param_focuses_a_month_wide_inquiry(app, fakes):
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    inq_id = int(_ask_month(client).get_json()["data"]["inquiry"]["id"])
    view = _view(app, client, f"?month={MONTH}&ask={inq_id}")
    assert view["focus_ask"] == {"id": inq_id, "day": None}
    html = _html(client, f"?month={MONTH}&ask={inq_id}")
    assert f'data-focus-id="{inq_id}"' in html and f'data-inq-id="{inq_id}"' in html


def test_other_peoples_month_wide_inquiry_never_shows(app, fakes):
    client, me = _setup(app)
    _order("하나", workers=("가가",))
    row = InstallerPayInquiry(month=MONTH, worker_key="나나", user_id=me.id + 999, line_ref={}, reason="OTHER",
                              message="남의비밀문의", status="OPEN")
    db_session.add(row)
    db_session.commit()
    other_id = int(row.id)
    view = _view(app, client)
    assert view["month_asks"] == [] and view["month_waiting"] is False
    assert "남의비밀문의" not in _html(client)
    assert _view(app, client, f"?month={MONTH}&ask={other_id}")["focus_ask"] is None


# --- 3. 보낸 직후 그 자리에 상자가 선다(진짜 크롬) ---------------------------------
def test_sending_month_wide_inquiry_shows_box_at_once_in_real_browser(app, fakes):
    sync_api = pytest.importorskip("playwright.sync_api")
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    html = _html(client)
    script = (ROOT / "static" / crew_pay_paths.MY_SCRIPT).read_text(encoding="utf-8")
    sent: list[dict] = []
    reply = {"success": True, "data": {"inquiry": {"id": 77, "message": "빠진 날이 있어요",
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
        page.wait_for_selector("[data-ip-month]")
        assert page.eval_on_selector("[data-ip-month-asks]", "e => e.hidden") is True
        page.click("[data-ip-month]")
        page.click('[data-ip-reason="MISSING_DAY"]')
        page.fill("[data-ip-message]", "빠진 날이 있어요")
        page.click("[data-ip-send]")
        page.wait_for_selector("[data-ip-month-wait]")
        assert sent and sent[0]["line_ref"] == {} and sent[0]["reason"] == "MISSING_DAY" and sent[0]["month"] == MONTH
        assert page.locator("[data-ip-month]").count() == 0                       # 단추는 사라지고
        assert WAIT_TEXT in page.inner_text("[data-ip-month-wait]")               # '답을 기다립니다'
        assert page.eval_on_selector("[data-ip-month-asks]", "e => e.hidden") is False
        assert "foms-ip__card" in page.get_attribute("[data-ip-month-asks]", "class")
        assert page.eval_on_selector("[data-ip-month-head]", "e => e.hidden") is False
        box = page.inner_text('[data-ip-month-asks] [data-inq-id="77"]')
        assert "문의함" in box and "빠진 날이 있습니다" in box and "빠진 날이 있어요" in box
        assert page.eval_on_selector("[data-ip-sheet]", "e => e.hidden") is True    # 창은 닫혔다
        browser.close()


# --- 4. 마감 전 지난 달 ----------------------------------------------------------
def test_unclosed_past_month_hero_changes_but_this_month_stays(app, fakes):
    client, _ = _setup(app)
    _order("하나", workers=("가가",))
    past = _view(app, client)                                  # 오늘 2031-04-02, 3월은 지난 달
    assert past["state"] == "live"
    assert past["hero"]["label"] == "3월 받으실 돈"
    assert past["hero"]["warn"] == "아직 마감 전이라 숫자가 바뀔 수 있습니다."
    fakes["value"] = date(2031, 3, 20)                         # 3월 한가운데 — 이번 달
    now = _view(app, client)
    assert now["hero"]["label"] == "지금까지 받으실 돈"
    assert now["hero"]["warn"] == "3/31 마감 전이라 숫자가 바뀔 수 있습니다. 시공이 끝나면 다음 날 더해집니다."
    fakes["value"] = date(2031, 3, 31)                         # 마지막 날도 이번 달
    assert _view(app, client)["hero"]["label"] == "지금까지 받으실 돈"


def test_home_card_always_asks_for_the_current_month():
    """홈 칸은 이번 달만 부르므로 '지난 달' 글이 닿지 않는다."""
    text = (ROOT / "foms/services/installer_pay/home_card.py").read_text(encoding="utf-8")
    assert 'month = today.strftime("%Y-%m")' in text and "month=month, this_month=month" in text and "ask=None" in text


# --- 5. 돈 드린 달의 '돈 드림' 작은 글 ----------------------------------------------
def test_paid_month_step_shows_paid_date_instead_of_pay_day(app, fakes):
    client, _ = _setup(app, pay_day=25)
    _order("하나", workers=("가가",))
    _check_all(client)
    assert _close(client).status_code in (200, 201)
    view = _view(app, client)
    assert view["steps"][3]["small"] == "매달 25일"
    sid = _statements()["가가"].id
    assert client.post(f"{URL}/statements/{sid}/paid").status_code in (200, 201)
    view = _view(app, client)
    badge = view["hero"]["badge"]
    assert badge["kind"] == "paid" and badge["text"].startswith("돈 드림 · ")
    md = badge["text"].split(" · ", 1)[1]
    assert re.fullmatch(r"\d{1,2}/\d{1,2}", md)
    assert view["steps"][3]["small"] == md and "매달" not in view["steps"][3]["small"]
    assert [s["state"] for s in view["steps"]][:3] == ["done", "done", "done"]
