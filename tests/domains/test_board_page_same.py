"""현황판 화면과 태블릿 옆 창의 옛 코드와 새 코드가 같은 자료에 똑같이 답하는지.

화면 글 · 응답 머리글 · 화면에 넘긴 값 · DB 에 보낸 SQL 과 값 · 담아 두는 값과 그 열쇠를 글자까지 견준다.
"""

from __future__ import annotations

import datetime
import re
from typing import Any

import pytest
from flask import template_rendered
from sqlalchemy import event

from db import db_session, engine
from foms.platform import area_switch
from foms.services import context_processors
from foms.services.common import dashboard_cache, menu_choice
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.erp_actions.lifecycle import propose
from foms.services.integrations.naver_commerce.constants import (
    OWNER_USERNAME,
    SOURCE_MARKER,
)
from foms.services.orders.glance_rules import business_window_dates
from models import (
    Order,
    OrderAssignment,
    OrderAttachment,
    OrderDraft,
    PartnerOrg,
    ProductionDefect,
    User,
)
from tests.domains.test_graft_cells import _switch
from tests.domains.test_history_same import CLOCK, Answer, _log_in, _plain
from tests.support import board_paths
from tests.support.fragver_fake_redis import FakeRedis

URL = "/erp/dashboard"
#: 부를 때마다, 또는 싣는 파일의 이름에 따라 달라지는 머리글. 이름이 있는지만 견준다.
CHANGING_HEADERS = {"Content-Length", "ETag", "X-FOMS-REQ-DIAG", "X-Request-ID", "Set-Cookie", "Date"}
#: 걸린 시간이 든 머리글. 숫자만 가리고 이름과 차례는 견준다.
TIMED_HEADERS = {"Server-Timing", "X-FOMS-EPT-B7-RENDER-MS", "X-FOMS-EPT-B7-PHASES"}
#: 견줄 값이 아닌 것. 날씨 띠를 그리는 함수는 옛 코드에서는 전역으로, 새 코드에서는 값으로 템플릿에 준다.
NOT_VALUES = {"session", "company", "wx_timeline_band", "wx_timeline_defs"}
#: 옛 화면이 따로따로 싣던 파일. 새 화면은 아래 두 묶음으로 싣는다.
OLD_FILES = re.compile(
    r'<(?:link|script)[^>]*/static/(?:css/components/foms-(?:v2-cs-hero|call-log|draft-resume)'
    r"|css/contexts/orders/dashboard-(?:grid|gateway-notifications|control-tower|tower-weather)|js/foms/mobile-(?:queue-scroll|queue-focus|tower|tower-colors))"
    r"\.(?:css|js)[^>]*>(?:</script>)?"
    r"|/static/js/foms/tablet-bulk-select\.js\S*"  # 한꺼번에 싣는 파일 목록에 적힌 주소
)
NEW_FILES = re.compile(
    r"<(?:link|script)[^>]*/static/dist/(?:board|board-phone)\.(?:css|js)[^>]*>(?:</script>)?"
    r'|\?v=[0-9a-f]+(?=" alt="[^"]*" class="erp-lahom-logo)'  # 새 화면은 로고 주소에도 판 번호를 붙인다
)
#: 옛 화면이 태그에 바로 적던 모양을 새 화면은 class 로 적는다. 어느 class 가 어느 모양인지까지 견준다.
MOVED_STYLES = {
    "board-head": "font-size: 1.1rem; font-weight: 700; color: #495057; background-color: #e9ecef;",
    "board-cell": "font-size: 1.1rem; color: #495057;",
    "board-cell-long": "font-size: 1.1rem; color: #495057; word-break: break-word;",
    "board-cell-customer": "font-size: 1.1rem; color: #212529; min-width: 120px;",
    "board-fit": "width: fit-content;",
    "board-dates": "line-height:1.6;",
    "board-date-input": "font-size: 1rem; max-width: 10rem;",
    "board-empty": "font-size: 1.1rem;",
    "board-file-count": "cursor: pointer; font-size: 1rem !important; padding: 0.4em 0.7em !important; text-align: center; display: inline-block;",
    "board-detail-link": "cursor: pointer; font-size: 1rem !important; padding: 0.4em 0.7em !important; text-align: center; display: inline-block; text-decoration: none;",
    "board-detail-icon": "font-size: 1rem !important;",
    "board-quest-mark": "font-size: 1rem; padding: 0.4em 0.7em;",
    "board-quest-toggle": "font-size: 1.1rem; padding: 0.5em 0.8em;",
    "board-quest-title": "font-size: 1.05rem;",
    "board-quest-state": "font-size: 0.9rem; padding: 0.4em 0.6em;",
    "board-quest-small": "font-size: 0.9rem;",
    "board-quest-team": "font-size: 1rem;",
    "board-quest-approved": "font-size: 0.9rem; padding: 0.3em 0.6em;",
    "board-quest-approve": "font-size: 0.9rem; padding: 0.3rem 0.6rem;",
    "board-bulk-status": "width: auto; min-width: 8rem;",
    "board-filters": "border-top: 1px solid #e9ecef; border-bottom-left-radius: 8px; border-bottom-right-radius: 8px; padding: 0.75rem 1.25rem;",
    "board-filter-name": "color: #6c757d; font-weight: 600; font-size: 0.95rem;",
    "board-filter-search": "width: auto; flex: 1; min-width: 200px; max-width: 320px;",
    "board-filter-choice": "width: auto; min-width: 110px;",
    "board-filter-check": "width: 1.1em; height: 1.1em; cursor: pointer;",
    "board-filter-check-name": "font-size: 0.9rem; cursor: pointer; padding-top: 2px;",
}
#: 다른 규칙의 !important 에 늘 져서 화면에 나타나지 않던 모양. 새 화면은 적지 않는다.
UNSEEN_STYLES = re.compile(r'(<span class="badge bg-[^"]*")\s+style="font-size: 1\.1rem; padding: 0\.5em 0\.[78]em;"')
#: 설정을 담은 빈 칸. 옛 화면은 style 로, 새 화면은 hidden 으로 숨긴다.
HIDDEN_BOX = re.compile(r'(<div id="erp-dashboard-config"[^\n]*) hidden(?= aria-hidden="true"></div>)')
TAG = re.compile(r"""<([a-z][a-z0-9]*)((?:\s+[^\s=<>"']+(?:=(?:"[^"]*"|'[^']*'))?)+)(\s*/?>)""")
MOVED_CLASS = re.compile(r'(?<=[ "])(?:' + "|".join(sorted(MOVED_STYLES, key=len, reverse=True)) + r')(?=[ "])')
#: 옛 화면이 태그에 바로 적던 움직임과, 새 화면이 그 자리에 두고 `board.js` 가 찾는 표시.
MOVED_ACTIONS = {
    'onchange="this.form.submit()"': "data-board-filter",
    'onclick="saveDraftsmanAssignment()"': "data-board-save-draftsmen",
    'onclick="submitDrawingRevision()"': "data-board-send-revision",
}
OLD_TEMPLATES = {new: old for name, (old, new) in board_paths._FILES.items() if name.endswith("_TEMPLATE")}
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}
TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"}
PC = {"foms_ptr": "fine", "foms_vw": "wide"}
SHELL = {"X-FOMS-ERP-SHELL": "1"}
ACCOUNTS = [("ADMIN", None), ("STAFF", "SALES"), ("STAFF", "DRAWING"), ("VIEWER", None), ("FREELANCER", "SALES")]
RISKS = ("construction_unready", "drawing_stalled", "measure_unassigned", "balance_due")
FILTERS = (
    "", "page=2", "page=0", "page=99", "page=x", "stage=MEASURE", "stage=DRAWING&sort=amount", "stage=없는단계",
    "urgent=1", "has_alert=1", "alert_type=urgent", "alert_type=construction_d3", "team=CS", "team=SALES", "team=DRAWING",
    "mine=1", "mine=1&q=김가나", "today=1", "status=ON_HOLD", "sort=schedule", "sort=measure_date&dir=asc", "sort=construction_date&dir=desc",
    "view=queue", "tower_mine=1", "order=5", *(f"risk={risk}" for risk in RISKS), "risk=balance_due&q=김가나", "risk=없는위험",
)
#: 이력으로 넘기거나 '과거 이력에 더 있다'고 알리는 갈래와, 그것을 막는 조건.
SEARCHES = (
    "q=김가나", "q=지난손님", "q=없는말", "q=없는말&from_history=1", "q=없는말&from_dashboard=1", "q=없는말&page=2", "q=김가나&page=2",
    "q=없는말&mine=1", "q=없는말&team=CS", "q=없는말&urgent=1", "q=없는말&has_alert=1", "q=없는말&alert_type=urgent",
    "q=김가나&urgent=1", "q=없는말&risk=balance_due", "q=ㄱㄱㄴ", "q=없는말&stage=MEASURE", "q=없는말&foms_shell=1",
)


def _order(number: int, stage: str, name: str = "김가나", **columns: Any) -> Order:
    """가짜 주문 하나. `days` 는 시공까지 남은 날수, `document` 는 문서에 덮어쓸 값이다."""
    day = (get_today_kst() + datetime.timedelta(days=columns.pop("days", 20))).isoformat()
    document = {
        "parties": {"customer": {"name": name, "phone": "010-1234-5678"}, "manager": {"name": "맡은사람"},
                    "orderer": {"name": "라홈" if number % 4 == 0 else "가짜상회"}},
        "site": {"address_full": f"가짜시 가짜구 {number}"},
        "items": [{"product_name": "가짜장", "price": 1_000_000}],
        "totals": {"balance_amount": 700_000},
        "schedule": {"construction": {"date": day}, "measurement": {"date": day}},
        "workflow": {"stage": stage},
        **columns.pop("document", {}),
    }
    return Order(**{
        "received_date": "2026-03-01", "customer_name": name, "phone": "010-1234-5678", "address": f"가짜시 가짜구 {number}",
        "product": "가짜장", "status": stage, "is_erp_order": True, "manager_name": "맡은사람" if number % 2 else "남의담당",
        "structured_data": document, "erp_stage_code": stage, "erp_construction_date": day, "erp_measurement_date": day,
        "erp_stage_updated_at": now_utc_naive() - datetime.timedelta(days=5),
        "created_at": datetime.datetime.now() - datetime.timedelta(hours=number + 1), **columns,
    })


def _risky_orders() -> list[Order]:
    """네 가지 챙길 일에 하나씩 걸리는 주문. 전화가 있는 것과 없는 것을 섞는다."""
    no_phone = {"parties": {"customer": {"name": "번호없는손님"}, "manager": {"name": "맡은사람"}}}
    # 이 날짜 안에 드는 주문만 급하다고 본다. 쉬는 날에 돌려도 걸리도록 그 안에서 고른다.
    today = get_today_kst()
    soon = (datetime.date.fromisoformat(business_window_dates(today, max_business_days=3, window_days=10)[0]) - today).days
    nobody = {"parties": {"customer": {"name": "담당없는손님", "phone": "010-1234-5678"}}}
    return [
        _order(100, "RECEIVED", days=soon), _order(101, "MEASURE", "번호없는손님", days=soon, phone="", document=no_phone),
        _order(102, "CONSTRUCTION", days=soon, erp_urgent=True, document={"flags": {"urgent": True}}),
        _order(103, "MEASURE", "담당없는손님", days=soon, manager_name="", document=nobody), _order(104, "DRAWING"), _order(105, "CONFIRM"),
    ]


@pytest.fixture()
def world(app) -> dict[str, Any]:
    """두 쪽을 넘는 주문과 화면의 갈래마다 하나씩 걸리는 주문."""
    partner = PartnerOrg(name="가짜협력사")
    keeper = User(username=OWNER_USERNAME, password="x", role="STAFF", name="보류함", is_active=True)
    db_session.add_all([partner, keeper])
    db_session.flush()
    stages = ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED", "AS")
    orders = [_order(number, stages[number % len(stages)], partner_org_id=partner.id if number % 5 == 0 else None) for number in range(54)]
    orders += _risky_orders()
    collected = _order(110, "RECEIVED", "수집손님", document={"source": SOURCE_MARKER})
    past = _order(111, "COMPLETED", "지난손님", erp_stage_updated_at=datetime.datetime.now() - datetime.timedelta(days=100))
    gone = _order(112, "RECEIVED", "지운손님", status="DELETED", deleted_at="2026-03-01 12:00:00")
    plain = _order(113, "RECEIVED", "옛방식손님", is_erp_order=False)
    db_session.add_all([*orders, collected, past, gone, plain])
    db_session.flush()
    db_session.add_all([
        OrderAssignment(order_id=collected.id, domain="SALES", user_id=keeper.id, source="INITIAL_OWNER", active=True,
                        assigned_by_user_id=keeper.id),
        ProductionDefect(order_id=orders[0].id, reason="파손", reported_at=now_utc_naive()),
        OrderAttachment(order_id=orders[1].id, filename="가짜사진.jpg", file_type="image", category="measurement", item_index=0,
                        storage_key="orders/1/fake.jpg"),
    ])
    db_session.commit()
    ids = [order.id for order in (*orders, past, collected)]
    return {"ids": ids, "partner": partner.id, "past": past.id, "gone": gone.id, "plain": plain.id, "photo": orders[1].id}


@pytest.fixture()
def ask(app, client, monkeypatch):
    """같은 요청을 옛 코드와 새 코드에 보내 모두 같은지 보고, 그 답을 돌려준다."""
    seen: list[tuple[str, str]] = []
    given: list[tuple[str, str]] = []
    counted: list[tuple[str, str]] = []
    warm: list[bool] = []
    for limiter in app.extensions["limiter"]:  # '너무 많이 불렀다'는 답끼리 견주지 않게.
        monkeypatch.setattr(limiter, "enabled", False)
    # 차림표 기본값은 30초만 기억한다. 견주는 도중에 그 시간이 끝나면 한쪽만 다시 읽는다.
    monkeypatch.setattr(menu_choice, "_TTL_SEC", 86_400.0)
    # 관리자 머리글의 직원 목록은 60초만 기억한다. 같은 까닭으로 붙잡아 둔다.
    monkeypatch.setattr(context_processors, "_ADMIN_SWITCH_USERS_TTL_SEC", 86_400.0)
    menu_choice.clear_cache()

    def note(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        if "area_switches" not in str(parameters):
            # 바탕의 함수는 설정 한 줄을 다른 글로 읽는다. 어떤 설정을 몇 번 읽는지만 견준다.
            if statement.startswith("SELECT system_settings."):
                statement, parameters = "설정 한 줄 읽기", parameters[:1]
            seen.append((statement, "" if "SET last_login" in statement else CLOCK.sub(r"\1", str(parameters))))

    def draw(_app: Any, template: Any, context: dict[str, Any], **_rest: Any) -> None:
        drawn = OLD_TEMPLATES.get(template.name, template.name)
        given.extend((f"{drawn}: {name}", _plain(value)) for name, value in sorted(context.items()) if name not in NOT_VALUES)

    def once(url: str, areas: str, headers: dict[str, str], signed_in: dict[str, Any], redis: FakeRedis) -> Answer:
        monkeypatch.setenv(area_switch.LOCAL_ENV, areas)
        monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", lambda: redis)
        monkeypatch.setattr(dashboard_cache, "is_dashboard_micro_cache_enabled", lambda: True)
        # 담을 때 남기는 글에 화면 이름 · 조각 이름 · 열쇠 · 담아 둘 초가 들어 있다.
        monkeypatch.setattr(dashboard_cache.logger, "debug", lambda text, *words, **_rest: counted.append((text, str(words))))
        monkeypatch.setattr(dashboard_cache, "record_slice_observation", lambda name, result, _ms: counted.append((name, result)))
        with client.session_transaction() as session:
            session.clear()
            session.update(signed_in)
        for noted in (seen, given, counted):
            noted.clear()
        got = client.get(url, headers=headers)
        sql = list(seen)
        with client.session_transaction() as session:
            after = {name: value for name, value in session.items() if name != "last_seen_touch_ts"}
        body = _without_files(got.data, NEW_FILES if areas else OLD_FILES)
        body = body if areas else _with_marks(body)
        body = _with_styles_first(body)
        return Answer(got.status_code, body, _steady(got.headers), list(given), sql, [*counted, *sorted(redis.kv.items())], after)

    def both(url: str, *, is_stored: bool = False, **headers: str) -> Answer:
        with client.session_transaction() as session:
            signed_in = dict(session)
        if not warm:  # 처음 한 번만 읽어 기억하는 값을 채워 옛것과 새것의 처지를 같게 한다.
            once(URL, "", {}, signed_in, FakeRedis())
            warm.append(True)
        stored = FakeRedis()
        old = once(url, "", headers, signed_in, stored)
        new = once(url, "board", headers, signed_in, stored if is_stored else FakeRedis())
        for field in ("status", "body", "given") if is_stored else Answer._fields:
            assert getattr(new, field) == getattr(old, field), f"{url}: {field}"
        return new

    event.listen(engine, "before_cursor_execute", note)
    template_rendered.connect(draw, app)
    yield both
    template_rendered.disconnect(draw, app)
    event.remove(engine, "before_cursor_execute", note)
    menu_choice.clear_cache()


@pytest.fixture()
def phone_shell(monkeypatch) -> None:
    """휴대폰 화면을 쓰는 사람으로 만든다. 불량 표도 켠다."""
    for name, value in (("ERP_MOBILE_V2_ENABLED", "true"), ("FOMS_V3_SHELL_COHORT", "all"),
                        ("FOMS_PRODUCTION_DEFECT_BOARD", "on"), ("FOMS_PRODUCTION_DEFECT_TAG", "on")):
        monkeypatch.setenv(name, value)


def _without_files(body: bytes, files: re.Pattern[str]) -> bytes:
    """이름이 바뀐 스타일과 스크립트를 싣는 줄, 그 자리에 남는 빈 줄을 지운다."""
    # 새 화면은 설명글을 브라우저로 보내지 않는다. 설명글은 화면에 보이지 않으니 양쪽에서 빼고 견준다.
    shown = re.sub(r"<!-- .*? -->", "", body.decode())
    lines = (files.sub("", line) for line in shown.splitlines())
    return "\n".join(line for line in lines if line.strip()).encode()


def _with_styles_first(body: bytes) -> bytes:
    """class 로 옮긴 모양을 옛 글로 되돌리고, 태그에 적은 모양을 모두 맨 앞에 둔다. 그 밖의 글은 그대로다."""

    def rewrite(tag: re.Match[str]) -> str:
        name, words, end = tag.groups()
        styles = re.findall(r'\sstyle="([^"]*)"', words)
        words = re.sub(r'(?:\n\s*|\s)style="[^"]*"', "", words)
        written = re.search(r'\sclass="([^"]*)"', words)
        for moved in MOVED_CLASS.findall(written[0]) if written else ():
            styles.append(MOVED_STYLES[moved])
            words = words.replace(f' class="{moved}"', "", 1).replace(f' {moved}"', '"', 1)
        return f"<{name}{''.join(f' style={style!r}' for style in styles)}{words}{end}"

    text = HIDDEN_BOX.sub(r'\1 style="display:none"', UNSEEN_STYLES.sub(r"\1", body.decode()))
    return TAG.sub(rewrite, text).encode()


def _with_marks(body: bytes) -> bytes:
    """옛 화면의 움직임을 새 화면의 표시로 바꿔 적는다. 새 화면에 옛 글이 남거나 표시가 빠지면 어긋난다."""
    for action, mark in MOVED_ACTIONS.items():
        body = body.replace(action.encode(), mark.encode())
    return body


def _steady(headers: Any) -> list[tuple[str, str]]:
    def shown(name: str, value: str) -> str:
        if name in CHANGING_HEADERS:
            return ""
        return re.sub(r"\d+(\.\d+)?", "0", value) if name in TIMED_HEADERS else value

    return sorted((name, shown(name, value)) for name, value in headers)


def _hold(client: Any, device: dict[str, str]) -> None:
    """화면을 여는 기기를 바꾼다."""
    for name in PHONE:
        client.delete_cookie(name, domain="localhost")
    for name, value in device.items():
        client.set_cookie(name, value, domain="localhost")


def _value(answer: Answer, name: str) -> str:
    """현황판 화면에 넘긴 값 하나."""
    return next(value for key, value in answer.given if key.startswith("orders/") and key.endswith(f": {name}"))


def test_new_code_answers(app, client, world, monkeypatch) -> None:
    """견줄 때 새 코드가 정말 불리는지. 아니면 옛 코드끼리 견주고도 초록이 된다."""
    called: list[str] = []
    from foms.areas.board.routes import page, sheet

    monkeypatch.setattr(page, "find_orders", lambda *_rest: called.append("page") or _stop())
    monkeypatch.setattr(sheet, "order_for_sheet", lambda *_rest: called.append("sheet"))
    _log_in(client, world, "ADMIN", None)
    monkeypatch.setenv(area_switch.LOCAL_ENV, "board")
    assert client.get(URL).status_code == 500
    assert client.get(f"{URL}/tablet-sheet/{world['photo']}").status_code == 404
    assert called == ["page", "sheet"]


def test_new_page_loads_the_new_files(client, world, phone_shell, monkeypatch) -> None:
    """견줄 때 지운 파일을 새 화면이 정말 싣는지, 옛 파일을 함께 싣지는 않는지."""
    _log_in(client, world, "ADMIN", None)
    pages = {}
    for areas in ("", "board"):
        monkeypatch.setenv(area_switch.LOCAL_ENV, areas)
        pages[areas] = client.get(URL).get_data(as_text=True)
    assert OLD_FILES.search(pages[""]) and not NEW_FILES.search(pages[""])
    assert not OLD_FILES.search(pages["board"])
    assert all(f"/static/dist/{name}" in pages["board"] for name in ("board.css", "board.js", "board-phone.css", "board-phone.js"))


def test_new_calendar_draws_with_the_new_band(app, client, world, phone_shell, monkeypatch) -> None:
    """옛 코드가 전역으로 둔 날씨 띠 함수가 없어져도 새 홈과 새 달력이 그려지는지."""
    _log_in(client, world, "ADMIN", None)
    _hold(client, PHONE)
    monkeypatch.setenv(area_switch.LOCAL_ENV, "board")
    for name in ("wx_timeline_band", "wx_timeline_defs"):
        monkeypatch.delitem(app.jinja_env.globals, name)
    assert 'class="tl-svg' in client.get(URL).get_data(as_text=True)
    assert 'class="tl-svg' in client.get(f"{URL}/field-calendar").get_json()["data"]["html"]


def _stop() -> None:
    raise LookupError


@pytest.mark.parametrize("role, team", ACCOUNTS)
def test_list_is_the_same(client, ask, world, role, team) -> None:
    _log_in(client, world, role, team)
    found = {address: ask(f"{URL}?{address}") for address in (*FILTERS, f"partner_org={world['partner']}")}
    assert {answer.status for answer in found.values()} == {200}
    assert "'risk_cta'" not in _value(found[""], "orders")
    if role == "FREELANCER":
        return
    assert "김가나" in _value(found["page=2"], "orders")
    assert "tel:01012345678" in _value(found["risk=balance_due"], "orders")
    assert "/mobile" in _value(found["risk=balance_due"], "orders")  # 전화번호가 없는 주문
    assert "focus=assignee" in _value(found["risk=measure_unassigned"], "orders")
    assert "desk.channel.io" in _value(found["risk=construction_unready"], "orders")
    assert "가짜사진.jpg" in _value(found["stage=MEASURE"], "orders") or "fake" in _value(found["stage=MEASURE"], "orders")


@pytest.mark.parametrize("role, team", ACCOUNTS)
def test_search_is_the_same(client, ask, world, role, team) -> None:
    """찾는 말이 없는 주문은 과거 이력으로 넘기고, 지난 주문이 더 있으면 알린다. 프리랜서에게는 둘 다 하지 않는다."""
    _log_in(client, world, role, team)
    # 고른 협력사는 쿠키에 남아 그 뒤의 화면도 거르므로 맨 끝에 부른다.
    addresses = (*SEARCHES, "q=지난손님&from_history=1", f"q=없는말&partner_org={world['partner']}")
    found = {address: ask(f"{URL}?{address}") for address in addresses}
    moved = {address for address, answer in found.items() if answer.status == 302}
    if role == "FREELANCER":
        assert not moved and _value(found["q=김가나"], "history_more") == "None"
        return
    assert {"q=없는말", "q=지난손님", "q=없는말&foms_shell=1", f"q=없는말&partner_org={world['partner']}"} <= moved
    assert not moved & {"q=없는말&from_history=1", "q=없는말&page=2", "q=없는말&mine=1", "q=없는말&team=CS", "q=없는말&urgent=1"}
    assert "'count'" in _value(found["q=지난손님&from_history=1"], "history_more")


@pytest.mark.parametrize("role, team", ACCOUNTS)
def test_linked_order_is_the_same(client, ask, world, role, team) -> None:
    """검색 카드로 찾아온 주문은 끝난 지 오래됐어도 맨 위에 나온다. 휴지통에 있거나 옛 방식 주문이면 나오지 않는다."""
    _log_in(client, world, role, team)
    past = ask(f"{URL}?focus_order={world['past']}")
    assert "지난손님" in _value(past, "orders")
    for address in (
        f"focus_order={world['gone']}", f"focus_order={world['plain']}", f"focus_order={world['ids'][0]}", f"focus_order={world['ids'][1]}",
        "focus_order=x", f"focus_order={world['past']}&q=없는말",
        f"focus_order={world['past']}&has_alert=1&team=CS",
        f"focus_order={world['past']}&sort=amount",  # 금액이 같으면 읽은 차례가 그대로 남는다.
        f"focus_order={world['past']}&partner_org={world['partner']}",  # 고른 협력사는 쿠키에 남으므로 맨 끝에 부른다.
    ):
        assert ask(f"{URL}?{address}").status == 200 or role == "FREELANCER"


@pytest.mark.parametrize("device", [PHONE, TABLET, PC], ids=["phone", "tablet", "pc"])
@pytest.mark.parametrize("role, team", [("ADMIN", None), ("STAFF", "SALES"), ("FREELANCER", "SALES")])
def test_devices_are_the_same(client, ask, world, phone_shell, device, role, team) -> None:
    """휴대폰 홈 · 주문 목록 · 이어 붙일 다음 쪽과 태블릿 나눠 보기."""
    _log_in(client, world, role, team)
    with client.session_transaction() as session:
        user_id = session["user_id"]
    db_session.add(OrderDraft(user_id=user_id, draft_key="가짜초안", payload={}, expires_at=datetime.datetime(2099, 1, 1)))
    db_session.commit()
    _hold(client, device)
    home = ask(URL)
    assert _value(home, "tower_mode") == "True"
    assert (_value(home, "control_tower") == "None") == (device != PHONE)
    assert _value(home, "foms_split_enabled") == str(device != PHONE)
    assert _value(home, "draft_resume_count") == ("1" if device == PHONE else "0")
    for address in ("tower_mine=1", "view=queue", "view=queue&page=2", "stage=MEASURE", "today=1", "mine=1", "team=CS", "urgent=1",
                    "has_alert=1", "alert_type=urgent", "date=2026-03-01&field=construction", "focus_order=x", "q=김가나",
                    f"view=queue&order={world['ids'][3]}", *(f"risk={risk}" for risk in RISKS)):
        asked = ask(f"{URL}?{address}")
        if role == "FREELANCER" and "order=" in address and "focus_order=" not in address:
            assert asked.status == 404  # 남의 주문은 문지기가 막는다.
            continue
        assert _value(asked, "tower_mode") == str(address == "tower_mine=1"), address
    piece = ask(f"{URL}?mobile_chunk=1", **SHELL)
    assert any(name.startswith("orders/partials/dashboard_mobile_v2_chunk.html: ") for name, _ in piece.given)
    ask(f"{URL}?mobile_chunk=1&page=2&stage=MEASURE")
    assert _value(ask(f"{URL}?partner_org={world['partner']}"), "tower_mode") == "False"


def test_defect_mark_is_the_same(client, ask, world, phone_shell) -> None:
    """불량 표는 휴대폰 주문 목록에만 붙는다."""
    _log_in(client, world, "ADMIN", None)
    _hold(client, PHONE)
    address = f"{URL}?focus_order={world['ids'][0]}"
    assert "has_open_defect" in _value(ask(address), "orders")
    _hold(client, PC)
    assert "has_open_defect" not in _value(ask(address), "orders")


def test_shell_piece_and_slash_are_the_same(client, ask, world, monkeypatch) -> None:
    """셸이 갈아 끼우는 조각과 끝에 빗금이 붙은 주소. 상담 화면의 주소를 바꾼 때도 본다."""
    _log_in(client, world, "ADMIN", None)
    for address in ("", "stage=MEASURE&page=1", "q=김가나", "q=없는말"):
        ask(f"{URL}?{address}", **SHELL)
        ask(f"{URL}?{address}&view=fragment", **SHELL)
        assert ask(f"{URL}/?{address}").status == 302
    for written in ("  https://desk.example.com/a  ", "   "):
        monkeypatch.setenv("CHANNEL_DESK_URL", written)
        answer = ask(f"{URL}?risk=construction_unready")
        assert (written.strip() or "https://desk.channel.io/haud") in _value(answer, "orders")


def test_new_code_reads_what_old_code_stored(client, ask, world, phone_shell) -> None:
    """스위치를 켠 순간, 옛 코드가 담아 둔 값을 새 코드가 그대로 받아 쓴다."""
    _log_in(client, world, "STAFF", "SALES")
    _hold(client, PHONE)
    slices = ("summary_counts", "attachment_assignee_maps")
    for address in ("", "tower_mine=1", "q=김가나", "today=1", "stage=MEASURE", "risk=balance_due"):
        answer = ask(f"{URL}?{address}", is_stored=True)
        wanted = (*slices, "mobile_control_tower") if address in ("", "tower_mine=1") else slices
        assert {(name, "hit") for name in wanted} <= set(answer.cached), address


@pytest.mark.parametrize("role, team", ACCOUNTS)
def test_sheet_is_the_same(client, ask, world, role, team) -> None:
    """태블릿 옆 창. 새 탭으로 열면 제 화면으로 보낸다."""
    _log_in(client, world, role, team)
    statuses = [ask(f"{URL}/tablet-sheet/{number}", **headers).status
                for number in (world["photo"], world["ids"][0], world["past"], world["plain"], world["gone"], 987654)
                for headers in ({}, {"Sec-Fetch-Dest": "document"}, {"Sec-Fetch-Dest": "empty"})]
    if role == "ADMIN":
        assert statuses == [200, 302, 200] * 4 + [404, 302, 404] * 2
    elif role == "VIEWER":
        assert statuses[:3] == [403, 302, 403]


def test_sheet_proposal_is_the_same(client, ask, world, monkeypatch) -> None:
    """태블릿 옆 창의 'AI 제안' 상자."""
    _switch(monkeypatch, "all", "brain_ui", "actions", "cell_tablet")
    _log_in(client, world, "ADMIN", None)
    order = db_session.get(Order, world["photo"])
    day = (get_today_kst() + datetime.timedelta(days=9)).isoformat()
    made = propose(db_session, action="move_construction", proposed_by="agent:ops", order=order, params={"date": day, "time": "오전"},
                   reason="가짜 까닭", evidence=[], source_kind="sweep", source_ref="1", level=1, now=now_utc_naive())
    db_session.commit()
    assert made is not None
    assert "'reject_codes'" in _value(ask(f"{URL}/tablet-sheet/{order.id}"), "graft_proposal")
    assert _value(ask(f"{URL}/tablet-sheet/{world['ids'][0]}"), "graft_proposal") == "None"


def test_signed_out_is_the_same(ask, world) -> None:
    assert ask(URL).status in (302, 401)
    assert ask(f"{URL}/tablet-sheet/{world['photo']}").status in (302, 401)
