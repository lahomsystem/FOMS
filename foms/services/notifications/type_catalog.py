"""알림 종류 정본 — 폰으로 울리는 종류 목록과 겹침 묶음(설계서 2026-12-17-notification-text-and-link §5).

- ``DEFAULT_P1_TYPES``: 긴급이 아니어도 폰으로 보내는 종류. ``push_sender._p1_types()`` 가 환경변수
  ``FOMS_PUSH_P1_TYPES`` 로 이 목록을 통째로 덮어쓸 수 있다(그 동작은 push_sender 에 그대로 있다).
- ``overlap_slot``: 같은 일을 두 번 알리는 알림끼리 한 사람 폰에 한 번만 울리게 하려고, 종류마다 (묶음, 순서)를 준다.
  같은 주문 · 같은 사람 · 앞뒤 2분 안에 같은 묶음의 알림이 둘 이상이면 순서가 앞선 것만 울린다.
- ``is_list_only``: 종 목록에만 남기고 폰은 울리지 않는 알림(사장님 답 2026-12-17: 도면 바로 반영).

이 파일은 글을 만들지 않는다. 글은 ``push_text``, 보내기는 ``push_sender`` 몫이다.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Tuple

from foms.services.notifications.brain_ask_push import BRAIN_ASK_TEAM_TYPE
from foms.services.notifications.cs_draft_link import NOTIFY_DRAFT_READY
from foms.services.notifications.drawing_deadline_push import NOTIFICATION_TYPE as DRAWING_DEADLINE_DUE
from foms.services.notifications.drawing_factory_request_push import (
    REJECTED_TYPE as DRAWING_FACTORY_REQUEST_REJECTED,
    REQUEST_TYPE as DRAWING_FACTORY_REQUEST,
)
from foms.services.notifications.erp_action_push import ERP_ACTION_PROPOSAL_TYPE
from foms.services.notifications.facts import PRODUCTION_CHANGE_KINDS
from foms.services.production import floor_alarm_text

# 긴급이 아니어도 push 를 발송하는 P1 종류 기본 집합. 목록에 없으면 enqueue 해도 조용히 안 나간다(등록 누락 = 무음 push 의 유일한 기전).
# 운영 WORKER 에 FOMS_PUSH_P1_TYPES 가 있으면 그 값이 이 목록을 통째로 덮으므로, 새 종류는 그 값에도 더해야 나간다.
DEFAULT_P1_TYPES = frozenset(
    {
        # 지방 주문 도면 자동 보내기 — 관리자에게 "다시 보낼까요?" · "도면을 못 보냈습니다"(설계서 2026-12-06).
        "REGIONAL_SHARE_ASK",
        "DRAWING_TRANSFERRED",
        "DRAWING_REVISION",
        # 전달 취소도 영업 휴대폰에 알린다 — 받은 도면을 그대로 들고 고객에게 가면 안 된다.
        "DRAWING_TRANSFER_CANCELLED",
        # 컨펌 전 도면 한 장 빼기(설계서 2026-12-08) — 영업이 들고 있는 도면에서 한 장이 빠졌다.
        "DRAWING_FILE_REMOVED",
        # 영업이 고객컨펌 완료를 누르면 도면팀이 최종 도면을 올려 생산으로 넘긴다(사장님 2026-12-15).
        "DRAWING_CUSTOMER_CONFIRMED",
        # 도면팀이 최종 도면을 올리고 생산으로 넘기면 영업 담당에게(2026-12-15).
        "DRAWING_HANDED_TO_PRODUCTION",
        # 시공일이 오늘~모레인데 아직 고객컨펌 단계면 도면팀에게 하루 한 번(2026-12-16).
        "DRAWING_HANDOFF_DUE",
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion) — 도면팀 부탁 · 영업에게 도착 · 도면팀에 수정 요청.
        "AS_DRAWING_REQUEST",
        "AS_DRAWING_TRANSFERRED",
        "AS_DRAWING_REVISION",
        "ERP_ORDER_CHANGED",
        # 시공일 이동은 상차 · 차량 · 팀 배정을 즉시 무효로 만든다 — 화면을 안 보고 있어도 알린다.
        "SHIPMENT_ORDER_CHANGED",
        # 제품 상차지(1 · 2공장)가 바뀜 — 시공 담당이 엉뚱한 공장에 들르지 않게. 폰은 시공일이 오늘 · 내일인 주문만 울린다.
        "SHIPMENT_LOAD_CHANGED",
        # 생산 진행 중 주문의 시공일 · 도면 변경/취소도 같은 성질이다(재작업 · 자재 낭비 직결).
        "PRODUCTION_ORDER_CHANGED",
        # 발송은 했는데 주문 등록이 안 된 마법사 초안 — 화면을 떠난 뒤라 폰으로만 닿는다.
        "DRAFT_SENT_NOT_REGISTERED",
        # 안 보낸 초안이라도 고객명 · 연락처까지 적고 떠났으면 작성자 폰에 한 번 알린다.
        "DRAFT_NOT_REGISTERED",
        # 에스컬레이션 row 는 is_urgent=False(재진입 방지)이므로 P1 로 OS push 허용.
        "URGENT_ESCALATION",
        # 앱 인증 만료는 화면을 안 보고 있어도 알려야 한다 — 만료되면 주문 수집이 조용히 전면 중단된다(NAVER-INGEST-01 §5).
        "NAVER_APP_EXPIRY",
        # 수집 뒤 고객이 취소한 건. 화면을 안 보고 있으면 취소된 집으로 생산 · 시공이 나간다.
        "NAVER_ORDER_CLAIMED",
        # 시공 배정 · 휴무 신청 결과(설계서 2026-12-17-installer-dayoff-and-notices §2) — 시공팀은 목록이 안 보여 폰이 유일한 길이다.
        # 시공팀이라도 이 두 종류는 muted_teams.PUSH_ALLOWED_FOR_MUTED_TYPES 로 상태 · 푸시가 만들어진다.
        "INSTALLER_ASSIGNED",
        "INSTALLER_DAYOFF_DECIDED",
        # 기사님이 받은 휴무를 취소했다. 바로 다음 날일 수도 있어 출고팀 폰에 간다.
        "INSTALLER_DAYOFF_CANCELED",
        # 시공 당일에 도면팀이 체크리스트를 고쳤다. 기사님은 알림 목록이 안 보여 폰으로만 안다.
        "INSTALL_CHECKLIST_CHANGED",
        # 회계팀이 시공비 문의에 답하면 그 기사님 폰에(설계서 2026-12-19-installer-pay-phone-dashboard §3.5). 문의(기사님 → 회계)는 화면 알림만이라 여기에 없다.
        # 운영에 FOMS_PUSH_P1_TYPES 가 있으면 이 목록을 통째로 덮으므로 승격 때 그 값에도 더해야 한다.
        "INSTALLER_PAY_INQUIRY_ANSWERED",
        # 기사님이 [시공 완료]를 누르면 출고 · CS · 회계 팀과 그 주문 영업 담당 폰에도(사장님 12-17 "폰 푸시도").
        "CONSTRUCTION_DONE",
        "CONSTRUCTION_UNDONE",
        # 워커 정지. 이 알림만은 rq 를 거치지 않고 감시자(SIDEFX)가 직접 발송한다(2026-09-08 사고).
        "WORKER_STALLED",
        # 복구도 push 한다. 멎음 push 와 같은 tag 라 OS 알림이 쌓이지 않고 교체되며 renotify=False 라 소리 없이 배너만 바뀐다.
        "WORKER_RECOVERED",
        # 새 코드에 오류가 이어져 저절로 옛 코드로 돌아갔다. 관리자가 화면을 안 보고 있어도 알아야 까닭을 고친다.
        "AREA_RETURNED",
        # 오늘(KST) 실측이 새로 들어온 주문. 영업이 화면을 안 보고 있어도 당일 안에 알아야 한다.
        "MEASURE_SAME_DAY_ADDED",
        # AI 상담 초안이 떴다(플랜 C10-5) — 구독한 상담 직원에게만 만든다(cs_agent.staff_alert).
        NOTIFY_DRAFT_READY,
        # 협력사 명세서 발행 대기(출고 전날 9시, 주문마다 한 번) — 입금 기한(출고 전날 16:00) 전에 발행해야 한다.
        "PARTNER_STATEMENT_DUE",
        # 프리랜서 영업 차감이 생기거나 취소됨(FCOMM-01 §7 · D17) — 프리랜서는 회사 화면을 늘 보지 않는다.
        "SALES_COMMISSION_DEDUCTION",
        # 프리랜서가 주문 담당으로 새로 들어감(FCOMM-01 §5 · §7) — 당일 추가 주문도 바로 알아야 한다(§6.1-2).
        "SALES_ORDER_ASSIGNED",
        # 협력사나 프리랜서가 보류하거나 풀었다. 그 단계를 맡은 팀이 일을 멈추거나 다시 이어야 한다.
        "ORDER_HOLD_ON",
        "ORDER_HOLD_OFF",
        # 보류를 다시 확인하기로 한 날 아침 9시에 확인 담당에게 한 번 간다.
        "ORDER_HOLD_CHECK",
        # AI 할 일 제안 승인 대기(접목판 3.14 · D210) — 알림 줄은 FOMS_GRAFT_PUSH 가 켜졌을 때만 생긴다.
        ERP_ACTION_PROPOSAL_TYPE,
        # 물어보기 [○○팀에 묻기](D233) — 그 팀 직원 폰에도 알린다(사용자 결정 D240). 질문 글은 싣지 않는다.
        BRAIN_ASK_TEAM_TYPE,
        # 도면 마감 알림(설계서 2026-11-22-production-drawing-arrival-upgrade §9-5) — 일하는 날 아침 하루 한 번, 걸린 주문을 사람마다 한 줄로 모은다.
        DRAWING_DEADLINE_DUE,
        # 공장 도면 수정 요청(설계서 2026-11-25 §6) — 영업 수정 요청(DRAWING_REVISION)과 똑같이 도면팀 전원 + 관리자 폰에.
        DRAWING_FACTORY_REQUEST,
        # 도면팀 [요청 반려] — 요청한 사람(반장 · 파트 담당) 폰에.
        DRAWING_FACTORY_REQUEST_REJECTED,
        # 생산 불량 — 그 주문 영업 담당 · 관리자 폰에(설계서 2026-12-01 불량 모아 보기 §5, 사장님 답 133). 줄은 스위치
        # FOMS_PRODUCTION_DEFECT_NOTIFY 가 켜졌을 때만 생긴다.
        "PRODUCTION_DEFECT_ALERT",
        # 하우드 상담 새 글 — CS팀 · 관리자 폰에(사장님 답 2026-12-14 "알림 종 + 앱 푸시").
        "HAUD_CONSULT_MESSAGE",
    }
)

#: 폰 글을 만드는 종류가 아닌데 글이 따로 있는 긴급 종류(목록에는 없고 긴급 표시로 나간다).
URGENT_CALL_TYPE = "URGENT_MENTION"
#: 시공일이 바뀌면 도면팀 화면에 뜨는 파란 전체 화면 알림. 화면에만 띄우고 폰은 울리지 않는다.
DRAWING_DATE_CHANGED = "DRAWING_DATE_CHANGED"

DRAWING_GROUP = "drawing"
DATE_GROUP = "date"

# 묶음 안 순서(작을수록 앞선다 — 같은 묶음에서 앞선 것이 있으면 뒤선 것은 울리지 않는다).
_SLOTS = {
    "REGIONAL_SHARE_ASK": (DRAWING_GROUP, 1),
    "DRAWING_TRANSFERRED": (DRAWING_GROUP, 2),
    "SHIPMENT_ORDER_CHANGED": (DATE_GROUP, 1),
}
_FLOOR_SLOTS = {
    floor_alarm_text.STOP_DRAWING: (DRAWING_GROUP, 0),
    floor_alarm_text.STOP_REVISING: (DRAWING_GROUP, 0),
    floor_alarm_text.STOP_DATE: (DATE_GROUP, 0),
}
_PRODUCTION_SLOTS = {
    "drawing_hotfix": (DRAWING_GROUP, 3),
    "drawing_resent": (DRAWING_GROUP, 3),
    "drawing_revision_requested": (DRAWING_GROUP, 3),
    "construction_date": (DATE_GROUP, 2),
}

#: 생산 변경 알림 제목 앞머리 "[생산] <종류> — " 의 종류 글 → 사실 칸 kind (production_change._title_prefix 와 같은 글).
#: "도면 변경"은 다시 옴인지 수정 요청인지 제목만으로 알 수 없어 "도면 다시 옴"(drawing_resent)으로 둔다.
_PRODUCTION_LABEL_KINDS = {
    "도면 바뀜": "drawing_hotfix",
    "시공일 변경": "construction_date",
    "도면 변경": "drawing_resent",
    "품목 취소": "item_cancelled",
    "주문 취소": "order_cancelled",
}
_PRODUCTION_HEAD = "[생산] "
_PRODUCTION_SEP = " — "

#: 도면 전달 알림 제목 — 도면팀이 고쳐서 바로 반영하면 이 제목이다(erp_orders_drawing).
HOTFIX_TRANSFER_TITLE = "도면 바로 반영됨"
#: 종 목록 제목이 ``도면 바로 반영 — 고객이름`` 꼴로 바뀌어도 알아보는 앞머리(옛 제목도 이 앞머리로 시작한다).
HOTFIX_TITLE_HEAD = "도면 바로 반영"


def normalize_type(ntype: Any) -> str:
    """알림 종류를 대문자 · 공백 없는 글로."""
    return (str(ntype or "")).strip().upper()


def production_change_kind(title: Any, facts: Optional[Mapping[str, Any]]) -> Optional[str]:
    """생산 변경 알림의 kind. 사실 칸이 있으면 그것, 없으면 제목 앞머리 ``[생산] <종류> — ``, 둘 다 못 읽으면 None."""
    kind = (facts or {}).get("kind")
    if kind in PRODUCTION_CHANGE_KINDS:
        return kind
    text = str(title or "")
    if not text.startswith(_PRODUCTION_HEAD):
        return None
    label = text[len(_PRODUCTION_HEAD):].split(_PRODUCTION_SEP, 1)[0].strip()
    return _PRODUCTION_LABEL_KINDS.get(label)


def is_list_only(ntype: Any, title: Any, facts: Optional[Mapping[str, Any]]) -> bool:
    """폰은 울리지 않는 알림 — 도면 바로 반영(영업 · CS 가 받는 도면 전달 알림)과 도면팀 시공일 변경."""
    if normalize_type(ntype) == DRAWING_DATE_CHANGED:
        return True
    if normalize_type(ntype) != "DRAWING_TRANSFERRED":
        return False
    return (facts or {}).get("kind") == "drawing_hotfix" or str(title or "").strip().startswith(HOTFIX_TITLE_HEAD)


def overlap_slot(ntype: Any, title: Any, facts: Optional[Mapping[str, Any]]) -> Optional[Tuple[str, int]]:
    """겹침 묶음과 묶음 안 순서 ``(묶음, 순서)``. 묶음이 없는 종류는 None."""
    nt = normalize_type(ntype)
    if nt in _SLOTS:
        return _SLOTS[nt]
    if nt in _FLOOR_SLOTS:
        return _FLOOR_SLOTS[nt]
    if nt == "PRODUCTION_ORDER_CHANGED":
        return _PRODUCTION_SLOTS.get(production_change_kind(title, facts) or "")
    return None


def tag_group(ntype: Any, title: Any, facts: Optional[Mapping[str, Any]]) -> str:
    """잠금 화면에서 한 줄로 접는 꼬리표 뒷부분. 생산 변경은 한 줄(시공일 + 도면을 이어 붙이려고), 묶음이 없으면 종류 이름."""
    nt = normalize_type(ntype)
    if nt == "PRODUCTION_ORDER_CHANGED":
        return "production"
    slot = overlap_slot(nt, title, facts)
    return slot[0] if slot else nt.lower()


#: 이 종류는 같은 꼬리표의 앞 배너를 바꿀 때 다시 울린다 — 할 일이 있는 것(지방 도면 묻기 · 수정 요청 · 취소)과 도면 바로 반영.
_RENOTIFY_TYPES = frozenset(
    {"REGIONAL_SHARE_ASK", "DRAWING_REVISION", "DRAWING_TRANSFER_CANCELLED"}
)
_RENOTIFY_PRODUCTION_KINDS = frozenset({"drawing_hotfix", "drawing_revision_requested", "item_cancelled", "order_cancelled"})


def renotify_again(ntype: Any, title: Any, facts: Optional[Mapping[str, Any]]) -> bool:
    """같은 꼬리표 배너를 바꿀 때 소리 · 진동을 다시 낼 종류인가."""
    nt = normalize_type(ntype)
    if nt in _RENOTIFY_TYPES:
        return True
    if nt == "DRAWING_TRANSFERRED":
        return is_list_only(nt, title, facts)
    if nt == "PRODUCTION_ORDER_CHANGED":
        return production_change_kind(title, facts) in _RENOTIFY_PRODUCTION_KINDS
    return False
