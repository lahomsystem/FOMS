"""알림 종류 전수 — 누를 곳이 비지 않고 실제 화면 주소인지, 여는 길이 안전한지.

설계서 docs/specs/2026-12-17-notification-text-and-link_SPEC.md 8절 '종류 전수' · '여는 길'.

- ``foms/`` 소스에서 알림을 만드는 자리(``notification_type=…``)를 모두 모아 종류 글자로 푼다.
- 값이 실행 중에 정해지는 자리는 아래 ``DYNAMIC_SITES`` 표에 파일마다 적는다. 새 자리가 생기면 이 시험이 깨진다.
- 종류 × 받는 사람 일곱 × 폰/PC × 주문 있음/없음마다 누를 곳이 같은 사이트의 실제 라우트인지 본다.
"""
from __future__ import annotations

import datetime
import pathlib
import re
from types import SimpleNamespace

import pytest
from werkzeug.exceptions import HTTPException
from werkzeug.routing import RequestRedirect

from db import db_session
from foms.services.notifications import link_target as lt
from foms.services.notifications.installer_notice_text import TYPE_DONE, TYPE_UNDONE
from foms.services.notifications.partner_push import PARTNER_NOTIFICATION_TYPES
from foms.services.production import floor_alarm_text
from models import Notification, NotificationRecipientSource, NotificationUserState, Order, User
from tests.support.session_login import login_user

ROOT = pathlib.Path(__file__).resolve().parents[2]
FOMS = ROOT / "foms"

# 알림을 만들 때 종류가 실행 중에 정해지는 자리 — 파일 → 그 자리가 만드는 종류.
_FLOOR_TYPES = frozenset(
    v for k, v in vars(floor_alarm_text).items()
    if k.isupper() and isinstance(v, str) and v.startswith(floor_alarm_text.PREFIX) and v != floor_alarm_text.PREFIX
)
DYNAMIC_SITES = {
    "foms/api/notifications/__init__.py": {"ANNOUNCEMENT", "URGENT_ANNOUNCEMENT"},
    "foms/services/cs_agent/report.py": {"CS_MORNING_REPORT", "CS_PROMISE_OVERDUE", "CS_WEBHOOK_PENDING",
                                         "CS_INBOUND_MISSING"},
    "foms/areas/assistant/service/report.py": {"CS_MORNING_REPORT", "CS_PROMISE_OVERDUE", "CS_WEBHOOK_PENDING",
                                               "CS_INBOUND_MISSING"},
    "foms/services/notifications/draft_send_reminder.py": {"DRAFT_SENT_NOT_REGISTERED", "DRAFT_NOT_REGISTERED"},
    "foms/services/partners/notify.py": set(PARTNER_NOTIFICATION_TYPES),
    "foms/areas/partner_portal/service/notify.py": set(PARTNER_NOTIFICATION_TYPES),
    "foms/services/production/floor_alarm.py": set(_FLOOR_TYPES),
    "foms/services/notifications/installer_notices.py": {TYPE_DONE, TYPE_UNDONE},
    "foms/services/notifications/remake_notice.py": {"REMAKE_REGISTERED", "REMAKE_TO_FACTORY", "REMAKE_MADE"},
    "foms/services/orders/as_drawing_notify.py": {"AS_DRAWING", "AS_DRAWING_REQUEST", "AS_DRAWING_TRANSFERRED",
                                                  "AS_DRAWING_REVISION"},
    "foms/areas/drawing_as/service/drawing_notify.py": {"AS_DRAWING", "AS_DRAWING_REQUEST", "AS_DRAWING_TRANSFERRED",
                                                        "AS_DRAWING_REVISION"},
    "foms/areas/drawing_agent/queries/notice.py": {"DRAWING_AGENT_NOTE"},
    "foms/areas/drawing_base/service/notice_rows.py": {"DRAWING_HANDED_TO_PRODUCTION", "DRAWING_FILE_REMOVED",
                                                      "DRAWING_CUSTOMER_CONFIRMED"},
    "foms/areas/drawing_confirm/queries/receipt.py": {"DRAWING_CUSTOMER_CONFIRMED"},
    "foms/areas/drawing_confirm/queries/revision.py": {"DRAWING_REVISION", "DRAWING_REVISION_CANCELLED"},
    "foms/areas/drawing_confirm/service/revision_notify.py": {"DRAWING_REVISION", "DRAWING_REVISION_CANCELLED"},
    "foms/services/security/account_requests.py": {"ACCOUNT_SIGNUP", "ACCOUNT_RESET_REQUEST"},
    "foms/services/worker_watchdog.py": {"WORKER_STALLED", "WORKER_RECOVERED"},
}

_SITE = re.compile(r"""(?:\bnotification_type\s*=(?!=)|['"]notification_type['"]\s*:)\s*([^,)\n]+)""")
_LITERAL = re.compile(r"""^['"]([A-Z][A-Z0-9_]*)['"]$""")
_NAME = re.compile(r"^[A-Za-z_]\w*$")


def _rel(path: pathlib.Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _const_in(text: str, name: str) -> str | None:
    found = re.search(rf"""^\s*{re.escape(name)}\s*(?::\s*[\w\[\]]+\s*)?=\s*['"]([A-Z][A-Z0-9_]*)['"]\s*(?:#.*)?$""", text, re.M)
    return found.group(1) if found else None


def _module_file(module: str) -> pathlib.Path | None:
    base = ROOT.joinpath(*module.split("."))
    for cand in (base.with_suffix(".py"), base / "__init__.py"):
        if cand.exists():
            return cand
    return None


_FROM_IMPORT = re.compile(r"from\s+([\w.]+)\s+import\s+(?:\(([^)]*)\)|([^\n]+))")


def _resolve_name(text: str, name: str, depth: int = 0) -> str | None:
    """이름 하나를 종류 글자로 — 같은 파일 정의, 아니면 ``from X import 이름 [as 별칭]`` 을 따라간다."""
    value = _const_in(text, name)
    if value or depth > 3:
        return value
    for module, grouped, single in _FROM_IMPORT.findall(text):
        for part in (grouped or single).split(","):
            bits = part.split("#", 1)[0].split()
            if not bits:
                continue
            original = bits[0]
            alias = bits[2] if len(bits) == 3 and bits[1] == "as" else original
            if alias != name:
                continue
            target = _module_file(module)
            if target is not None:
                return _resolve_name(target.read_text(encoding="utf-8"), original, depth + 1)
    return None


def collect_sites() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """(종류 → 만드는 파일들, 풀지 못한 파일 → 그 자리 글) 을 돌려준다."""
    types: dict[str, set[str]] = {}
    dynamic: dict[str, set[str]] = {}
    for path in sorted(FOMS.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        rel = _rel(path)
        for raw in _SITE.findall(text):
            expr = raw.strip()
            if expr.endswith(".notification_type") or expr in {"Any", "str"}:
                continue  # 이미 있는 알림 줄을 옮겨 적는 자리 · 형 표시
            literal = _LITERAL.match(expr)
            value = literal.group(1) if literal else (_resolve_name(text, expr) if _NAME.match(expr) else None)
            if value:
                types.setdefault(value, set()).add(rel)
            else:
                dynamic.setdefault(rel, set()).add(expr)
    return types, dynamic


def all_types() -> set[str]:
    types, _dynamic = collect_sites()
    out = set(types)
    for values in DYNAMIC_SITES.values():
        out |= values
    return out


# ── 종류 모으기 ────────────────────────────────────────────────────────────


def test_every_dynamic_site_is_listed():
    _types, dynamic = collect_sites()
    unknown = {rel: exprs for rel, exprs in dynamic.items() if rel not in DYNAMIC_SITES}
    assert unknown == {}, f"종류가 실행 중에 정해지는 새 자리 — DYNAMIC_SITES 에 적어 주세요: {unknown}"
    stale = set(DYNAMIC_SITES) - set(dynamic)
    assert stale == set(), f"DYNAMIC_SITES 에만 있고 소스에는 없는 자리: {stale}"


def test_collector_finds_known_creators():
    types, _dynamic = collect_sites()
    for expected in ("DRAWING_TRANSFERRED", "PRODUCTION_ORDER_CHANGED", "NAVER_ORDER_CLAIMED", "FOMS_NOTICE",
                     "CS_DRAFT_READY", "URGENT_ESCALATION", "SHIPMENT_ORDER_CHANGED"):
        assert expected in types, expected


def test_every_type_is_in_catalog():
    missing = sorted(t for t in all_types() if not lt.is_known_type(t))
    assert missing == [], f"누를 곳 목록에 없는 종류: {missing}"
    assert _FLOOR_TYPES, "현장 알람 종류를 못 모았다"


def test_negative_control_fake_type_is_not_in_catalog():
    assert not lt.is_known_type("ZZ_NOT_A_TYPE")


# ── 받는 사람 × 폰/PC × 주문 있음/없음 ────────────────────────────────────

RECIPIENTS = {
    "영업": SimpleNamespace(team="SALES", role="STAFF", partner_org_id=None),
    "CS": SimpleNamespace(team="CS", role="STAFF", partner_org_id=None),
    "관리자": SimpleNamespace(team=None, role="ADMIN", partner_org_id=None),
    "도면": SimpleNamespace(team="DRAWING", role="STAFF", partner_org_id=None),
    "생산": SimpleNamespace(team="PRODUCTION", role="STAFF", partner_org_id=None),
    "출고": SimpleNamespace(team="SHIPMENT", role="STAFF", partner_org_id=None),
    "협력사": SimpleNamespace(team=None, role="PARTNER", partner_org_id=3),
}
ORDER_ID = 4321
ORDER_SD = {
    "schedule": {"construction": {"date": "2026-12-18"}},
    "drawing_transfer_history": [
        {"action": "TRANSFER", "at": "2026-12-17 10:00:00", "by_user_id": 9, "target_drawing_number": 2},
        {"action": "REQUEST_REVISION", "at": "2026-12-17 11:00:00", "by_user_id": 9},
        {"action": "ERP_ORDER_CHANGED", "at": "2026-12-17 12:00:00", "by_user_id": 9},
    ],
}


def _route_ok(app, url: str) -> bool:
    """같은 사이트의 실제 GET 라우트인지."""
    if not lt.is_same_site_path(url):
        return False
    path = url.split("?", 1)[0]
    try:
        app.url_map.bind("localhost").match(path, method="GET")
    except (RequestRedirect, HTTPException):
        return False
    return True


def _note(ntype: str, order_id, message: str = "알림 글") -> SimpleNamespace:
    return SimpleNamespace(notification_type=ntype, order_id=order_id, message=message,
                           created_at=datetime.datetime(2026, 12, 17, 10, 0, 1), facts=None, id=1)


def test_negative_control_bare_erp_is_not_a_route(app):
    assert not _route_ok(app, "/erp")
    assert not _route_ok(app, "//evil.example/x")
    assert _route_ok(app, "/erp/dashboard")


def test_every_type_every_recipient_has_a_real_route(app):
    bad = []
    for ntype in sorted(all_types()):
        for who, recipient in RECIPIENTS.items():
            for phone in (True, False):
                for oid in (ORDER_ID, None):
                    note = _note(ntype, oid)
                    sd = ORDER_SD if oid else None
                    listed = lt.notification_target(note, sd, recipient, phone=phone)
                    opened = lt.open_target(note, sd, recipient, phone=phone)
                    if not listed.url or not _route_ok(app, opened.url):
                        bad.append((ntype, who, phone, oid, listed.url, opened.url))
                    elif listed.url != opened.url:
                        bad.append((ntype, who, phone, oid, "목록 ≠ 여는 길", listed.url, opened.url))
                    elif who == "협력사" and not opened.url.startswith("/partner"):
                        bad.append((ntype, who, phone, oid, "협력사에게 /erp", opened.url))
    assert bad == []


def test_haud_desk_link_stays_on_bell_and_open_goes_inside():
    """하우드 상담은 종 목록이 채널톡 상담(바깥 주소) 그대로, 여는 길은 같은 사이트로(4-2 '그대로')."""
    from foms.services.cs_agent.report import DESK_CHAT_URL

    desk = DESK_CHAT_URL.format(channel_id="ch1", chat_id="abc")
    note = _note("HAUD_CONSULT_MESSAGE", None, message=f"주문 77 홍길동 고객이 하우드 채널톡에 글을 남겼습니다\n[상담] {desk}")
    listed = lt.notification_target(note, None, RECIPIENTS["CS"], phone=False)
    opened = lt.open_target(note, None, RECIPIENTS["CS"], phone=False)
    assert listed.url == desk  # 종 목록은 채널톡 상담 그대로
    assert opened.url == "/edit/77?open=erp-order"  # 여는 길은 바깥으로 안 나가고 그 주문 화면


# ── 4-0 · 4-2 표 대표 줄 ────────────────────────────────────────────────


@pytest.mark.parametrize("who,phone,expected", [
    ("영업", True, f"/erp/orders/{ORDER_ID}/mobile"),
    ("영업", False, f"/edit/{ORDER_ID}?open=erp-order"),
    ("CS", False, f"/edit/{ORDER_ID}?open=erp-order"),
    ("도면", True, f"/erp/drawing-workbench/{ORDER_ID}"),
    ("생산", False, f"/erp/production/home?order={ORDER_ID}"),
    ("출고", True, f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}"),
    ("협력사", False, f"/partner/orders/{ORDER_ID}"),
])
def test_order_screen_by_recipient(who, phone, expected):
    note = _note("DRAWING_HANDED_TO_PRODUCTION", ORDER_ID)
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS[who], phone=phone).url == expected


def test_freelancer_gets_mobile_order_on_pc():
    note = _note("DRAWING_HANDED_TO_PRODUCTION", ORDER_ID)
    url = lt.notification_target(note, ORDER_SD, RECIPIENTS["영업"], phone=False, freelancer=True).url
    assert url == f"/erp/orders/{ORDER_ID}/mobile"


def test_production_change_goes_to_changes_tab_row_for_production():
    note = _note("PRODUCTION_ORDER_CHANGED", ORDER_ID)
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS["생산"], phone=False).url == (
        f"/erp/production/home?tab=changes&order={ORDER_ID}")
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS["영업"], phone=True).url == (
        f"/erp/orders/{ORDER_ID}/mobile")


def test_shipment_change_uses_fact_new_date_first():
    note = _note("SHIPMENT_ORDER_CHANGED", ORDER_ID)
    note.facts = {"kind": "shipment_date_changed", "date_from": "2026-12-16", "date_to": "2026-12-20"}
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS["출고"], phone=False).url == (
        f"/erp/shipment?date=2026-12-20&focus_order={ORDER_ID}")
    note.facts = None
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS["출고"], phone=False).url == (
        f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}")


def test_escalation_follows_source_type_once():
    note = _note("URGENT_ESCALATION", ORDER_ID)
    note.facts = {"kind": "escalated", "source_type": "NAVER_ORDER_CLAIMED"}
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS["관리자"], phone=False).url == "/admin/naver-ingest/triage"
    note.facts = {"kind": "escalated", "source_type": "URGENT_ESCALATION"}  # 자기 자신 — 되돌지 않는다
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS["관리자"], phone=False).url == (
        f"/edit/{ORDER_ID}?open=erp-order")
    assert lt.notification_target(_note("URGENT_ESCALATION", None), None, RECIPIENTS["관리자"],
                                  phone=False).url == "/erp/dashboard"


def test_drawing_transfer_points_at_history_row():
    target = lt.notification_target(_note("DRAWING_TRANSFERRED", ORDER_ID), ORDER_SD, RECIPIENTS["영업"], phone=True)
    assert target.tab == "timeline" and target.target_no == 2
    assert target.event_id == "0:TRANSFER:2026-12-17 10:00:00:9"
    assert target.url == (f"/erp/drawing-workbench/{ORDER_ID}?tab=timeline"
                          f"&event_id=0%3ATRANSFER%3A2026-12-17%2010%3A00%3A00%3A9&target_no=2")


@pytest.mark.parametrize("ntype,expected", [
    ("REGIONAL_SHARE_ASK", f"/regional_dashboard?search_query={ORDER_ID}"),
    ("DRAWING_TRANSFER_CANCELLED", f"/erp/drawing-workbench/{ORDER_ID}"),
    ("DRAWING_FILE_REMOVED", f"/erp/drawing-workbench/{ORDER_ID}"),
    ("DRAWING_CUSTOMER_CONFIRMED", f"/erp/drawing-workbench/{ORDER_ID}"),
    ("DRAWING_HANDOFF_DUE", f"/erp/drawing-workbench/{ORDER_ID}"),
    ("DRAWING_REVISION_CANCELLED", f"/erp/drawing-workbench/{ORDER_ID}?tab=requests"),
    ("NAVER_ORDER_CLAIMED", "/admin/naver-ingest/triage"),
    ("NAVER_AUTO_DISPATCH", "/admin/naver-ingest/triage"),
    ("NAVER_APP_EXPIRY", "/admin/naver-ingest"),
    ("PARTNER_AS_REGISTERED", f"/erp/as?focus_order={ORDER_ID}"),
    ("PARTNER_CONSTRUCTION_REQUESTED", f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}"),
    ("PARTNER_STATEMENT_DUE", f"/erp/partner-statements?order={ORDER_ID}"),
    ("ACCOUNT_SIGNUP", "/admin/users"),
    ("CS_MORNING_REPORT", "/erp/dashboard?open_notif=1"),
    ("WORKER_STALLED", "/erp/dashboard?open_notif=1"),
    ("REMAKE_TO_FACTORY", f"/erp/production/home?order={ORDER_ID}"),
    ("REMAKE_MADE", f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}&remake=1"),
    ("DRAFT_SENT_NOT_REGISTERED", "/admin/sent-unregistered-drafts"),
    ("FOMS_NOTICE", "/notices"),
])
def test_table_rows_for_admin_pc(ntype, expected):
    assert lt.notification_target(_note(ntype, ORDER_ID), ORDER_SD, RECIPIENTS["관리자"], phone=False).url == expected


# ── 초안 · 네이버 알림: 사실 칸으로 그 일을 짚는다(옛 알림은 예전 주소) ──────────────


@pytest.mark.parametrize("ntype", ["DRAFT_SENT_NOT_REGISTERED", "DRAFT_NOT_REGISTERED"])
@pytest.mark.parametrize("who", ["영업", "관리자"])
@pytest.mark.parametrize("phone", [True, False])
def test_draft_reminder_opens_that_draft_in_wizard(app, ntype, who, phone):
    """작성자 알림(초안 열쇠 있음)은 홈 '작성 중' 줄과 같은 이어 쓰기 주소로 — 관리자가 쓴 초안이어도."""
    note = _note(ntype, None)
    note.facts = {"kind": "draft_not_registered", "draft_key": "new.0123abcd", "step": 3}
    url = lt.open_target(note, None, RECIPIENTS[who], phone=phone).url
    assert url == "/add?key=new.0123abcd&wizard=1&step=3"
    assert lt.notification_target(note, None, RECIPIENTS[who], phone=phone).url == url
    assert _route_ok(app, url)


def test_draft_reminder_step_falls_back_to_1():
    note = _note("DRAFT_NOT_REGISTERED", None)
    note.facts = {"kind": "draft_not_registered", "draft_key": "new.x"}
    assert lt.open_target(note, None, RECIPIENTS["영업"], phone=True).url == "/add?key=new.x&wizard=1&step=1"
    note.facts = {"kind": "draft_not_registered", "draft_key": "new.x", "step": 9}
    assert lt.open_target(note, None, RECIPIENTS["영업"], phone=True).url == "/add?key=new.x&wizard=1&step=1"


def test_old_draft_reminder_without_facts_keeps_old_target():
    """초안 열쇠가 없는 옛 알림 — 작성자는 대시보드, 관리자 발송 후 미등록은 관리자 화면(음성 대조군)."""
    for ntype in ("DRAFT_SENT_NOT_REGISTERED", "DRAFT_NOT_REGISTERED"):
        assert lt.open_target(_note(ntype, None), None, RECIPIENTS["영업"], phone=True).url == "/erp/dashboard"
    assert lt.open_target(_note("DRAFT_SENT_NOT_REGISTERED", None), None, RECIPIENTS["관리자"],
                          phone=False).url == "/admin/sent-unregistered-drafts"
    assert lt.open_target(_note("DRAFT_NOT_REGISTERED", None), None, RECIPIENTS["관리자"],
                          phone=False).url == "/erp/dashboard"


def test_naver_claim_opens_that_household():
    note = _note("NAVER_ORDER_CLAIMED", ORDER_ID)
    note.facts = {"kind": "naver_order_claimed", "link_id": 77}
    for who in ("관리자", "영업"):
        assert lt.open_target(note, ORDER_SD, RECIPIENTS[who], phone=True).url == (
            "/admin/naver-ingest/triage?tab=work&link_id=77")
    note.facts = None  # 옛 알림
    assert lt.open_target(note, ORDER_SD, RECIPIENTS["관리자"], phone=True).url == "/admin/naver-ingest/triage"


def test_naver_auto_dispatch_opens_todays_dispatch_strip():
    note = _note("NAVER_AUTO_DISPATCH", None)
    note.facts = {"kind": "naver_auto_dispatch", "date": "2026-12-18"}
    assert lt.open_target(note, None, RECIPIENTS["관리자"], phone=False).url == (
        "/admin/naver-ingest/triage?tab=work&open=dispatch#wb-bulkdispatch")
    note.facts = None  # 옛 알림
    assert lt.open_target(note, None, RECIPIENTS["관리자"], phone=False).url == "/admin/naver-ingest/triage"


def test_floor_alarm_opens_production_home_order():
    ntype = sorted(_FLOOR_TYPES)[0]
    assert lt.notification_target(_note(ntype, ORDER_ID), ORDER_SD, RECIPIENTS["생산"], phone=False).url == (
        f"/erp/production/home?order={ORDER_ID}")
    assert lt.notification_target(_note(ntype, None), None, RECIPIENTS["생산"], phone=False).url == "/erp/production/home"


def test_urgent_mention_without_order_goes_to_dashboard():
    assert lt.notification_target(_note("URGENT_MENTION", None), None, RECIPIENTS["영업"], phone=True).url == (
        "/erp/dashboard")


# ── 여는 길 ─────────────────────────────────────────────────────────────


def _mk_user(username: str, team: str = "SALES", role: str = "STAFF") -> User:
    user = User(username=username, password="x", name=username, team=team, role=role, is_active=True)
    db_session.add(user)
    db_session.flush()
    return user


def _mk_order() -> Order:
    order = Order(received_date=datetime.date(2026, 12, 1), customer_name="고객", phone="010-0000-0000",
                  address="Seoul", product="가구", status="ERPORDER", manager_name="담당자", is_erp_order=True,
                  structured_data={"workflow": {"stage": "ERPORDER"}})
    db_session.add(order)
    db_session.flush()
    return order


def _mk_note(user_id: int, order_id, ntype: str = "DRAWING_HANDED_TO_PRODUCTION") -> Notification:
    note = Notification(notification_type=ntype, order_id=order_id, target_type="USER", target_user_id=user_id,
                        title="알림", message="확인 요청", is_urgent=False)
    db_session.add(note)
    db_session.flush()
    db_session.add(NotificationUserState(notification_id=note.id, user_id=user_id,
                                         recipient_source=NotificationRecipientSource.TARGET_USER))
    db_session.flush()
    return note


def test_open_redirects_to_target_and_marks_read(client, app):
    user = _mk_user("open_sales")
    order = _mk_order()
    note = _mk_note(user.id, order.id)
    uid, oid, nid = user.id, order.id, note.id
    db_session.commit()
    login_user(client, db_session.get(User, uid))
    res = client.get(lt.open_path(nid))  # 창 크기 쿠키가 없으면 폰으로 친다
    assert res.status_code == 302
    assert res.headers["Location"].endswith(f"/erp/orders/{oid}/mobile")
    client.set_cookie("foms_ptr", "fine")
    client.set_cookie("foms_vw", "wide")
    res = client.get(lt.open_path(nid))  # 넓은 PC 창
    assert res.headers["Location"].endswith(f"/edit/{oid}?open=erp-order")
    state = db_session.query(NotificationUserState).filter_by(notification_id=nid, user_id=uid).one()
    db_session.refresh(state)
    assert state.read_at is not None


def test_open_list_and_open_agree(client, app):
    user = _mk_user("open_drawing", team="DRAWING")
    order = _mk_order()
    note = _mk_note(user.id, order.id, ntype="DRAWING_CUSTOMER_CONFIRMED")
    uid, nid = user.id, note.id
    db_session.commit()
    login_user(client, db_session.get(User, uid))
    rows = client.get("/erp/api/notifications").get_json()["notifications"]
    listed = {row["id"]: row["deep_link_url"] for row in rows}[nid]
    res = client.get(lt.open_path(nid))
    assert res.headers["Location"].endswith(listed)


def test_open_someone_elses_notification_goes_to_dashboard(client, app):
    owner = _mk_user("open_owner")
    other = _mk_user("open_other")
    note = _mk_note(owner.id, _mk_order().id)
    other_id, nid, owner_id = other.id, note.id, owner.id
    db_session.commit()
    login_user(client, db_session.get(User, other_id))
    res = client.get(lt.open_path(nid))
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/erp/dashboard")
    state = db_session.query(NotificationUserState).filter_by(notification_id=nid, user_id=owner_id).one()
    assert state.read_at is None
    missing = client.get(lt.open_path(999999))
    assert missing.headers["Location"].endswith("/erp/dashboard")


def test_open_requires_login_with_next(client, app):
    res = client.get(lt.open_path(5))
    assert res.status_code == 302
    location = res.headers["Location"]
    assert "/login" in location and "next=" in location
    assert "notifications" in location


def test_open_partner_gets_partner_screen_only(client, app):
    from models import PartnerOrg

    org = PartnerOrg(name="협력사 시험")
    db_session.add(org)
    db_session.flush()
    user = User(username="open_partner", password="x", name="협력사 직원", role="PARTNER", is_active=True,
                partner_org_id=org.id)
    db_session.add(user)
    db_session.flush()
    order = _mk_order()
    note = _mk_note(user.id, order.id, ntype="PARTNER_DRAWING_READY")
    uid, oid, nid = user.id, order.id, note.id
    db_session.commit()
    login_user(client, db_session.get(User, uid))
    res = client.get(lt.open_path(nid))
    assert res.status_code == 302
    assert res.headers["Location"].endswith(f"/partner/orders/{oid}")


def test_open_never_redirects_outside(client, app, monkeypatch):
    user = _mk_user("open_outside")
    note = _mk_note(user.id, None, ntype="HAUD_CONSULT_MESSAGE")
    uid, nid = user.id, note.id
    db_session.commit()
    monkeypatch.setattr(lt, "notification_target",
                        lambda *a, **k: lt.Target(url="https://evil.example/steal"))
    login_user(client, db_session.get(User, uid))
    res = client.get(lt.open_path(nid))
    assert res.status_code == 302
    location = res.headers["Location"]
    assert "evil.example" not in location
    assert location.endswith("/erp/dashboard")
