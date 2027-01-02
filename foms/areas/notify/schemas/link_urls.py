"""알림을 눌렀을 때 갈 화면 주소와 종류 묶음."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

from foms.areas.notify.schemas.brain_change_notice import BRAIN_CHANGE_REQUEST_TYPE
from foms.areas.notify.schemas.cs_draft_link import NOTIFY_DRAFT_READY
from foms.areas.notify.schemas.installer_text import (
    PAY_INQUIRY_TYPES,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_ASSIGNED as INSTALLER_ASSIGNED,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_CHECKLIST as INSTALL_CHECKLIST_CHANGED,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_DAYOFF_DECIDED as INSTALLER_DAYOFF_DECIDED,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_DONE as CONSTRUCTION_DONE,
)
from foms.areas.notify.schemas.installer_text import (
    TYPE_UNDONE as CONSTRUCTION_UNDONE,
)
from foms.areas.notify.schemas.partner_push import PARTNER_NOTIFICATION_TYPES
from foms.areas.notify.schemas.proposal_push import ERP_ACTION_PROPOSAL_TYPE
from foms.areas.notify.schemas.regional_missing import (
    NOTIFICATION_TYPE as REGIONAL_MISSING_NOTIFICATION,
)
from foms.services.brain.chat_team_ask import BRAIN_ASK_TEAM_TYPE
from foms.services.notifications.production_defect_notice import (
    NOTIFICATION_TYPE as PRODUCTION_DEFECT_ALERT,
)
from foms.services.production.floor_alarm_text import PREFIX as FLOOR_ALARM_PREFIX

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
    "URGENT_MENTION", CONSTRUCTION_UNDONE,
    "ORDER_HOLD_ON", "ORDER_HOLD_OFF", "ORDER_HOLD_CHECK",
})

# 시공 완료 · 협력사 주문 삭제 — 받는 사람에 따라 시공 완료 탭 · 휴지통 · 종 목록으로 간다.
_COMPLETION_TYPES = frozenset({CONSTRUCTION_DONE})
_TRASH_TYPES = frozenset({"PARTNER_ORDER_DELETED"})

# 관리자 공지 — 주문이 걸렸으면 그 주문 화면, 아니면 대시보드를 열면서 종 목록을 펼쳐 그 공지를 보여 준다.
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

# 시공 배정 · 휴무 결과 — 시공 첫 화면. 폰 알림에는 그날 주소를 따로 싣는다(push_payload).
_INSTALLER_TYPES = frozenset({INSTALLER_ASSIGNED, INSTALLER_DAYOFF_DECIDED, INSTALL_CHECKLIST_CHANGED})
_AS_FOCUS_TEAMS = frozenset({"SALES", "CS"})  # AS 도면 전달을 'AS 도면' 묶음으로 여는 팀 · 관리자는 도면 · 생산 · 출고 팀이 아닐 때

# 누를 곳을 아는 종류 전부(현장 알람 PRODUCTION_FLOOR_* 는 머리글자로 따로 본다).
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
    """누를 곳을 아는 종류인지(현장 알람은 머리글자로)."""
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
