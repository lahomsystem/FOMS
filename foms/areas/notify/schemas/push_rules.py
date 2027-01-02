"""휴대폰 알림을 보낼지와 얼마나 급한지 가리는 규칙."""

from __future__ import annotations

import datetime as _dt
import hashlib
from typing import Any

from foms.areas.notify.schemas.cs_draft_link import NOTIFY_DRAFT_READY
from foms.areas.notify.schemas.drawing_deadline_push import (
    NOTIFICATION_TYPE as DRAWING_DEADLINE_DUE,
)
from foms.areas.notify.schemas.drawing_factory_request_push import (
    REQUEST_TYPE as DRAWING_FACTORY_REQUEST,
)
from foms.areas.notify.schemas.notice_push import is_notice_notification_type
from foms.areas.notify.schemas.partner_push import is_partner_notification_type
from foms.areas.notify.schemas.push_text import (
    CUSTOMER_NAME_MAX,
    WORKER_HEALTH_TYPES,
    clean_customer_name,
    generic_body,
    generic_title,
)
from foms.areas.notify.schemas.types import DEFAULT_P1_TYPES
from foms.core.settings import env_text
from foms.services.datetime_kst import now_utc_naive
from models import Notification, NotificationDeliveryStatus

# 대기열에 넣을 때 적는 작업 함수의 자리. queue.py 와 같은 꼴이다.
_TASK_PATH_PREFIX = "foms.services.jobs.tasks"
_PUSH_TASK = f"{_TASK_PATH_PREFIX}.send_push_for_notification_task"
_TRUTHY = frozenset({"1", "true", "yes", "on"})

#: 푸시 서비스가 알림을 맡아 두는 시간(초). pywebpush 의 기본값 0 은 "지금 못 닿으면 버려라"라서, 휴대폰이 꺼져 있거나
#: 잠깐 망이 끊긴 사이의 알림이 모두 사라진다. 하루면 다음 날 아침까지 닿는다.
PUSH_TTL_SECONDS = 86400

#: 푸시 서비스의 답을 기다리는 시간(초). pywebpush 의 기본값은 끝없이 기다리는 것이라, 한 곳이 답을 안 하면 보내는 일이
#: 통째로 멈춘다. 보통은 2초 안에 답이 온다.
PUSH_HTTP_TIMEOUT_SECONDS = 10

#: 긴급 표시가 없어도 푸시 서비스에 ``Urgency: high`` 로 보내는 종류.
#: 절전 중인 안드로이드 폰은 normal 로 온 알림을 몇 분에서 몇 시간까지 미루거나 띄우지 않는다. 늦게 닿으면 뜻이 없는 것만 넣는다.
_HIGH_URGENCY_TYPES = frozenset(
    {
        # AI 상담 초안이 떴다 — 손님 글이 오고 90초 안에 답을 보내는 것이 목표다.
        NOTIFY_DRAFT_READY,
        "MEASURE_SAME_DAY_ADDED",
        "DRAWING_TRANSFERRED",
        "DRAWING_REVISION",
        "DRAWING_TRANSFER_CANCELLED",
        # 완료 주문 AS 도면 — 부탁 · 도착 · 수정 요청 모두 원래 도면과 똑같이 급하다.
        "AS_DRAWING_REQUEST",
        "AS_DRAWING_TRANSFERRED",
        "AS_DRAWING_REVISION",
        # 도면 마감 아침 알림 — 그날 안에 닿아야 뜻이 있다.
        DRAWING_DEADLINE_DUE,
        # 공장 도면 수정 요청 — 영업의 수정 요청(DRAWING_REVISION)과 똑같이 급하다.
        DRAWING_FACTORY_REQUEST,
        # 생산 불량 — 늦게 닿으면 그날 시공을 어떻게 할지 이야기가 늦어진다.
        # 글은 production_defect_notice.NOTIFICATION_TYPE 과 같다(그 파일이 이 파일을 부르므로 import 하지 않는다 — 시험이 맞춰 본다).
        "PRODUCTION_DEFECT_ALERT",
        # 하우드 상담 새 글 — 지방 하우드 주문 고객이 남긴 글이다.
        # 글은 haud_consult_alert.NOTIFICATION_TYPE 과 같다(그 파일이 이 파일을 부르므로 import 하지 않는다 — 시험이 맞춰 본다).
        "HAUD_CONSULT_MESSAGE",
    }
)

# 긴급이 아니어도 폰에 보내는 종류의 기본 목록.
_DEFAULT_P1_TYPES = DEFAULT_P1_TYPES

#: 대기열에서 꺼낸 알림이 이보다 오래됐으면 보내지 않는다. 워커가 오래 멈췄다 돌아오면 밀린 알림이 잠금 화면에
#: 한꺼번에 쏟아지기 때문이다. SIDEFX 가 보내는 길(notification_push_delivery.STALE_AFTER)도 똑같이 30분이다.
QUEUED_PUSH_STALE_AFTER = _dt.timedelta(minutes=30)

#: 폰 알림에 싣는 고객 이름의 최대 글자 수(넘으면 잘라 "…" 를 붙인다).
_CUSTOMER_NAME_MAX = CUSTOMER_NAME_MAX

#: 워커가 멈춤 · 돌아옴 알림을 폰에서 한 줄로 접는 꼬리표. 두 종류가 같은 글을 써야 한다. 번호를 붙이면 알림이 줄줄이 쌓인다.
_WORKER_HEALTH_TAG = "foms-worker-health"

#: 워커를 지켜보는 쪽(worker_watchdog)이 만드는 두 종류.
_WORKER_HEALTH_TYPES = WORKER_HEALTH_TYPES

# 이미 열어 봤거나 확인한 알림이면 보낸 결과로 상태를 덮어쓰지 않는다.
_TERMINAL_STATUSES = frozenset(
    {
        NotificationDeliveryStatus.OPENED,
        NotificationDeliveryStatus.ACK,
        NotificationDeliveryStatus.RESOLVED,
    }
)


def _p1_types() -> frozenset:
    """긴급이 아니어도 폰에 보내는 종류. 환경변수 ``FOMS_PUSH_P1_TYPES`` 에 쉼표로 이어 적으면 그 값이 목록을 통째로 대신한다."""
    raw = env_text("FOMS_PUSH_P1_TYPES")
    if not raw:
        return _DEFAULT_P1_TYPES
    return frozenset({t.strip().upper() for t in raw.split(",") if t.strip()})


def _endpoint_hash(endpoint: str) -> str:
    """기기 주소의 sha256 값. 기록에 주소를 그대로 남기지 않으려고 쓴다."""
    return hashlib.sha256((endpoint or "").encode("utf-8")).hexdigest()


def _now() -> _dt.datetime:
    """지금 시각. 시간대 표시가 없는 UTC 로, 알림 표에 적히는 시각과 같은 꼴이다."""
    return now_utc_naive()


def _should_push(notif: Notification) -> bool:
    """폰에 보낼 알림인가. 긴급이거나 정해 둔 종류면 보낸다."""
    return _should_push_type(notif.notification_type, bool(notif.is_urgent))


def _should_push_type(notification_type: Any, urgent: bool) -> bool:
    """알림 줄 없이 종류와 긴급 여부만으로 폰에 보낼지 가린다. 겹친 알림을 거를 때도 쓴다."""
    if urgent:
        return True
    ntype = (notification_type or "").strip().upper()
    # 협력사 알림은 폰 말고는 협력사에게 닿을 길이 없고 공지는 모두 폰으로 보내므로, 환경변수로 목록을 바꿔도 늘 보낸다.
    # 새 코드가 저절로 꺼졌다는 알림도 늘 보낸다. 관리자가 화면을 안 보고 있어도 알아야 한다.
    return (
        ntype in _p1_types()
        or is_partner_notification_type(ntype)
        or is_notice_notification_type(ntype)
        or ntype == "AREA_RETURNED"
    )


def _urgency(notif: Notification) -> str:
    """푸시 서비스에 보내는 ``Urgency`` 값. 긴급이거나 정해 둔 종류면 "high", 아니면 "normal"."""
    if bool(notif.is_urgent):
        return "high"
    ntype = (notif.notification_type or "").strip().upper()
    return "high" if ntype in _HIGH_URGENCY_TYPES else "normal"


# 폰 글은 push_text 가 만든다. 아래는 옛 이름으로 부르는 곳을 위해 둔 것이다.
_generic_title = generic_title
_generic_body = generic_body
_clean_customer_name = clean_customer_name
