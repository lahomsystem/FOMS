"""ERP 알림 Web Push 발송 서비스 (Phase 3C).

RQ worker 에서 실행되는 순수 발송 함수와, 알림 생성 트랜잭션 커밋 이후 push job 을
enqueue 하는 헬퍼를 제공한다. 설계 원칙:

- job payload 에는 ``notification_id`` 만 싣는다. endpoint/p256dh/auth 같은 구독 비밀은
  worker 가 DB 에서 재조회하며, 절대 payload·로그·이벤트에 원문을 남기지 않는다(sha256 hex 만).
- 주문에 걸린 알림은 배너에 **고객 이름**(최대 20자)과 주문번호를 싣는다 — 일반 문구만으로는
  영업이 어느 주문 이야기인지 알 수 없었다(사용자 결정 2026-09-30, 잠금화면 노출 감수,
  DECISIONS.md). 고객 이름은 워커가 알림 1건당 주문을 한 번 읽어 얻는다. 알림 row 의
  title/message(현장 주소·사유·메모가 들어 있다)는 여전히 읽지 않는다. 주문이 없거나 이름을
  못 찾으면 예전 일반 문구로 보낸다. deep_link 는 same-origin ``/erp/...`` 경로만 담는다.
- severity 게이트: 긴급(is_urgent)=P0 항상 발송, 지정된 P1 유형만 발송, 그 외 P2 는 no-op.
- ``pywebpush`` 는 lazy import(함수 내부) 한다 — 미설치 환경에서 app import 가 죽지 않게 한다.
"""

from __future__ import annotations

import datetime as _dt

from foms.services.datetime_kst import format_datetime_kst, get_today_kst, now_utc_naive
from foms.services.notifications.brain_ask_push import (
    BRAIN_ASK_TEAM_TYPE,
    brain_ask_deep_link,
    brain_ask_push_text,
    brain_ask_tag,
    is_brain_ask_notification_type,
)
from foms.services.notifications.cs_draft_link import NOTIFY_DRAFT_READY, cs_draft_chat, cs_send_link
from foms.services.notifications.drawing_deadline_push import (
    NOTIFICATION_TYPE as DRAWING_DEADLINE_DUE,
    drawing_deadline_deep_link,
    drawing_deadline_push_text,
)
from foms.services.notifications.drawing_factory_request_push import (
    REJECTED_TYPE as DRAWING_FACTORY_REQUEST_REJECTED,
    REQUEST_TYPE as DRAWING_FACTORY_REQUEST,
    factory_request_deep_link,
    factory_request_push_text,
    is_factory_request_type,
)
from foms.services.notifications.erp_action_push import (
    ERP_ACTION_PROPOSAL_TYPE,
    erp_action_deep_link,
    erp_action_push_text,
    erp_action_tag,
    is_erp_action_notification_type,
)
from foms.services.notifications.installer_notice_text import (
    PUSH_TYPES as INSTALLER_PUSH_TYPES,
    TYPE_ASSIGNED as INSTALLER_ASSIGNED,
    assigned_day,
    push_parts as installer_push_parts,
)
from foms.services.notifications.measure_same_day_payload import measure_same_day_link
from foms.services.notifications.muted_teams import muted_user_ids, push_exempt
from foms.services.notifications.notice_push import (
    is_notice_notification_type,
    notice_deep_link,
    notice_push_text,
)
from foms.services.notifications.partner_push import (
    is_partner_notification_type,
    partner_deep_link,
    partner_push_text,
)
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.production.nav_target import PRODUCTION_CHANGES_HREF, PRODUCTION_DEFECTS_HREF
import hashlib
import json
import logging
import os
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sqlalchemy import func

from db import db_session, get_db
from models import (
    Notification,
    NotificationDeliveryStatus,
    NotificationEvent,
    NotificationEventType,
    NotificationPushSubscription,
    NotificationUserState,
    Order,
    User,
)

logger = logging.getLogger(__name__)

# RQ enqueue 시 사용하는 canonical task 경로 접두어(queue.py 와 동일 규약).
_TASK_PATH_PREFIX = "foms.services.jobs.tasks"
_PUSH_TASK = f"{_TASK_PATH_PREFIX}.send_push_for_notification_task"

_TRUTHY = frozenset({"1", "true", "yes", "on"})

#: push 서비스에 맡기는 보관 시간(초). pywebpush 2.0.0 ``webpush(ttl=0)`` 기본값은
#: "지금 기기에 못 닿으면 버려라" 라서, 휴대폰이 꺼져 있거나 잠깐 망이 끊긴 사이의
#: 알림이 전부 사라졌다(2026-09-23 설치 소스로 확인). 하루면 다음 날 아침까지 닿는다.
PUSH_TTL_SECONDS = 86400

#: push 서비스 HTTP 호출 상한(초). pywebpush 2.0.0 ``webpush(timeout=None)`` 기본값은 무한
#: 대기라, push 서비스 하나가 응답을 안 주면 그 발송을 도는 루프(SIDEFX 전달·하트비트)가
#: 통째로 멈춘다. 정상 응답은 p99 2초 안이다(2026-10-01 운영 30일 웹푸시 잡 실측).
PUSH_HTTP_TIMEOUT_SECONDS = 10

#: 긴급(is_urgent)이 아니어도 push 서비스에 ``Urgency: high`` 로 보내는 유형.
#: 절전 중인 안드로이드는 normal 을 몇 분~몇 시간 미룬다 — 당일 실측 긴급 추가는
#: 몇 시간 뒤에 닿으면 의미가 없다. 도면 도착·수정 요청·전달 취소도 같다 — normal 로
#: 보낸 도면 배너는 같은 안드로이드 폰에 뜨지 않았고 high 인 당일 실측만 떴다(2026-09-30
#: 운영 시험, 두 유형 모두 FCM 이 받아 감).
_HIGH_URGENCY_TYPES = frozenset(
    {
        # AI 상담 초안이 떴다 — 손님 글 뒤 90초 안 발송이 목표라(설계서 17.3) 절전 폰이 미루면 뜻이 없다.
        NOTIFY_DRAFT_READY,
        "MEASURE_SAME_DAY_ADDED",
        "DRAWING_TRANSFERRED",
        "DRAWING_REVISION",
        "DRAWING_TRANSFER_CANCELLED",
        # 완료 주문 AS 도면 — 원래 도면과 같은 성질(부탁 · 도착 · 수정 요청).
        "AS_DRAWING_REQUEST",
        "AS_DRAWING_TRANSFERRED",
        "AS_DRAWING_REVISION",
        # 도면 마감 날 아침 · 저녁(설계서 2026-11-22-production-drawing-arrival-upgrade §9) — 그날 안에 닿아야 뜻이 있다.
        DRAWING_DEADLINE_DUE,
        # 공장 도면 수정 요청(설계서 2026-11-25 §6 — 사장님 "영업 수정 요청과 똑같이") — DRAWING_REVISION 과 같은 무리.
        DRAWING_FACTORY_REQUEST,
        # 생산 불량(설계서 2026-12-01 불량 모아 보기 §5-3) — 절전 폰이 미루면 그날 시공 이야기가 늦는다(공장 도면 수정 요청과 같은 까닭).
        # 글은 production_defect_notice.NOTIFICATION_TYPE 과 같다(그 파일이 이 파일을 부르므로 import 하지 않는다 — 시험이 맞춰 본다).
        "PRODUCTION_DEFECT_ALERT",
        # 하우드 상담 새 글 — 지방 하우드 주문 고객 글(사장님 답 2026-12-14). 상담 초안처럼 늦게 닿으면 뜻이 없다.
        # 글은 haud_consult_alert.NOTIFICATION_TYPE 과 같다(그 파일이 이 파일을 부르므로 import 하지 않는다 — 시험이 맞춰 본다).
        "HAUD_CONSULT_MESSAGE",
    }
)

# 비긴급 알림 중 push 를 발송하는 P1 유형 기본 집합(env 로 override 가능).
_DEFAULT_P1_TYPES = frozenset(
    {
        # 지방 주문 도면 자동 보내기 — 관리자에게 "다시 보낼까요?" · "도면을 못 보냈습니다"(설계서 2026-12-06).
        "REGIONAL_SHARE_ASK",
        "DRAWING_TRANSFERRED",
        "DRAWING_REVISION",
        # 전달 취소도 영업 휴대폰에 알린다 — 받은 도면을 그대로 들고 고객에게 가면 안 된다.
        "DRAWING_TRANSFER_CANCELLED",
        # 컨펌 전 도면 한 장 빼기(설계서 2026-12-08) — 영업이 들고 있는 도면에서 한 장이 빠졌다. 사유는 알림 목록에서 본다.
        "DRAWING_FILE_REMOVED",
        # 영업이 고객컨펌 완료를 누르면 도면팀이 최종 도면을 올려 생산으로 넘긴다(사장님 2026-12-15).
        # 글은 drawing_customer_confirmed.NOTIFICATION_TYPE 과 같다(그 파일이 이 파일을 부르므로 import 하지 않는다).
        "DRAWING_CUSTOMER_CONFIRMED",
        # 도면팀이 최종 도면을 올리고 생산으로 넘기면 영업 담당에게(2026-12-15). 글은 drawing_handed_to_production.NOTIFICATION_TYPE.
        "DRAWING_HANDED_TO_PRODUCTION",
        # 시공일이 오늘~모레인데 아직 고객컨펌 단계면 도면팀에게 하루 한 번(2026-12-16). 글은 drawing_handoff_due.NOTIFICATION_TYPE.
        "DRAWING_HANDOFF_DUE",
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion) — 도면팀 부탁 · 영업에게 도착 ·
        # 도면팀에 수정 요청. 접수(CS 팀 전체)와 확인은 유형 AS_DRAWING 이라 벨만 간다.
        "AS_DRAWING_REQUEST",
        "AS_DRAWING_TRANSFERRED",
        "AS_DRAWING_REVISION",
        "QUEST_ASSIGNED",
        "ERP_ORDER_CHANGED",
        # 시공일 이동은 상차·차량·팀 배정을 즉시 무효로 만든다 — 화면을 안 보고 있어도 알린다.
        # (미등록이면 enqueue 해도 조용히 no-op 된다 — 등록 누락 = 무음 push 의 유일한 기전.)
        "SHIPMENT_ORDER_CHANGED",
        # 제품 상차지(1 · 2공장)가 바뀜 — 시공 담당이 엉뚱한 공장에 들르지 않게(글은 shipment_load_change.NOTIFICATION_TYPE 과 같다).
        # 폰은 시공일이 오늘 · 내일인 주문만 울린다(알림을 만드는 쪽이 enqueue 를 가른다). 빠지면 enqueue 해도 조용히 안 나간다.
        "SHIPMENT_LOAD_CHANGED",
        # 생산 진행 중 주문의 시공일·도면 변경/취소도 같은 성질이다(재작업·자재 낭비 직결).
        "PRODUCTION_ORDER_CHANGED",
        # 발송은 했는데 주문 등록이 안 된 마법사 초안 — 화면을 떠난 뒤라 폰으로만 닿는다.
        "DRAFT_SENT_NOT_REGISTERED",
        # 안 보낸 초안이라도 고객명·연락처까지 적고 떠났으면 작성자 폰에 한 번 알린다.
        "DRAFT_NOT_REGISTERED",
        # 에스컬레이션 row 는 is_urgent=False(재진입 방지)이므로 P1 로 OS push 허용.
        "URGENT_ESCALATION",
        # 앱 인증 만료는 화면을 안 보고 있어도 알려야 한다 — 만료되면 주문 수집이
        # 조용히 전면 중단되고 우리 화면엔 아무 에러도 안 뜬다(NAVER-INGEST-01 §5).
        "NAVER_APP_EXPIRY",
        # 수집 뒤 고객이 취소한 건. 화면을 안 보고 있으면 취소된 집으로 생산·시공이 나간다.
        "NAVER_ORDER_CLAIMED",
        # 시공 배정 · 휴무 신청 결과(설계서 2026-12-17 §2, 사장님 답 "배정 알림만 푸시로") — 시공팀은 목록이 안 보여 폰이 유일한 길이다.
        # 시공팀이라도 이 두 종류는 muted_teams.PUSH_ALLOWED_FOR_MUTED_TYPES 로 상태 · 푸시가 만들어진다.
        "INSTALLER_ASSIGNED",
        "INSTALLER_DAYOFF_DECIDED",
        # 기사님이 [시공 완료]를 누르면 출고 · CS · 회계 팀과 그 주문 영업 담당 폰에도(사장님 12-17 "폰 푸시도").
        # 시공팀은 이 종류가 꺼진 팀이라 받지 않는다(muted_teams).
        "CONSTRUCTION_DONE",
        # 워커 정지. 이 알림만은 **rq 를 거치지 않고** 감시자(SIDEFX)가 직접 발송한다 —
        # 큐가 죽었다는 사실을 큐에 넣어 알릴 수는 없다(2026-09-08 사고).
        "WORKER_STALLED",
        # 복구도 push 한다. 멎음 push 와 같은 tag 라 OS 알림이 쌓이지 않고 **교체**되며,
        # 이 유형만 renotify=False 라 소리 없이 배너만 바뀐다. 복구를 화면에만 남기면
        # 잠금화면에 "멈췄습니다" 배너가 거짓인 채로 남는다.
        "WORKER_RECOVERED",
        # 오늘(KST) 실측이 새로 들어온 주문. 영업이 화면을 안 보고 있어도 당일 안에
        # 알아야 한다 — 미등록이면 enqueue 해도 조용히 안 나간다.
        "MEASURE_SAME_DAY_ADDED",
        # AI 상담 초안이 떴다(플랜 C10-5) — 구독한 상담 직원에게만 만든다(cs_agent.staff_alert).
        NOTIFY_DRAFT_READY,
        # 협력사 명세서 발행 대기(출고 전날 9시, 주문마다 한 번) — 입금 기한(출고 전날 16:00) 전에 발행해야 한다.
        "PARTNER_STATEMENT_DUE",
        # 프리랜서 영업 차감이 생기거나 취소됨(FCOMM-01 §7 · D17) — 프리랜서는 회사 화면을 늘 보지 않는다.
        "SALES_COMMISSION_DEDUCTION",
        # 프리랜서가 주문 담당으로 새로 들어감(FCOMM-01 §5 · §7) — 당일 추가 주문도 바로 알아야 한다(§6.1-2).
        "SALES_ORDER_ASSIGNED",
        # AI 할 일 제안 승인 대기(접목판 3.14 · D210) — 알림 줄은 FOMS_GRAFT_PUSH 가 켜졌을 때만 생긴다(erp_actions.notify).
        ERP_ACTION_PROPOSAL_TYPE,
        # 물어보기 [○○팀에 묻기](D233) — 그 팀 직원 폰에도 알린다(사용자 결정 D240). 질문 글은 싣지 않는다.
        BRAIN_ASK_TEAM_TYPE,
        # 도면 마감 알림(설계서 2026-11-22-production-drawing-arrival-upgrade §9-5) — 벨 + 폰. 도면 담당 · 영업 쪽이
        # 마감 날 아침 · 저녁, 마감이 지나면 일하는 날 아침마다 받는다.
        DRAWING_DEADLINE_DUE,
        # 공장 도면 수정 요청(설계서 2026-11-25 §6) — 영업 수정 요청(DRAWING_REVISION)과 똑같이 도면팀 전원 + 관리자 폰에.
        DRAWING_FACTORY_REQUEST,
        # 도면팀 [요청 반려] — 요청한 사람(반장 · 파트 담당) 폰에(종 + 폰, 설계서 2026-11-25 §6).
        DRAWING_FACTORY_REQUEST_REJECTED,
        # 생산 불량 — 그 주문 영업 담당 · 관리자 폰에(설계서 2026-12-01 불량 모아 보기 §5, 사장님 답 133). 줄은 스위치
        # FOMS_PRODUCTION_DEFECT_NOTIFY 가 켜졌을 때만 생긴다. 운영 WORKER 에 FOMS_PUSH_P1_TYPES 가 있으면 그 값에도 더해야 나간다.
        "PRODUCTION_DEFECT_ALERT",
        # 하우드 상담 새 글 — CS팀 · 관리자 폰에(사장님 답 2026-12-14 "알림 종 + 앱 푸시"). 운영 WORKER 에 FOMS_PUSH_P1_TYPES 가 있으면 그 값에도 더해야 나간다.
        "HAUD_CONSULT_MESSAGE",
    }
)

#: rq 로 꺼낸 push job 이 이보다 오래된 알림이면 보내지 않는다. worker 가 0대여도 enqueue
#: 하므로, worker 가 오래 멈췄다 돌아오면 밀린 배너가 한꺼번에 잠금화면에 쏟아질 수 있다.
#: SIDEFX outbox 경로(notification_push_delivery.STALE_AFTER)와 같은 30분.
QUEUED_PUSH_STALE_AFTER = _dt.timedelta(minutes=30)

#: 배너에 싣는 고객 이름 최대 글자 수(넘으면 잘라 "…" 를 붙인다).
_CUSTOMER_NAME_MAX = 20

#: 워커 건강(멎음·복구) push 를 한 자리에 접는 OS 알림 tag. 두 유형이 같은 문자열을 쓰는
#: 것이 핵심이다 — id 를 붙이면 알림이 20건 쌓이던 2026-09-08 사건이 그대로 돌아온다.
_WORKER_HEALTH_TAG = "foms-worker-health"

#: 감시자가 만드는 두 유형(worker_watchdog 의 상수와 같은 문자열).
_WORKER_HEALTH_TYPES = ("WORKER_STALLED", "WORKER_RECOVERED")

# 이미 더 진행된 상태이면 last_delivery_status 를 push 결과로 덮어쓰지 않는다.
_TERMINAL_STATUSES = frozenset(
    {
        NotificationDeliveryStatus.OPENED,
        NotificationDeliveryStatus.ACK,
        NotificationDeliveryStatus.RESOLVED,
    }
)


# ---------------------------------------------------------------------------
# env / helpers
# ---------------------------------------------------------------------------

def _web_push_enabled() -> bool:
    """``FOMS_WEB_PUSH_ENABLED`` env 가 truthy 인지 반환(기본 off)."""
    return (os.environ.get("FOMS_WEB_PUSH_ENABLED", "") or "").strip().lower() in _TRUTHY


def _vapid_private_key() -> str:
    """VAPID 개인키 문자열(미설정 시 빈 문자열)."""
    return (os.environ.get("VAPID_PRIVATE_KEY", "") or "").strip()


def _vapid_claims_sub() -> str:
    """VAPID ``sub`` 클레임(mailto). 미설정 시 운영 기본 주소."""
    return (
        os.environ.get("VAPID_CLAIMS_SUB", "") or ""
    ).strip() or "mailto:lahomsystem@gmail.com"


def _p1_types() -> frozenset:
    """push 대상 P1 유형 집합. env ``FOMS_PUSH_P1_TYPES``(콤마구분)로 override."""
    raw = (os.environ.get("FOMS_PUSH_P1_TYPES", "") or "").strip()
    if not raw:
        return _DEFAULT_P1_TYPES
    return frozenset({t.strip().upper() for t in raw.split(",") if t.strip()})


def _endpoint_hash(endpoint: str) -> str:
    """push endpoint 원문의 sha256 hex(로그/이벤트용, 원문 유출 방지)."""
    return hashlib.sha256((endpoint or "").encode("utf-8")).hexdigest()


def _now() -> _dt.datetime:
    """현재 시각(naive UTC — 모델 기본값 now_utc_naive 와 동일 규약)."""
    return now_utc_naive()


def _import_pywebpush() -> Tuple[Any, Any]:
    """``(webpush, WebPushException)`` 반환. 미설치면 ImportError 를 그대로 전파."""
    from pywebpush import WebPushException, webpush  # lazy import

    return webpush, WebPushException


def _should_push(notif: Notification) -> bool:
    """severity 게이트: 긴급이거나 지정 P1 유형이면 True(그 외 P2 no-op)."""
    if bool(notif.is_urgent):
        return True
    ntype = (notif.notification_type or "").strip().upper()
    # 협력사 알림은 협력사에게 닿는 유일한 길이라 env 로 P1 집합을 바꿔도 늘 보낸다(PARTNER-FOMS 6).
    # 공지도 같다 — 모든 공지를 폰으로 보낸다는 사용자 결정(2026-11-02, 공지 설계서 §7).
    return (
        ntype in _p1_types()
        or is_partner_notification_type(ntype)
        or is_notice_notification_type(ntype)
    )


def _urgency(notif: Notification) -> str:
    """push 서비스용 ``Urgency`` 헤더 값. 긴급이거나 지정 유형이면 "high", 아니면 "normal"."""
    if bool(notif.is_urgent):
        return "high"
    ntype = (notif.notification_type or "").strip().upper()
    return "high" if ntype in _HIGH_URGENCY_TYPES else "normal"


#: 하우드 상담 새 글 알림 글 첫머리 "주문 <번호> " (haud_consult_alert 가 이렇게 쓴다).
_HAUD_ORDER_HEAD = re.compile(r"^주문 (\d+) ")


def _deep_link(notif: Notification) -> str:
    """same-origin deep link. 도면 주문변경/수정요청은 워크벤치, 그 외 주문은 상세."""
    if is_erp_action_notification_type(notif.notification_type):
        # AI 할 일 제안 — 주문이 걸려 있어도 주문 화면이 아니라 승인 대기의 그 제안(/brain?tab=inbox&proposal=<번호>).
        return erp_action_deep_link(notif.message)
    if is_brain_ask_notification_type(notif.notification_type):
        # 물어보기 [팀에 묻기] — 물어보기 화면의 그 질문(/brain/ask?question=<번호>).
        return brain_ask_deep_link(notif.message)
    if notif.order_id:
        ntype = (notif.notification_type or "").strip().upper()
        oid = int(notif.order_id)
        if is_partner_notification_type(ntype):
            return partner_deep_link(oid)
        if ntype == "ERP_ORDER_CHANGED":
            return f"/erp/drawing-workbench/{oid}?tab=timeline"
        if ntype == "REGIONAL_SHARE_ASK":
            # 관리자가 보낼지 정하는 곳 — 지방 주문 대시보드의 그 주문(주문번호 = 주문 id).
            return f"/regional_dashboard?search_query={oid}"
        if ntype in ("DRAWING_TRANSFERRED", "DRAWING_REVISION"):
            tab = "timeline" if ntype == "DRAWING_TRANSFERRED" else "requests"
            return f"/erp/drawing-workbench/{oid}?tab={tab}"
        if ntype in ("DRAWING_CUSTOMER_CONFIRMED", "DRAWING_HANDOFF_DUE"):
            # 도면팀이 최종 도면을 올리고 생산으로 넘기는 곳 — 도면 작업실 그 주문.
            return f"/erp/drawing-workbench/{oid}"
        if ntype in ("AS_DRAWING_REQUEST", "AS_DRAWING_REVISION"):
            # 도면팀이 일하는 곳 — 실행판 맨 위 AS 도면 카드.
            return f"/erp/drawing-workbench/{oid}"
        if is_factory_request_type(ntype):
            # 공장 요청 = 도면 작업실 그 주문 요청사항 칸, 반려 = 생산 첫 화면 '바뀐 것'(설계서 2026-11-25 §6).
            return factory_request_deep_link(ntype, oid)
        if ntype == DRAWING_DEADLINE_DUE:
            # 도면 마감 — 도면 작업실 그 주문(그리기 · 고치기 · 담당 정하기 · 고객컨펌 완료를 거기서 한다, §9-5).
            return drawing_deadline_deep_link(oid)
        if ntype == "SHIPMENT_ORDER_CHANGED":
            # 날짜는 붙이지 않는다 — Notification 모델에 날짜 컬럼이 없다. 대시보드는 오늘로 열리며, 정확한 날짜 링크는 벨 목록 API
            # (`_resolve_notification_deep_link`)가 주문 현재 시공일에서 파생해 준다.
            return "/erp/shipment"
        if ntype == "SHIPMENT_LOAD_CHANGED":
            # 상차 순서를 보는 곳 = 출고 탭(오늘로 열린다).
            return "/erp/shipment"
        if ntype == "PRODUCTION_ORDER_CHANGED":
            # 생산 첫 화면의 '바뀐 것' 탭이 이 알림의 작업 화면이다(주문 상세가 아니라, 설계서
            # 2026-11-21-production-pc-viewer §9-6). 받는 팀(CS · 영업 · 생산)은 모두 첫 화면을 본다 — 프리랜서는 팀 알림을 안 받는다.
            return PRODUCTION_CHANGES_HREF
        if ntype == "PRODUCTION_DEFECT_ALERT":
            # 생산 불량 — 생산 첫 화면 '불량' 탭(설계서 2026-12-01 불량 모아 보기 §5-3). 받는 사람(영업 담당 · 관리자)은 모두 첫 화면을 본다.
            return PRODUCTION_DEFECTS_HREF
        if ntype == "MEASURE_SAME_DAY_ADDED":
            # 실측 기사의 작업 화면은 오늘 실측 목록이다 — 그 줄로 스크롤해 카드 시트를 연다.
            return measure_same_day_link(oid, notif.created_at)
        if ntype == "SALES_COMMISSION_DEDUCTION":
            # 프리랜서는 주문 상세가 아니라 내 수수료 화면에서 차감을 본다(FCOMM-01 §2.2-3).
            return f"/erp/my-commission?order={oid}"
        if ntype == "SALES_ORDER_ASSIGNED":
            # 프리랜서는 휴대폰이 주 화면이다 — 모바일 주문 상세로 연다(FCOMM-01 §6.3 허용 화면).
            return f"/erp/orders/{oid}/mobile"
        return f"/erp/orders/{oid}"
    if (notif.notification_type or "").strip().upper() == NOTIFY_DRAFT_READY:
        return cs_send_link(notif.message) or "/erp"
    if (notif.notification_type or "").strip().upper() == "HAUD_CONSULT_MESSAGE":
        # 하우드 상담 새 글 — 채널톡 주소는 서비스 워커가 막는다(같은 사이트 /erp/ 만). 알림 글 첫머리 "주문 N" 의 주문 상세로 연다.
        match = _HAUD_ORDER_HEAD.match(notif.message or "")
        return f"/erp/orders/{int(match.group(1))}" if match else "/erp"
    return "/erp"


def _generic_title(urgent: bool, ntype: str) -> str:
    """유형별 일반 제목(주문·고객 이름을 모를 때 쓰는 문구)."""
    if urgent:
        return "긴급 알림"
    if ntype == "ERP_ORDER_CHANGED":
        return "도면·주문 변경"
    if ntype in ("DRAWING_TRANSFERRED", "DRAWING_REVISION"):
        return "도면 알림"
    if ntype == "DRAWING_TRANSFER_CANCELLED":
        return "도면 전달 취소"
    if ntype == "DRAWING_FILE_REMOVED":
        return "도면 한 장 빠짐"
    if ntype == "DRAWING_CUSTOMER_CONFIRMED":
        return "고객컨펌 완료"
    if ntype == "DRAWING_HANDED_TO_PRODUCTION":
        return "생산으로 넘어감"
    if ntype == "DRAWING_HANDOFF_DUE":
        return "아직 생산으로 안 넘김"
    if ntype in ("AS_DRAWING_REQUEST", "AS_DRAWING_TRANSFERRED", "AS_DRAWING_REVISION"):
        return "AS 도면 알림"
    if ntype == DRAWING_DEADLINE_DUE:
        return "도면 마감 알림"
    if ntype == "SHIPMENT_ORDER_CHANGED":
        return "출고 일정 변경"
    if ntype == "SHIPMENT_LOAD_CHANGED":
        return "상차지 변경"
    if ntype == "PRODUCTION_ORDER_CHANGED":
        # 시공일/도면/취소 세 종류를 묶는 제목 — 사유는 넣지 않는다(고객 이름은 뒤에 붙는다).
        return "생산 주문 변경"
    if ntype == "PRODUCTION_DEFECT_ALERT":
        # 사유 · 메모는 넣지 않는다(잠금 화면 — 설계서 2026-12-01 불량 모아 보기 §5-3). 고객 이름은 뒤에 붙는다.
        return "생산 불량"
    if ntype == "HAUD_CONSULT_MESSAGE":
        return "하우드 상담 새 글"
    if ntype == "QUEST_ASSIGNED":
        return "업무 배정 알림"
    if ntype == "URGENT_ESCALATION":
        return "에스컬레이션"
    if ntype == "MEASURE_SAME_DAY_ADDED":
        return "긴급 실측 추가"
    if ntype == "WORKER_STALLED":
        return "자동 처리가 멈췄습니다"
    if ntype == "WORKER_RECOVERED":
        return "자동 처리가 다시 시작됐습니다"
    if ntype == NOTIFY_DRAFT_READY:
        return "상담 초안"
    if ntype == "SALES_COMMISSION_DEDUCTION":
        return "수수료 차감"
    if ntype == "SALES_ORDER_ASSIGNED":
        return "새 주문 배정"
    return "새 알림"


def _generic_body(urgent: bool, ntype: str) -> str:
    """유형별 일반 본문(주문·고객 이름을 모를 때 쓰는 문구).

    워커 건강 두 유형은 kind 이름도 경과 분도 넣지 않는다. 몇 분째 어느 루프인지는
    알림 센터 message 에 이미 있고, push 의 임무는 "앱을 열어라" 까지다.

    :param urgent: 긴급 알림 여부
    :param ntype: 대문자 정규화된 notification_type
    :return: push 본문 문자열
    """
    if urgent:
        return "긴급 확인이 필요한 알림이 있습니다."
    if ntype == "URGENT_ESCALATION":
        return "미확인 긴급 알림이 에스컬레이션되었습니다."
    if ntype == "DRAWING_FILE_REMOVED":
        # 사유 · 파일 이름은 잠금 화면에 싣지 않는다 — 눌러서 알림 목록에서 본다.
        return "도면 한 장이 빠졌어요 — 눌러서 확인해 주세요"
    if ntype == "DRAWING_CUSTOMER_CONFIRMED":
        return "고객컨펌이 끝났어요 — 최종 도면을 올리고 생산으로 넘겨 주세요"
    if ntype == "DRAWING_HANDED_TO_PRODUCTION":
        return "도면팀이 최종 도면을 올리고 생산으로 넘겼어요"
    if ntype == "DRAWING_HANDOFF_DUE":
        return "시공일이 얼마 안 남았는데 아직 생산으로 넘기지 않았어요"
    if ntype == "MEASURE_SAME_DAY_ADDED":
        # 주소·시간은 넣지 않는다. 고객 이름을 알면 _order_bound_text 가 대신 쓴다.
        return "오늘 실측이 긴급 추가됐어요"
    if ntype == "WORKER_STALLED":
        return "발주확인·발송처리 같은 자동 처리가 멈췄습니다. 앱을 열어 확인하세요."
    if ntype == "WORKER_RECOVERED":
        return "자동 처리가 다시 시작됐습니다."
    if ntype == NOTIFY_DRAFT_READY:
        # 손님 글 · 초안은 싣지 않는다(잠금화면) — 눌러서 보내기 화면을 연다.
        return "새 상담 초안이 떴어요 — 눌러서 보내기 화면을 여세요"
    if ntype == "SHIPMENT_LOAD_CHANGED":
        # 어느 제품이 몇 공장으로 바뀌었는지는 싣지 않는다 — 눌러서 출고 탭에서 본다. 고객 이름을 알면 _order_bound_text 가 앞에 붙인다.
        return "상차지가 바뀌었어요"
    if ntype == "SALES_COMMISSION_DEDUCTION":
        # 금액 · 사유는 잠금 화면에 싣지 않는다 — 눌러서 내 수수료 화면에서 본다.
        return "수수료 차감이 바뀌었어요 — 눌러서 확인해 주세요"
    if ntype == "SALES_ORDER_ASSIGNED":
        return "새 주문이 배정됐어요 — 눌러서 확인해 주세요"
    if ntype == DRAWING_DEADLINE_DUE:
        return "도면 마감 확인이 필요해요 — 눌러서 도면 작업실을 여세요"
    if ntype == "PRODUCTION_DEFECT_ALERT":
        # 고객 이름을 알면 _order_bound_text 가 앞에 "주문 #N (고객명)" 을 붙인다 — 사유 · 메모 · 알린 사람은 싣지 않는다(§5-3).
        return "불량을 알렸어요 — 눌러서 확인해 주세요"
    if ntype == "HAUD_CONSULT_MESSAGE":
        # 고객이 쓴 글은 잠금 화면에 싣지 않는다 — 눌러서 주문을 열고, 상담방은 알림 종 목록에서 연다.
        return "지방 주문 고객이 하우드 채널톡에 글을 남겼어요 — 눌러서 확인해 주세요"
    return "확인이 필요한 새 알림이 있습니다."


def _clean_customer_name(raw: Any) -> str:
    """배너용 고객 이름: 공백을 한 칸으로 접고 최대 ``_CUSTOMER_NAME_MAX`` 자로 자른다."""
    text = " ".join(str(raw or "").split())
    if len(text) > _CUSTOMER_NAME_MAX:
        text = text[: _CUSTOMER_NAME_MAX - 1] + "…"
    return text


def _order_customer_name(db: Any, notif: Any) -> str:
    """알림이 걸린 주문의 고객 이름(없으면 빈 문자열).

    알림 1건당 한 번만 부른다(구독·수신자 루프 밖). structured_data 의
    ``parties.customer.name`` 이 정본이고, 비어 있으면 ``Order.customer_name`` 칸을 쓴다.
    조회가 실패해도 발송은 일반 문구로 계속한다.
    """
    oid = getattr(notif, "order_id", None)
    ntype = (getattr(notif, "notification_type", "") or "").strip().upper()
    # AI 할 일 제안 잠금화면에는 손님 이름을 싣지 않는다(접목판 3.14) — 이름을 읽지도 않는다.
    if not oid or ntype in _WORKER_HEALTH_TYPES or is_erp_action_notification_type(ntype):
        return ""
    try:
        row = (
            db.query(Order.structured_data, Order.customer_name)
            .filter(Order.id == int(oid))
            .first()
        )
    except Exception as exc:  # noqa: BLE001 - 이름이 없어도 배너는 나가야 한다
        logger.warning("[push] customer name lookup failed order=%s: %s", oid, exc)
        return ""
    if row is None:
        return ""
    sd, column_name = row
    sd = sd if isinstance(sd, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name")
    return _clean_customer_name(name) or _clean_customer_name(column_name)


def _order_bound_text(
    urgent: bool, ntype: str, order_id: int, name: str
) -> Tuple[str, str]:
    """고객 이름을 아는 주문 알림의 (제목, 본문).

    도면·당일 실측은 전용 문구, 그 밖의 유형은 일반 제목 뒤에 `` · 고객명`` 을 붙이고
    본문 앞에 ``주문 #N (고객명)`` 을 붙인다.
    """
    label = f"주문 #{order_id} ({name})"
    if not urgent:
        if ntype == "DRAWING_TRANSFERRED":
            return f"도면 도착 · {name}", f"{label} 도면이 준비됐어요"
        if ntype == "DRAWING_REVISION":
            return f"도면 수정 요청 · {name}", f"{label} 도면 수정 요청이 들어왔어요"
        if ntype == "DRAWING_TRANSFER_CANCELLED":
            return f"도면 전달 취소 · {name}", f"{label} 도면 전달이 취소됐어요"
        if ntype == "AS_DRAWING_REQUEST":
            return f"AS 도면 부탁 · {name}", f"{label} AS 도면을 부탁했어요"
        if ntype == "AS_DRAWING_TRANSFERRED":
            return f"AS 도면 도착 · {name}", f"{label} AS 도면이 왔어요. 확인해 주세요"
        if ntype == "AS_DRAWING_REVISION":
            return f"AS 도면 수정 요청 · {name}", f"{label} AS 도면 수정 요청이 들어왔어요"
        if ntype == "MEASURE_SAME_DAY_ADDED":
            return "긴급 실측 추가", f"{name} 실측이 오늘 긴급 추가됐어요"
        if ntype == "SALES_COMMISSION_DEDUCTION":
            return f"수수료 차감 · {name}", f"{name} 주문 수수료 차감이 바뀌었어요"
        if ntype == "SALES_ORDER_ASSIGNED":
            return f"새 주문 배정 · {name}", f"{name} 주문이 배정됐어요"
    return (
        f"{_generic_title(urgent, ntype)} · {name}",
        f"{label} {_generic_body(urgent, ntype)}",
    )


def _installer_day(db: Any, notif: Any) -> str:
    """시공 배정 알림이면 그 주문의 시공일(오늘 이후 가장 이른 날) — 다른 알림은 조회 없이 빈 글."""
    oid = getattr(notif, "order_id", None)
    if (getattr(notif, "notification_type", "") or "").strip().upper() != INSTALLER_ASSIGNED or not oid:
        return ""
    try:
        sd = db.query(Order.structured_data).filter(Order.id == int(oid)).scalar()
    except Exception as exc:  # noqa: BLE001 - 날짜를 몰라도 배너는 나간다(시공 첫 화면 오늘로 연다)
        logger.warning("[push] installer day lookup failed order=%s: %s", oid, exc)
        return ""
    return assigned_day(sd, get_today_kst())


def _notice_recipient_is_partner(db: Any, notif: Any) -> bool:
    """공지 알림을 받는 사람이 협력사 직원인가(알림 1건당 한 번 — 공지 알림은 받는 사람이 한 명이다)."""
    if not is_notice_notification_type(getattr(notif, "notification_type", "")):
        return False
    uid = getattr(notif, "target_user_id", None)
    if not uid:
        return False
    try:
        org_id = db.query(User.partner_org_id).filter(User.id == int(uid)).scalar()
    except Exception as exc:  # noqa: BLE001 - 주소를 몰라도 배너는 나가야 한다(본사 목록으로 연다)
        logger.warning("[push] notice recipient lookup failed user=%s: %s", uid, exc)
        return False
    return org_id is not None


def _build_payload(
    notif: Notification, customer_name: str = "", *, partner_recipient: bool = False, construction_day: str = ""
) -> Dict[str, Any]:
    """push payload 구성. 알림 row 의 title/message(주소·사유·메모)는 읽지 않는다.

    공지(``FOMS_NOTICE``)만 예외로 알림 title(= 공지 제목)을 본문에 싣는다 — 본문 내용은 싣지 않는다(공지 설계서 §7).
    물어보기 [팀에 묻기](``BRAIN_ASK_TEAM``)는 알림 title 에서 코드가 만든 팀 이름만 읽는다(질문 글은 싣지 않는다 — D240).

    :param notif: 알림 row
    :param customer_name: ``_order_customer_name`` 결과. 비어 있거나 주문이 없으면 일반 문구.
    :param partner_recipient: 공지 알림을 받는 사람이 협력사 직원이면 True(누르면 ``/partner/notices``).
    :param construction_day: 시공 배정 알림의 시공일(``YYYY-MM-DD``) — 누르면 그날 시공 첫 화면으로 연다.
    """
    urgent = bool(notif.is_urgent)
    ntype = (notif.notification_type or "").strip().upper()
    name = _clean_customer_name(customer_name)
    if is_notice_notification_type(ntype):
        title, body = notice_push_text(notif.title)
        return {
            "title": title,
            "body": body,
            "tag": f"foms-notice-{int(notif.id)}",
            "data": {"notification_id": int(notif.id), "deep_link": notice_deep_link(partner_recipient)},
        }
    if ntype in INSTALLER_PUSH_TYPES:
        # 시공 배정 · 휴무 결과 — 시공팀은 목록이 안 보여 코드가 만든 알림 글을 그대로 싣는다(installer_notice_text 설명).
        title, body, link = installer_push_parts(ntype, notif.message, construction_day)
        return {"title": title, "body": body, "tag": f"foms-installer-{int(notif.id)}",
                "data": {"notification_id": int(notif.id), "deep_link": link}}
    if is_erp_action_notification_type(ntype):
        # AI 할 일 제안 승인 대기 — 제목 고정 + '<할 일 이름> · 주문 #<번호>'(손님 이름 · 주소 · 날짜 · 제안 글 없음).
        title, body = erp_action_push_text(notif.message)
        payload = {"title": title, "body": body,
                   "data": {"notification_id": int(notif.id), "deep_link": erp_action_deep_link(notif.message)}}
        tag = erp_action_tag(notif.message)
        if tag:
            payload["tag"] = tag
        return payload
    if is_brain_ask_notification_type(ntype):
        # 물어보기 [팀에 묻기] — 제목 고정 + '<○○팀>에 물어본 질문이 왔어요'(질문 글 · 묻는 사람 · 답 없음, D240).
        title, body = brain_ask_push_text(notif.title)
        payload = {"title": title, "body": body,
                   "data": {"notification_id": int(notif.id), "deep_link": brain_ask_deep_link(notif.message)}}
        tag = brain_ask_tag(notif.message)
        if tag:
            payload["tag"] = tag
        return payload
    if is_partner_notification_type(ntype):
        # 협력사 알림 문장은 협력사 알림 서비스가 주소 · 메모 없이, 고객 이름을 가려서 만든다.
        title, body = partner_push_text(ntype, notif.message)
    elif is_factory_request_type(ntype) and notif.order_id:
        # 공장 도면 수정 요청 · 반려 — 제목 + 번호 · 고객 이름 · 고정 글(사유는 잠금 화면에 싣지 않는다).
        title, body = factory_request_push_text(ntype, int(notif.order_id), name)
    elif ntype == DRAWING_DEADLINE_DUE and notif.order_id:
        # 도면 마감 — 제목은 코드가 만든 세 글 가운데 하나일 때만 그대로, 본문은 번호 · 고객 이름 · 고정 글(알림 글은 안 읽는다).
        title, body = drawing_deadline_push_text(notif.title, int(notif.order_id), name)
    elif name and notif.order_id and ntype not in _WORKER_HEALTH_TYPES:
        title, body = _order_bound_text(urgent, ntype, int(notif.order_id), name)
    else:
        title, body = _generic_title(urgent, ntype), _generic_body(urgent, ntype)
    payload: Dict[str, Any] = {
        "title": title,
        "body": body,
        "data": {"notification_id": int(notif.id), "deep_link": _deep_link(notif)},
    }
    if urgent:
        # sw.js notificationclick 이 이 표지를 보고 창을 다시 읽지 않고 빨간 창을 띄운다.
        payload["data"]["urgent"] = True
        payload["requireInteraction"] = True
        payload["tag"] = f"foms-urgent-{int(notif.id)}"
        payload["renotify"] = True
    elif ntype in _WORKER_HEALTH_TYPES:
        # 고정 tag = 같은 사건이 잠금화면에서 1건으로 접히고, 복구가 멎음 배너를 교체한다.
        # requireInteraction 은 긴급에만 붙이는 현행 규칙을 지킨다(인프라 사건은 긴급이 아니다).
        payload["tag"] = _WORKER_HEALTH_TAG
        # 멎음은 진동·소리로 알리고, 복구는 조용히 배너만 바꾼다(소음 0).
        payload["renotify"] = ntype == "WORKER_STALLED"
        # renotify=False 는 **같은 tag 의 기존 알림을 교체할 때만** 무음이다. 사람이
        # 멎음 배너를 이미 지웠으면 복구는 새 알림이 되고, static/sw.js 의
        # ``payload.vibrate || [80, 40, 80]`` 이 기본 진동을 붙여 새벽에 울린다.
        # JS 에서 빈 배열은 truthy 라 []를 그대로 보내면 진동이 꺼진다.
        payload["vibrate"] = [] if ntype == "WORKER_RECOVERED" else [80, 40, 80]
    elif ntype == NOTIFY_DRAFT_READY and cs_draft_chat(notif.message):
        # 상담마다 같은 tag — 갈아 끼운 새 초안 알림이 잠금화면의 앞 알림을 바꾸고(쌓이지 않음) 다시 울린다(검수 R16-2).
        payload["tag"] = f"foms-cs-draft-{cs_draft_chat(notif.message)}"
        payload["renotify"] = True
    elif ntype == "MEASURE_SAME_DAY_ADDED":
        # 알림별 tag(주문·날짜당 1건은 outbox dedupe 가 보장): 같은 알림 재배달은 1건으로 접히되
        # 소리는 다시 낸다.
        # requireInteraction 은 긴급(is_urgent) 전용 규칙이라 붙이지 않는다.
        payload["tag"] = f"foms-meas-{int(notif.id)}"
        payload["renotify"] = True
    return payload


def _test_payload() -> Dict[str, Any]:
    """구독 검증용 generic 테스트 payload."""
    return {
        "title": "테스트 알림",
        "body": "푸시 알림이 정상적으로 동작합니다.",
        "data": {"test": True, "deep_link": "/erp"},
    }


# ---------------------------------------------------------------------------
# DB 조회 헬퍼
# ---------------------------------------------------------------------------

def _pending_states(db: Any, notification_id: int) -> List[NotificationUserState]:
    """아직 열람/확인/해결되지 않은 수신자 state 목록."""
    return (
        db.query(NotificationUserState)
        .filter(
            NotificationUserState.notification_id == int(notification_id),
            ~NotificationUserState.last_delivery_status.in_(_TERMINAL_STATUSES),
        )
        .all()
    )


def _active_subscriptions(db: Any, user_id: int) -> List[NotificationPushSubscription]:
    """대상 사용자의 활성(미revoke) 구독 전체(다중 디바이스 지원)."""
    return (
        db.query(NotificationPushSubscription)
        .filter(
            NotificationPushSubscription.user_id == int(user_id),
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .all()
    )


def _unread_counts(db: Any, user_ids: Iterable[int]) -> Dict[int, int]:
    """수신자별 미읽음·미보관 알림 수를 GROUP BY 한 번으로 구한다.

    배지 API(``foms/api/notifications/push.py`` ``_unread_count``)와 같은 조건이다 —
    두 곳의 숫자가 다르면 앱 아이콘 숫자와 벨 숫자가 어긋난다. 수신자 루프 안에서
    한 명씩 세면 N+1 이 되므로 여기서 한 번에 센다.

    :param db: 세션
    :param user_ids: 수신자 user id 모음
    :return: {user_id: 미읽음 수} (0 건인 사용자는 키가 없다)
    """
    ids = sorted({int(u) for u in user_ids if u is not None})
    if not ids:
        return {}
    rows = (
        db.query(NotificationUserState.user_id, func.count(NotificationUserState.id))
        .filter(
            NotificationUserState.user_id.in_(ids),
            NotificationUserState.archived_at.is_(None),
            NotificationUserState.read_at.is_(None),
        )
        .group_by(NotificationUserState.user_id)
        .all()
    )
    return {int(uid): int(cnt or 0) for uid, cnt in rows}


def _payload_for_recipient(base: Dict[str, Any], unread: int) -> str:
    """기본 payload 를 복사해 수신자별 ``data.unread_count`` 를 넣고 JSON 으로 만든다.

    ``payload.badge`` 는 이미 아이콘 URL 이라 숫자는 ``unread_count`` 라는 다른 이름을 쓴다.
    """
    payload = dict(base)
    payload["data"] = dict(base.get("data") or {}, unread_count=int(unread))
    return json.dumps(payload, ensure_ascii=False)


def _record_event(
    db: Any,
    notif: Notification,
    state: NotificationUserState,
    event_type: str,
    endpoint_hash: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> None:
    """append-only push 이벤트 1건 기록(endpoint 원문 금지, hash 만)."""
    db.add(
        NotificationEvent(
            notification_id=notif.id,
            user_state_id=state.id,
            recipient_user_id=state.user_id,
            event_type=event_type,
            channel="webpush",
            endpoint_hash=endpoint_hash,
            metadata_json=metadata,
        )
    )


def _update_state_status(state: NotificationUserState, any_success: bool) -> None:
    """구독 발송 결과를 state 에 반영(더 진행된 상태는 덮어쓰지 않음)."""
    if state.last_delivery_status in _TERMINAL_STATUSES:
        return
    state.last_delivery_status = (
        NotificationDeliveryStatus.PUSH_ATTEMPTED
        if any_success
        else NotificationDeliveryStatus.PUSH_FAILED
    )


# ---------------------------------------------------------------------------
# 발송 core
# ---------------------------------------------------------------------------

def _deliver_one(
    db: Any,
    notif: Notification,
    state: NotificationUserState,
    sub: NotificationPushSubscription,
    payload_json: str,
    webpush: Any,
    web_push_exc: Any,
    urgency: str,
) -> str:
    """단일 구독 발송. 'sent' / 'revoked' / 'failed' 중 하나를 반환(예외 미전파).

    ``vapid_claims`` 와 ``headers`` 는 **호출마다 새 dict** 여야 한다. pywebpush 는
    ``vapid_claims`` 에 aud(엔드포인트 출처)·exp 를 직접 써 넣으므로, 한 dict 를 여러
    구독에 돌려 쓰면 두 번째 구독(다른 push 서비스)이 첫 구독의 aud 로 서명돼 거부된다.
    """
    ep_hash = _endpoint_hash(sub.endpoint)
    sub_info = {
        "endpoint": sub.endpoint,
        "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
    }
    try:
        webpush(
            sub_info,
            payload_json,
            vapid_private_key=_vapid_private_key(),
            vapid_claims={"sub": _vapid_claims_sub()},
            ttl=PUSH_TTL_SECONDS,
            headers={"Urgency": urgency},
            timeout=PUSH_HTTP_TIMEOUT_SECONDS,
        )
    except web_push_exc as exc:  # 구독 만료/유효성 실패
        code = getattr(getattr(exc, "response", None), "status_code", None)
        if code in (404, 410):
            if sub.revoked_at is None:
                sub.revoked_at = _now()
            _record_event(db, notif, state, NotificationEventType.PUSH_FAILED,
                          ep_hash, {"code": code, "reason": "gone"})
            return "revoked"
        logger.warning("[push] webpush failed hash=%s code=%s", ep_hash, code)
        _record_event(db, notif, state, NotificationEventType.PUSH_FAILED,
                      ep_hash, {"code": code})
        return "failed"
    except Exception as exc:  # noqa: BLE001 - 다음 구독 계속(raise 안 함)
        logger.error("[push] unexpected send error hash=%s: %s", ep_hash, exc)
        _record_event(db, notif, state, NotificationEventType.PUSH_FAILED,
                      ep_hash, {"error": "send_error"})
        return "failed"
    _record_event(db, notif, state, NotificationEventType.PUSH_ATTEMPTED, ep_hash)
    return "sent"


def _send_push_impl(
    db: Any,
    notification_id: int,
    *,
    skip_attempted: bool = False,
    max_age: Optional[_dt.timedelta] = None,
) -> Dict[str, Any]:
    """실제 발송 로직(주어진 세션 사용, commit 은 호출자 책임).

    ``skip_attempted`` 가 True 면 이미 ``PUSH_ATTEMPTED`` 인 수신자는 건너뛴다(outbox 재시도가
    같은 사람에게 잠금화면 알림을 두 번 보내지 않게 한다).

    기능 플래그를 **여기서** 본다. enqueue 경로에만 두면 rq 를 거치지 않는 직접 호출자
    (워커 정지 감시자가 정확히 그렇다)가 플래그를 통째로 우회한다 — "웹푸시가 꺼져 있다"
    의 정본은 발송 함수 하나여야 하고, 호출자마다 검사를 복제하면 규칙이 두 벌이 된다.
    """
    if not _web_push_enabled():
        return {"sent": 0, "failed": 0, "revoked": 0, "reason": "flag_off"}

    notif = (
        db.query(Notification).filter(Notification.id == int(notification_id)).first()
    )
    if notif is None:
        return {"sent": 0, "failed": 0, "revoked": 0, "reason": "notification_not_found"}
    if not _should_push(notif):
        return {"sent": 0, "failed": 0, "revoked": 0, "reason": "severity_skipped"}
    if max_age is not None and notif.created_at is not None and notif.created_at < _now() - max_age:
        logger.info("[push] 알림 %s 이 %s 넘게 지나 보내지 않음", notif.id, max_age)
        return {"sent": 0, "failed": 0, "revoked": 0, "reason": "stale"}

    states = _pending_states(db, notif.id)
    muted = muted_user_ids(db, (s.user_id for s in states))
    # 배정 · 휴무 결정은 시공팀도 폰으로 받는다(muted_teams 예외) — 대신 앱 숫자는 0으로 둔다(목록 · 배지가 안 보이므로).
    exempt_muted = set(muted) if push_exempt(notif.notification_type) else set()
    muted = muted - exempt_muted
    if muted:  # 시공팀은 알림을 받지 않는다 — 상태를 직접 만드는 길(긴급 호출 등)까지 여기서 막는다
        states = [s for s in states if int(s.user_id) not in muted]
    if skip_attempted:
        states = [
            s for s in states
            if s.last_delivery_status != NotificationDeliveryStatus.PUSH_ATTEMPTED
        ]
    if not states:
        return {"sent": 0, "failed": 0, "revoked": 0, "reason": "no_pending_states"}

    try:
        webpush, web_push_exc = _import_pywebpush()
    except ImportError:
        logger.error("[push] pywebpush 미설치 - 발송 불가")
        return {"sent": 0, "failed": 0, "revoked": 0, "reason": "pywebpush_unavailable"}

    base_payload = _build_payload(
        notif,
        _order_customer_name(db, notif),
        partner_recipient=_notice_recipient_is_partner(db, notif),
        construction_day=_installer_day(db, notif),
    )
    urgency = _urgency(notif)
    unread_by_user = {uid: n for uid, n in _unread_counts(db, (s.user_id for s in states)).items()
                      if uid not in exempt_muted}
    sent = failed = revoked = 0
    for state in states:
        subs = _active_subscriptions(db, state.user_id)
        if not subs:
            continue
        payload_json = _payload_for_recipient(
            base_payload, unread_by_user.get(int(state.user_id), 0)
        )
        any_success = False
        for sub in subs:
            outcome = _deliver_one(
                db, notif, state, sub, payload_json, webpush, web_push_exc, urgency
            )
            if outcome == "sent":
                sent += 1
                any_success = True
            elif outcome == "revoked":
                revoked += 1
                failed += 1
            else:
                failed += 1
        _update_state_status(state, any_success)
    db.flush()
    return {"sent": sent, "failed": failed, "revoked": revoked, "reason": None}


def send_push_for_notification(
    notification_id: int,
    db: Any = None,
    *,
    skip_attempted: bool = False,
    max_age: Optional[_dt.timedelta] = None,
) -> Dict[str, Any]:
    """알림 1건을 대상 수신자들에게 Web Push 발송(RQ task 진입점).

    job payload 는 ``notification_id`` 만 전달되며, 구독 비밀은 여기서 DB 재조회한다.
    발송 성공/실패는 append-only 이벤트와 user_state 상태로 기록한다. 개별 구독 실패는
    다음 구독으로 계속 진행하고 전체를 raise 하지 않는다(알림 자체는 영향 없음).

    :param notification_id: 발송 대상 알림 id
    :param db: 테스트/재사용용 세션(기본 None → worker db_session 자체 관리)
    :param skip_attempted: True 면 이미 PUSH_ATTEMPTED 인 수신자는 다시 보내지 않는다
    :param max_age: 주면 알림이 이보다 오래됐을 때 보내지 않는다(reason ``stale``)
    :return: {sent, failed, revoked, reason} 요약
    """
    owns_session = db is None
    if owns_session:
        db = db_session()
    try:
        result = _send_push_impl(
            db, int(notification_id), skip_attempted=skip_attempted, max_age=max_age
        )
        if owns_session:
            db.commit()
        return result
    except Exception:
        if owns_session:
            db.rollback()
        raise
    finally:
        if owns_session:
            db_session.remove()


# ---------------------------------------------------------------------------
# enqueue
# ---------------------------------------------------------------------------

def _mark_queue_unavailable(db: Any, notification_id: int) -> None:
    """큐/worker 미가용 시 대상 state 를 queue_unavailable 로 표시 + 이벤트 기록."""
    notif = (
        db.query(Notification).filter(Notification.id == int(notification_id)).first()
    )
    if notif is None:
        return
    for state in _pending_states(db, notif.id):
        if state.last_delivery_status not in _TERMINAL_STATUSES:
            state.last_delivery_status = NotificationDeliveryStatus.QUEUE_UNAVAILABLE
        db.add(
            NotificationEvent(
                notification_id=notif.id,
                user_state_id=state.id,
                recipient_user_id=state.user_id,
                event_type=NotificationEventType.PUSH_QUEUE_UNAVAILABLE,
                channel="webpush",
            )
        )
    db.flush()


def enqueue_push_for_notification(
    notification_id: int, db: Any = None
) -> Dict[str, Any]:
    """알림 생성 커밋 이후 push job 을 enqueue.

    - flag off → 조용히 skip(이벤트 없음).
    - 큐 없음·Redis 닿지 않음 → 대상 state 를 queue_unavailable 로 표시하고 이벤트를
      남긴다(조용히 버리지 않음). 호출측 API 는 이 reason 으로 os_push 미보장을 노출할 수 있다.
    - Redis 는 닿는데 worker 가 0대(확실히 0대든 못 셌든) → **그래도 enqueue 한다**. job 은
      Redis 에 남아 있다가 worker 가 뜨면 나간다. WORKER 재배포 중 약 1분은 worker 가 0대라,
      예전처럼 여기서 막으면 그 사이 알림의 폰 배너가 재시도 없이 버려졌다(2026-09-30 운영
      시험 알림 801). 너무 늦게 꺼낸 job 은 :data:`QUEUED_PUSH_STALE_AFTER` 가 버린다.
      진짜로 큐가 죽었다면 아래 ``q.enqueue`` 가 예외를 내고, 그 예외를 잡는 ``except`` 가
      같은 queue_unavailable 로 처리한다(자기교정).
    - 정상 → RQ 문자열 경로로 enqueue.

    :param notification_id: enqueue 대상 알림 id
    :param db: queue_unavailable 표기에 쓸 세션(기본 None → 요청 컨텍스트 get_db)
    :return: {enqueued: bool, reason: Optional[str]}
    """
    if not _web_push_enabled():
        return {"enqueued": False, "reason": "flag_off"}

    from foms.services.jobs.queue import get_rq_queue, get_rq_runtime_status

    if db is None:
        db = get_db()

    q = get_rq_queue()
    status = get_rq_runtime_status()
    # state 가 없는 status(구 테스트 더블 등)는 닿는 것으로 본다.
    if q is None or status.get("state", "reachable") in ("disabled", "unreachable"):
        _mark_queue_unavailable(db, int(notification_id))
        db.commit()
        return {"enqueued": False, "reason": "queue_unavailable"}
    # "0대"와 "못 셌다"를 가른다 — 못 센 것은 0대로 적지 않는다.
    no_live_worker = bool(status.get("worker_count_known", True)) and (
        int(status.get("worker_count", 0) or 0) == 0
    )

    try:
        q.enqueue(_PUSH_TASK, int(notification_id), job_timeout="2m")
        if no_live_worker:
            logger.info("[push] worker 0대 — Redis 에 대기 enqueue id=%s", notification_id)
        return {"enqueued": True, "reason": "waiting_for_worker" if no_live_worker else None}
    except Exception as exc:  # noqa: BLE001 - enqueue 실패도 미보장으로 표기
        logger.error("[push] enqueue failed id=%s: %s", notification_id, exc, exc_info=True)
        _mark_queue_unavailable(db, int(notification_id))
        db.commit()
        return {"enqueued": False, "reason": "queue_unavailable"}


# ---------------------------------------------------------------------------
# 테스트 발송(구독 직접 발송, notification row 없음)
# ---------------------------------------------------------------------------

def _send_test_impl(db: Any, subscription_id: int, owns: bool) -> Dict[str, Any]:
    """구독 1건에 generic 테스트 payload 를 즉시 발송."""
    try:
        webpush, web_push_exc = _import_pywebpush()
    except ImportError:
        return {"sent": False, "reason": "pywebpush_unavailable"}
    if not _vapid_private_key():
        return {"sent": False, "reason": "vapid_not_configured"}

    sub = (
        db.query(NotificationPushSubscription)
        .filter(
            NotificationPushSubscription.id == int(subscription_id),
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .first()
    )
    if sub is None:
        return {"sent": False, "reason": "no_active_subscription"}

    ep_hash = _endpoint_hash(sub.endpoint)
    sub_info = {
        "endpoint": sub.endpoint,
        "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
    }
    payload = json.dumps(_test_payload(), ensure_ascii=False)
    try:
        webpush(
            sub_info,
            payload,
            vapid_private_key=_vapid_private_key(),
            vapid_claims={"sub": _vapid_claims_sub()},
            ttl=PUSH_TTL_SECONDS,
            headers={"Urgency": "normal"},
            timeout=PUSH_HTTP_TIMEOUT_SECONDS,
        )
    except web_push_exc as exc:
        code = getattr(getattr(exc, "response", None), "status_code", None)
        if code in (404, 410):
            if sub.revoked_at is None:
                sub.revoked_at = _now()
            if owns:
                db.commit()
            return {"sent": False, "reason": "subscription_expired", "code": code}
        logger.warning("[push] test webpush failed hash=%s code=%s", ep_hash, code)
        return {"sent": False, "reason": "push_failed", "code": code}
    except Exception as exc:  # noqa: BLE001
        logger.error("[push] test send error hash=%s: %s", ep_hash, exc)
        return {"sent": False, "reason": "push_failed"}
    return {"sent": True, "reason": None}


def send_test_push(subscription_id: int, db: Any = None) -> Dict[str, Any]:
    """구독 id 로 즉시 테스트 푸시 발송(알림 row 없이 generic payload).

    :param subscription_id: 대상 활성 구독 id
    :param db: 재사용 세션(기본 None → 요청 컨텍스트 get_db 사용, remove 안 함)
    :return: {sent: bool, reason: Optional[str], code?: int}
    """
    owns = db is None
    if owns:
        db = get_db()
    return _send_test_impl(db, int(subscription_id), owns)


# ---------------------------------------------------------------------------
# 관리자 구독 상태 표(영업별 설치·허용·마지막 발송)
# ---------------------------------------------------------------------------

def _team_users(db: Any, target: str) -> List[Any]:
    """활성 사용자 중 ``normalize_team(team) == target`` 인 사람(쿼리 1회)."""
    return [
        u for u in (
            db.query(User.id, User.name, User.username, User.team)
            .filter(User.is_active.is_(True), User.team.isnot(None))
            .all()
        )
        if normalize_team(u.team) == target
    ]


def _subscription_aggregates(db: Any, ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """활성 구독의 사용자별 개수·최근 접속·최신 구독 플랫폼/권한(쿼리 1회).

    id 오름차순으로 읽어 마지막 행이 최신 구독이 되게 한다. endpoint·키는 읽지 않는다.
    """
    out: Dict[int, Dict[str, Any]] = {}
    rows = (
        db.query(
            NotificationPushSubscription.user_id,
            NotificationPushSubscription.platform,
            NotificationPushSubscription.permission_state,
            NotificationPushSubscription.last_seen_at,
        )
        .filter(
            NotificationPushSubscription.user_id.in_(ids),
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .order_by(NotificationPushSubscription.id.asc())
        .all()
    )
    for sub in rows:
        agg = out.setdefault(int(sub.user_id), {"count": 0, "last_seen": None})
        agg["count"] += 1
        seen = sub.last_seen_at
        if seen is not None and (agg["last_seen"] is None or seen > agg["last_seen"]):
            agg["last_seen"] = seen
        agg["platform"] = sub.platform
        agg["permission_state"] = sub.permission_state
    return out


def _last_push_times(db: Any, ids: List[int]) -> Dict[int, Any]:
    """수신자별 마지막 push 발송(PUSH_ATTEMPTED) 시각(GROUP BY 쿼리 1회)."""
    rows = (
        db.query(NotificationEvent.recipient_user_id, func.max(NotificationEvent.created_at))
        .filter(
            NotificationEvent.recipient_user_id.in_(ids),
            NotificationEvent.event_type == NotificationEventType.PUSH_ATTEMPTED,
        )
        .group_by(NotificationEvent.recipient_user_id)
        .all()
    )
    return {int(uid): at for uid, at in rows}


def subscription_status_rows(db: Any, team: Optional[str] = None) -> List[Dict[str, Any]]:
    """팀(기본 SALES) 활성 사용자별 web push 구독 상태 행(쿼리 최대 3회).

    팀 비교는 ``normalize_team`` 을 거친다 — 옛 표기 MEASURE 계정도 SALES 로 센다
    (권한 판정과 같은 규칙). endpoint 원문·키는 행에 싣지 않는다. 시각은 KST 문자열.

    :param db: 세션
    :param team: 팀 코드(빈 값이면 SALES)
    :return: [{user_id, name, username, team, active_subscriptions, last_seen_at,
              platform, permission_state, last_push_at}] (이름순)
    """
    users = _team_users(db, normalize_team(team) or "SALES")
    ids = [int(u.id) for u in users]
    subs = _subscription_aggregates(db, ids) if ids else {}
    last_push = _last_push_times(db, ids) if ids else {}
    rows: List[Dict[str, Any]] = []
    for u in sorted(users, key=lambda x: ((x.name or ""), int(x.id))):
        agg = subs.get(int(u.id)) or {"count": 0, "last_seen": None}
        rows.append(
            {
                "user_id": int(u.id),
                "name": u.name,
                "username": u.username,
                "team": (u.team or "").strip().upper(),
                "active_subscriptions": int(agg["count"]),
                "last_seen_at": format_datetime_kst(agg["last_seen"], "%Y-%m-%d %H:%M"),
                "platform": agg.get("platform"),
                "permission_state": agg.get("permission_state"),
                "last_push_at": format_datetime_kst(
                    last_push.get(int(u.id)), "%Y-%m-%d %H:%M"
                ),
            }
        )
    return rows


__all__ = [
    "PUSH_TTL_SECONDS",
    "send_push_for_notification",
    "enqueue_push_for_notification",
    "send_test_push",
    "subscription_status_rows",
]
