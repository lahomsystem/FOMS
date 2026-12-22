"""완료 탭 — 날마다 한 일 한 줄(2026-12-22 사장님 "각 각 완료/ 미완료 내역은 사진을 올리기 때문에 완료탭 당일에 다 보여 줘야 돼").

한 집에 본 시공일 · 일부만 끝낸 날 · 못 한 날 · AS 미결 방문일 · AS 처리 완료(판정 없는) 방문일이 있으면
그 날짜마다 한 줄씩 그날 사진과 함께 보인다. 뒤에 AS 가 또 접수돼도 지난 날 줄은 그대로다.
서버 시험은 기록(방문 줄 · 못 한 날 이력 · AS 기록)에서 줄을 만드는지, 진짜 크롬 시험은 화면 넷(PC 완료 칸 · 기사 폰
[오늘] · [끝남] · 관리자 폰)에 줄이 나오는지 본다(브라우저가 없는 주 CI 에서는 건너뛴다). 이름 · 번호는 모두 가짜다.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest
from sqlalchemy import text
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/cs"
TODAY = datetime.date(2026, 12, 16)
UID_A = "11111111-1111-4111-8111-111111111111"
UID_B = "22222222-2222-4222-8222-222222222222"


# ── 서버: 기록에서 줄 만들기 ─────────────────────────────────────────────

_CURRENT_INDEX = "uq_construction_attempt_current"


@pytest.fixture
def visit_history(app):
    """한 주문에 닫힌 방문 줄 여러 개를 둘 수 있게 한다(SQLite 는 부분 색인 조건을 버린다 — test_item_construction_done_api 꼴)."""
    from db import db_session, engine
    sqlite = engine.dialect.name == "sqlite"
    if sqlite:
        with engine.begin() as conn:
            conn.execute(text(f"DROP INDEX IF EXISTS {_CURRENT_INDEX}"))
            conn.execute(text(f"CREATE UNIQUE INDEX {_CURRENT_INDEX} ON order_construction_attempts (order_id) WHERE is_current"))
    yield
    if sqlite:
        db_session.remove()
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM order_construction_attempts"))
            conn.execute(text(f"DROP INDEX IF EXISTS {_CURRENT_INDEX}"))
            conn.execute(text(f"CREATE UNIQUE INDEX {_CURRENT_INDEX} ON order_construction_attempts (order_id)"))

def _admin(db_session, username):
    from models import User
    u = User(username=username, password=generate_password_hash("x"), role="ADMIN", team="CS", name=username)
    u.as_installer = True
    db_session.add(u)
    db_session.commit()
    return u


def _att(db_session, order_id, name, category="construction", as_log_id=None, created=None):
    from models import OrderAttachment
    a = OrderAttachment(order_id=order_id, category=category, as_log_id=as_log_id, filename=f"{name}.jpg", file_type="image/jpeg",
                        storage_key=f"wd-{order_id}-{name}", created_at=created or datetime.datetime(2026, 12, 1, 1, 0))
    db_session.add(a)
    db_session.flush()
    return a


def _scope(db_session):
    from models import Order
    return db_session.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True))


def _seed(db_session):
    """한 집: 12-08 못 한 날 → 12-09 일부만 끝낸 날 → 12-10 다 끝냄 → 12-12 AS 미결 → 12-14 AS 처리 완료(판정 없음)."""
    from models import Order, OrderConstructionAttempt
    order = Order(received_date="2026-11-20", customer_name="날마다집", phone="010-0000-0000", address="가짜시", product="붙박이",
                  status="AS_COMPLETED", is_erp_order=True, as_axis_status="resolved",
                  structured_data={
                      "parties": {"customer": {"name": "날마다집"}, "sales": {"name": "영업가"}},
                      "items": [{"uid": UID_A, "product_name": "붙박이장"}, {"uid": UID_B, "product_name": "화장대"}],
                      "construction_fail_history": [{"id": 1, "failed_at": "2026-12-08T02:00:00", "failed_by": "가짜기사",
                                                     "reason": "site_issue", "detail": "벽이 안 맞음"}],
                      "shipment": {"construction_workers": ["가짜기사"], "as_log": [
                          {"id": "c1", "ts": "2026-12-12T03:00:00", "by": "가짜AS", "type": "completion", "round": 1, "text": "<p>봤습니다</p>"},
                          {"id": "v1", "ts": "2026-12-12T04:00:00", "by": "사무실", "type": "verdict", "round": 1, "verdict": "unresolved", "text": ""},
                          {"id": "c2", "ts": "2026-12-14T03:00:00", "by": "가짜AS", "type": "completion", "round": 2, "text": "<p>다 고침</p>"},
                      ]},
                  })
    db_session.add(order)
    db_session.flush()
    fail_photo = _att(db_session, order.id, "fail")
    p1, p2 = _att(db_session, order.id, "part1"), _att(db_session, order.id, "part2")
    main = _att(db_session, order.id, "main")
    as1, as2 = _att(db_session, order.id, "as1", "as", "c1"), _att(db_session, order.id, "as2", "as", "c2")
    db_session.add_all([
        OrderConstructionAttempt(order_id=order.id, status="REWORKED", fail_reason="site_issue", fail_detail="벽이 안 맞음",
                                 started_at=datetime.datetime(2026, 12, 8, 1, 0), evidence={"before": [], "after": [fail_photo.id]}),
        OrderConstructionAttempt(order_id=order.id, status="VISITED", completed_by="가짜기사", completed_at=datetime.datetime(2026, 12, 9, 6, 0),
                                 started_at=datetime.datetime(2026, 12, 9, 1, 0),
                                 evidence={"before": [p1.id], "after": [p2.id], "visit": {"date": "2026-12-09", "item_uids": [UID_A]}}),
        OrderConstructionAttempt(order_id=order.id, status="COMPLETED", completed_at=datetime.datetime(2026, 12, 10, 6, 0),
                                 evidence={"before": [], "after": [main.id]}),
    ])
    db_session.commit()
    return order, {"fail": fail_photo.id, "part": {p1.id, p2.id}, "as1": as1.id, "as2": as2.id}


def test_work_days_partial_and_fail_rows_with_that_day_photos(app, visit_history) -> None:
    from db import db_session
    from foms.services.cs import completion_work_days as wd
    with app.app_context():
        order, ids = _seed(db_session)
        rows = [r for r in wd.load_work_days(db_session, _scope(db_session), today=TODAY, period="recent") if r["order_id"] == order.id]
        by_day = {r["visit_date"]: r for r in rows}
        assert sorted(by_day) == ["2026-12-08", "2026-12-09"]
        part, fail = by_day["2026-12-09"], by_day["2026-12-08"]
        assert part["kind"] == "partial" and part["note"] == "붙박이장" and part["installer"] == "가짜기사"
        assert {p["id"] for p in part["photos"]} == ids["part"] and part["photo_count"] == 2
        assert fail["kind"] == "fail" and fail["note"] == "현장 문제 · 벽이 안 맞음" and fail["visit_time"] == "11:00"
        assert [p["id"] for p in fail["photos"]] == [ids["fail"]]
        assert all(r["id"].startswith("wd-") for r in rows)


def test_fail_without_started_visit_uses_that_day_unsealed_photos(app) -> None:
    """[시공 시작] 없이 못 한 날: 봉인 줄이 없으니 그날(KST) 올린, 다른 방문에 안 묶인 시공 사진으로 대신한다."""
    from db import db_session
    from foms.services.cs import completion_work_days as wd
    from models import Order
    with app.app_context():
        order = Order(received_date="2026-11-20", customer_name="바로불가집", phone="010-0000-0001", address="가짜시", product="붙박이",
                      status="CONSTRUCTION", is_erp_order=True,
                      structured_data={"construction_fail_history": [{"id": 1, "failed_at": "2026-12-11T05:00:00", "failed_by": "가짜기사",
                                                                       "reason": "product_defect", "detail": ""}]})
        db_session.add(order)
        db_session.flush()
        same_day = _att(db_session, order.id, "same", created=datetime.datetime(2026, 12, 10, 16, 0))  # KST 12-11 01:00
        _att(db_session, order.id, "other", created=datetime.datetime(2026, 12, 9, 3, 0))
        db_session.commit()
        rows = [r for r in wd.load_work_days(db_session, _scope(db_session), today=TODAY, period="recent") if r["order_id"] == order.id]
        assert [(r["kind"], r["visit_date"], r["note"]) for r in rows] == [("fail", "2026-12-11", "제품 불량")]
        assert [p["id"] for p in rows[0]["photos"]] == [same_day.id]


def test_every_photo_of_the_day_is_returned_without_a_cap(app, visit_history) -> None:
    """그날 사진은 장수 제한 없이 모두 준다("다 보여 줘야 돼") — 못 한 날 줄과 AS 방문 줄 둘 다 15장."""
    from db import db_session
    from foms.services.cs import completion_as_visits as av
    from foms.services.cs import completion_work_days as wd
    from models import OrderConstructionAttempt
    with app.app_context():
        order, _ids = _seed(db_session)
        admin = _admin(db_session, "wd_admin_many")
        many = [_att(db_session, order.id, f"many{i}").id for i in range(15)]
        for i in range(14):
            _att(db_session, order.id, f"asmany{i}", "as", "c1")
        row = db_session.query(OrderConstructionAttempt).filter_by(order_id=order.id, status="REWORKED").one()
        row.evidence = {"before": [], "after": many}
        db_session.commit()
        fail = next(r for r in wd.load_work_days(db_session, _scope(db_session), today=TODAY, period="recent")
                    if r["order_id"] == order.id and r["kind"] == "fail")
        visit = next(r for r in av.load_as_visits(db_session, admin, today=TODAY, period="recent")
                     if r["order_id"] == order.id and r["visit_date"] == "2026-12-12")
        assert [p["id"] for p in fail["photos"]] == many and fail["photo_count"] == 15
        assert len(visit["photos"]) == visit["photo_count"] == 15


def test_as_visit_rows_include_done_without_verdict_and_survive_next_receipt(app, visit_history) -> None:
    """AS 미결 방문일 · 판정 없이 [AS 처리 완료]로 끝낸 방문일 = 두 줄. 다음 AS 가 접수돼도 그대로."""
    from db import db_session
    from foms.services.cs import completion_as_visits as av
    from foms.services.cs import completion_work_days as wd
    with app.app_context():
        order, ids = _seed(db_session)
        admin = _admin(db_session, "wd_admin1")

        def snapshot():
            visits = [(r["visit_date"], r["verdict"], tuple(p["id"] for p in r["photos"]))
                      for r in av.load_as_visits(db_session, admin, today=TODAY, period="recent") if r["order_id"] == order.id]
            days = [(r["visit_date"], r["kind"]) for r in wd.load_work_days(db_session, _scope(db_session), today=TODAY, period="recent")
                    if r["order_id"] == order.id]
            return visits, days

        before = snapshot()
        assert before[0] == [("2026-12-14", "done", (ids["as2"],)), ("2026-12-12", "unresolved", (ids["as1"],))]
        assert before[1] == [("2026-12-09", "partial"), ("2026-12-08", "fail")]
        # 3회차 AS 접수(주문 상태가 바뀐다) — 지난 날 줄은 그대로다
        order.status, order.as_axis_status = "AS_RECEIVED", "received"
        db_session.commit()
        assert snapshot() == before


def test_completion_api_carries_work_days(app, client, visit_history) -> None:
    from db import db_session
    with app.app_context():
        order, _ids = _seed(db_session)
        admin = _admin(db_session, "wd_admin2")
        with client.session_transaction() as sess:
            sess["user_id"] = admin.id
        body = client.get("/api/orders/completion").get_json()
        assert body["success"] is True
        mine = [r for r in body["work_days"] if r["order_id"] == order.id]
        assert {r["kind"] for r in mine} == {"partial", "fail"}


# ── 화면: 진짜 크롬 ───────────────────────────────────────────────────

SCRIPTS = ["completion-cards.js", "completion-as-visit.js", "completion-day-rows.js", "completion-desk.js", "completion-viewer.js", "completion-remake.js", "completion-feed.js"]
URL = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='8' height='8'/>"


def _photo(i: int, category: str = "construction") -> dict:
    return {"id": i, "filename": f"p{i}.jpg", "file_type": "image", "category": category, "uploader_side": None,
            "view_url": URL, "small_url": URL, "download_url": URL}


def _order_row(oid: int, name: str, **extra) -> dict:
    base = {"id": oid, "customer_name": name, "workers": ["가짜기사"], "worker_count": 1, "manager_name": "영업가", "items_label": "붙박이장",
            "product_summary": "붙박이장", "address": "", "phone": "", "remaining_summary": "", "as_content_text": "문짝",
            "signature": None, "as_visit_date": "", "as_received_date": "2026-12-15", "as_completed_date": "",
            "status": "AS_RECEIVED", "construction_iso": "2026-12-10", "completed_at": "2026-12-10 15:00", "this_week": False,
            "construction_photos": [_photo(oid * 10 + i) for i in range(2)], "photo_count": 2, "as_photo_count": 0}
    base.update(extra)
    return base


def _vis(vid: str, day: str, **extra) -> dict:
    base = {"id": vid, "order_id": 7001, "order_no": "#7001", "customer_name": "날마다집", "visit_date": day, "visit_time": "12:00",
            "installer": "가짜기사", "manager_name": "영업가", "photos": [{"id": 1, "view_url": URL, "small_url": URL}], "photo_count": 1}
    base.update(extra)
    return base


def _payload(view: str, today: str) -> dict:
    orders = [
        _order_row(7001, "날마다집"),  # 본 시공일 12-10, 지금은 3회차 AS 접수
        _order_row(7002, "옛AS끝집", status="AS_COMPLETED", as_completed_date="", construction_iso="2026-12-11", completed_at="2026-12-11 15:00"),
        _order_row(7003, "AS끝집", status="AS_COMPLETED", as_completed_date="2026-12-13", as_visit_date="2026-12-13",
                   construction_photos=[_photo(71), _photo(72, "as")], photo_count=1, as_photo_count=1),
    ]
    visits = [
        _vis("asv-7001-v1", "2026-12-12", round=1, verdict="unresolved", next_round=2, installer_note="", as_content=""),
        _vis("asv-7001-c2", "2026-12-14", round=2, verdict="done", next_round=None, installer_note="다 고침", as_content=""),
    ]
    work_days = [
        _vis("wd-7001-vA", "2026-12-09", kind="partial", note="붙박이장",
             photos=[{"id": 2, "view_url": URL, "small_url": URL}, {"id": 3, "view_url": URL, "small_url": URL}], photo_count=2),
        _vis("wd-7001-f1", "2026-12-08", kind="fail", note="현장 문제 · 벽이 안 맞음"),
    ]
    return {"success": True, "orders": orders, "as_visits": visits, "work_days": work_days,
            "data": {"view": view, "today": today, "week": {"total": 3, "done": 1, "as": 1, "left": 0, "label": ""},
                     "options": {"workers": [], "managers": []}}}


def _html(view: str, as_installer: bool = False) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8"></head><body>
<div class="erp-completion foms-cmp" data-completion-view="{view}" data-as-installer="{str(as_installer).lower()}" data-can-finance="false" data-can-upload="false">
<div class="foms-cmp-desk"><div data-cmp-desk-days></div><input type="search" data-cmp-search>
<section data-cmp-queue></section><section data-cmp-detail></section><section data-cmp-asbox></section></div>
<div class="foms-cmp-phone"><div data-cmp-tabs><button data-tab="today"><span class="foms-cmp-tab__num"></span></button>
<button data-tab="done"><span class="foms-cmp-tab__num"></span></button><button data-tab="as"><span class="foms-cmp-tab__num"></span></button></div>
<section data-cmp-ring></section><div id="erp-completion-list"></div><button data-cmp-more hidden></button></div>
</div>""" + "".join(f'<script src="/static/js/cs/{n}"></script>' for n in SCRIPTS) + "</body></html>"


def _open(view: str, today: str = "2026-12-16", as_installer: bool = False):
    sync_api = pytest.importorskip("playwright.sync_api")
    payload = json.dumps(_payload(view, today), ensure_ascii=False)
    html = _html(view, as_installer)

    def handle(route):
        url = route.request.url
        if "/api/orders/completion" in url:
            return route.fulfill(status=200, content_type="application/json", body=payload)
        if "/static/js/cs/" in url:
            name = url.split("/static/js/cs/", 1)[1].split("?")[0]
            return route.fulfill(status=200, content_type="application/javascript", body=(JS / name).read_bytes())
        return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)

    p = sync_api.sync_playwright().start()
    try:
        browser = p.chromium.launch()
    except Exception as exc:  # 주 CI 는 브라우저가 없다
        p.stop()
        pytest.skip(f"크롬 없음: {exc}")
    page = browser.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", handle)
    page.goto("http://qa.local/page")
    return p, browser, page, errors


# 목록을 (날짜 머리, 줄 글) 묶음으로 읽는다.
_GROUPS = """() => { const out = []; let head = '';
  document.querySelectorAll('#erp-completion-list .foms-cmp-day-head, #erp-completion-list .foms-cmp-row').forEach(el => {
    if (el.classList.contains('foms-cmp-day-head')) head = el.querySelector('b').textContent;
    else out.push([head, el.innerText.replace(/\\s+/g, ' ')]); });
  return out; }"""


def _rows_for(groups, name):
    return [(head, text) for head, text in groups if name in text]


def test_pc_done_column_has_a_row_for_each_day_with_its_photos() -> None:
    p, browser, page, errors = _open("boss")
    try:
        page.wait_for_selector("[data-cmp-queue] [data-cmp-pick]")
        expect = {"2026-12-08": ("wd-7001-f1", "미완료"), "2026-12-09": ("wd-7001-vA", "미완료"), "2026-12-10": ("7001", "AS 접수"),
                  "2026-12-12": ("asv-7001-v1", "AS 미결"), "2026-12-14": ("asv-7001-c2", "AS 처리 완료")}
        for day, (pick, word) in expect.items():
            page.eval_on_selector("[data-cmp-desk-day-pick]", "(el, d) => { el.value = d; el.dispatchEvent(new Event('change', { bubbles: true })); }", day)
            picks = page.eval_on_selector_all("[data-cmp-queue] [data-cmp-pick]", "els => els.map(e => e.dataset.cmpPick)")
            assert pick in picks, (day, picks)
            assert word in page.inner_text(f"[data-cmp-queue] [data-cmp-pick='{pick}']")
        page.eval_on_selector("[data-cmp-desk-day-pick]", "el => { el.value = '2026-12-09'; el.dispatchEvent(new Event('change', { bubbles: true })); }")
        page.click("[data-cmp-queue] [data-cmp-pick='wd-7001-vA']")
        detail = page.inner_text("[data-cmp-detail]")
        assert "미완료" in detail and "그날 사진 2장" in detail and "붙박이장" in detail
        assert page.locator("[data-cmp-detail] [data-cmp-vview='wd-7001-vA']").count() == 2
        page.click("[data-cmp-detail] [data-cmp-vview='wd-7001-vA'][data-index='1']")
        page.wait_for_selector(".foms-cmp-viewer")
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_installer_done_tab_keeps_every_day_and_does_not_count_them() -> None:
    p, browser, page, errors = _open("field")
    try:
        page.wait_for_selector("#erp-completion-list .foms-cmp-row")  # 숫자는 목록과 함께 채워진다
        assert page.inner_text("[data-cmp-tabs] [data-tab='done'] .foms-cmp-tab__num") == "2"  # 끝난 집(AS 끝 두 집)만 센다
        page.click("[data-cmp-tabs] [data-tab='done']")
        groups = page.evaluate(_GROUPS)
        mine = _rows_for(groups, "날마다집")
        assert len(mine) == 5, mine  # 못 한 날 · 일부 끝낸 날 · 본 시공일 · AS 미결 · AS 처리 완료
        assert sum("미완료" in t for _h, t in mine) == 2
        # AS 완료일이 없는 옛 AS 끝 집은 한 줄만(같은 날 두 줄이던 문제)
        assert len(_rows_for(groups, "옛AS끝집")) == 1
        # AS 완료일이 있는 집은 본 시공일 줄 + AS 끝난 날 줄
        assert len(_rows_for(groups, "AS끝집")) - len(_rows_for(groups, "옛AS끝집")) == 2
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_installer_today_tab_shows_todays_unfinished_visit_row() -> None:
    p, browser, page, errors = _open("field", today="2026-12-09")
    try:
        page.wait_for_selector("#erp-completion-list .foms-cmp-row")
        rows = page.eval_on_selector_all("#erp-completion-list [data-cmp-vview]", "els => els.map(e => e.dataset.cmpVview)")
        assert "wd-7001-vA" in rows
        page.click("#erp-completion-list [data-cmp-vview='wd-7001-vA']")
        page.wait_for_selector(".foms-cmp-viewer")
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_boss_phone_day_buttons_show_work_day_rows() -> None:
    p, browser, page, errors = _open("boss", today="2026-12-10")
    try:
        page.wait_for_selector("[data-cmp-day='2026-12-09']")
        for day, pick in (("2026-12-09", "wd-7001-vA"), ("2026-12-08", "wd-7001-f1")):
            page.click(f"[data-cmp-day='{day}']")
            ids = page.eval_on_selector_all("#erp-completion-list [data-cmp-vview]", "els => els.map(e => e.dataset.cmpVview)")
            assert ids == [pick], (day, ids)
            assert "미완료" in page.inner_text(f"#erp-completion-list [data-cmp-vview='{pick}']")
        page.click("#erp-completion-list [data-cmp-vview='wd-7001-f1']")
        page.wait_for_selector(".foms-cmp-viewer")
        head = page.inner_text(".foms-cmp-viewer__head")
        assert "12-08 시공 불가" in head and "날짜 미정" not in head
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_pc_as_column_finished_as_shows_as_done_badge() -> None:
    """AS 칸에서 AS 가 끝난 집을 고르면 'AS 끝' 배지와 AS 사진이 보인다('완료'가 아니라)."""
    p, browser, page, errors = _open("boss")
    try:
        page.wait_for_selector("[data-cmp-desk-days]")
        page.eval_on_selector("[data-cmp-desk-day-pick]", "el => { el.value = '2026-12-13'; el.dispatchEvent(new Event('change', { bubbles: true })); }")
        page.click("[data-cmp-asbox] [data-cmp-pick='7003']")
        top = page.inner_text("[data-cmp-detail] .foms-cmp-detail__top")
        assert "AS 끝" in top and "완료" not in top
        assert "AS 사진 1장" in page.inner_text("[data-cmp-detail]")
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_installer_phone_as_rows_open_that_days_photos() -> None:
    """시공 기사 폰: AS 미결 · 완료 줄을 누르면 그날 사진이 뜬다(주문 화면으로 가면 권한이 없어 출고 탭으로 튕겼다)."""
    p, browser, page, errors = _open("field")
    try:
        page.click("[data-cmp-tabs] [data-tab='done']")
        for pick, word in (("asv-7001-v1", "AS 미결 · 사진 1"), ("asv-7001-c2", "AS 처리 완료 · 사진 1")):
            row = f"#erp-completion-list [data-cmp-vview='{pick}']"
            assert word in page.inner_text(row)
            page.click(row)
            page.wait_for_selector(".foms-cmp-viewer .foms-cmp-viewer__frame img", state="attached")
            assert "1 / 1장" in page.inner_text(".foms-cmp-viewer__head")
            page.click(".foms-cmp-viewer__head [data-viewer-close]")
            page.wait_for_selector(".foms-cmp-viewer", state="detached")
        assert page.locator("#erp-completion-list a[href^='/edit/']").count() == 0
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_pc_as_column_names_the_as_installer_not_the_main_one() -> None:
    """AS 칸 줄 · 자세히 칸의 기사 이름은 AS 에 나가는 기사다. 아직 안 정했으면 '기사 미정'."""
    p, browser, page, errors = _open("boss")
    try:
        page.wait_for_selector("[data-cmp-queue] [data-cmp-pick]")
        names = page.evaluate("""() => { const c = window.FomsCompletion;
          return [c.asWorker({workers: ['본'], as_workers: ['에이']}), c.asWorker({workers: ['본'], as_workers: []}), c.asWorker({workers: ['본']})]; }""")
        assert names == ["에이", "", "본"]
        page.evaluate("""() => { const c = window.FomsCompletion;
          Object.assign(c.findOrder(7001), {as_workers: ['AS기사'], as_visit_date: '2026-12-16'}); c.render(); }""")
        page.eval_on_selector("[data-cmp-desk-day-pick]", "el => { el.value = '2026-12-16'; el.dispatchEvent(new Event('change', { bubbles: true })); }")
        row = "[data-cmp-asbox] [data-cmp-pick='7001']"
        assert "방문 · AS기사" in page.inner_text(row)
        page.click(row)
        facts = page.inner_text("[data-cmp-detail] .foms-cmp-facts")
        assert "AS 기사" in facts and "AS기사" in facts and "가짜기사" not in facts
        assert errors == []
    finally:
        browser.close()
        p.stop()


@pytest.mark.parametrize("vid", ["wd-7001-vA", "wd-7001-f1", "asv-7001-v1"])
def test_visit_row_viewer_has_no_upload_button_but_order_viewer_does(vid) -> None:
    """다녀온 날 줄에서 올린 사진은 그 줄에 안 붙으므로 단추를 감춘다. 시공 완료 줄의 창에는 단추가 그대로 있다."""
    p, browser, page, errors = _open("field")
    try:
        page.wait_for_selector("[data-cmp-tabs] [data-tab='done']")
        page.evaluate("""id => { const c = window.FomsCompletion; c.state.canUpload = true;
          const v = c.findVisit(id); c.openViewer(c.visitAsOrder(v), v.kind ? 'construction' : 'as', 0); }""", vid)
        page.wait_for_selector(".foms-cmp-viewer")
        assert page.locator("[data-viewer-upload]").count() == 0
        page.reload()
        page.wait_for_selector("[data-cmp-tabs] [data-tab='done']")
        page.evaluate("() => { const c = window.FomsCompletion; c.state.canUpload = true; c.openViewer(c.findOrder('7001'), 'construction', 0); }")
        page.wait_for_selector(".foms-cmp-viewer")
        assert page.locator("[data-viewer-upload]").count() >= 1
        assert errors == []
    finally:
        browser.close()
        p.stop()


def test_as_installer_phone_visit_row_opens_that_days_photos() -> None:
    """AS 담당 기사가 AS 줄을 누르면 AS 탭(끝난 집은 빈 목록)으로 가지 않고 그날 사진이 바로 뜬다."""
    p, browser, page, errors = _open("field", as_installer=True)
    try:
        page.click("[data-cmp-tabs] [data-tab='done']")
        for vid in ("asv-7001-v1", "asv-7001-c2"):
            page.click(f"#erp-completion-list [data-cmp-vview='{vid}']")
            page.wait_for_selector(".foms-cmp-viewer .foms-cmp-viewer__frame img", state="attached")  # 가짜 그림이라 크기는 0
            assert page.url == "http://qa.local/page"
            page.click(".foms-cmp-viewer [data-viewer-close]")
            page.wait_for_selector(".foms-cmp-viewer", state="detached")
        assert page.locator("#erp-completion-list a[href^='/erp/as']").count() == 0
        assert errors == []
    finally:
        browser.close()
        p.stop()


@pytest.mark.parametrize("view", ["field", "boss"])
def test_finished_remake_row_is_green_and_opens_that_days_photos(monkeypatch, view) -> None:
    """재시공을 끝낸 날 줄: '재시공 완료' 배지(미완료 아님), PC 가운데 칸 · 폰 사진 창에 그날 사진."""
    base = _payload

    def with_redone(v, today):
        body = base(v, today)
        body["work_days"].append(_vis("wd-7009-d1", today, order_id=7009, customer_name="재시공끝집", kind="redone", note="신발장", installer="이가짜"))
        return body

    monkeypatch.setitem(globals(), "_payload", with_redone)
    p, browser, page, errors = _open(view)
    try:
        row = page.locator("#erp-completion-list .foms-cmp-row", has_text="재시공끝집").first
        row.wait_for(state="attached")
        text = " ".join(row.inner_text().split())
        assert "재시공 완료 · 사진 1" in text and "신발장 · 이가짜" in text and "미완료" not in text
        assert "as-ok" in row.get_attribute("class")
        html = page.evaluate("() => FomsCompletion.visitDetailHtml(FomsCompletion.findVisit('wd-7009-d1'), {})")
        assert "다시 시공한 제품" in html and "미완료" not in html
        row.click()
        page.locator("text=재시공 완료").first.wait_for(state="attached")
        assert errors == []
    finally:
        browser.close()
        p.stop()
