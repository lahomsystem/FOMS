"""휴대폰 알림을 보낼지와 얼마나 급한지 가리는 규칙."""

from __future__ import annotations

import datetime as _dt
import hashlib
import os
from typing import Any

from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.cs_draft_link import NOTIFY_DRAFT_READY
from foms.services.notifications.drawing_deadline_push import NOTIFICATION_TYPE as DRAWING_DEADLINE_DUE
from foms.services.notifications.drawing_factory_request_push import REQUEST_TYPE as DRAWING_FACTORY_REQUEST
from foms.services.notifications.notice_push import is_notice_notification_type
from foms.services.notifications.partner_push import is_partner_notification_type
from foms.services.notifications.push_text import (
    CUSTOMER_NAME_MAX,
    WORKER_HEALTH_TYPES,
    clean_customer_name,
    generic_body,
    generic_title,
)
from foms.services.notifications.type_catalog import DEFAULT_P1_TYPES
from models import Notification, NotificationDeliveryStatus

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
        # 도면 마감 아침 알림(설계서 2026-11-22-production-drawing-arrival-upgrade §9) — 그날 안에 닿아야 뜻이 있다.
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

# 비긴급 알림 중 push 를 발송하는 P1 유형 기본 집합(정본은 type_catalog.DEFAULT_P1_TYPES, env 로 override 가능).
_DEFAULT_P1_TYPES = DEFAULT_P1_TYPES

#: rq 로 꺼낸 push job 이 이보다 오래된 알림이면 보내지 않는다. worker 가 0대여도 enqueue
#: 하므로, worker 가 오래 멈췄다 돌아오면 밀린 배너가 한꺼번에 잠금화면에 쏟아질 수 있다.
#: SIDEFX outbox 경로(notification_push_delivery.STALE_AFTER)와 같은 30분.
QUEUED_PUSH_STALE_AFTER = _dt.timedelta(minutes=30)

#: 배너에 싣는 고객 이름 최대 글자 수(넘으면 잘라 "…" 를 붙인다).
_CUSTOMER_NAME_MAX = CUSTOMER_NAME_MAX

#: 워커 건강(멎음·복구) push 를 한 자리에 접는 OS 알림 tag. 두 유형이 같은 문자열을 쓰는
#: 것이 핵심이다 — id 를 붙이면 알림이 20건 쌓이던 2026-09-08 사건이 그대로 돌아온다.
_WORKER_HEALTH_TAG = "foms-worker-health"

#: 감시자가 만드는 두 유형(worker_watchdog 의 상수와 같은 문자열).
_WORKER_HEALTH_TYPES = WORKER_HEALTH_TYPES

# 이미 더 진행된 상태이면 last_delivery_status 를 push 결과로 덮어쓰지 않는다.
_TERMINAL_STATUSES = frozenset(
    {
        NotificationDeliveryStatus.OPENED,
        NotificationDeliveryStatus.ACK,
        NotificationDeliveryStatus.RESOLVED,
    }
)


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


def _should_push(notif: Notification) -> bool:
    """severity 게이트: 긴급이거나 지정 P1 유형이면 True(그 외 P2 no-op)."""
    return _should_push_type(notif.notification_type, bool(notif.is_urgent))


def _should_push_type(notification_type: Any, urgent: bool) -> bool:
    """:func:`_should_push` 의 본체 — 알림 줄 없이 종류와 긴급 여부만으로 판정한다(겹침 거르기도 쓴다)."""
    if urgent:
        return True
    ntype = (notification_type or "").strip().upper()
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


# 폰 글은 push_text 가 만든다. 아래 이름은 옛 호출 · 시험이 그대로 쓰도록 남긴 별칭이다.
_generic_title = generic_title
_generic_body = generic_body
_clean_customer_name = clean_customer_name
