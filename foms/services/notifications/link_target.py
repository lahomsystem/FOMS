"""알림을 누르면 열 곳 — 종 목록 · 폰 알림 · 알림 창이 모두 이 한 함수로 정한다.

설계서 docs/specs/2026-12-17-notification-text-and-link_SPEC.md 3-1 · 4-0 · 4-2.

- 주소는 알림 줄에 저장하지 않고 **읽을 때** 정한다. 받는 사람의 팀 · 폰인지를 그때 안다.
- 조회는 0번이다. 필요한 것(주문 structured_data · 받는 사람 · 켜진 프리랜서인지)은 부르는 쪽이 넘긴다.
- ``url`` 은 늘 채운다. 모르는 종류 · 빈 값이면 그 주문 화면, 주문도 없으면 대시보드다.
- 폰 알림은 ``open_path`` (여는 길)만 싣고, 여는 길이 이 함수로 주소를 정해 넘긴다.
"""
from __future__ import annotations

import datetime as dt_mod
import re
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import quote

from foms.services.datetime_kst import get_today_kst
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.auth.freelancer_scope import could_be_freelancer
from foms.services.brain.chat_team_ask import BRAIN_ASK_TEAM_TYPE, team_ask_link
from foms.services.notifications.brain_change_notice import BRAIN_CHANGE_REQUEST_TYPE, request_link
from foms.services.notifications.cs_draft_link import NOTIFY_DRAFT_READY, cs_send_link
from foms.services.notifications.drawing_deadline_push import drawing_deadline_deep_link, is_drawing_deadline_type
from foms.services.notifications.drawing_factory_request_push import factory_request_deep_link, is_factory_request_type
from foms.services.notifications.erp_action_push import ERP_ACTION_PROPOSAL_TYPE, erp_action_deep_link
from foms.services.feature_flags import wants_mobile_width_surfaces
from foms.services.notifications.facts import read_facts
from foms.services.notifications.haud_consult_alert import desk_link_from_message
from foms.services.notifications.installer_notice_text import (
    TYPE_ASSIGNED as INSTALLER_ASSIGNED, TYPE_CHECKLIST as INSTALL_CHECKLIST_CHANGED,
    TYPE_DAYOFF_DECIDED as INSTALLER_DAYOFF_DECIDED, dayoff_past_url, dayoff_result_url,
    TYPE_DONE as CONSTRUCTION_DONE, TYPE_UNDONE as CONSTRUCTION_UNDONE,
    assigned_day, checklist_link, construction_home_link, PAY_INQUIRY_TYPES, pay_inquiry_url,
)
from foms.services.notifications.measure_same_day_payload import measure_same_day_link
from foms.services.notifications.notice_push import is_notice_notification_type, notice_deep_link
from foms.services.notifications.open_path import open_path  # noqa: F401 — 기존 호출부가 이 이름으로 가져간다
from foms.services.notifications.partner_push import PARTNER_NOTIFICATION_TYPES
from foms.services.notifications.production_defect_notice import NOTIFICATION_TYPE as PRODUCTION_DEFECT_ALERT
from foms.services.notifications.link_target_shipment import (
    CONSTRUCTION_TEAM,  # noqa: F401 — 기존 이름 유지
    SHIPMENT_URL,
    add_focus as _add_focus,  # noqa: F401
    fact_date as _fact_date,
    load_change_url as _load_change_url,
    recipient_team as _team,
    remake_board_url as _remake_board_url,
    shipment_url as _shipment_url,
    wish_url as _wish_url,
)
from foms.services.notifications.regional_missing_alert import NOTIFICATION_TYPE as REGIONAL_MISSING_NOTIFICATION
from foms.services.orders.regional_missing_orders import MISSING_ORDERS_URL
from foms.services.production.floor_alarm_text import PREFIX as FLOOR_ALARM_PREFIX
from foms.services.production.home_access import PRODUCTION_HOME_PATH
from foms.services.production.nav_target import (
    PRODUCTION_CHANGES_HREF,
    production_defect_href,
    production_order_href,
)

DASHBOARD_URL = "/erp/dashboard"
COMPLETION_URL = "/erp/completion"  # 시공 완료 탭 — ``?focus_order=`` 로 그 집을 짚는다
TRASH_URL = "/trash"  # 휴지통 — 관리자 · 매니저만 열 수 있다(foms/web/orders/trash.py 와 같은 기준)
TRASH_ROLES = frozenset({"ADMIN", "MANAGER"})
PARTNER_HOME_URL = "/partner"
PARTNER_NOTICES_URL = "/partner/notices"
NAVER_TRIAGE_URL = "/admin/naver-ingest/triage"
NAVER_INGEST_URL = "/admin/naver-ingest"
CS_AGENT_URL = "/admin/cs-agent"
USERS_URL = "/admin/users"
SENT_UNREGISTERED_DRAFTS_URL = "/admin/sent-unregistered-drafts"
DRAFT_RESUME_URL = "/add"
DRAFT_MAX_STEP = 4  # 마법사 단계 수 — foms/web/orders/listing.py add_order 와 같은 상한
PARTNER_STATEMENTS_URL = "/erp/partner-statements"
AS_URL = "/erp/as"

HAUD_CONSULT_TYPE = "HAUD_CONSULT_MESSAGE"
ESCALATION_TYPE = "URGENT_ESCALATION"
_HAUD_ORDER_HEAD = re.compile(r"^주문 (\d+) ")

# 도면 기록 짚기 — 종류 → (기록의 action, 작업실 탭)
_HISTORY_TYPES = {
    "ERP_ORDER_CHANGED": ("ERP_ORDER_CHANGED", "timeline"),
    "DRAWING_TRANSFERRED": ("TRANSFER", "timeline"),
    "DRAWING_REVISION": ("REQUEST_REVISION", "requests"),
}
_WORKBENCH_TYPES = frozenset({
    "DRAWING_TRANSFER_CANCELLED", "DRAWING_FILE_REMOVED", "DRAWING_CUSTOMER_CONFIRMED", "DRAWING_HANDOFF_DUE",
    "AS_DRAWING_REQUEST", "AS_DRAWING_REVISION", "DRAWING_DATE_CHANGED",
})
_ORDER_SCREEN_TYPES = frozenset({
    "DRAWING_HANDED_TO_PRODUCTION", "AS_DRAWING_TRANSFERRED",
    "PARTNER_ORDER_CREATED", "PARTNER_ORDER_INFO_EDITED", "PARTNER_ORDER_ITEMS_EDITED",
    "URGENT_MENTION", CONSTRUCTION_UNDONE, "ORDER_HOLD_ON", "ORDER_HOLD_OFF", "ORDER_HOLD_CHECK",
})
# 시공 완료 · 협력사 주문 삭제 — 받는 사람에 따라 시공 완료 탭 · 휴지통 · 종 목록으로 간다(2026-12-18).
_COMPLETION_TYPES = frozenset({CONSTRUCTION_DONE})
_TRASH_TYPES = frozenset({"PARTNER_ORDER_DELETED"})
# 관리자 공지 — 주문이 걸렸으면 그 주문 화면, 아니면 대시보드를 열면서 종 목록을 펼쳐 그 공지를 보여 준다(2026-12-18).
_ANNOUNCEMENT_TYPES = frozenset({"ANNOUNCEMENT", "URGENT_ANNOUNCEMENT"})
OPEN_NOTIF_PARAM = "open_notif"  # 대시보드 화면 쪽(JS)과 맞춘 이름 — 바꾸면 화면도 함께 바꾼다
_AS_SCREEN_TYPES = frozenset({"PARTNER_AS_REGISTERED", "AS_DRAWING"})
_NAVER_TRIAGE_TYPES = frozenset({"NAVER_ORDER_CLAIMED", "NAVER_AUTO_DISPATCH"})
_DRAFT_TYPES = frozenset({"DRAFT_SENT_NOT_REGISTERED", "DRAFT_NOT_REGISTERED"})
_REMAKE_TYPES = frozenset({"REMAKE_REGISTERED", "REMAKE_TO_FACTORY", "REMAKE_MADE"})
_ADMIN_SCREENS = {"ACCOUNT_SIGNUP": USERS_URL, "ACCOUNT_RESET_REQUEST": USERS_URL, "AREA_RETURNED": "/admin/area-switches"}
# 상담 아침 보고 · 약속 기한 넘김(여러 건이 본문에만 있다) · 서버 작업 멈춤 · 되살아남(상태 화면이 없다) — 종 목록에서 그 알림을 펼친다.
_BELL_ONLY_TYPES = frozenset({"CS_MORNING_REPORT", "CS_PROMISE_OVERDUE", "WORKER_STALLED", "WORKER_RECOVERED"})
_CS_AGENT_TYPES = frozenset({
    "CS_MORNING_REPORT", "CS_PROMISE_OVERDUE", "CS_WEBHOOK_PENDING", "CS_INBOUND_MISSING",  # 아래 = cs_agent/drafting_post.py · latest_models.py 와 같은 이름
    "CS_MEMO_PUBLIC", "CS_MEMO_UNVERIFIED", "CS_MODEL_CHANGED",
})
# 시공 배정 · 휴무 결과 — 시공 첫 화면. 폰 알림은 push_sender 가 그날 주소를 따로 싣는다(installer_notice_text).
_INSTALLER_TYPES = frozenset({INSTALLER_ASSIGNED, INSTALLER_DAYOFF_DECIDED, INSTALL_CHECKLIST_CHANGED})
_AS_FOCUS_TEAMS = frozenset({"SALES", "CS"})  # AS 도면 전달을 'AS 도면' 묶음으로 여는 팀 · 관리자는 도면 · 생산 · 출고 팀이 아닐 때

# 이 함수가 갈래를 갖고 있는 종류 전부(현장 알람 PRODUCTION_FLOOR_* 는 머리글자로 따로 본다).
KNOWN_TYPES = frozenset(
    set(_HISTORY_TYPES) | _WORKBENCH_TYPES | _ORDER_SCREEN_TYPES | _COMPLETION_TYPES | _TRASH_TYPES | _ANNOUNCEMENT_TYPES | _AS_SCREEN_TYPES | _NAVER_TRIAGE_TYPES
    | _DRAFT_TYPES | _REMAKE_TYPES | set(_ADMIN_SCREENS) | _CS_AGENT_TYPES | _BELL_ONLY_TYPES | _INSTALLER_TYPES | PAY_INQUIRY_TYPES
    | PARTNER_NOTIFICATION_TYPES
    | {
        REGIONAL_MISSING_NOTIFICATION, HAUD_CONSULT_TYPE, "REGIONAL_SHARE_ASK", "SHIPMENT_ORDER_CHANGED",
        "SHIPMENT_LOAD_CHANGED", "INSTALLER_DAYOFF_CANCELED", "DRAWING_AGENT_NOTE", BRAIN_CHANGE_REQUEST_TYPE, BRAIN_ASK_TEAM_TYPE,
        ERP_ACTION_PROPOSAL_TYPE, "FOMS_NOTICE", "PARTNER_NOTICE", NOTIFY_DRAFT_READY, "MEASURE_SAME_DAY_ADDED",
        "SALES_COMMISSION_DEDUCTION", "SALES_ORDER_ASSIGNED", "DRAWING_FACTORY_REQUEST",
        "DRAWING_FACTORY_REQUEST_REJECTED", PRODUCTION_DEFECT_ALERT, "DRAWING_DEADLINE_DUE",
        "PRODUCTION_ORDER_CHANGED", ESCALATION_TYPE, "PARTNER_CONSTRUCTION_REQUESTED", "PARTNER_STATEMENT_DUE",
        "NAVER_APP_EXPIRY", "DRAWING_REVISION_CANCELLED",
    }
)


def is_known_type(notification_type: Any) -> bool:
    """이 함수가 누를 곳을 아는 종류인지(현장 알람은 머리글자로)."""
    ntype = str(notification_type or "").strip().upper()
    return ntype in KNOWN_TYPES or ntype.startswith(FLOOR_ALARM_PREFIX)


@dataclass(frozen=True)
class Target:
    """누를 곳 — 종 목록 API 가 주는 네 칸 그대로."""

    url: str
    tab: Optional[str] = None
    event_id: Optional[str] = None
    target_no: Optional[int] = None

    def as_api_dict(self) -> dict[str, Any]:
        return {
            "deep_link_url": self.url,
            "deep_tab": self.tab,
            "deep_event_id": self.event_id,
            "deep_target_no": self.target_no,
        }


def is_same_site_path(url: Any) -> bool:
    """같은 사이트 경로인지 — ``/`` 로 시작하고 ``//`` · ``/\\`` 가 아닌 것만."""
    text = str(url or "")
    return text.startswith("/") and not text.startswith("//") and not text.startswith("/\\")


def _is_partner(recipient: Any) -> bool:
    if recipient is None:
        return False
    if getattr(recipient, "partner_org_id", None) is not None:
        return True
    return str(getattr(recipient, "role", None) or "").strip().upper() == "PARTNER"


def _is_admin(recipient: Any) -> bool:
    return str(getattr(recipient, "role", None) or "").strip().upper() == "ADMIN"


def can_open_trash(recipient: Any) -> bool:
    """휴지통을 열 수 있는 사람인가 — 관리자 · 매니저(``/trash`` 의 ``role_required`` 와 같은 기준)."""
    return str(getattr(recipient, "role", None) or "").strip().upper() in TRASH_ROLES


def _order_id(notification: Any) -> Optional[int]:
    try:
        oid = int(getattr(notification, "order_id", None) or 0)
    except (TypeError, ValueError):
        return None
    return oid if oid > 0 else None


def _notification_id(notification: Any) -> Optional[int]:
    try:
        nid = int(getattr(notification, "id", None) or 0)
    except (TypeError, ValueError):
        return None
    return nid if nid > 0 else None


def _bell_url(notification: Any) -> str:
    """대시보드를 열면서 종 목록을 펼쳐 이 알림을 짚는 주소(번호를 모르면 대시보드만)."""
    nid = _notification_id(notification)
    return f"{DASHBOARD_URL}?{OPEN_NOTIF_PARAM}={nid}" if nid else DASHBOARD_URL


def order_screen_url(oid: int, order_sd: Any, recipient: Any, *, phone: bool, freelancer: bool = False,
                     facts: Optional[dict] = None) -> str:
    """4-0 '그 주문 화면' — 받는 사람의 팀 · 폰인지에 따라."""
    if _is_partner(recipient):
        return f"/partner/orders/{int(oid)}"
    team = _team(recipient)
    if team == "DRAWING":
        return f"/erp/drawing-workbench/{int(oid)}"
    if team == "PRODUCTION":
        return production_order_href(oid)
    if team == "SHIPMENT":
        return _shipment_url(facts or {}, order_sd, oid)
    if freelancer or phone:
        return f"/erp/orders/{int(oid)}/mobile"
    return f"/edit/{int(oid)}?open=erp-order"


def _parse_history_time(value: Any) -> Optional[dt_mod.datetime]:
    if not value:
        return None
    try:
        return dt_mod.datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _build_drawing_event_key(idx: int, event: Any) -> str:
    """도면 기록 한 줄의 고유 키(작업실이 같은 꼴로 짚는다)."""
    action = str((event or {}).get("action") or "")
    at = str((event or {}).get("at") or (event or {}).get("transferred_at") or "")
    by_user_id = str((event or {}).get("by_user_id") or "")
    return f"{idx}:{action}:{at}:{by_user_id}"


def _history_target(n_type: str, oid: int, notification: Any, order_sd: Any) -> Target:
    """도면 작업실 그 주문 · 그 전달(변경 · 수정 요청) 줄 — 알림 시각과 가장 가까운 기록을 짚는다."""
    target_action, target_tab = _HISTORY_TYPES[n_type]
    history = list(((order_sd or {}).get("drawing_transfer_history", []) or [])) if isinstance(order_sd, dict) else []
    if not history:
        return Target(url=f"/erp/drawing-workbench/{oid}?tab={target_tab}", tab=target_tab)

    created_at = getattr(notification, "created_at", None)
    matched = None
    matched_idx = -1
    best_score = None
    for idx, h in enumerate(history):
        if not isinstance(h, dict) or str(h.get("action") or "") != target_action:
            continue
        h_dt = _parse_history_time(h.get("at") or h.get("transferred_at"))
        score = abs((created_at - h_dt).total_seconds()) if created_at and h_dt else float("inf")
        if best_score is None or score < best_score:
            best_score, matched, matched_idx = score, h, idx

    event_id = _build_drawing_event_key(matched_idx, matched) if matched is not None and matched_idx >= 0 else None
    target_no = None
    if isinstance(matched, dict):
        try:
            target_no = int(matched.get("target_drawing_number") or matched.get("replace_target_number") or 0) or None
        except (TypeError, ValueError):
            target_no = None

    parts = [f"tab={target_tab}"]
    if event_id:
        parts.append(f"event_id={quote(str(event_id), safe='')}")
    if target_no:
        parts.append(f"target_no={target_no}")
    return Target(url=f"/erp/drawing-workbench/{oid}?{'&'.join(parts)}", tab=target_tab,
                  event_id=event_id, target_no=target_no)


def _partner_target(n_type: str, oid: Optional[int]) -> Target:
    """협력사 직원은 ``/erp`` 가 막혀 있어 협력사 화면만 준다."""
    if is_notice_notification_type(n_type) or n_type == "PARTNER_NOTICE":
        return Target(url=PARTNER_NOTICES_URL)
    if oid:
        return Target(url=f"/partner/orders/{oid}")
    return Target(url=PARTNER_HOME_URL)


def _haud_order_url(notification: Any, recipient: Any, *, phone: bool, freelancer: bool) -> Optional[str]:
    """하우드 상담 알림 글 첫머리 "주문 N " 의 주문 화면(여는 길이 바깥 주소를 못 넘길 때 쓴다)."""
    found = _HAUD_ORDER_HEAD.match(str(getattr(notification, "message", None) or ""))
    if not found:
        return None
    return order_screen_url(int(found.group(1)), None, recipient, phone=phone, freelancer=freelancer)


def _as_drawing_focus_url(oid: Optional[int], recipient: Any, freelancer: bool) -> Optional[str]:
    """AS 도면 전달 — 영업 · CS · 관리자는 주문 화면 'AS 도면' 묶음으로(PC · 폰 같은 주소). 그 밖에는 ``None`` = ``order_screen_url``."""
    team = _team(recipient)
    if not oid or freelancer or not (team in _AS_FOCUS_TEAMS or (_is_admin(recipient) and team not in ("DRAWING", "PRODUCTION", "SHIPMENT"))):
        return None
    return f"/edit/{int(oid)}?open=erp-order&focus=as-drawing"


def _draft_resume_url(facts: dict) -> Optional[str]:
    """초안 이어 쓰기 주소 — 홈 '작성 중' 줄(``static/js/foms/draft_resume.js``)과 같은 ``/add?key=…&wizard=1&step=n``.

    ``wizard=1`` 이 있어야 PC 에서도 데스크톱 주문 추가 대신 마법사가 그 초안을 불러온다
    (``feature_flags.prefers_mobile_wizard_client``).
    """
    key = str(facts.get("draft_key") or "").strip()
    if not key:
        return None
    step = facts.get("step")
    step = step if isinstance(step, int) and not isinstance(step, bool) and 1 <= step <= DRAFT_MAX_STEP else 1
    return f"{DRAFT_RESUME_URL}?key={quote(key, safe='')}&wizard=1&step={step}"


def _naver_triage_url(n_type: str, facts: dict) -> str:
    """네이버 주문 처리 화면에서 그 일을 짚는 주소. 사실 칸이 없는 옛 알림은 화면 첫머리."""
    link_id = facts.get("link_id")
    if n_type == "NAVER_ORDER_CLAIMED" and isinstance(link_id, int) and not isinstance(link_id, bool) and link_id > 0:
        # 그 집을 펼친다 — 도크의 워크벤치 링크(``dock._workbench_link_url``)와 같은 꼴.
        return f"{NAVER_TRIAGE_URL}?tab=work&link_id={link_id}"
    if n_type == "NAVER_AUTO_DISPATCH" and facts.get("kind") == "naver_auto_dispatch":
        # '오늘 실측한 네이버 건' 띠를 펼쳐 그 자리로(templates/admin/naver_workbench.html ``open=dispatch``).
        return f"{NAVER_TRIAGE_URL}?tab=work&open=dispatch#wb-bulkdispatch"
    return NAVER_TRIAGE_URL


def _rule_url(n_type: str, oid: Optional[int], notification: Any, order_sd: Any, recipient: Any,
              facts: dict, *, phone: bool, freelancer: bool, depth: int) -> Optional[str]:
    """종류별 누를 곳. ``None`` 이면 부르는 쪽이 그 주문 화면 · 대시보드로 메운다."""
    message = getattr(notification, "message", None)
    team = _team(recipient)

    def order_url(target_oid: Optional[int] = oid) -> Optional[str]:
        if not target_oid:
            return None
        return order_screen_url(target_oid, order_sd, recipient, phone=phone, freelancer=freelancer, facts=facts)

    if n_type.startswith(FLOOR_ALARM_PREFIX):
        return production_order_href(oid) if oid else PRODUCTION_HOME_PATH
    if n_type == REGIONAL_MISSING_NOTIFICATION:
        return MISSING_ORDERS_URL
    if n_type == HAUD_CONSULT_TYPE:
        # 종 목록은 채널톡 상담 주소(바깥 주소) 그대로 — 4-2 표 "그대로".
        return desk_link_from_message(message)
    if n_type == "REGIONAL_SHARE_ASK":
        return f"/regional_dashboard?search_query={oid}" if oid else None
    if n_type == "SHIPMENT_ORDER_CHANGED":
        return _shipment_url(facts, order_sd, oid) if (oid or _fact_date(facts)) else SHIPMENT_URL
    if n_type == "PARTNER_CONSTRUCTION_REQUESTED":
        return _wish_url(facts, order_sd, oid)
    if n_type == "INSTALLER_DAYOFF_CANCELED":
        return dayoff_past_url(phone)
    if n_type == "SHIPMENT_LOAD_CHANGED":
        return _load_change_url(facts, order_sd, oid, recipient) if oid else SHIPMENT_URL
    if n_type in _COMPLETION_TYPES:
        return f"{COMPLETION_URL}?focus_order={oid}" if oid else COMPLETION_URL
    if n_type in _TRASH_TYPES:
        return TRASH_URL if can_open_trash(recipient) else _bell_url(notification)
    if n_type == "DRAWING_AGENT_NOTE":
        return "/erp/drawing-workbench/agent-note"
    if n_type == BRAIN_CHANGE_REQUEST_TYPE:
        return request_link(message)
    if n_type == BRAIN_ASK_TEAM_TYPE:
        return team_ask_link(message)
    if n_type == ERP_ACTION_PROPOSAL_TYPE:
        return erp_action_deep_link(message)
    if is_notice_notification_type(n_type):
        return notice_deep_link(False)
    if n_type == NOTIFY_DRAFT_READY:
        return cs_send_link(message) or CS_AGENT_URL
    if n_type == "MEASURE_SAME_DAY_ADDED":
        return measure_same_day_link(oid, getattr(notification, "created_at", None)) if oid else None
    if n_type == "SALES_COMMISSION_DEDUCTION":
        return f"/erp/my-commission?order={oid}" if oid else "/erp/my-commission"
    if n_type == "SALES_ORDER_ASSIGNED":
        return f"/erp/orders/{oid}/mobile" if oid else None
    if is_factory_request_type(n_type):
        return factory_request_deep_link(n_type, oid)
    if n_type == PRODUCTION_DEFECT_ALERT:
        return production_defect_href(oid, getattr(notification, "created_at", None))  # 14일 지나면 작업 시트
    if n_type == "AS_DRAWING_TRANSFERRED":
        return _as_drawing_focus_url(oid, recipient, freelancer)
    if is_drawing_deadline_type(n_type):
        return drawing_deadline_deep_link(oid)  # 주문 여럿을 모은 알림은 번호가 없다 — 작업실 목록
    if n_type == "PRODUCTION_ORDER_CHANGED":
        if not oid:
            return PRODUCTION_CHANGES_HREF
        if team == "PRODUCTION":
            return f"{PRODUCTION_CHANGES_HREF}&order={oid}"
        return order_url()
    if n_type == ESCALATION_TYPE:
        # 원래 긴급 알림이 가리키던 곳 — 사실 칸의 원래 종류로 한 번만 되돌아 계산한다.
        source = str(facts.get("source_type") or "").strip().upper()
        if source and source != ESCALATION_TYPE and depth == 0:
            return _rule_url(source, oid, notification, order_sd, recipient, {}, phone=phone,
                             freelancer=freelancer, depth=depth + 1)
        return order_url()
    return _rule_url_tail(n_type, oid, notification, order_sd, recipient, facts, team, order_url, phone=phone)


def _rule_url_tail(n_type: str, oid: Optional[int], notification: Any, order_sd: Any, recipient: Any,
                   facts: dict, team: str, order_url: Any, *, phone: bool = False) -> Optional[str]:
    """``_rule_url`` 의 뒷부분(도면 · AS · 초안 · 계정 · 시공팀 · 나머지) — 함수 길이 100줄 상한 때문에 나눴다."""
    if n_type in _WORKBENCH_TYPES:
        return f"/erp/drawing-workbench/{oid}" if oid else None
    if n_type == "DRAWING_REVISION_CANCELLED":
        return f"/erp/drawing-workbench/{oid}?tab=requests" if oid else None
    if n_type in _AS_SCREEN_TYPES:
        return f"{AS_URL}?focus_order={oid}" if oid else AS_URL
    if n_type == "PARTNER_STATEMENT_DUE":
        return f"{PARTNER_STATEMENTS_URL}?order={oid}" if oid else PARTNER_STATEMENTS_URL
    if n_type in _REMAKE_TYPES:
        if team == "PRODUCTION" or n_type == "REMAKE_TO_FACTORY":
            return production_order_href(oid) if oid else PRODUCTION_HOME_PATH
        # PC: 출고 탭 맨 위 재시공 묶음에서 그 주문 줄 · 폰: 묶음이 없어 그 주문 시공일 출고표의 그 줄(날짜 없으면 폰 주문 상세)
        return _remake_board_url(oid, order_sd, phone=phone, team=team) or f"/erp/orders/{int(oid)}/mobile"
    if n_type in _NAVER_TRIAGE_TYPES:
        return _naver_triage_url(n_type, facts)
    if n_type == "NAVER_APP_EXPIRY":
        return NAVER_INGEST_URL
    if n_type in _DRAFT_TYPES:
        # 작성자에게 간 알림은 사실 칸에 초안 열쇠가 있다 — 그 초안을 이어 쓰는 마법사로.
        # 관리자 알림 · 열쇠가 없는 옛 알림은 예전 그대로.
        resume = _draft_resume_url(facts)
        if resume:
            return resume
        if n_type == "DRAFT_SENT_NOT_REGISTERED" and _is_admin(recipient):
            return SENT_UNREGISTERED_DRAFTS_URL
        return DASHBOARD_URL
    if n_type in _ADMIN_SCREENS:
        return _ADMIN_SCREENS[n_type]
    if n_type in _BELL_ONLY_TYPES:
        return _bell_url(notification)
    if n_type in _CS_AGENT_TYPES:
        return CS_AGENT_URL
    if n_type in _ANNOUNCEMENT_TYPES:
        return order_url() if oid else _bell_url(notification)
    if n_type in PAY_INQUIRY_TYPES:  # 시공비 문의 · 답 — 사실 칸(달 · 기사님 · 문의 번호)으로 만든다
        return pay_inquiry_url(n_type, facts)
    if n_type == INSTALLER_ASSIGNED:
        # 그 집 현장 상세(폰) + 폰 알림과 같은 시공일 — 번호를 모르면 시공 첫 화면, 날짜를 모르면 날짜 없이.
        day = assigned_day(order_sd, get_today_kst()) if (oid and order_sd) else ""
        return construction_home_link(day, oid)
    if n_type in _INSTALLER_TYPES:
        return checklist_link(oid) if n_type == INSTALL_CHECKLIST_CHANGED else dayoff_result_url(getattr(notification, "title", None))
    # 주문 화면 종류(_ORDER_SCREEN_TYPES) · 협력사 직원용 종류 · 모르는 종류는 그 주문 화면.
    return order_url()


def viewer_flags(user: Any, req: Any) -> tuple[bool, bool]:
    """요청을 보낸 사람의 (폰인지, 켜진 프리랜서인지) — 부르는 쪽(종 목록 · 여는 길)이 한 번만 계산해 넘긴다.

    프리랜서 판정은 될 수 있는 계정(영업 직원 · 매니저)일 때만 설정을 읽는다(요청 안 캐시).
    """
    phone = bool(wants_mobile_width_surfaces(req))
    freelancer = bool(could_be_freelancer(user) and is_list_freelancer(user))
    return phone, freelancer


def notification_target(notification: Any, order_sd: Any, recipient: Any, *, phone: bool,
                        freelancer: bool = False) -> Target:
    """알림 하나를 누르면 열 곳.

    Args:
        notification: 알림 줄(``notification_type`` · ``order_id`` · ``message`` · ``created_at`` · ``facts``).
        order_sd: 그 주문의 ``structured_data``(없으면 ``None``).
        recipient: 누르는 사람(``team`` · ``role`` · ``partner_org_id``). 모르면 ``None``.
        phone: 폰 화면인지(``wants_mobile_width_surfaces``).
        freelancer: 켜진 프리랜서인지 — 조회가 필요하므로 부르는 쪽이 계산해 넘긴다.
    """
    n_type = str(getattr(notification, "notification_type", "") or "").strip().upper()
    oid = _order_id(notification)

    if _is_partner(recipient):
        return _partner_target(n_type, oid)

    if n_type in _HISTORY_TYPES and oid:
        return _history_target(n_type, oid, notification, order_sd)

    facts = read_facts(notification)
    url = _rule_url(n_type, oid, notification, order_sd, recipient, facts, phone=phone,
                    freelancer=freelancer, depth=0)
    if not url:
        url = (order_screen_url(oid, order_sd, recipient, phone=phone, freelancer=freelancer, facts=facts)
               if oid else DASHBOARD_URL)
    return Target(url=url)


def open_target(notification: Any, order_sd: Any, recipient: Any, *, phone: bool,
                freelancer: bool = False) -> Target:
    """여는 길이 넘길 곳 — 같은 사이트 주소만. 바깥 주소(하우드 상담 채널톡)는 주문 화면 · 대시보드로 바꾼다."""
    target = notification_target(notification, order_sd, recipient, phone=phone, freelancer=freelancer)
    if is_same_site_path(target.url):
        return target
    oid = _order_id(notification)
    if oid:
        url = order_screen_url(oid, order_sd, recipient, phone=phone, freelancer=freelancer,
                               facts=read_facts(notification))
    else:
        url = _haud_order_url(notification, recipient, phone=phone, freelancer=freelancer) or DASHBOARD_URL
    return Target(url=url)
