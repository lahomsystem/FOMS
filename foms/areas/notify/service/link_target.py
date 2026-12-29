"""알림 한 줄을 눌렀을 때 그 사람이 갈 화면을 고른다."""

from __future__ import annotations

import datetime as dt_mod
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Optional
from urllib.parse import quote

from foms.areas.notify.schemas.brain_change_notice import (
    BRAIN_CHANGE_REQUEST_TYPE,
    request_link,
)
from foms.areas.notify.schemas.consult_link import desk_link_from_message
from foms.areas.notify.schemas.cs_draft_link import NOTIFY_DRAFT_READY, cs_send_link
from foms.areas.notify.schemas.drawing_deadline_push import (
    NOTIFICATION_TYPE as DRAWING_DEADLINE_DUE,
)
from foms.areas.notify.schemas.drawing_deadline_push import drawing_deadline_deep_link
from foms.areas.notify.schemas.drawing_factory_request_push import (
    TYPES as FACTORY_REQUEST_TYPES,
)
from foms.areas.notify.schemas.drawing_factory_request_push import (
    factory_request_deep_link,
)
from foms.areas.notify.schemas.facts import read_facts
from foms.areas.notify.schemas.installer_text import (
    PAY_INQUIRY_TYPES,
    assigned_day,
    checklist_link,
    construction_home_link,
    pay_inquiry_url,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_ASSIGNED as INSTALLER_ASSIGNED,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_CHECKLIST as INSTALL_CHECKLIST_CHANGED,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_DAYOFF_DECIDED as INSTALLER_DAYOFF_DECIDED,
    dayoff_past_url,
    dayoff_result_url,
)
from foms.areas.notify.schemas.link_urls import (
    _ACCOUNT_TYPES,
    _ANNOUNCEMENT_TYPES,
    _AS_FOCUS_TEAMS,
    _AS_SCREEN_TYPES,
    _BELL_ONLY_TYPES,
    _COMPLETION_TYPES,
    _CS_AGENT_TYPES,
    _DRAFT_TYPES,
    _HAUD_ORDER_HEAD,
    _HISTORY_TYPES,
    _NAVER_TRIAGE_TYPES,
    _REMAKE_TYPES,
    _TRASH_TYPES,
    _WORKBENCH_TYPES,
    AS_URL,
    COMPLETION_URL,
    CS_AGENT_URL,
    DASHBOARD_URL,
    DRAFT_MAX_STEP,
    DRAFT_RESUME_URL,
    ESCALATION_TYPE,
    HAUD_CONSULT_TYPE,
    NAVER_INGEST_URL,
    NAVER_TRIAGE_URL,
    OPEN_NOTIF_PARAM,
    PARTNER_HOME_URL,
    PARTNER_NOTICES_URL,
    PARTNER_STATEMENTS_URL,
    SENT_UNREGISTERED_DRAFTS_URL,
    TRASH_ROLES,
    TRASH_URL,
    USERS_URL,
    Target,
    is_same_site_path,
)
from foms.areas.notify.schemas.notice_push import (
    FOMS_NOTICE_TYPE,
    is_notice_notification_type,
    notice_deep_link,
)
from foms.areas.notify.schemas.proposal_push import (
    ERP_ACTION_PROPOSAL_TYPE,
    erp_action_deep_link,
)
from foms.areas.notify.schemas.regional_missing import (
    NOTIFICATION_TYPE as REGIONAL_MISSING_NOTIFICATION,
)
from foms.areas.notify.service.link_target_shipment import SHIPMENT_URL
from foms.areas.notify.service.link_target_shipment import fact_date as _fact_date
from foms.areas.notify.service.link_target_shipment import (
    load_change_url as _load_change_url,
)
from foms.areas.notify.service.link_target_shipment import recipient_team as _team
from foms.areas.notify.service.link_target_shipment import (
    remake_board_url as _remake_board_url,
)
from foms.areas.notify.service.link_target_shipment import shipment_url as _shipment_url
from foms.areas.notify.service.link_target_shipment import wish_url as _wish_url
from foms.areas.notify.service.measure_same_day_payload import measure_same_day_link
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.auth.freelancer_scope import could_be_freelancer
from foms.services.brain.chat_team_ask import BRAIN_ASK_TEAM_TYPE, team_ask_link
from foms.services.datetime_kst import get_today_kst
from foms.services.feature_flags import wants_mobile_width_surfaces
from foms.services.notifications.production_defect_notice import (
    NOTIFICATION_TYPE as PRODUCTION_DEFECT_ALERT,
)
from foms.services.orders.regional_missing_orders import MISSING_ORDERS_URL
from foms.services.production.floor_alarm_text import PREFIX as FLOOR_ALARM_PREFIX
from foms.services.production.home_access import PRODUCTION_HOME_PATH
from foms.services.production.nav_target import (
    PRODUCTION_CHANGES_HREF,
    production_defect_href,
    production_order_href,
)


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
    """그 주문 화면. 받는 사람의 팀과 폰인지에 따라 다르다."""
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
    except ValueError:  # 옛 도면 기록의 시각이 어떤 꼴이어도 알림은 열려야 한다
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


@dataclass(frozen=True)
class _Tap:
    """알림 한 번 누름 — 어떤 알림을 누가 어디서 눌렀는지."""

    n_type: str
    oid: Optional[int]
    notification: Any
    order_sd: Any
    recipient: Any
    facts: dict
    phone: bool
    freelancer: bool

    @property
    def message(self) -> Any:
        return getattr(self.notification, "message", None)

    @property
    def created_at(self) -> Any:
        return getattr(self.notification, "created_at", None)

    def order_url(self) -> Optional[str]:
        """그 주문 화면. 주문이 없는 알림이면 ``None``."""
        if not self.oid:
            return None
        return order_screen_url(self.oid, self.order_sd, self.recipient, phone=self.phone,
                                freelancer=self.freelancer, facts=self.facts)


def _shipment_change_url(tap: _Tap) -> str:
    if tap.oid or _fact_date(tap.facts):
        return _shipment_url(tap.facts, tap.order_sd, tap.oid)
    return SHIPMENT_URL


def _shipment_load_url(tap: _Tap) -> str:
    return _load_change_url(tap.facts, tap.order_sd, tap.oid, tap.recipient) if tap.oid else SHIPMENT_URL


def _trash_url(tap: _Tap) -> str:
    return TRASH_URL if can_open_trash(tap.recipient) else _bell_url(tap.notification)


def _same_day_url(tap: _Tap) -> Optional[str]:
    return measure_same_day_link(tap.oid, tap.created_at) if tap.oid else None


def _production_change_url(tap: _Tap) -> Optional[str]:
    if not tap.oid:
        return PRODUCTION_CHANGES_HREF
    if _team(tap.recipient) == "PRODUCTION":
        return f"{PRODUCTION_CHANGES_HREF}&order={tap.oid}"
    return tap.order_url()


def _escalation_url(tap: _Tap) -> Optional[str]:
    """원래 긴급 알림이 가리키던 곳. 사실 칸에는 원래 종류만 있어, 그 종류로 한 번 더 찾는다."""
    source = str(tap.facts.get("source_type") or "").strip().upper()
    if source and source != ESCALATION_TYPE:
        return _rule_url(replace(tap, n_type=source, facts={}))
    return tap.order_url()


def _remake_url(tap: _Tap) -> str:
    team = _team(tap.recipient)
    if team == "PRODUCTION" or tap.n_type == "REMAKE_TO_FACTORY":
        return production_order_href(tap.oid) if tap.oid else PRODUCTION_HOME_PATH
    # 폰에서 시공일이 아직 없으면 짚을 출고표가 없어 폰 주문 상세를 연다.
    return (_remake_board_url(tap.oid, tap.order_sd, phone=tap.phone, team=team)
            or f"/erp/orders/{int(tap.oid)}/mobile")


def _draft_url(tap: _Tap) -> str:
    """쓰던 사람에게 간 알림은 사실 칸에 초안 열쇠가 있어 그 초안을 이어 쓰게 한다. 열쇠가 없으면 목록이나 대시보드로 간다."""
    resume = _draft_resume_url(tap.facts)
    if resume:
        return resume
    if tap.n_type == "DRAFT_SENT_NOT_REGISTERED" and _is_admin(tap.recipient):
        return SENT_UNREGISTERED_DRAFTS_URL
    return DASHBOARD_URL


def _announcement_url(tap: _Tap) -> Optional[str]:
    return tap.order_url() if tap.oid else _bell_url(tap.notification)


def _installer_assigned_url(tap: _Tap) -> str:
    """폰 알림과 같은 시공일의 그 집 현장 상세. 번호를 모르면 시공 첫 화면, 날짜를 모르면 날짜 없이 연다."""
    day = assigned_day(tap.order_sd, get_today_kst()) if (tap.oid and tap.order_sd) else ""
    return construction_home_link(day, tap.oid)


#: 누가 누르든 늘 같은 화면.
_FIXED_URLS: dict[str, str] = {
    REGIONAL_MISSING_NOTIFICATION: MISSING_ORDERS_URL,
    "DRAWING_AGENT_NOTE": "/erp/drawing-workbench/agent-note",
    FOMS_NOTICE_TYPE: notice_deep_link(False),
    "NAVER_APP_EXPIRY": NAVER_INGEST_URL,
    **dict.fromkeys(_ACCOUNT_TYPES, USERS_URL),
    **dict.fromkeys(_CS_AGENT_TYPES - _BELL_ONLY_TYPES, CS_AGENT_URL),
}

#: 주문 번호가 있어야 만들 수 있는 주소.
_ORDER_PATHS: dict[str, str] = {
    "REGIONAL_SHARE_ASK": "/regional_dashboard?search_query={oid}",
    "SALES_ORDER_ASSIGNED": "/erp/orders/{oid}/mobile",
    "DRAWING_REVISION_CANCELLED": "/erp/drawing-workbench/{oid}?tab=requests",
    **dict.fromkeys(_WORKBENCH_TYPES, "/erp/drawing-workbench/{oid}"),
}

#: 화면은 늘 같고, 주문 번호가 있으면 그 주문까지 짚는 종류 → (화면, 주문 번호를 싣는 칸).
_FOCUS_URLS: dict[str, tuple[str, str]] = {
    "SALES_COMMISSION_DEDUCTION": ("/erp/my-commission", "order"),
    "PARTNER_STATEMENT_DUE": (PARTNER_STATEMENTS_URL, "order"),
    **dict.fromkeys(_COMPLETION_TYPES, (COMPLETION_URL, "focus_order")),
    **dict.fromkeys(_AS_SCREEN_TYPES, (AS_URL, "focus_order")),
}

#: 그 밖에 저마다 규칙이 있는 종류.
_RULES: dict[str, Callable[[_Tap], Optional[str]]] = {
    HAUD_CONSULT_TYPE: lambda tap: desk_link_from_message(tap.message),
    BRAIN_CHANGE_REQUEST_TYPE: lambda tap: request_link(tap.message),
    BRAIN_ASK_TEAM_TYPE: lambda tap: team_ask_link(tap.message),
    ERP_ACTION_PROPOSAL_TYPE: lambda tap: erp_action_deep_link(tap.message),
    NOTIFY_DRAFT_READY: lambda tap: cs_send_link(tap.message) or CS_AGENT_URL,
    "SHIPMENT_ORDER_CHANGED": _shipment_change_url,
    "SHIPMENT_LOAD_CHANGED": _shipment_load_url,
    INSTALLER_DAYOFF_DECIDED: lambda tap: dayoff_result_url(getattr(tap.notification, "title", None)),
    "INSTALLER_DAYOFF_CANCELED": lambda tap: dayoff_past_url(tap.phone),
    "PARTNER_CONSTRUCTION_REQUESTED": lambda tap: _wish_url(tap.facts, tap.order_sd, tap.oid),
    "MEASURE_SAME_DAY_ADDED": _same_day_url,
    "AS_DRAWING_TRANSFERRED": lambda tap: _as_drawing_focus_url(tap.oid, tap.recipient, tap.freelancer),
    DRAWING_DEADLINE_DUE: lambda tap: drawing_deadline_deep_link(tap.oid),
    PRODUCTION_DEFECT_ALERT: lambda tap: production_defect_href(tap.oid, tap.created_at),
    "PRODUCTION_ORDER_CHANGED": _production_change_url,
    ESCALATION_TYPE: _escalation_url,
    INSTALLER_ASSIGNED: _installer_assigned_url,
    INSTALL_CHECKLIST_CHANGED: lambda tap: checklist_link(tap.oid),
    **dict.fromkeys(FACTORY_REQUEST_TYPES, lambda tap: factory_request_deep_link(tap.n_type, tap.oid)),
    **dict.fromkeys(_TRASH_TYPES, _trash_url),
    **dict.fromkeys(_REMAKE_TYPES, _remake_url),
    **dict.fromkeys(_NAVER_TRIAGE_TYPES, lambda tap: _naver_triage_url(tap.n_type, tap.facts)),
    **dict.fromkeys(_DRAFT_TYPES, _draft_url),
    **dict.fromkeys(_BELL_ONLY_TYPES, lambda tap: _bell_url(tap.notification)),
    **dict.fromkeys(_ANNOUNCEMENT_TYPES, _announcement_url),
    **dict.fromkeys(PAY_INQUIRY_TYPES, lambda tap: pay_inquiry_url(tap.n_type, tap.facts)),
}


def _rule_url(tap: _Tap) -> Optional[str]:
    """종류별 누를 곳. ``None`` 이면 부르는 쪽이 그 주문 화면 · 대시보드로 메운다."""
    if tap.n_type.startswith(FLOOR_ALARM_PREFIX):
        return production_order_href(tap.oid) if tap.oid else PRODUCTION_HOME_PATH
    if tap.n_type in _FIXED_URLS:
        return _FIXED_URLS[tap.n_type]
    if tap.n_type in _ORDER_PATHS:
        return _ORDER_PATHS[tap.n_type].format(oid=tap.oid) if tap.oid else None
    if tap.n_type in _FOCUS_URLS:
        screen, param = _FOCUS_URLS[tap.n_type]
        return f"{screen}?{param}={tap.oid}" if tap.oid else screen
    if tap.n_type in _RULES:
        return _RULES[tap.n_type](tap)
    return tap.order_url()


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
    tap = _Tap(n_type, oid, notification, order_sd, recipient, facts, phone, freelancer)
    return Target(url=_rule_url(tap) or tap.order_url() or DASHBOARD_URL)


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
