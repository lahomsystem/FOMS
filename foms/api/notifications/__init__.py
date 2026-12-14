"""
ERP 알림 API: 목록/배지/읽음/보관/확인 처리.

Phase 0B: 읽음/보관/확인의 SSOT 를 사용자별 `notification_user_states` 로 전환.
공유 `Notification` row 는 append-only 콘텐츠로만 취급하고, per-user 상태(read/archive/ack)
는 절대 공유 row 를 오염시키지 않는다. 모든 write 는 same-origin 헤더 guard 를 통과해야 한다.
"""
import datetime as dt_mod
from foms.services.error_logging import log_handled_exception
import time
from typing import Any
from urllib.parse import quote

from flask import Blueprint, g, jsonify, request, session
from sqlalchemy import func, or_

from foms.web.auth import log_access, login_required
from foms.services.audit_message_display import describe_action, describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.integrations.naver_commerce.constants import ACTOR_USERNAME, OWNER_USERNAME
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.auth.freelancer_scope import FREELANCER_URGENT_TARGET_MSG, FREELANCER_URGENT_TARGET_TEAMS
from foms.services.notifications.measure_same_day_payload import measure_same_day_link
from foms.services.notifications.muted_teams import is_notification_muted, user_id_is_muted
from foms.services.notifications.cs_draft_link import NOTIFY_DRAFT_READY, cs_send_link
from foms.services.notifications.drawing_deadline_push import drawing_deadline_deep_link, is_drawing_deadline_type
from foms.services.notifications.drawing_factory_request_push import factory_request_deep_link, is_factory_request_type
from foms.services.notifications.notice_push import is_notice_notification_type, notice_deep_link
from foms.services.notifications.regional_missing_alert import NOTIFICATION_TYPE as REGIONAL_MISSING_NOTIFICATION
from foms.services.notifications.haud_consult_alert import NOTIFICATION_TYPE as HAUD_CONSULT_NOTIFICATION
from foms.services.notifications.haud_consult_alert import desk_link_from_message
from foms.services.orders.regional_missing_orders import MISSING_ORDERS_URL
from foms.services.brain.chat_team_ask import BRAIN_ASK_TEAM_TYPE, team_ask_link
from foms.services.notifications.brain_change_notice import BRAIN_CHANGE_REQUEST_TYPE, request_link
from foms.services.notifications.erp_action_push import ERP_ACTION_PROPOSAL_TYPE, erp_action_deep_link
from foms.services.notifications.production_defect_notice import NOTIFICATION_TYPE as PRODUCTION_DEFECT_ALERT
from foms.services.production.nav_target import PRODUCTION_DEFECTS_HREF
from foms.services.production.floor_alarm_text import LIKE_ESCAPE as FLOOR_LIKE_ESCAPE, LIKE_PATTERN as FLOOR_LIKE_PATTERN
from foms.services.production.part_access import is_part_admin
from foms.services.notifications.recipients import (
    INTERNAL_USERS_ONLY,
    broad_recipient_ids,
    fan_out_new_notification,
    manager_name_recipient_ids,
    team_condition,
)
from foms.services.request_write_guard import require_same_origin_write
from foms.services.sidefx_outbox import enqueue_side_effect
from db import get_db
from models import (
    Notification,
    NotificationDeliveryStatus,
    NotificationEvent,
    NotificationEventType,
    NotificationRecipientSource,
    NotificationUserState,
    Order,
    User,
)

notifications_bp = Blueprint(
    "notifications",
    __name__,
    url_prefix="/erp/api",
)

# 알림 write 엔드포인트 공용 same-origin guard 헤더.
NOTIFICATION_WRITE_HEADER = "X-FOMS-Notification-Write"
notification_write_guard = require_same_origin_write(NOTIFICATION_WRITE_HEADER)

# 배지 카운트 캐시: user_id -> (count, expiry_unix_ts). DB 부하 감소용.
_badge_cache = {}
BADGE_CACHE_TTL_SECONDS = 30


def reset_badge_cache_for_tests():
    """테스트 격리용 — 알림 종 배지 캐시(사용자 id 열쇠 · 30초)를 비운다. 시험은 테스트마다 id 를 1 부터 다시 매긴다."""
    _badge_cache.clear()


def _invalidate_badge_cache(user_id):
    """사용자별 배지 캐시 무효화 (읽음 처리 시 호출)."""
    if user_id is not None:
        _badge_cache.pop(user_id, None)


def invalidate_badge_cache_for_user_ids(user_ids):
    """여러 사용자의 배지 캐시를 한 번에 무효화."""
    if not user_ids:
        return
    for uid in user_ids:
        try:
            _invalidate_badge_cache(int(uid))
        except (TypeError, ValueError):
            continue


def resolve_notification_recipient_user_ids(
    db, target_type=None, target_team=None, target_manager_name=None,
    target_user_ids=None, include_admin=True, target_role=None, order_id=None
):
    """알림 타겟 기준으로 수신 사용자 ID 집합을 계산(실시간 소켓 전송 · 배지 무효화 대상).

    target_type:
      ALL  -> 전체 활성 사용자
      ROLE -> target_role 역할의 활성 사용자 (NOTIF-ROLE-01)
      TEAM -> target_team 기준
      USER -> target_user_ids 직접 지정
      ORDER/None -> 기존 방식 (target_team/target_manager_name)

    `resolve_recipients_for_notification`(state 물질화)과 같은 공통 규칙(``recipients.broad_recipient_ids`` ·
    ``recipients.manager_name_recipient_ids``)만 쓴다 — 넓은 경로는 협력사 · 켜진 프리랜서를 빼고, 담당 이름
    경로의 프리랜서는 ``order_id`` 주문에 연결 줄이 있어야 받는다(FCOMM-01 겹 5 · 검수 A4). 그래야 소켓 전송 ·
    배지 무효화 대상이 실제 state 수신자와 어긋나지 않는다. ``include_admin`` 은 관리자(ADMIN)를 더한다.
    """
    ttype = (target_type or "").strip().upper()

    if ttype == "ALL":
        return broad_recipient_ids(db)

    role = (target_role or "").strip().upper()
    if ttype == "ROLE" and role:
        return broad_recipient_ids(db, func.upper(User.role) == role)

    if ttype == "USER" and target_user_ids:
        out = set()
        for uid in target_user_ids:
            try:
                out.add(int(uid))
            except (TypeError, ValueError):
                continue
        return out

    # MEASURE 표기 계정도 영업(SALES)으로 받는다 — recipients 팀 경로와 같은 집합(배지 무효화 일치).
    broad = []
    team_cond = team_condition(target_team)
    if team_cond is not None:
        broad.append(team_cond)
    if include_admin:
        broad.append(User.role == "ADMIN")
    out = broad_recipient_ids(db, or_(*broad)) if broad else set()
    # MULTI-MGR-01: "김의종, 한용희" = 담당자 여러 명(recipients 와 같은 규칙).
    out |= manager_name_recipient_ids(db, target_manager_name, order_id)
    return out


def _parse_history_time(value):
    """도면 히스토리 문자열 시각을 datetime으로 파싱."""
    if not value:
        return None
    try:
        return dt_mod.datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _build_drawing_event_key(idx, event):
    """도면 이벤트 고유 키 생성."""
    action = str((event or {}).get("action") or "")
    at = str((event or {}).get("at") or (event or {}).get("transferred_at") or "")
    by_user_id = str((event or {}).get("by_user_id") or "")
    return f"{idx}:{action}:{at}:{by_user_id}"


def _resolve_notification_deep_link(
    notification: Any, order_structured_data: Any, recipient: User | None = None,
) -> dict[str, Any]:
    """알림·주문 데이터·조회 수신자로 작업 화면 링크를 계산해 반환. 추가 쿼리 없음."""
    n_type = str(getattr(notification, "notification_type", "") or "").upper()
    oid = getattr(notification, "order_id", None)

    if n_type == REGIONAL_MISSING_NOTIFICATION:
        return {
            "deep_tab": None, "deep_event_id": None, "deep_target_no": None,
            "deep_link_url": MISSING_ORDERS_URL,
        }

    if n_type == HAUD_CONSULT_NOTIFICATION:
        # 하우드 상담 새 글 — 알림 글 둘째 줄의 채널톡 상담 주소로 연다(질의 0).
        return {
            "deep_tab": None, "deep_event_id": None, "deep_target_no": None,
            "deep_link_url": desk_link_from_message(getattr(notification, "message", None)),
        }

    if n_type == "URGENT_MENTION" and oid and (getattr(recipient, "team", None) or "").strip().upper() == "DRAWING":
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": f"/erp/drawing-workbench/{oid}",
        }

    if n_type == "REGIONAL_SHARE_ASK" and oid:
        # 지방 주문 도면 자동 보내기 — 폰 알림과 같은 곳(지방 주문 대시보드의 그 주문, 주문번호 = 주문 id).
        return {
            "deep_tab": None, "deep_event_id": None, "deep_target_no": None,
            "deep_link_url": f"/regional_dashboard?search_query={int(oid)}",
        }

    if n_type == "SHIPMENT_ORDER_CHANGED" and oid:
        # Notification 모델에는 링크/날짜 컬럼이 없다 — 링크는 이미 로드한 주문
        # structured_data 에서 읽는 시점에 파생한다(추가 쿼리 0).
        from foms.services.notifications.shipment_change import shipment_change_deep_link

        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": shipment_change_deep_link(order_structured_data),
        }

    if n_type == "SHIPMENT_LOAD_CHANGED":
        # 상차지 바뀜 — 시공 담당 폰 알림과 같은 곳(출고 탭 '내 주문')으로 연다.
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": "/erp/shipment",
        }

    if n_type == "DRAWING_AGENT_NOTE":
        # AI 도면팀원 주간 노트(주문 없음) — 노트 화면으로 연다(설계서 2026-10-27-drawing-ai-teammate-spec A3).
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": "/erp/drawing-workbench/agent-note",
        }

    if n_type == BRAIN_CHANGE_REQUEST_TYPE:
        # 문장으로 고치기 반영 알림(설계서 2026-11-18 4절) — 그 묶음 화면. 알림 글에서 주소만 읽는다(질의 0).
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": request_link(getattr(notification, "message", None)),
        }

    if n_type == BRAIN_ASK_TEAM_TYPE:
        # 물어보기 [○○팀에 묻기](접목판 점검 2차 w2-19 · D233) — 물어보기 화면의 그 질문. 알림 글에서 주소만 읽는다(질의 0).
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": team_ask_link(getattr(notification, "message", None)),
        }

    if n_type == ERP_ACTION_PROPOSAL_TYPE:
        # AI 할 일 제안 승인 대기(접목판 3.14) — 폰 알림과 같은 곳(그 제안의 승인 대기). 알림 글에서 번호만 읽는다(질의 0).
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": erp_action_deep_link(getattr(notification, "message", None)),
        }

    if is_notice_notification_type(n_type):
        # 공지 폰 알림(공지 설계서 §7) — 폰 알림과 같은 곳: 협력사 직원은 협력사 공지 목록, 본사 직원은 공지 목록.
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": notice_deep_link(getattr(recipient, "partner_org_id", None) is not None),
        }

    if n_type == NOTIFY_DRAFT_READY:
        # AI 상담 초안(주문 없음, 플랜 C10-5) — 알림 글의 [보내기] 화면 같은 출처 경로(폰 알림과 같은 곳).
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": cs_send_link(getattr(notification, "message", None)),
        }

    if n_type == "MEASURE_SAME_DAY_ADDED" and oid:
        # 알림 벨 목록도 폰 알림과 같은 곳(그날 실측 목록의 그 줄)으로 연다.
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": measure_same_day_link(oid, getattr(notification, "created_at", None)),
        }

    if n_type == "SALES_COMMISSION_DEDUCTION":
        # 프리랜서 영업 차감(FCOMM-01 §7) — 폰 알림과 같은 곳(내 수수료 화면)으로 연다.
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": f"/erp/my-commission?order={oid}" if oid else "/erp/my-commission",
        }

    if n_type == "SALES_ORDER_ASSIGNED" and oid:
        # 프리랜서 배정 알림(FCOMM-01 §7) — 폰 알림과 같은 곳(모바일 주문 상세)으로 연다.
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": f"/erp/orders/{oid}/mobile",
        }

    if n_type in ("AS_DRAWING_REQUEST", "AS_DRAWING_REVISION") and oid:
        # 완료 주문 AS 도면 — 폰 알림과 같은 곳(작업실 실행판 AS 도면 카드)으로 연다.
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": f"/erp/drawing-workbench/{oid}",
        }

    if is_factory_request_type(n_type):
        # 공장 도면 수정 요청 · 반려(설계서 2026-11-25 §6) — 폰 알림과 같은 곳(요청 = 작업실 요청사항 칸, 반려 = 생산 '바뀐 것').
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": factory_request_deep_link(n_type, oid),
        }

    if n_type == PRODUCTION_DEFECT_ALERT:
        # 생산 불량(설계서 2026-12-01 불량 모아 보기 §5-3) — 폰 알림과 같은 곳(생산 첫 화면 '불량' 탭).
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": PRODUCTION_DEFECTS_HREF,
        }

    if is_drawing_deadline_type(n_type) and oid:
        # 도면 마감 알림(설계서 2026-11-22-production-drawing-arrival-upgrade §9-5) — 폰 알림과 같은 곳(도면 작업실 그 주문).
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": drawing_deadline_deep_link(oid),
        }

    if n_type not in ("DRAWING_TRANSFERRED", "DRAWING_REVISION", "ERP_ORDER_CHANGED") or not oid:
        return {
            "deep_tab": None,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": None,
        }

    if n_type == "ERP_ORDER_CHANGED":
        target_action = "ERP_ORDER_CHANGED"
        target_tab = "timeline"
    elif n_type == "DRAWING_TRANSFERRED":
        target_action = "TRANSFER"
        target_tab = "timeline"
    else:
        target_action = "REQUEST_REVISION"
        target_tab = "requests"
    history = list(((order_structured_data or {}).get("drawing_transfer_history", []) or []))
    if not history:
        return {
            "deep_tab": target_tab,
            "deep_event_id": None,
            "deep_target_no": None,
            "deep_link_url": f"/erp/drawing-workbench/{oid}?tab={target_tab}",
        }

    created_at = getattr(notification, "created_at", None)
    matched = None
    matched_idx = -1
    best_score = None

    for idx, h in enumerate(history):
        if not isinstance(h, dict):
            continue
        if str(h.get("action") or "") != target_action:
            continue
        h_dt = _parse_history_time(h.get("at") or h.get("transferred_at"))
        if created_at and h_dt:
            score = abs((created_at - h_dt).total_seconds())
        else:
            score = float("inf")
        if best_score is None or score < best_score:
            best_score = score
            matched = h
            matched_idx = idx

    if matched is None:
        for idx in range(len(history) - 1, -1, -1):
            h = history[idx]
            if isinstance(h, dict) and str(h.get("action") or "") == target_action:
                matched = h
                matched_idx = idx
                break

    deep_event_id = _build_drawing_event_key(matched_idx, matched) if matched is not None and matched_idx >= 0 else None
    deep_target_no = None
    if isinstance(matched, dict):
        try:
            deep_target_no = int(matched.get("target_drawing_number") or matched.get("replace_target_number") or 0) or None
        except (TypeError, ValueError):
            deep_target_no = None

    query_parts = [f"tab={target_tab}"]
    if deep_event_id:
        query_parts.append(f"event_id={quote(str(deep_event_id), safe='')}")
    if deep_target_no:
        query_parts.append(f"target_no={deep_target_no}")
    deep_link_url = f"/erp/drawing-workbench/{oid}?{'&'.join(query_parts)}"
    return {
        "deep_tab": target_tab,
        "deep_event_id": deep_event_id,
        "deep_target_no": deep_target_no,
        "deep_link_url": deep_link_url,
    }


def _record_event(
    db, notification_id, event_type, *,
    user_state_id=None, actor_user_id=None, recipient_user_id=None, metadata=None,
):
    """append-only `notification_events` 감사 로그 1건 추가(flush 는 호출자 책임)."""
    db.add(NotificationEvent(
        notification_id=notification_id,
        user_state_id=user_state_id,
        actor_user_id=actor_user_id,
        recipient_user_id=recipient_user_id,
        event_type=event_type,
        metadata_json=metadata,
    ))


def _owner_state(db, notification_id, user_id):
    """(notification_id, user_id) owner state row 조회. 없으면 None."""
    return (
        db.query(NotificationUserState)
        .filter(
            NotificationUserState.notification_id == notification_id,
            NotificationUserState.user_id == user_id,
        )
        .first()
    )


def _user_can_access_order_urgent(user, order):
    """긴급 호출(멘션/대상조회) sender·target-list 게이트 = Order read scope.

    URGENT-CALL-01(§5.2, report line 157): "Order read scope/participant인 authenticated
    actor에게 허용하므로 관련 주문을 조회할 수 있는 VIEWER도 쓸 수 있다." FOMS read scope
    는 전역(§2.1 line 144)이므로 인증 active 사용자면 team·assignment 무관하게 통과한다.
    participant/target/rate 재검사는 각 route 가 담당한다. CHANNEL-AUTH-01 `user_can_read_order`
    를 단일 chokepoint 로 재사용한다(지연 import 로 순환 의존 회피).
    """
    from foms.services.orders.order_mutation_policy import user_can_read_order

    return user_can_read_order(user, order)


def _urgent_target_payload(u: User) -> dict[str, Any]:
    """긴급 호출 대상 사용자 표시용 dict."""
    from foms.web.auth import TEAMS

    selection_team = "_ETC" if u.username in (ACTOR_USERNAME, OWNER_USERNAME) else u.team
    return {"id": u.id, "name": u.name, "team": u.team, "role": u.role,
            "selection_team": selection_team, "team_label": TEAMS.get(selection_team) or "기타"}


@notifications_bp.route("/notifications", methods=["GET"])
@login_required
def api_notifications_list():
    """현재 사용자의 알림 목록 조회(user_states 기준). unread_only, limit 지원."""
    try:
        db = get_db()
        user_id = session.get("user_id")
        user = getattr(g, "current_user", None)

        if not user:
            return jsonify({"success": False, "message": "사용자 정보를 찾을 수 없습니다."}), 404

        if is_notification_muted(user):  # 시공팀은 알림을 받지 않는다(muted_teams)
            return jsonify({"success": True, "notifications": [], "unread_count": 0})
        unread_only = request.args.get("unread_only", "false").lower() == "true"
        limit = int(request.args.get("limit", 20))

        query = (
            db.query(Notification, NotificationUserState)
            .join(
                NotificationUserState,
                NotificationUserState.notification_id == Notification.id,
            )
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.archived_at.is_(None),
            )
        )
        if unread_only:
            query = query.filter(NotificationUserState.read_at.is_(None))

        query = query.order_by(Notification.created_at.desc()).limit(limit)
        rows = query.all()

        unread_count = (
            db.query(func.count(NotificationUserState.id))
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.archived_at.is_(None),
                NotificationUserState.read_at.is_(None),
            )
            .scalar()
            or 0
        )

        order_ids = list({int(n.order_id) for (n, _s) in rows if n.order_id is not None})
        order_map = {}
        if order_ids:
            order_rows = db.query(Order.id, Order.structured_data).filter(Order.id.in_(order_ids)).all()  # perf-ok: order_ids from paginated notifications
            for oid, sd in order_rows:
                order_map[int(oid)] = _ensure_dict(sd)

        notif_payloads = []
        for n, state in rows:
            row = n.to_dict()
            # per-user 상태로 덮어쓰기: 공유 row 의 is_read/read_at 은 사용하지 않는다.
            row["is_read"] = state.read_at is not None
            row["read_at"] = format_datetime_kst(state.read_at)
            row["archived_at"] = format_datetime_kst(state.archived_at)
            row["ack_at"] = format_datetime_kst(state.ack_at)
            sd = order_map.get(n.order_id, {}) if n.order_id else {}
            deep = _resolve_notification_deep_link(n, sd, recipient=user)
            row.update(deep)
            notif_payloads.append(row)

        return jsonify({
            "success": True,
            "notifications": notif_payloads,
            "unread_count": int(unread_count),
        })
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/notifications/badge", methods=["GET"])
@login_required
def api_notifications_badge():
    """알림 배지 카운트(미읽음 user_states 수). 사용자별 30초 캐시로 DB 부하 완화."""
    try:
        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"success": True, "count": 0})

        now_ts = time.time()
        cached = _badge_cache.get(user_id)
        if cached is not None and cached[1] > now_ts:
            return jsonify({"success": True, "count": cached[0]})

        db = get_db()
        if user_id_is_muted(db, user_id):
            return jsonify({"success": True, "count": 0})
        count = (
            db.query(func.count(NotificationUserState.id))
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.archived_at.is_(None),
                NotificationUserState.read_at.is_(None),
            )
            .scalar()
            or 0
        )
        count = int(count)
        _badge_cache[user_id] = (count, now_ts + BADGE_CACHE_TTL_SECONDS)
        return jsonify({"success": True, "count": count})
    except Exception:
        return jsonify({"success": True, "count": 0})


# 끊긴 동안 온 확인창(interrupt) 알림을 다시 띄우기 위한 재조회 대상 유형.
# 도면 수정 요청은 대상이 아니다(도면 확인창 동작 불변).
_PENDING_INTERRUPT_TYPES = ("MEASURE_SAME_DAY_ADDED",)
_PENDING_INTERRUPT_LIMIT = 5


@notifications_bp.route("/notifications/pending-interrupts", methods=["GET"])
@login_required
def api_notifications_pending_interrupts():
    """내(본인) 미확인 interrupt 알림 — 재연결·화면 복귀 때 확인창을 다시 띄운다.

    조건: 본인 state, ack·보관 안 됨, 오늘(KST 0시) 이후 생성, 오래된 것부터 최대 5건.
    화면 payload 는 socket emit 과 같은 빌더(`build_measure_same_day_payload`) 하나로 만든다.
    """
    try:
        from foms.services.datetime_kst import get_today_kst, to_utc_naive
        from foms.services.notifications.measure_same_day import (
            build_measure_same_day_payload,
        )
        from foms.services.order_date_sync import collect_order_schedule_date_specs

        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"success": True, "data": {"items": []}, "error": None})

        today_start_utc = to_utc_naive(
            dt_mod.datetime.combine(get_today_kst(), dt_mod.time.min),
            assume_utc_if_naive=False,
        )
        db = get_db()
        if user_id_is_muted(db, user_id):
            return jsonify({"success": True, "data": {"items": []}, "error": None})
        notifications = (
            db.query(Notification)
            .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.ack_at.is_(None),
                NotificationUserState.archived_at.is_(None),
                Notification.notification_type.in_(_PENDING_INTERRUPT_TYPES),
                Notification.created_at >= today_start_utc,
            )
            .order_by(Notification.created_at.asc(), Notification.id.asc())
            .limit(_PENDING_INTERRUPT_LIMIT * 4)  # 아래에서 지난 주문을 거른 뒤 5건으로 자른다
            .all()
        )
        order_ids = {int(n.order_id) for n in notifications if n.order_id}
        orders_by_id = {}
        if order_ids:
            orders_by_id = {
                o.id: o for o in db.query(Order).filter(Order.id.in_(order_ids)).all()
            }

        today_iso = get_today_kst().isoformat()

        def _still_today(order) -> bool:
            # 삭제·취소됐거나 실측일에서 오늘이 빠진 주문은 다시 띄우지 않는다.
            if getattr(order, "deleted_at", None):
                return False
            if str(getattr(order, "status", "") or "").upper() in ("DELETED", "CANCELLED"):
                return False
            return any(
                spec.get("kind") == "measurement" and str(spec.get("date") or "") == today_iso
                for spec in collect_order_schedule_date_specs(order)
            )

        items = []
        for n in notifications:
            order = orders_by_id.get(n.order_id)
            if order is None or not _still_today(order):
                continue
            items.append(
                build_measure_same_day_payload(
                    order,
                    notification_id=n.id,
                    added_by=n.created_by_name or "",
                    added_at=n.created_at,
                )
            )
            if len(items) >= _PENDING_INTERRUPT_LIMIT:
                break
        return jsonify({"success": True, "data": {"items": items}, "error": None})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500


# 끊긴 동안·창이 닫힌 동안 온 긴급(is_urgent) 알림을 다시 띄우기 위한 재조회 범위.
_PENDING_URGENT_LIMIT = 5
_PENDING_URGENT_WINDOW = dt_mod.timedelta(hours=24)


@notifications_bp.route("/notifications/pending-urgent", methods=["GET"])
@login_required
def api_notifications_pending_urgent():
    """내(본인) 미확인 긴급 알림 — 재연결·화면 복귀·PC 팝업 클릭 때 빨간 창을 다시 띄운다.

    조건: 본인 state, ack·보관 안 됨, ``is_urgent``, 최근 24시간, 오래된 것부터 최대 5건.
    """
    try:
        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"success": True, "data": {"items": []}, "error": None})

        since = now_utc_naive() - _PENDING_URGENT_WINDOW
        db = get_db()
        if user_id_is_muted(db, user_id):
            return jsonify({"success": True, "data": {"items": []}, "error": None})
        query = (
            db.query(Notification)
            .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.ack_at.is_(None),
                NotificationUserState.archived_at.is_(None),
                Notification.is_urgent.is_(True),
                Notification.created_at >= since,
            )
        )
        if is_part_admin(getattr(g, "current_user", None)):  # 관리자는 생산 사이렌을 받지 않는다(사장님 2026-12-14) — 이미 받아 둔 것도 다시 띄우지 않는다
            query = query.filter(~Notification.notification_type.like(FLOOR_LIKE_PATTERN, escape=FLOOR_LIKE_ESCAPE))
        notifications = (
            query
            .order_by(Notification.created_at.asc(), Notification.id.asc())
            .limit(_PENDING_URGENT_LIMIT)
            .all()
        )
        items = [
            {
                "urgent": True,
                "notification_id": int(n.id),
                "notification_type": n.notification_type,
                "title": n.title or "",
                "message": n.message or "",
                "order_id": int(n.order_id) if n.order_id else None,
                "created_by_name": n.created_by_name or "",
            }
            for n in notifications
        ]
        return jsonify({"success": True, "data": {"items": items}, "error": None})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500


@notifications_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
@notification_write_guard
def api_notification_mark_read(notification_id):
    """알림 읽음 처리(owner state 기준). 없으면 404, 이미 읽음이면 no-op."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        state = _owner_state(db, notification_id, user_id)
        if not state:
            return jsonify({"success": False, "message": "알림을 찾을 수 없습니다."}), 404

        if state.read_at is None:
            now = now_utc_naive()
            state.read_at = now
            _record_event(
                db, notification_id, NotificationEventType.READ,
                user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
            )
            # 호환 dual-write: USER 전용 소유 알림만 legacy 필드 갱신. 공유 row 는 금지.
            notification = db.query(Notification).filter(Notification.id == notification_id).first()
            if (
                notification is not None
                and notification.target_type == "USER"
                and notification.target_user_id == user_id
            ):
                notification.is_read = True
                notification.read_at = now
                notification.read_by_user_id = user_id

        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": "알림을 읽음 처리했습니다."})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/notifications/read-all", methods=["POST"])
@login_required
@notification_write_guard
def api_notifications_mark_all_read():
    """현재 사용자의 미읽음·미보관 user_states 전체 읽음 처리."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        base_filter = (
            NotificationUserState.user_id == user_id,
            NotificationUserState.read_at.is_(None),
            NotificationUserState.archived_at.is_(None),
        )
        rep_nid = (
            db.query(NotificationUserState.notification_id)
            .filter(*base_filter)
            .order_by(NotificationUserState.notification_id.desc())
            .first()
        )
        now = now_utc_naive()
        updated = (
            db.query(NotificationUserState)
            .filter(*base_filter)
            .update({NotificationUserState.read_at: now}, synchronize_session=False)
        )
        if updated and rep_nid is not None:
            _record_event(
                db, int(rep_nid[0]), NotificationEventType.READ,
                actor_user_id=user_id, recipient_user_id=user_id,
                metadata={"bulk": True, "count": int(updated)},
            )

        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": f"{updated}개 알림을 읽음 처리했습니다.", "count": updated})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/notifications/<int:notification_id>/archive", methods=["POST"])
@login_required
@notification_write_guard
def api_notification_archive(notification_id):
    """알림 보관 처리(owner state 기준). 목록에서 제거된다."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        state = _owner_state(db, notification_id, user_id)
        if not state:
            return jsonify({"success": False, "message": "알림을 찾을 수 없습니다."}), 404

        if state.archived_at is None:
            state.archived_at = now_utc_naive()
            _record_event(
                db, notification_id, NotificationEventType.ARCHIVE,
                user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
            )

        log_access(
            describe_action("NOTIFICATION_ARCHIVED", target_label=f"알림 #{notification_id}"),
            user_id,
            auto_commit=False,
            action="NOTIFICATION_ARCHIVED", target_type="notification",
            target_id=int(notification_id), detail={"bulk": False},
        )
        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": "알림을 보관했습니다."})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/notifications/archive-all", methods=["POST"])
@login_required
@notification_write_guard
def api_notifications_archive_all():
    """현재 사용자의 미보관 user_states 전체 보관 처리."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        base_filter = (
            NotificationUserState.user_id == user_id,
            NotificationUserState.archived_at.is_(None),
        )
        rep_nid = (
            db.query(NotificationUserState.notification_id)
            .filter(*base_filter)
            .order_by(NotificationUserState.notification_id.desc())
            .first()
        )
        now = now_utc_naive()
        updated = (
            db.query(NotificationUserState)
            .filter(*base_filter)
            .update({NotificationUserState.archived_at: now}, synchronize_session=False)
        )
        if updated and rep_nid is not None:
            _record_event(
                db, int(rep_nid[0]), NotificationEventType.ARCHIVE,
                actor_user_id=user_id, recipient_user_id=user_id,
                metadata={"bulk": True, "count": int(updated)},
            )

        log_access(
            describe_action("NOTIFICATION_ARCHIVED", target_label="알림", note=f"{updated}건 일괄"),
            user_id,
            auto_commit=False,
            action="NOTIFICATION_ARCHIVED", target_type="notification", target_id=None,
            detail={"bulk": True, "count": int(updated)},
        )
        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": f"{updated}개 알림을 보관했습니다.", "count": updated})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/notifications/<int:notification_id>/ack", methods=["POST"])
@login_required
@notification_write_guard
def api_notification_ack(notification_id):
    """긴급(P0) 알림 확인(ack) 처리(owner state 기준). read 와 독립, idempotent."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        state = _owner_state(db, notification_id, user_id)
        if not state:
            return jsonify({"success": False, "message": "알림을 찾을 수 없습니다."}), 404

        if state.ack_at is None:
            state.ack_at = now_utc_naive()
            state.last_delivery_status = NotificationDeliveryStatus.ACK
            _record_event(
                db, notification_id, NotificationEventType.ACK,
                user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
            )

        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": "긴급 알림을 확인했습니다."})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/notifications/delete-all", methods=["POST"])
@login_required
@notification_write_guard
def api_notifications_delete_all():
    """관리자 전용 - 공유 Notification row 하드 삭제(운영 정리용)."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")
        user = getattr(g, "current_user", None)

        if not user or str(getattr(user, "role", "") or "").upper() != "ADMIN":
            return jsonify({"success": False, "message": "권한이 없습니다."}), 403

        deleted = db.query(Notification).delete(synchronize_session="fetch")
        log_access(
            describe_action("NOTIFICATIONS_DELETED", target_label="알림",
                            note=f"{deleted}건 하드 삭제"),
            user_id,
            auto_commit=False,
            action="NOTIFICATIONS_DELETED", target_type="notification", target_id=None,
            detail={"count": int(deleted)},
        )
        db.commit()
        _badge_cache.clear()
        return jsonify({"success": True, "message": f"{deleted}개 알림을 삭제했습니다.", "count": deleted})
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception:
                log_handled_exception("notifications rollback")
        return jsonify({"success": False, "message": str(e)}), 500


def _freelancer_urgent_target_ok(u: User) -> bool:
    """켜진 프리랜서가 부를 수 있는 사람 — 내 주문을 맡는 팀(``FREELANCER_URGENT_TARGET_TEAMS``) 직원, 시스템 계정 빼고."""
    return (str(u.team or "").strip().upper() in FREELANCER_URGENT_TARGET_TEAMS
            and u.username not in (ACTOR_USERNAME, OWNER_USERNAME))


def _urgent_targets_payload(db, user_id, *, freelancer: bool = False):
    """긴급 호출 후보 목록 — 활성 사용자 전원(자기 자신 제외), 팀 표시순→이름순.

    ``/urgent-targets`` 가 쓴다(옛 주문 문맥 ``/orders/<id>/urgent-targets`` 는 2026-10-06 삭제 —
    운영 기록 4일간 호출 0건). 각 항목에 team_label(팀 라벨, 팀 미등록/미상=기타)을 붙인다.

    ``freelancer`` (켜진 프리랜서, FCOMM-01): 창은 사람을 골라 보내므로 이름은 남기되, 내 주문을 맡는 팀 직원만
    주고 직급(role)은 뺀다 — 직원 명단 · 팀 · 직급 전체가 바깥 사람에게 나가지 않게.
    """
    # 팀 표시순·라벨은 auth 사용자관리와 동일한 TEAMS SSOT 를 따른다.
    # (지연 import 로 auth↔notifications 순환 의존 회피)
    from foms.web.auth import TEAMS

    # 활성 사용자 1회 조회(N+1 없음), 자기 자신만 제외하고 등록 인원 전체를 후보로 연다.
    # 운영 규모상 상한 500 으로 bound.
    active_users = db.query(User).filter(User.is_active == True, INTERNAL_USERS_ONLY).limit(500).all()  # perf-ok: bounded active-user candidate scan
    targets = [
        _urgent_target_payload(u)
        for u in active_users
        if u.id != user_id and not is_notification_muted(u)  # 시공팀은 알림을 받지 않아 부를 수 없다
        and (not freelancer or _freelancer_urgent_target_ok(u))
    ]
    if freelancer:
        for t in targets:
            t.pop("role", None)
    # 팀 미등록/미상(=기타)은 TEAMS 뒤로, 같은 팀은 이름순. JS 는 이 순서대로 그룹핑한다.
    team_index = {code: idx for idx, code in enumerate(TEAMS)}
    targets.sort(key=lambda t: (
        team_index.get(t["selection_team"], len(team_index)),
        str(t["name"] or ""),
    ))
    return targets


@notifications_bp.route("/urgent-targets", methods=["GET"])
@login_required
def api_urgent_targets():
    """주문 없는 긴급 호출 후보 목록 — 맨 위 줄 ⚡ 창(SPEC 2026-10-01 §3.2).

    로그인한 활성 사용자면 누구나 받는다(⚡ 는 모든 직원에게 보인다 — 사용자 결정 2).
    """
    try:
        db = get_db()
        user = getattr(g, "current_user", None)
        if not user:
            return jsonify({"success": False, "message": "사용자 정보를 찾을 수 없습니다."}), 404
        targets = _urgent_targets_payload(db, session.get("user_id"), freelancer=is_list_freelancer(user))
        return jsonify({"success": True, "targets": targets})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/notifications/send", methods=["POST"])
@login_required
@notification_write_guard
def api_notifications_send():
    """관리자/매니저 전용 - 공지/알림 발송.

    target_type:
      ALL  -> 전체 사용자에게 레코드 복제
      TEAM -> 특정 팀 대상 사용자에게 레코드 복제
      USER -> target_user_ids 목록에 레코드 복제
    """
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")
        user = getattr(g, "current_user", None)
        if not user or user.role not in ("ADMIN", "MANAGER"):
            return jsonify({"success": False, "message": "권한이 없습니다."}), 403

        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        message = (data.get("message") or "").strip()
        is_urgent = bool(data.get("is_urgent"))
        target_type = (data.get("target_type") or "ALL").strip().upper()
        target_team_val = (data.get("target_team") or "").strip().upper() or None
        target_user_ids_raw = data.get("target_user_ids") or []
        order_id_val = data.get("order_id")

        if not title:
            return jsonify({"success": False, "message": "제목을 입력해주세요."}), 400
        if target_type not in ("ALL", "TEAM", "USER"):
            return jsonify({"success": False, "message": "대상 유형이 올바르지 않습니다."}), 400
        if target_type == "TEAM" and not target_team_val:
            return jsonify({"success": False, "message": "팀을 선택해주세요."}), 400
        if target_type == "USER" and not target_user_ids_raw:
            return jsonify({"success": False, "message": "사용자를 선택해주세요."}), 400

        ntype = "URGENT_ANNOUNCEMENT" if is_urgent else "ANNOUNCEMENT"

        recipient_ids = resolve_notification_recipient_user_ids(
            db,
            target_type=target_type,
            target_team=target_team_val,
            target_user_ids=target_user_ids_raw,
            include_admin=True,
        )
        if not recipient_ids:
            return jsonify({"success": False, "message": "수신 대상자가 없습니다."}), 400

        # 전체/팀/개인 발송 시 수신자별 레코드 생성. 각 레코드는 해당 수신자 전용이므로
        # target_type 을 'USER' 로 저장해, 브리핑 보드 등에서 target_user_id 로 1건만 조회되게 함.
        stored_target_type = "USER" if target_type in ("ALL", "TEAM", "USER") else target_type
        created_notif_ids = []
        notif_id_by_uid = {}
        for uid in recipient_ids:
            notif = Notification(
                order_id=int(order_id_val) if order_id_val else None,
                notification_type=ntype,
                target_type=stored_target_type,
                target_team=target_team_val,
                target_user_id=uid,
                is_urgent=is_urgent,
                title=title,
                message=message or None,
                created_by_user_id=user_id,
                created_by_name=str(user.name or ""),
                is_read=False,
            )
            db.add(notif)
            db.flush()
            # 같은 트랜잭션에서 수신자 state + 'created' 이벤트 생성(고아 알림 방지).
            fan_out_new_notification(db, notif, actor_user_id=user_id)
            created_notif_ids.append(notif.id)
            notif_id_by_uid[uid] = notif.id

        log_access(
            describe_action("NOTIFICATION_SENT", target_label="알림 발송", note=title),
            user_id,
            auto_commit=False,
            action="NOTIFICATION_SENT", target_type="notification", target_id=None,
            detail={"title": title, "target_type": target_type,
                    "target_team": target_team_val, "recipients": len(created_notif_ids)},
        )
        db.commit()

        # 커밋 후 Web Push enqueue(worker 가 커밋된 row 를 재조회하도록 commit 이후 실행).
        from foms.services.notifications.push_sender import enqueue_push_for_notification
        for nid in created_notif_ids:
            enqueue_push_for_notification(nid, db=db)

        invalidate_badge_cache_for_user_ids(recipient_ids)

        from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
        payload = {
            "title": title,
            "message": message,
            "urgent": is_urgent,
            "notification_type": ntype,
            "order_id": int(order_id_val) if order_id_val else None,
            "created_by_name": str(user.name or ""),
        }
        if is_urgent:
            # 수신자마다 자기 Notification row 가 있다 — 각자 자기 id 로 ack 하도록 따로 보낸다.
            realtime_sent = 0
            for uid in recipient_ids:
                personal = dict(payload, notification_id=int(notif_id_by_uid[uid]))
                realtime_sent += emit_erp_notification_to_users([uid], personal)
        else:
            realtime_sent = emit_erp_notification_to_users(list(recipient_ids), payload)

        msg = f"{len(recipient_ids)}명에게 알림을 발송했습니다."
        if realtime_sent < len(recipient_ids) and len(recipient_ids) > 0:
            msg += f" (실시간 전송: {realtime_sent}명 - 일부는 새로고침 시 확인)"

        return jsonify({
            "success": True,
            "message": msg,
            "sent_count": len(recipient_ids),
            "realtime_sent": realtime_sent,
        })
    except Exception as e:
        log_handled_exception()
        if db is not None:
            try:
                db.rollback()
            except Exception:
                log_handled_exception("notifications rollback")
        return jsonify({"success": False, "message": str(e)}), 500


# 긴급 호출 rate: actor+order 당 시간당 상한(URGENT-CALL-01, report line 157).
# 주문 없는 호출은 제한하지 않는다(사용자 결정 2026-10-01, SPEC §5-1).
URGENT_MENTION_RATE_PER_HOUR = 5


def _urgent_input(data: dict[str, Any], sender_id: int) -> tuple[list[int], str]:
    """요청과 발신자 id를 검사해 중복 없는 수신자 id·사유를 반환, 오류는 ValueError."""
    if "target_user_ids" in data and "target_user_id" in data:
        raise ValueError("호출 대상은 한 가지 형식으로 보내주세요.")
    raw = data.get("target_user_ids") if "target_user_ids" in data else [data.get("target_user_id")]
    if not isinstance(raw, list) or not raw or len(raw) > 500:
        raise ValueError("호출 대상은 1명 이상 500명 이하로 선택해주세요.")
    ids = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            raise ValueError("올바르지 않은 사용자입니다.")
        if isinstance(value, str) and (not value.isascii() or not value.isdecimal() or len(value) > 19):
            raise ValueError("올바르지 않은 사용자입니다.")
        uid = int(value)
        if not 0 < uid <= 2**63 - 1:
            raise ValueError("올바르지 않은 사용자입니다.")
        if uid == sender_id:
            raise ValueError("자기 자신은 호출할 수 없습니다.")
        if uid not in ids:
            ids.append(uid)
    msg = data.get("message", "")
    if not isinstance(msg, str) or not msg.strip():
        raise ValueError("호출 사유를 입력해주세요.")
    msg = msg.strip()
    if len(msg) > 500:
        raise ValueError("메시지는 500자 이내여야 합니다.")
    return ids, msg


def _urgent_rate_exceeded(db: Any, sender_id: int, order_id: int | None, count: int) -> bool:
    """세션·발신자·주문·새 수신자 수로 기존 시간당 발송량 초과 여부를 반환."""
    if order_id is None:
        return False
    recent = db.query(func.count(Notification.id)).filter(
        Notification.created_by_user_id == sender_id,
        Notification.order_id == order_id,
        Notification.notification_type == "URGENT_MENTION",
        Notification.created_at >= now_utc_naive() - dt_mod.timedelta(hours=1),
    ).scalar() or 0
    return recent + count > URGENT_MENTION_RATE_PER_HOUR


def _create_urgent_receipts(db: Any, sender: User, targets: list[User], title: str,
                           message: str, order_id: int | None) -> list[tuple[Notification, NotificationEvent]]:
    """검증한 직접 수신자들의 알림·state·created event를 일괄 생성해 반환. commit 없음."""
    # 직접 수신자를 이미 일괄 검증했다. 일반 fan-out resolver를 사람마다 다시 조회하지 않는다.
    notifications = [Notification(
        order_id=order_id, notification_type="URGENT_MENTION", target_type="USER",
        target_user_id=u.id, is_urgent=True, title=title, message=message,
        created_by_user_id=sender.id, created_by_name=str(sender.name or ""), is_read=False,
    ) for u in targets]
    db.add_all(notifications)
    db.flush()
    states = [NotificationUserState(
        notification_id=n.id, user_id=n.target_user_id,
        recipient_source=NotificationRecipientSource.TARGET_USER,
    ) for n in notifications]
    db.add_all(states)
    db.flush()
    events = [NotificationEvent(
        notification_id=s.notification_id, user_state_id=s.id, actor_user_id=sender.id,
        recipient_user_id=s.user_id, event_type=NotificationEventType.CREATED,
    ) for s in states]
    db.add_all(events)
    db.flush()
    return list(zip(notifications, events))


def _queue_urgent_delivery(db: Any, sender: User, target: User, notif: Notification,
                         event: NotificationEvent, order: Order | None) -> None:
    """세션·송수신자·알림/event·주문으로 기존 outbox와 감사 로그 기록. commit 없음."""
    enqueue_side_effect(
        db, source_domain="NOTIFICATION_EVENT", source_id=event.id, effect_type="NOTIFICATION",
        payload={"notification_id": notif.id, "recipient_user_id": target.id,
                 "order_id": notif.order_id, "kind": "URGENT_MENTION"},
        dedupe_key=f"urgent_mention:{notif.id}",
    )
    detail = {"target_user_id": target.id, "notification_id": notif.id}
    if order is not None:
        detail.update(order_audit_context(order))
        label = describe_order_action(order_id=order.id, action="URGENT_MENTION_SENT",
                                      **order_audit_context(order))
    else:
        label = describe_action("URGENT_MENTION_SENT", target_label=f"{target.name}님")
    log_access(label, sender.id, auto_commit=False, action="URGENT_MENTION_SENT",
               target_type="order" if order is not None else "user",
               target_id=order.id if order is not None else target.id, detail=detail, db=db)


def _send_urgent_call(db: Any, sender: User, data: dict[str, Any], order: Order | None = None) -> tuple[dict, int]:
    """세션·발신자·요청·선택 주문으로 전원 발송. 알림/receipt/event/outbox는 한 commit, 오류는 전체 롤백."""
    from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users

    try:
        ids, msg = _urgent_input(data, sender.id)
    except ValueError as exc:
        return {"success": False, "message": str(exc)}, 400
    by_id = {u.id: u for u in db.query(User).filter(User.id.in_(ids)).limit(len(ids)).all()}
    if len(by_id) != len(ids):
        return {"success": False, "message": "대상 사용자를 찾을 수 없습니다."}, 404
    targets = [by_id[uid] for uid in ids]
    if any(not u.is_active for u in targets):
        return {"success": False, "message": "비활성 사용자에게는 호출할 수 없습니다."}, 422
    if any(u.partner_org_id is not None for u in targets):
        return {"success": False, "message": "내부 직원에게만 긴급 호출을 보낼 수 있습니다."}, 422
    if any(is_notification_muted(u) for u in targets):
        return {"success": False, "message": "시공팀은 알림을 받지 않아 긴급 호출을 보낼 수 없습니다."}, 422
    if is_list_freelancer(sender) and not all(_freelancer_urgent_target_ok(u) for u in targets):
        return {"success": False, "message": FREELANCER_URGENT_TARGET_MSG}, 422
    order_id = order.id if order is not None else None
    if _urgent_rate_exceeded(db, sender.id, order_id, len(ids)):
        return {"success": False, "message": f"긴급 호출은 주문당 시간당 {URGENT_MENTION_RATE_PER_HOUR}회까지만 보낼 수 있습니다."}, 429
    title = f"[긴급 호출] {sender.name}님이 호출했습니다"
    if order is not None:
        customer = order.customer_name or f"#{order_id}"
        title = f"[긴급 멘션] {sender.name}님이 #{order_id} {customer} 주문에서 호출했습니다"
    receipts = _create_urgent_receipts(db, sender, targets, title, msg, order_id)
    payloads = []
    for target, (notif, event) in zip(targets, receipts):
        _queue_urgent_delivery(db, sender, target, notif, event, order)
        payloads.append((target.id, {"title": title, "message": msg, "urgent": True,
                        "notification_type": "URGENT_MENTION", "order_id": order_id,
                        "created_by_name": str(sender.name or ""), "notification_id": int(notif.id)}))
    name = f"{targets[0].name}님" if len(ids) == 1 else f"{len(ids)}명"
    db.commit()  # 전원의 notification+state+event+outbox+감사 로그를 원자 커밋.
    invalidate_badge_cache_for_user_ids(ids)
    for uid, payload in payloads:
        emit_erp_notification_to_users([uid], payload)
    return {"success": True, "message": f"{name}에게 긴급 호출을 보냈습니다."}, 200


def _urgent_call_response(order_id):
    """``/urgent-call`` 껍데기 — 보낸 사람·주문 조회, sender 게이트, 예외 시 롤백.

    ``order_id`` 가 None 이면 주문 없는 호출이다. 옛 주문 라우트 ``/orders/<id>/urgent-mention`` 은
    2026-10-06 삭제(운영 기록 4일간 호출 0건).
    """
    db = None
    try:
        db = get_db()
        sender_id = session.get("user_id")
        sender = db.query(User).filter(User.id == sender_id).first()
        if not sender:
            return jsonify({"success": False, "message": "사용자 정보를 찾을 수 없습니다."}), 404

        order = None
        if order_id is not None:
            order = db.query(Order).filter(Order.id == order_id).first()
            if not order:
                return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404
            # sender 게이트: Order read scope(participant incl VIEWER). read scope 밖(비활성/
            # role 부재)은 403 — 정상 로그인 active 사용자는 전역 read 로 통과한다.
            if not _user_can_access_order_urgent(sender, order):
                return jsonify({"success": False, "message": "이 주문의 긴급 호출 권한이 없습니다."}), 403

        data = request.get_json(silent=True) or {}
        body, status = _send_urgent_call(db, sender, data, order=order)
        return jsonify(body), status
    except Exception as e:
        log_handled_exception()
        if db is not None:
            try:
                db.rollback()
            except Exception:
                log_handled_exception("notifications rollback")
        return jsonify({"success": False, "message": str(e)}), 500


@notifications_bp.route("/urgent-call", methods=["POST"])
@login_required
@notification_write_guard
def api_urgent_call():
    """맨 위 줄 ⚡ 긴급 호출 — 주문은 골라도 되고 안 골라도 된다(SPEC 2026-10-01 §3.2).

    Body: ``{ target_user_ids: [int], message: str(trim 1..500), order_id?: int }``.
    기존 단일 target_user_id 요청도 지원한다(두 형식 동시 전달은 금지).
    order_id 가 있으면 주문 문맥 규칙(read scope 게이트·주문당 5회/시간), 없으면
    로그인 사용자 누구나·횟수 제한 없음.
    """
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "올바르지 않은 요청입니다."}), 400
    raw = data.get("order_id")
    order_id = None
    if raw not in (None, ""):
        try:
            order_id = int(raw)
        except (TypeError, ValueError):
            return jsonify({"success": False, "message": "올바르지 않은 주문입니다."}), 400
    return _urgent_call_response(order_id)


__all__ = [
    "notifications_bp",
    "invalidate_badge_cache_for_user_ids",
    "resolve_notification_recipient_user_ids",
    "api_notifications_list",
    "api_notifications_badge",
    "api_notifications_pending_urgent",
    "api_notification_mark_read",
    "api_notifications_mark_all_read",
    "api_notification_archive",
    "api_notifications_archive_all",
    "api_notification_ack",
    "api_notifications_delete_all",
    "api_urgent_targets",
    "api_notifications_send",
    "api_urgent_call",
]
