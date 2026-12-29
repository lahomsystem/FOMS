"""휴대폰 알림 한 건에 실을 내용을 만든다."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from foms.areas.notify.schemas.brain_ask_push import (
    brain_ask_push_text,
    brain_ask_tag,
    is_brain_ask_notification_type,
)
from foms.areas.notify.schemas.cs_draft_link import NOTIFY_DRAFT_READY, cs_draft_chat
from foms.areas.notify.schemas.drawing_deadline_push import (
    NOTIFICATION_TYPE as DRAWING_DEADLINE_DUE,
)
from foms.areas.notify.schemas.drawing_deadline_push import drawing_deadline_push_text
from foms.areas.notify.schemas.drawing_factory_request_push import (
    factory_request_push_text,
    is_factory_request_type,
)
from foms.areas.notify.schemas.facts import read_facts
from foms.areas.notify.schemas.installer_text import PUSH_TYPES as INSTALLER_PUSH_TYPES
from foms.areas.notify.schemas.installer_text import (
    TYPE_PAY_ANSWERED as INSTALLER_PAY_ANSWERED,
)
from foms.areas.notify.schemas.installer_text import pay_inquiry_url
from foms.areas.notify.schemas.installer_text import push_parts as installer_push_parts
from foms.areas.notify.schemas.notice_push import (
    is_notice_notification_type,
    notice_deep_link,
    notice_push_text,
)
from foms.areas.notify.schemas.open_path import open_path
from foms.areas.notify.schemas.partner_push import (
    is_partner_notification_type,
    partner_deep_link,
    partner_push_text,
)
from foms.areas.notify.schemas.proposal_push import (
    erp_action_push_text,
    erp_action_tag,
    is_erp_action_notification_type,
)
from foms.areas.notify.schemas.push_rules import (
    _WORKER_HEALTH_TAG,
    _WORKER_HEALTH_TYPES,
    _clean_customer_name,
)
from foms.areas.notify.schemas.push_text import (
    ANNOUNCEMENT_TYPES,
    merged_production_body,
    order_bound_text,
)
from foms.areas.notify.schemas.types import renotify_again, tag_group
from models import Notification


def _order_bound_text(
    urgent: bool, ntype: str, order_id: int, name: str, title: str = "", facts: Any = None, sender: str = ""
) -> Tuple[str, str]:
    """주문에 걸린 알림의 (제목, 본문) — 만드는 곳은 push_text."""
    return order_bound_text(urgent, ntype, order_id, name, title, facts, sender)


def _special_payload(
    ntype: str, notif: Notification, notif_id: int, row_title: str, partner_recipient: bool,
    construction_day: str = "",
) -> Optional[Dict[str, Any]]:
    """공지 · 시공팀 배정 · 휴무 결과 · AI 할 일 제안 · 물어보기는 각자 모듈이 글을 만든다. 그 밖의 종류면 None."""
    if is_notice_notification_type(ntype):
        title, body = notice_push_text(row_title)
        return {
            "title": title,
            "body": body,
            "tag": f"foms-notice-{notif_id}",
            "data": {"notification_id": notif_id, "deep_link": notice_deep_link(partner_recipient)},
        }
    if ntype in INSTALLER_PUSH_TYPES:
        # 시공 배정 · 휴무 결과 — 시공팀은 목록이 안 보여 코드가 만든 알림 글을 그대로 싣는다(installer_notice_text 설명).
        title, body, link = installer_push_parts(ntype, notif.message, construction_day,
                                                  getattr(notif, "order_id", None), row_title)
        return {"title": title, "body": body, "tag": f"foms-installer-{notif_id}",
                "data": {"notification_id": notif_id, "deep_link": link}}
    if is_erp_action_notification_type(ntype):
        # AI 할 일 제안 승인 대기 — 제목 고정 + '<할 일 이름> · 주문 #<번호>'(손님 이름 · 주소 · 날짜 · 제안 글 없음).
        title, body = erp_action_push_text(notif.message)
        payload = {"title": title, "body": body,
                   "data": {"notification_id": notif_id, "deep_link": open_path(notif_id)}}
        tag = erp_action_tag(notif.message)
        if tag:
            payload["tag"] = tag
        return payload
    if is_brain_ask_notification_type(ntype):
        # 물어보기 [팀에 묻기] — 제목 고정 + '<○○팀>에 물어본 질문이 왔어요'(질문 글 · 묻는 사람 · 답 없음).
        title, body = brain_ask_push_text(row_title)
        payload = {"title": title, "body": body,
                   "data": {"notification_id": notif_id, "deep_link": open_path(notif_id)}}
        tag = brain_ask_tag(notif.message)
        if tag:
            payload["tag"] = tag
        return payload
    return None


def _apply_tag(
    payload: Dict[str, Any], notif: Notification, ntype: str, urgent: bool, partner: bool, row_title: str,
    facts: Dict[str, Any],
) -> None:
    """꼬리표(tag) · 다시 울림(renotify) · 긴급 표지를 종류별로 붙인다."""
    notif_id = int(notif.id)
    if urgent:
        # sw.js notificationclick 이 이 표지를 보고 창을 다시 읽지 않고 빨간 창을 띄운다.
        payload["data"]["urgent"] = True
        payload["requireInteraction"] = True
        payload["tag"] = f"foms-urgent-{notif_id}"
        payload["renotify"] = True
    elif ntype in ANNOUNCEMENT_TYPES:
        # 공지마다 따로 보인다 — 같은 주문에 걸린 공지 둘이 잠금 화면에서 한 줄로 접히지 않게 알림별 tag.
        payload["tag"] = f"foms-announce-{notif_id}"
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
        # 상담마다 같은 tag — 갈아 끼운 새 초안 알림이 잠금화면의 앞 알림을 바꾸고(쌓이지 않음) 다시 울린다.
        payload["tag"] = f"foms-cs-draft-{cs_draft_chat(notif.message)}"
        payload["renotify"] = True
    elif ntype == "MEASURE_SAME_DAY_ADDED":
        # 알림별 tag(주문·날짜당 1건은 outbox dedupe 가 보장): 같은 알림 재배달은 1건으로 접히되
        # 소리는 다시 낸다.
        # requireInteraction 은 긴급(is_urgent) 전용 규칙이라 붙이지 않는다.
        payload["tag"] = f"foms-meas-{notif_id}"
        payload["renotify"] = True
    elif notif.order_id and not partner:
        # 같은 주문의 같은 일(도면 · 시공일 · 생산 변경)은 잠금 화면에서 한 줄로 접힌다. 다시 울리는 것은
        # 할 일이 있는 알림(지방 도면 묻기 · 수정 요청 · 전달 취소 · 취소)과 도면 바로 반영뿐이다.
        payload["tag"] = f"foms-o{int(notif.order_id)}-{tag_group(ntype, row_title, facts)}"
        if renotify_again(ntype, row_title, facts):
            payload["renotify"] = True


def _title_and_body(
    notif: Notification, ntype: str, name: str, facts: Dict[str, Any], row_title: str,
    production_phrases: Optional[List[str]],
) -> Tuple[str, str]:
    """협력사 알림 · 공장 도면 요청 · 도면 마감 · 그 밖의 알림에 맞는 (제목, 본문)."""
    if is_partner_notification_type(ntype):
        # 협력사 알림 문장은 협력사 알림 서비스가 주소 · 메모 없이, 고객 이름을 가려서 만든다.
        return partner_push_text(ntype, notif.message)
    if is_factory_request_type(ntype) and notif.order_id:
        # 공장 도면 수정 요청 · 반려 — 제목 + 번호 · 고객 이름 · 고정 글(사유는 잠금 화면에 싣지 않는다).
        return factory_request_push_text(ntype, int(notif.order_id), name)
    if ntype == DRAWING_DEADLINE_DUE:
        # 도면 마감 — 제목은 코드가 만든 글일 때만 그대로, 본문은 번호 · 고객 이름 · 고정 글(알림 글은 안 읽는다). 여럿을 모은 줄은 번호가 없다.
        return drawing_deadline_push_text(row_title, notif.order_id, name)
    if ntype == "INSTALLER_DAYOFF_CANCELED":
        return row_title, notif.message  # 누가 어느 날을 취소했는지 폰에서 바로 보게 알림 글을 그대로 싣는다.
    oid = int(notif.order_id) if notif.order_id else None
    # 공지(ANNOUNCEMENT · URGENT_ANNOUNCEMENT)만 보낸 사람 이름(created_by_name)을 함께 읽는다 — 제목 "공지 · 이름".
    sender = (getattr(notif, "created_by_name", "") or "") if ntype in ANNOUNCEMENT_TYPES else ""
    title, body = _order_bound_text(bool(notif.is_urgent), ntype, oid, name, row_title, facts, sender)
    if ntype == "PRODUCTION_ORDER_CHANGED" and production_phrases and len(production_phrases) > 1:
        body = merged_production_body(name, oid, production_phrases)
    return title, body


def _build_payload(
    notif: Notification,
    customer_name: str = "",
    *,
    partner_recipient: bool = False,
    production_phrases: Optional[List[str]] = None,
    construction_day: str = "",
) -> Dict[str, Any]:
    """push payload 구성. 알림 row 의 title/message(주소·사유·메모)는 읽지 않는다.

    글은 알림의 사실 칸(``facts``)과 종류로 만든다(``push_text``). 예외: 공지(``FOMS_NOTICE``)는 알림 title(= 공지 제목)을
    본문에 싣고(내용은 싣지 않는다), 관리자 공지(``ANNOUNCEMENT`` · ``URGENT_ANNOUNCEMENT``)도 알림 title
    (= 공지 제목)을 본문에, 보낸 사람 이름(``created_by_name``)을 제목에 싣고(공지 본문 message 는 읽지 않는다),
    물어보기 [팀에 묻기](``BRAIN_ASK_TEAM``)는 알림 title 에서 코드가 만든
    팀 이름만 읽는다. 생산 변경 · 도면 전달 · 지방 도면 묻기는 제목의 정해진 앞머리 글만 종류를 가리는 데 쓴다.
    네이버 취소 · 반품(``NAVER_ORDER_CLAIMED``)은 제목 맨 앞 상태 이름(반품 요청 · 직권취소 완료 등)만 읽는다.

    누르면 열리는 곳(``data.deep_link``)은 ``/erp/notifications/<알림 번호>/open`` 하나다. 협력사 직원용 알림과
    협력사가 받는 공지만 ``/partner`` 주소를 그대로 싣는다(협력사에게는 ``/erp`` 가 막혀 있다).

    :param notif: 알림 row
    :param customer_name: ``_order_customer_name`` 결과. 비어 있으면 주문 번호만 앞에 붙는다.
    :param partner_recipient: 공지 알림을 받는 사람이 협력사 직원이면 True(누르면 ``/partner/notices``).
    :param construction_day: 시공 배정 알림의 시공일(``YYYY-MM-DD``) — 누르면 그날 시공 첫 화면으로 연다.
    :param production_phrases: 같은 주문의 생산 변경 짧은 말들(오래된 것부터, 이 알림 것이 맨 끝). 둘 이상이면 본문에 이어 붙인다.
    """
    urgent = bool(notif.is_urgent)
    ntype = (notif.notification_type or "").strip().upper()
    name = _clean_customer_name(customer_name)
    notif_id = int(notif.id)
    facts = read_facts(notif)
    row_title = getattr(notif, "title", "") or ""
    special = _special_payload(ntype, notif, notif_id, row_title, partner_recipient, construction_day)
    if special is not None:
        return special
    partner = is_partner_notification_type(ntype)
    title, body = _title_and_body(notif, ntype, name, facts, row_title, production_phrases)
    deep_link = partner_deep_link(int(notif.order_id)) if partner and notif.order_id else open_path(notif_id)
    if ntype == INSTALLER_PAY_ANSWERED:
        # 시공팀은 /erp/notifications/<id>/open 을 못 지난다(URL 문지기) — 내 시공비 화면 그 문의로 바로 연다.
        deep_link = pay_inquiry_url(ntype, facts)
    payload: Dict[str, Any] = {
        "title": title,
        "body": body,
        "data": {"notification_id": notif_id, "deep_link": deep_link},
    }
    _apply_tag(payload, notif, ntype, urgent, partner, row_title, facts)
    return payload


def _test_payload() -> Dict[str, Any]:
    """구독 검증용 generic 테스트 payload."""
    return {
        "title": "테스트 알림",
        "body": "푸시 알림이 정상적으로 동작합니다.",
        "data": {"test": True, "deep_link": "/erp/dashboard"},
    }


def _payload_for_recipient(base: Dict[str, Any], unread: int) -> str:
    """기본 payload 를 복사해 수신자별 ``data.unread_count`` 를 넣고 JSON 으로 만든다.

    ``payload.badge`` 는 이미 아이콘 URL 이라 숫자는 ``unread_count`` 라는 다른 이름을 쓴다.
    """
    payload = dict(base)
    payload["data"] = dict(base.get("data") or {}, unread_count=int(unread))
    return json.dumps(payload, ensure_ascii=False)
