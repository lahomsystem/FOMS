"""ERP 주문 AS(사후관리) API — canonical AS cycle 전이(STATE-AS-01) + AS 타임라인.

erp.py 에서 분리된 as/start·as/complete·as/register·as/schedule 을 canonical
``as_lifecycle`` cycle 상태기계(:mod:`foms.services.orders.as_cycle_service`)로 이관한다.
전이는 orthogonal AS 축(cycle transition history)만 쓰고 ``workflow.stage`` 를 AS_* 로
덮지 않는다(AS main stage 복구/오염 금지). ``order.status`` 는 legacy projection 으로
재계산되는 overlay 이며, version bump·idempotency receipt·``OrderEvent`` parity 는 REV-00
:func:`execute_order_mutation` 이 원자 보장한다(commit 은 이 route 소유).

AS 타임라인(``shipment.as_log`` append-only)·비용 판정(``shipment.as_billing``)은 상태축이
아닌 sd 기록이지만 같은 원자성 요구를 가지므로, 전이에 딸린 기록은 command 의 ``sd_hook``
으로 **같은 tx** 안에서 남기고(2-commit 금지), 독립 기록(as/log·as/billing)은
:func:`_run_sd_mutation` 으로 같은 REV-00 substrate 를 탄다.
"""
import copy
import datetime
import hashlib
import json
import logging
import re
import uuid
from typing import Any, Callable, Dict, List, Optional

from flask import Blueprint, g, jsonify, make_response, render_template, request, session
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.web.auth import get_user_by_id, log_access, login_required
from foms.api.cs.as_construction_push import is_construction_member, push_as_room_after_register
from foms.services.construction.undo import as_register_hook, capture
from foms.platform.db_lock_timeout import (
    SAVE_FAILED_MESSAGE,
    is_lock_wait_timeout,
    lock_wait_timeout_payload,
)
from foms.services.orders.remake_state import remake_block_body
from foms.services.orders.construction_finish_service import asks_finish_on_as_register, close_before_as_register
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.structured_put_guards import can_read_ref_order
from db import get_db
from foms.services.as_content_safety import (
    load_order_structured_data_for_update as _load_order_structured_data_for_update,
    sanitize_as_content_html,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import get_today_kst, normalize_manager_name
from foms.services.erp_permissions import can_edit_erp, erp_construction_edit_required, erp_edit_required
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.erp_utils import ensure_path
from foms.services.orders.as_cycle_service import (
    AS_COMPLETED,
    AS_IN_PROGRESS,
    AS_RECEIVED,
    register_workers_plan,
    complete_as_cycle,
    current_cycle,
    cycle_status,
    register_as_cycle,
    reopen_as_cycle,
    resync_completed_cycle_billing,
    schedule_as_cycle,
    set_as_classification,
    start_as_cycle,
    unschedule_as_cycle,
    workers_kept_stage,
)
from foms.services.orders.as_fault import set_fault
from foms.services.orders.as_cancel_policy import CANCEL_FORBIDDEN_MESSAGE, user_may_cancel_as
from foms.services.orders.as_cycle_cancel import CANCEL_REASON_MAX, cancel_as_cycle
from foms.services.orders.as_cycle_view import current_cycle_ordinal
from foms.services.orders.as_drawing import (
    SOURCE_AS_REQUEST,
    STATUS_WAITING,
    current_round as current_drawing_round,
    is_as_drawing_stage,
    open_as_cycle_id,
    open_round as open_drawing_round,
    round_no as drawing_round_no,
    round_view as drawing_round_view,
)
from foms.services.orders.as_drawing_notify import enqueue_as_drawing_push, notify_as_drawing
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.orders.as_assignees import build_history_line, last_assigned_names
from foms.services.shipment.as_recommendation import ASRecommendationError
from foms.services.shipment.as_recommendation_commit import (
    apply_as_recommendation_and_commit,
    cancel_or_detach_as_recommendation_and_commit,
    detach_as_recommendation_and_commit,
    has_as_recommendation_snapshot,
)
from foms.services.shipment.item_workers import clean_names, order_names, pop_item_workers
from foms.services.shipment.main_installers import main_names
from foms.services.orders.as_log import (
    AS_LOG_TEXT_MAX,
    append_client_log,
    append_system_log,
    append_verdict_log,
    sync_as_pending_with_verdict,
    build_as_timeline_view,
    coerce_client_log_type,
    current_as_cycle_id,
    current_as_round,
    current_reception_entry,
    decorate_entry,
    migrate_legacy_into_log,
)
from foms.services.orders.as_upload_anchor import (
    append_as_upload_park,
    bind_reception_attachments,
    carry_over_reception_attachments,
    lock_as_upload_anchor,
    peek_as_upload_anchor,
    promote_parked_as_attachments,
)
from foms.services.orders.as_schedule_link import (
    SOURCE_SHIPMENT,
    ack_link,
    clear_link,
    evaluate_drift,
    read_as_visit_date,
    read_link,
    relink,
)
from foms.services.orders import sales_delivery_link as sdl
from foms.services.orders.sales_delivery_staff import is_freelancer_name, resolve_assignable_manager
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.order_mutation_policy import team_has_capability
from foms.services.orders.revision import RevisionError, execute_order_mutation
from foms.services.orders.structured_diff import diff_structured
from models import Order

logger = logging.getLogger(__name__)

erp_orders_as_bp = Blueprint(
    "erp_orders_as",
    __name__,
    url_prefix="/api/orders",
)

# 상태축을 건드리지 않는 sd 기록의 REV-00 receipt scope 문자열(AS cycle POLICY_* 와 대칭).
POLICY_AS_BILLING = "STATE_AS_BILLING"
POLICY_AS_LOG_APPEND = "STATE_AS_LOG_APPEND"
POLICY_AS_VERDICT = "STATE_AS_VERDICT"
POLICY_AS_LOG_PATCH = "STATE_AS_LOG_PATCH"
POLICY_AS_LOG_DELETE = "STATE_AS_LOG_DELETE"
POLICY_AS_REREGISTER = "STATE_AS_REREGISTER"
POLICY_AS_SCHEDULE_LINK = "STATE_AS_SCHEDULE_LINK"
POLICY_AS_SALES_DELIVERY = "STATE_AS_SALES_DELIVERY"


def _invalidate_shipment_asrec_caches(
    reason: str, *, record_only: bool = False, shipment: bool = False
) -> None:
    """Dashboard + shipment AS recommendation cache bust (commit-after, best-effort).

    * 전이(접수·일정·일정 취소·시작·완료·재개봉, ``record_only=False``) — Tier A(broad):
      order.status 투영(AS↔CS↔AS_RECEIVED)과 AS 방문일이 바뀌어 출고 패널(AS 상태+방문일
      소속)·이력 단계 필터·시공 탭 사이 이동이 일어나므로 전체 무효화를 유지한다.
    * 기록(분류·비용·타임라인·판정·기준일정 링크·전달 링크, ``record_only=True``) — P1-2:
      대시보드 캐시를 손으로 비우지 않는다. 모두 ``_run_sd_mutation``/as_cycle_service →
      ``execute_order_mutation`` 이라 MUT-CACHE-01 리스너가 커밋 직후 orders + 현재 단계
      family 를 비운다. 바뀌는 값(as_log·as_billing·cycle 분류·링크)은 7 family 캐시 DTO
      어디에도 없다. ``shipment=True``(분류·전달)는 ``shipment.*`` 투영을 바꾸므로 출고
      family 를 더 비운다(field_update 의 sales_delivery 선례).
    * AS 추천 캐시(별도 캐시)는 두 경우 모두 비운다.
    """
    try:
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_SHIPMENT,
            invalidate_all_dashboard_slice_caches,
            invalidate_dashboard_families,
        )

        if not record_only:
            invalidate_all_dashboard_slice_caches()
        elif shipment:
            invalidate_dashboard_families(DASHBOARD_FAMILY_SHIPMENT)
    except Exception:
        logger.warning("[AS-REC] dashboard cache invalidate failed (%s)", reason, exc_info=True)
    try:
        from foms.services.shipment_as_recommendation_cache import (
            invalidate_shipment_as_recommendation_cache,
        )

        invalidate_shipment_as_recommendation_cache(reason=reason)
    except Exception:
        logger.warning("[AS-REC] shipment asrec cache invalidate failed (%s)", reason, exc_info=True)


def _scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(REV-00 receipt 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def _request_hash(body: dict[str, Any]) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용)."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _idempotency_key(body: dict[str, Any]) -> Optional[str]:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _open_drawing_round_on_register(
    sd: Dict[str, Any], spec: Dict[str, Any], user: Any, *, as_stage: bool,
) -> str:
    """접수 mutation 안에서 AS 도면 차수를 연다(설계서 2026-11-11-as-drawing-after-completion §6.2).

    Returns:
        ``opened`` · ``already_open``(이미 그리는 중) · ``not_as_stage``(시공이 안 끝난 주문).
    """
    if not as_stage:
        return "not_as_stage"
    if current_drawing_round(sd) is not None:
        return "already_open"
    open_drawing_round(
        sd, source=spec["source"], status=spec["status"], memo=spec.get("memo") or "",
        actor_id=getattr(user, "id", None), actor_name=getattr(user, "name", "") or "",
        now_iso=now_utc_naive().isoformat(), cycle_id=open_as_cycle_id(sd),
        registered_as=bool(spec.get("registered_as")),
    )
    return "opened"


def _invalidate_drawing_dashboards() -> None:
    """도면 작업실 목록 캐시를 비운다(실패는 TTL 이 결국 맞춘다)."""
    try:
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_DRAWING,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING)
    except Exception as err:  # noqa: BLE001 - fail-open
        logger.warning("AS drawing dashboard invalidate failed: %s", err, exc_info=True)


def _load_active_order(db, order_id):
    """활성 주문을 로드하고, 없거나 삭제됐으면 404 JSON 튜플을 돌려준다."""
    order = db.get(Order, order_id)
    if not order or order.status == "DELETED" or order.deleted_at is not None:
        return None, (jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404)
    return order, None


def _audit_as(
    order: Order,
    action: str,
    user_id: Any,
    note: str | None = None,
    extra: Dict[str, Any] | None = None,
) -> None:
    """AS 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)


def _as_error_response(db, exc: Exception):
    """AS cycle/REV 계약 위반을 409 로, 그 외는 500 으로 매핑하고 rollback 한다.

    :class:`ASCycleError` 는 ValueError 파생이고, structured_data 무결성 실패도 ValueError
    로 올라온다(둘 다 낙관/무결성 계열 = 409). 그 밖의 예외만 500 이다.
    """
    db.rollback()
    if isinstance(exc, (ValueError, RevisionError)):
        return jsonify({"success": False, "message": str(exc)}), 409
    logger.error("AS command failed", exc_info=True)
    return jsonify({"success": False, "message": str(exc)}), 500


def _run_sd_mutation(
    db: Session, *, order_id: int, actor_user_id: int, policy_id: str, command_id: str,
    apply: Callable[[Dict[str, Any], Order], None], body: Dict[str, Any],
) -> None:
    """AS cycle 전이가 아닌 sd 기록(as_log·as_billing)을 REV-00 원자 mutation 으로 감싼다.

    상태축을 바꾸지 않으므로 transition·``OrderEvent``·legacy status 재계산은 하지 않고,
    row lock(lost update 차단)·version bump·idempotency receipt 만 얻는다. ``apply(sd, order)``
    는 잠긴 row 아래에서 무손실 로드한 sd 사본을 mutate 한다(commit 은 호출자 소유).

    Args:
        db: 요청 세션. order_id: 대상 주문. actor_user_id: actor.
        policy_id: receipt 정책 식별자. command_id: scope hash 구성 문자열.
        apply: 잠긴 sd 를 mutate 하는 콜러블. body: 요청 payload(hash·idempotency).

    Returns:
        None. 계약 위반은 ValueError/RevisionError 로 전파된다(호출부가 409 매핑).
    """
    def _mutate(sess: Session, orders: List[Order]) -> Dict[int, List[str]]:
        order = orders[0]
        sd = _load_order_structured_data_for_update(order)
        apply(sd, order)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        sync_erp_flat_columns(order, sd)
        sess.flush()
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    execute_order_mutation(
        db, actor_user_id=actor_user_id, policy_id=policy_id, order_ids=[order_id],
        scope_hash=_scope_hash(command_id, order_id), request_hash=_request_hash(body),
        mutation=_mutate, idempotency_key=_idempotency_key(body),
    )


def ensure_as_upload_anchor_on_order(db: Session, order: Order, user) -> str:
    """현재 회차 접수/주차 id 를 돌려준다. 없으면 주차 메모를 만든다 (AS-BIND-01).

    업로드 경로가 빈 as_log_id 를 보낼 때와 ``POST .../as/upload-anchor`` 가 공유한다.
    주차 append 는 REV-00 mutation 으로만 한다(직접 flag_modified 금지).

    Args:
        db: 요청 세션.
        order: 대상 주문(호출 후 refresh 될 수 있음).
        user: 업로드 직원.

    Returns:
        결합할 as_log 항목 id.

    Raises:
        ValueError: 앵커를 만들거나 읽지 못함.
    """
    lock_as_upload_anchor(db, order.id)
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    existing = peek_as_upload_anchor(sd)
    if existing:
        return existing

    captured: dict[str, str] = {}
    actor_id = int(getattr(user, "id", 0) or 0)

    def _apply(locked_sd: Dict[str, Any], _locked: Order) -> None:
        lock_as_upload_anchor(db, order.id)
        found = peek_as_upload_anchor(locked_sd)
        captured["id"] = found or append_as_upload_park(locked_sd, user)

    _run_sd_mutation(
        db,
        order_id=order.id,
        actor_user_id=actor_id,
        policy_id=POLICY_AS_LOG_APPEND,
        command_id="AS_UPLOAD_ANCHOR",
        apply=_apply,
        body={"op": "as-upload-anchor", "order_id": order.id},
    )
    db.refresh(order)
    result = captured.get("id") or peek_as_upload_anchor(
        order.structured_data if isinstance(order.structured_data, dict) else {}
    )
    if not result:
        raise ValueError("AS 첨부 위치를 만들지 못했습니다.")
    return result


# --------------------------------------------------------------------------- #
# AS 비용 판정(as_billing) — 무상/유상/미정 상태기계
# --------------------------------------------------------------------------- #
_AS_BILLING_TYPES = ("free", "paid", "undecided")
# 타임라인 system 문구용 표기. 최초 판정과 전환은 **다른 사건**이라 어휘를 분리한다
# (기본값 free 를 이전 판정으로 읽어 첫 유상 확정을 "무상→유상 전환"으로 남기면 감사 기록 오기).
_AS_BILLING_LABELS = {"free": "무상", "paid": "유상", "undecided": "미정"}
_AS_BILLING_FIRST_EVENTS = {"free": "무상 확정", "paid": "유상 확정", "undecided": "미정 처리"}


def _prior_cycle_billing_sealed(sd: dict) -> bool:
    """현재(방금 발급된) 건 **직전** cycle 에 그 시점 비용 판정이 봉인돼 있는가.

    새 건 접수의 비용 재시드(S4)는 "지난 건 판정이 다른 곳에 남아 있다"가 전제다
    (cycle.billing_snapshot — as_cycle_service._seal_billing_snapshot 이 새 cycle 발급·
    완료 시 봉인). 레거시 AS 주문(as_lifecycle 없이 status 만 AS_*)은 직전 건이 cycle 로
    존재하지 않아 봉인분도 없다 — 그런 주문에서 덮으면 확정된 유상 판정이 흔적 없이
    사라진다(test_register_preserves_existing_confirmed_billing 이 핀하는 회귀).

    Args:
        sd: 새 cycle 발급 **후**의 structured_data 사본.

    Returns:
        직전 cycle 이 있고 그 cycle 에 billing_snapshot 이 봉인돼 있으면 True.
    """
    lifecycle = (sd or {}).get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        return False
    cycles = [c for c in (lifecycle.get("cycles") or []) if isinstance(c, dict)]
    current_id = str(lifecycle.get("current_cycle_id") or "")
    idx = next(
        (i for i, c in enumerate(cycles) if str(c.get("cycle_id") or "") == current_id), -1
    )
    if idx < 1:
        return False
    return isinstance(cycles[idx - 1].get("billing_snapshot"), dict)


def _default_as_billing() -> dict[str, object]:
    """as_billing 기본값(무상 추정·미확정)."""
    return {
        "type": "free",
        "confirmed": False,
        "amount": None,
        "reason": "",
        "decided_by": "",
        "decided_at": "",
    }


def _coerce_billing_type(raw: object) -> str:
    """billing 유형을 허용 enum으로 정규화. 미허용/빈값은 'free'."""
    value = str(raw or "").strip().lower()
    return value if value in _AS_BILLING_TYPES else "free"


def _coerce_billing_amount(raw: object) -> int | None:
    """금액을 0 이상 정수 또는 None으로 정규화. 음수/비정수는 ValueError."""
    if raw in (None, ""):
        return None
    try:
        amount = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("금액은 정수여야 합니다.") from exc
    if amount < 0:
        raise ValueError("금액은 0 이상이어야 합니다.")
    return amount


def _write_as_billing(sd: dict, *, billing_type: str, amount: int | None,
                      confirmed: bool, reason: str, user) -> dict:
    """sd['shipment']['as_billing']를 기존값 병합 후 갱신하고 반환."""
    shipment = ensure_path(sd, "shipment")
    billing = _default_as_billing()
    existing = shipment.get("as_billing")
    if isinstance(existing, dict):
        billing.update(existing)
    billing["type"] = billing_type
    billing["amount"] = amount
    billing["confirmed"] = bool(confirmed)
    if reason:
        billing["reason"] = reason
    billing["decided_by"] = (user.name if user else "") or ""
    billing["decided_at"] = now_utc_naive().isoformat()
    shipment["as_billing"] = billing
    return billing


# --------------------------------------------------------------------------- #
# AS 타임라인 본문 가드 · 단건 렌더
# --------------------------------------------------------------------------- #
# AS_LOG_TEXT_MAX(sanitize 통과 **결과**의 상한)는 여기서 import만 한다. as_log는 append-only라
# 항목당 상한이 없으면 sd가 무한히 커지는데(도면 위저드 64KB 캡 선례), 값의 SSOT는 생성 지점인
# as_log 모듈이다 — 사본을 두면 한쪽만 올렸을 때 라우트는 통과시키고 build_as_log_entry가
# 조용히 잘라 사용자가 유실을 모른다.

# AS_LOG_RAW_MAX: 원문(sanitize 전) 상한. 위 결과 상한만 있으면 그때까지 수 MB 페이로드를
# BeautifulSoup 이 전부 파싱한다 — 파싱 자체가 비용이라 진입부에서 먼저 자른다.
# 태그·엔티티 오버헤드를 넉넉히 잡아 결과 상한의 10배.
AS_LOG_RAW_MAX = 100_000


def _guard_as_log_raw_size(raw: object) -> None:
    """sanitize 파싱 **앞**에서 원문 크기를 자른다. 초과는 ValueError(호출부에서 400)."""
    if len(str(raw or "")) > AS_LOG_RAW_MAX:
        raise ValueError("내용이 너무 깁니다.")


def _clean_as_log_text(raw: object) -> str:
    """AS 기록 본문 sanitize + 길이 검증. 위반은 ValueError(호출부에서 400)."""
    _guard_as_log_raw_size(raw)
    text = sanitize_as_content_html(raw)
    if not text:
        raise ValueError("내용을 입력해주세요.")
    if len(text) > AS_LOG_TEXT_MAX:
        raise ValueError("내용이 너무 깁니다.")
    return text


def _render_as_billing_badge(billing: dict) -> str:
    """상태 셀 비용 배지 단건 렌더(목록과 동일 매크로) — 판정 변경 응답의 낙관적 교체용."""
    from foms.services.as_dashboard_display import as_billing_badge_kind

    return render_template(
        "cs/partials/as_billing_badge_partial.html", kind=as_billing_badge_kind(billing)
    ).strip()


def _as_billing_state_text(billing: dict) -> str:
    """타임라인 헤더의 현재 판정 표기(서버 렌더와 같은 SSOT를 응답으로 되돌려준다)."""
    from foms.services.as_dashboard_display import as_billing_state_text

    return as_billing_state_text(billing)


def _render_as_log_entry(entry: dict) -> str:
    """as_log 항목 1건을 목록과 동일한 매크로로 렌더(낙관적 DOM 삽입용)."""
    return render_template(
        "cs/partials/as_timeline_entry_partial.html", entry=decorate_entry(entry)
    )


def _resolve_as_log_entry(
    log: list, log_id: str, user, *, verb: str
) -> tuple[dict | None, tuple[str, int] | None]:
    """as_log 단건 조회 + 수정/삭제 공통 권한 판정 (두 라우트가 공유하는 SSOT).

    각 라우트가 따로 판정하면 한쪽만 손봤을 때 권한 매트릭스가 갈린다 — system/legacy/
    verdict 불가와 "작성자 본인 · 관리자 · CS팀 · 회계팀"은 수정·삭제가 같아야 한다. verb 만 문구로 주입한다.

    잠금 **전** 사본으로 미리 거른다(_run_sd_mutation 을 헛돌리지 않기 위해). 잠근 뒤
    항목이 사라지는 경쟁은 apply 안에서 다시 확인한다(patch·delete 공통 계약).

    Args:
        log: ``structured_data.shipment.as_log`` 리스트(호출부가 [] 로 정규화해 넘긴다).
        log_id: 대상 항목 id.
        user: 현재 사용자(None 가능).
        verb: 사용자 문구에 넣을 동작 이름('수정' / '삭제').

    Returns:
        (항목, None) 또는 (None, (사용자 문구, HTTP 상태)).
    """
    target = next((e for e in log if isinstance(e, dict) and e.get("id") == log_id), None)
    if target is None:
        return None, ("항목을 찾을 수 없습니다.", 404)
    if target.get("legacy") is True:
        return None, (f"이전 기록은 {verb}할 수 없습니다.", 400)
    if target.get("type") == "system":
        return None, (f"시스템 기록은 {verb}할 수 없습니다.", 400)
    if target.get("type") == "verdict":
        # 판정 수는 current_as_round 파생의 근거다 — 지우거나 고치면 이미 스탬프된
        # 이후 항목들의 round 와 어긋난다. 정정은 새 판정 append(T15 회차 규약).
        return None, (f"판정 기록은 {verb}할 수 없습니다. 정정은 새 판정으로 남겨주세요.", 400)
    if not _can_edit_others_as_log(user) and target.get("by_id") != (user.id if user else None):
        return None, (f"본인 · 관리자 · CS팀 · 회계팀만 {verb}할 수 있습니다.", 403)
    return target, None


def _can_edit_others_as_log(user) -> bool:
    """남이 쓴 AS 기록을 고치거나 지울 수 있는가 — 관리자 · CS팀 · 회계팀(사용자 결정 2026-11-20).

    영업이 접수한 AS 를 CS 가 이어받아 정리하는 게 실제 흐름인데, 작성자 본인과 관리자만
    되던 때는 CS 가 접수 글 하나 못 고쳤다. 회계팀은 CS 권한 별칭(``team_has_capability``)으로
    함께 통과한다. 영업팀은 그대로 자기 글만.
    """
    if user is None:
        return False
    if (getattr(user, "role", "") or "").upper() == "ADMIN":
        return True
    return team_has_capability(getattr(user, "team", None), ("CS",))


def _render_as_timeline_cell(order_id: int, sd: dict) -> str:
    """PC 요약 셀 재렌더(목록과 동일 매크로) — 기록 삭제 응답의 셀 교체용.

    클라가 증분으로 계산하면 방금 지운 기록의 본문이 '최근 1줄'에 그대로 남는다
    (남은 기록 목록을 클라가 갖고 있지 않다). 서버가 다시 그려 통째로 바꾼다.
    """
    from foms.services.as_dashboard_display import apply_timeline_cell_text

    view = build_as_timeline_view(sd)
    apply_timeline_cell_text(view)
    return render_template(
        "cs/partials/as_timeline_cell_partial.html", order_id=order_id, view=view
    ).strip()


@erp_orders_as_bp.route("/<int:order_id>/as/register", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_as_register(order_id):
    """AS 접수 등록: 새 RECEIVED cycle 발급 + 접수일 스탬프 + draft finalize(DRAFT-LIFECYCLE).

    접수 원문은 reception 항목으로, 접수 "사실"은 system 항목으로 타임라인에 남고,
    **새 건**이면 이번 접수에서 고른 as_billing 추정값을 (재)시드한다(모두 cycle 전이와
    같은 tx). 열린 건 재접수는 새 cycle 을 열지 않고 기록만 갱신하며 비용 판정은 잠근다.
    응답의 ``cycle_no``/``is_new_cycle`` 이 프런트 안내 문구를 가른다.

    선택 필드 ``drawing_request: {memo}`` — 접수 창의 '도면팀에 정확한 도면 부탁'(설계서
    ``2026-11-11-as-drawing-after-completion`` §4.1). 접수와 같은 mutation 안에서 AS 도면 차수를
    WAITING 으로 연다. 응답 ``as_drawing`` 은 ``opened``·``already_open``·``not_as_stage``.

    선택 필드 ``finish_construction: true`` — 사무실 접수 확인 창의 [네, 시공 끝났어요]. 시공일이 지난 시공 단계
    주문이면 완료로 닫고 AS 를 연다(같은 거래). 응답 ``main_flow_closed`` 가 닫았는지 알려 준다.
    """
    data = request.get_json(silent=True) or {}
    user = get_user_by_id(session.get("user_id"))
    # 시공팀 접수는 시공 끝 + AS 접수다(사장님 2026-12-14 "as접수 하면 as접수 단계로"): 시공 · CS 에 머문 주문은
    # 먼저 완료로 닫고(같은 거래) 그 다음 AS 를 연다. 보류 중이면 단계는 그대로 두고 AS 만 연다.
    construction = is_construction_member(user)
    # 열린 AS 에 시공팀이 다시 접수하면 아무것도 바꾸지 않고 막는다(사장님 2026-12-16 "다시 접수를 아예 막음").
    # 닫기(close_before_as_register) 같은 부수 효과가 일어나기 전에 판정한다. 사무실 · 관리자는 옛 동작 그대로.
    if construction and not can_edit_erp(user):
        _open_cycle = current_cycle((getattr(get_db().get(Order, order_id), "structured_data", None)) or {})
        if _open_cycle is not None and cycle_status(_open_cycle) in (AS_RECEIVED, AS_IN_PROGRESS):
            _msg = "이미 접수된 AS입니다. 처리가 끝났으면 AS 방문 카드에서 [AS 처리 완료]를 눌러 주세요."
            return jsonify({"success": False, "data": None, "error": _msg, "message": _msg}), 409
    # 재시공이 열린 주문에 기사님이 AS 를 접수하면 막는다(설계서 2026-12-16-remake-one-item §5) — 닫기 전에 판정한다.
    if construction:
        blocked = remake_block_body(get_db().get(Order, order_id), "as")
        if blocked is not None:
            return jsonify(blocked), 409
    # 시공이 남은 단계에서 받은 접수는 시공자 칸을 그대로 둔다(옛 규칙 그대로) — 닫기 전에 판정해 넘긴다.
    # 닫은 뒤에 판정하면 단계가 완료라 시공자 칸이 비고, 시공 기사가 완료 탭 · 내 주문에서 자기 주문을 못 본다.
    keep_workers = construction and workers_kept_stage(get_db().get(Order, order_id))
    undo_order, undo_before = _undo_before(order_id, data, construction)
    office_finish = not construction and data.get("finish_construction") is True
    closed = (construction or (office_finish and _asks_finish(order_id))) and close_before_as_register(
        get_db(), order_id, user)
    result = register_as_from_payload(
        order_id, data, session.get("user_id"), drawing_round=drawing_request_round(data),
        keep_workers=bool(keep_workers),
        undo_hook=as_register_hook(get_db(), undo_order, undo_before, user_id=session.get("user_id"),
                                   closed=bool(closed)) if undo_before else None,
    )
    return _with_construction_push(order_id, result, user, closed, office_finish)


def _asks_finish(order_id: int) -> bool:
    order = get_db().get(Order, order_id)
    return order is not None and asks_finish_on_as_register(order)


@erp_orders_as_bp.route("/<int:order_id>/as/finish-ask", methods=["GET"])
@login_required
@erp_construction_edit_required
def api_as_finish_ask(order_id):
    """AS 접수 앞에 "시공 완료로 처리할까요?"를 물을지 — ``{success, data: {ask}, error}``(읽기만).

    시공팀 접수는 묻지 않아도 늘 시공 끝으로 닫으므로 ``ask`` 가 거짓이다.
    """
    order, err = _load_active_order(get_db(), order_id)
    if err:
        return jsonify({"success": False, "data": None, "error": "주문을 찾을 수 없습니다."}), 404
    ask = not is_construction_member(get_user_by_id(session.get("user_id"))) and asks_finish_on_as_register(order)
    return jsonify({"success": True, "data": {"ask": ask}, "error": None})


def _undo_before(order_id, data, construction):
    """시공 탭에서 한 접수면 [AS 접수 취소]에 쓸 앞 값을 떠 둔다. 반환 ``(order, before)`` 또는 ``(None, None)``."""
    if not construction and data.get("source_screen") != "erp_construction_dashboard":
        return None, None
    order = get_db().get(Order, order_id)
    return (order, capture(get_db(), order)) if order is not None else (None, None)


def _with_construction_push(order_id, result, user, closed=False, office_finish=False):
    """시공팀 접수가 성공하면 AS방에도 바로 보내고 결과를 응답 ``channel_push`` 에 싣는다(사장님 2026-12-14).

    ``closed`` 는 접수 앞에서 시공 끝 처리(완료로 닫기)를 했는가다. 접수가 실패하면 그 처리도 되돌린다.
    ``office_finish`` 는 사무실이 [네, 시공 끝났어요]를 골랐는가 — 닫았는지(``main_flow_closed``)만 싣는다.
    """
    resp = make_response(result)
    body = resp.get_json(silent=True) if resp.status_code == 200 else None
    if not (isinstance(body, dict) and body.get("success")):
        if closed:
            get_db().rollback()
        return resp
    if not is_construction_member(user):
        if not office_finish:
            return resp
        body["main_flow_closed"] = bool(closed)
        return jsonify(body), 200
    body["main_flow_closed"] = bool(closed)
    body["channel_push"] = push_as_room_after_register(get_db(), user, order_id)
    return jsonify(body), 200


def _names_to_notify(old_sd: Dict[str, Any], new_sd: Dict[str, Any], picked: List[str]) -> List[str]:
    """접수 뒤 배정 알림을 받을 이름 — 새 건에서 고른 기사는 지금 시공자와 같은 분이어도 받는다(사장님 2026-12-23).

    ``picked`` 는 새 건 접수 창에서 고른 이름이다. 시공이 남은 단계라 차수에 안 적힌 이름은 뺀다(AS 기사로 안 정해졌다).
    그 밖(다시 접수 · 현장 접수)은 시공자 칸에 새로 들어간 이름만.
    """
    assigned = last_assigned_names(current_cycle(new_sd)) if picked else []
    if assigned:
        return assigned
    return added_names(order_names(old_sd), order_names(new_sd))


def drawing_request_round(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """접수 요청의 ``drawing_request`` 를 차수 사양으로 바꾼다(없거나 형식이 다르면 None)."""
    req = data.get("drawing_request") if isinstance(data, dict) else None
    if not isinstance(req, dict):
        return None
    return {
        "source": SOURCE_AS_REQUEST,
        "status": STATUS_WAITING,
        "memo": str(req.get("memo") or "").strip()[:2000],   # 여러 줄(설계서 §4.4 2판)
        "registered_as": False,
    }


def register_as_from_payload(order_id, data, user_id, *, drawing_round=None,
                              actor_label=None, system_text="AS 접수됨", reception_extra=None,
                              keep_workers=False, undo_hook=None):
    """AS 접수 본체 — 접수 API 와 도면팀 AS 도면 시작(``/drawing/as/start``)이 같이 부른다.

    권한은 부르는 쪽이 먼저 판정한다(접수 API = ``erp_construction_edit_required``, AS 도면 시작 =
    도면팀 정책). ``drawing_round`` 가 있으면 접수와 **같은 mutation** 안에서 AS 도면 차수를 연다 —
    접수만 되고 차수가 빠지는 반쪽 상태가 생기지 않는다.

    Args:
        order_id: 대상 주문.
        data: 접수 요청 본문(``as_content``·``billing_type``·``source_screen`` …).
        user_id: 접수자 id.
        drawing_round: ``{"source", "status", "memo", "registered_as"}`` 또는 None.
        actor_label: 접수 줄 ``by`` 에 남길 이름(없으면 접수자 이름). 협력사 접수는 "이름 (협력사)".
        system_text: 접수 "사실" 시스템 줄 글(협력사 접수는 "AS 접수됨 (협력사)").
        reception_extra: 새로 쌓는 접수 줄에 더할 칸(협력사 완공 사진 ``ref_attachment_ids`` 만 쓴다).
            설계서 docs/specs/2026-11-13-partner-as-intake-edit-push_SPEC.md §4.
        keep_workers: 새 건 접수에서도 시공자 칸을 비우지 않는다(시공팀 접수 — 접수 앞에서 시공을 끝내 완료로
            닫은 주문의 시공자 이름을 남긴다. :func:`clears_workers_on_register` 의 ``keep``).
        undo_hook: 새 건일 때 접수와 같은 거래에서 부르는 ``hook(sd)``(시공 탭 [AS 접수 취소] 기록).

    Returns:
        Flask 응답(라우트가 그대로 돌려준다).
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    as_stage = is_as_drawing_stage(order)
    try:
        # 파싱 전 원문 크기 선가드. register 는 자체 sanitize 가 먼저라 _clean_as_log_text
        # 안의 선가드만으로는 거대 페이로드가 이미 한 번 파싱된 뒤다.
        _guard_as_log_raw_size(data.get("as_content"))
        as_content = sanitize_as_content_html(data.get("as_content"))
        if as_content:
            # 접수 원문도 reception 로그가 되므로 quick-add와 같은 본문 캡을 지나야 한다
            # (안 그러면 register가 AS_LOG_TEXT_MAX 우회로가 된다). 빈 값은 register 계약상 허용.
            as_content = _clean_as_log_text(as_content)
        billing_type = _coerce_billing_type(data.get("billing_type") or "free")
        billing_amount = (
            _coerce_billing_amount(data.get("amount")) if billing_type == "paid" else None
        )
    except ValueError as ve:
        return jsonify({"success": False, "message": str(ve)}), 400
    source_screen = str(data.get("source_screen") or "").strip()
    # 재발 표식: "같은 하자가 또 났다"는 접수자 판단. 새 cycle core 에만 봉인한다
    # (열린 건 재접수는 같은 건의 기록 갱신이라 재발 대상이 아니다 — 아래 분기 참조).
    recurrence = bool(data.get("recurrence"))
    # 사무실 접수 창에서 고른 AS 기사(선택) — 고르면 시공자 칸을 비우는 대신 이름을 넣는다. 기사 폰 접수 창은 안 보낸다.
    as_worker_names = clean_names(data.get("as_worker_names"))
    # 시공 잘못 표시: 접수자가 "시공자 잘못으로 난 AS"라고 적은 것. 새 건에만 남기고(재발과 같은 규칙),
    # 열린 건 재접수에는 쓰지 않는다. 나중에 AS 탭 · 정산 화면에서 api_as_fault 로 바꿀 수 있다.
    installer_fault = data.get("installer_fault") is True
    shipping = str(data.get("shipping_scheduled_date") or "").strip() or None
    if shipping:
        try:
            # 지방주문 AS 재상차 상차일. 재접수 분기는 register_as_cycle 을 타지 않으므로
            # 여기서 걸러 두 경로가 같은 검증을 받게 한다. 상태코드는 409 — 이 필드의 형식
            # 오류는 양측 공통으로 409였고 test_as_received_date_kst 가 핀으로 고정한다
            # (본 파일의 일반 규칙 "검증 실패=400"의 기존 계약 예외).
            datetime.datetime.strptime(shipping, "%Y-%m-%d")
        except ValueError:
            return jsonify({
                "success": False, "message": "상차일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}), 409

    user = get_user_by_id(user_id)
    today = get_today_kst().strftime("%Y-%m-%d")
    old_sd = copy.deepcopy(order.structured_data or {})
    # meta['finalized_at']로 JSONB에 남는 값 — naive 타임스탬프는 UTC 규약(전역 규약 2).
    now = now_utc_naive()

    # /add draft 주문은 structured PUT 없이 AS 모달만 완료하므로 draft meta 를 먼저 정리한다
    # (남으면 Order.active_filter 에서 제외돼 AS 탭에 안 보임). 이후 register 의 projection 이
    # order.status 를 AS_RECEIVED overlay 로 최종 확정한다(finalize 의 stage 배정을 덮어씀).
    from foms.api.erp_orders_structured import _finalize_draft_state

    draft_cleared = _finalize_draft_state(order, order.structured_data, now, old_sd)
    if draft_cleared:
        flag_modified(order, "structured_data")

    # AS-FRESH-01 T3: 접수 모달이 올린 첨부를 접수 기록에 결합하려면 항목 id 가 필요하다.
    # append 를 건너뛴 무편집 재접수에서도 **기존 항목 id** 를 돌려줘야 그 파일이 고아가 되지 않는다.
    captured_register: Dict[str, Any] = {}

    # AUDIT-GAP-01: 이번 접수 저장 1회를 묶는 원장 id. 아래 _audit_as 의
    # detail['change_set'] 과 **같은 값**이어야 관리자 감사 화면이 헤더와 항목을 잇는다
    # (foms/web/admin/audit.py 의 detail->>'change_set' 조인).
    change_set_id = str(uuid.uuid4())

    def _record_as_ledger(before_sd: Dict[str, Any], after_sd: Dict[str, Any]) -> None:
        """접수 저장의 화이트리스트 변경을 ``order_field_changes`` 원장에 싣는다.

        경로를 손으로 적지 않고 :func:`diff_structured` 엔진에 맡긴다 — 손으로 적으면
        화이트리스트(``SCALAR_PATHS``)와 어긋나 원장이 감사 화면과 다른 말을 한다.
        ``max_changes=-1`` 은 상한 없는 전량(화면 40건 상한은 표를 읽기 위한 것이지 기록을
        줄이기 위한 것이 아니다). 변경이 없으면 행을 만들지 않는다.

        ``db`` 는 :func:`execute_order_mutation` 이 mutation 에 넘기는 세션과 **같은 객체**라
        (revision.py: ``mutation(session, locked)``) 이 쓰기는 sd 쓰기와 같은 tx·같은 row lock
        안이다. 호출은 전부 mutation **안**에서만 한다(호출부 주석 참조).

        Args:
            before_sd: 쓰기 **전** structured_data 사본.
            after_sd: 쓰기 후 structured_data(또는 저장될 모습을 투영한 사본).
        """
        changes = diff_structured(before_sd, after_sd, max_changes=-1).changes
        if not changes:
            return
        record_field_changes(
            db, changes, order_id=order_id, actor_user_id=user_id,
            change_set_id=change_set_id,
        )

    def _register_ledger_after(sd: Dict[str, Any]) -> Dict[str, Any]:
        """새 건 접수에서 **서비스가 hook 뒤에 쓸** 값을 투영한 비교용 사본.

        :func:`register_as_cycle` 의 apply 는 sd_hook 이 돈 **뒤**에
        ``shipment['as_content']`` (와 시공자)를 쓴다 — 이 순서는 legacy 영구화 계약이라
        바꿀 수 없다(``as_cycle_service._run_as_command`` docstring). 그래서 hook 안에서 실제
        sd 만 비교하면 접수 본문 변경이 통째로 안 보인다. 투영값은 이 라우트가 서비스에 넘긴
        값 **그대로**이고, 실제 저장 sd 는 건드리지 않는다 — 여기서 미리 쓰면 위
        ``already_logged`` 판정(직전 저장 본문과의 비교)이 무너진다.

        서비스가 자체 파생으로 쓰는 값(``_apply_classification_projection`` 의
        ``as_pending``·``sales_delivery`` 초기화)은 **투영하지 않는다** — 라우트가 모르는
        규칙을 흉내 내면 서비스가 바뀌는 날 원장이 거짓말을 한다(없는 기록보다 나쁘다).

        Args:
            sd: hook 이 부수 기록까지 마친 잠긴 sd 사본.

        Returns:
            비교 전용 사본(저장되지 않는다).
        """
        projected = copy.deepcopy(sd)
        shipment = ensure_path(projected, "shipment")
        shipment["as_content"] = as_content
        # 서비스가 새 건 접수에서 시공자 칸을 비우거나 고른 AS 기사로 바꾸는 규칙 그대로(같은 함수) — 원장에 "시공 인원: 누구 → 비움 · 이름" 이 남는다.
        planned_workers = register_workers_plan(order, shipment, keep=keep_workers, names=as_worker_names)
        if planned_workers is not None:
            shipment["construction_workers"] = planned_workers
            pop_item_workers(shipment)  # 품목마다 나눈 주문은 품목 칸도 같이 비운다(같은 규칙 — 제품별 시공자 §5.4)
        return projected

    def _register_side_records(sd: Dict[str, Any], *, new_cycle: bool) -> None:
        """cycle 전이와 같은 sd 사본에 접수 기록(reception·system·billing 시드)을 남긴다.

        Args:
            sd: 잠긴 row 의 structured_data 사본.
            new_cycle: 새 AS 건(cycle)으로 접수하는가. 열린 건 재접수면 False —
                비용 판정 재시드 여부가 이 값 하나로 갈린다(아래 billing 블록).
        """
        shipment = ensure_path(sd, "shipment")
        # 덮어쓰기 전에 이전 원문을 legacy로 굳힌다. append_client_log도 같은 마이그레이션을
        # 하지만 그건 원문이 **있을 때만** 돈다 — 빈 원문 재접수는 append가 없어 register 의
        # as_content 덮어쓰기가 이전 기록을 보존 없이 지웠다(멱등: 이미 as_log가 있으면 no-op).
        migrate_legacy_into_log(sd)
        # 재접수 모달은 기존 as_content 를 프리필한다(erp-order-shared.js) — 무편집 제출이면
        # 같은 본문이 그대로 돌아온다. 그 본문은 직전 reception 또는 방금 굳힌 legacy 로 이미
        # 로그에 있으므로 append 하면 append-only 리스트에 영구 중복이 남는다. "as_content 가
        # 그대로 + 같은 본문이 로그에 이미 존재" 둘 다일 때만 건너뛴다. 접수 "사실"은 아래
        # system 이벤트가 계속 남긴다.
        same_text_ids = [
            str(e.get("id") or "")
            for e in (shipment.get("as_log") or [])
            if isinstance(e, dict) and e.get("text") == as_content and e.get("id")
        ]
        already_logged = bool(as_content) and as_content == shipment.get("as_content") and bool(
            same_text_ids
        )
        # 열린 건 재접수는 새 접수 항목을 쌓는다(타임라인 계약). 그 전 접수 항목에 붙은
        # 첨부는 새 항목으로 옮겨야 한다 — 안 그러면 "수정하면 사진이 사라진다"(운영 #5736).
        prior_reception = None if new_cycle else current_reception_entry(sd)
        if prior_reception is not None:
            captured_register["prior_reception_log_id"] = str(prior_reception.get("id") or "")
        if as_content and not already_logged:
            entry = append_client_log(
                sd, log_type="reception", text=as_content,
                by=(actor_label or (user.name if user else "")), by_id=(user.id if user else None))
            if reception_extra:
                entry.update(reception_extra)
            captured_register["reception_log_id"] = entry["id"]
        elif same_text_ids:
            # 무편집 재접수: 방금 올린 첨부는 직전 동일 본문 항목에 붙인다.
            captured_register["reception_log_id"] = same_text_ids[-1]
        # 접수 원문(수기 reception)과 별개로 접수 "사실"을 이벤트로 남긴다 — 원문 없이
        # 접수만 하는 흐름에서도 타임라인 첫 줄이 비지 않는다.
        append_system_log(sd, text=system_text)
        # billing 시드 규칙(S4). as_billing 은 주문당 1슬롯이라 무조건 덮으면 위 경고대로
        # 확정된 유상 금액이 free/미확정으로 되돌아간다. 세 경우를 갈라 처리한다:
        #  * 판정이 아직 없다: 그대로 시드(종전 "최초 접수" 동작).
        #  * 열린 건 재접수(new_cycle=False): 같은 AS 건의 기록 갱신이므로 **잠금 유지**
        #    — 기존 판정에 손대지 않는다(지방 재상차 회귀 방지, 종전 동작 그대로).
        #  * 새 건 접수 + **직전 건 판정이 봉인됨**: 이번 접수에서 고른 판정으로 재시드.
        #    덮어도 지난 건 근거는 그 cycle 의 billing_snapshot 에 남는다. 봉인이 없는
        #    레거시 주문은 잠금을 유지한다(_prior_cycle_billing_sealed docstring 참조).
        # 확정·전환은 계속 전용 API 소관(스펙 §3.2).
        reseed_billing = new_cycle and _prior_cycle_billing_sealed(sd)
        if reseed_billing or not isinstance(shipment.get("as_billing"), dict):
            billing = _default_as_billing()
            billing["type"] = billing_type
            billing["amount"] = billing_amount
            shipment["as_billing"] = billing
        rec_id = str(captured_register.get("reception_log_id") or "")
        if rec_id:
            carry_over_reception_attachments(
                db, order, captured_register.get("prior_reception_log_id") or "", rec_id,
            )
            promote_parked_as_attachments(
                db, order, sd, rec_id,
                deleted_by=(user.name if user else "") or "시스템",
            )
            # 화면이 접수 직전에 올린 사진(끝난 AS 뒤 다시 접수면 옛 접수 줄에 붙어 있다)을 새 줄로.
            bind_reception_attachments(
                db, order, rec_id, data.get("reception_attachment_ids"), user_id=user_id)
        if drawing_round is not None:
            captured_register["as_drawing"] = _open_drawing_round_on_register(
                sd, drawing_round, user, as_stage=as_stage)

    def _register_with_ledger(sd: Dict[str, Any]) -> None:
        """새 건 접수 hook: 부수 기록 + 변경 원장(같은 tx·같은 sd 사본).

        원장 쓰기가 REV-00 mutation **안**이어야 하는 이유 — 밖(서비스 호출이 반환한 뒤)에
        두면 두 경로에서 어긋난다: ① 같은 Idempotency-Key replay 는 mutation 을 아예 실행하지
        않고 저장된 응답만 돌려주고(revision.py ``_lookup_receipt`` → ``_replay``), ② receipt
        insert 의 IntegrityError backstop 은 ``session.rollback()`` 뒤 replay 를 반환한다. 두
        경우 모두 sd 는 그대로인데 바깥 쓰기만 살아남아 **유령 행**이 된다(regional.py 가
        먼저 내린 같은 판단). 안에서 쓰면 replay 는 애초에 도달하지 않고 rollback 은 함께 지운다.

        비교 기준(before)은 hook 진입 시점이다 — 그 앞에서 도는 것은 새 cycle 발급
        (``as_lifecycle``)뿐이고 그 경로는 원장 화이트리스트가 아니다.

        Args:
            sd: 잠긴 row 의 structured_data 사본.
        """
        before_sd = copy.deepcopy(sd)
        captured_register["new_cycle"] = True  # 같은 요청 재생이면 안 돈다 — 배정 알림이 두 번 안 가게
        _register_side_records(sd, new_cycle=True)
        if installer_fault:
            # hook 진입 시점에 새 건이 이미 발급돼 있어 current_cycle 이 그 건이다.
            set_fault(current_cycle(sd), True, by=user_id, at=now.isoformat())
        _record_as_ledger(before_sd, _register_ledger_after(sd))
        if undo_hook is not None:
            undo_hook(sd)

    def _apply_reregistration(sd: Dict[str, Any], locked: Order) -> None:
        """열린 cycle 이 있는 재접수: 새 cycle 없이 접수 기록만 갱신한다.

        지방주문 AS 재상차는 같은 AS 건을 다시 접수하는 정상 업무 흐름이라, 여기서 새 cycle
        을 열면 한 건이 두 건으로 갈라진다. 상태·cycle 은 그대로 두고 접수 원문·타임라인·
        상차일만 갱신한다(서비스의 "중복 open cycle 거부" 불변식은 유지 — 라우트가 중재).
        """
        if photos_only:  # 사진만 다시 올렸다 — 처음 적은 내용 · 접수일은 그대로(사장님 2026-12-23)
            append_system_log(sd, text="AS 사진을 다시 올렸습니다")
            locked.as_received_date = received_date
            return
        before_sd = copy.deepcopy(sd)  # AUDIT-GAP-01: 원장 비교 기준은 쓰기 **전**이다.
        # as_content 를 덮기 전에 먼저(legacy 영구화 순서 계약). 같은 건이므로 새 cycle
        # 아님 → 비용 판정 잠금 유지, recurrence 도 스탬프하지 않는다.
        _register_side_records(sd, new_cycle=False)
        shipment = ensure_path(sd, "shipment")
        shipment["as_content"] = as_content
        # 다시 접수는 시공자 칸을 건드리지 않는다 — 이미 정해 둔 AS 담당을 지우거나 접수한 사람 이름으로 덮지 않는다(2026-11-23).
        locked.as_received_date = today
        locked.as_completed_date = None
        if shipping:
            locked.shipping_scheduled_date = shipping
        # AUDIT-GAP-01: 원장 쓰기는 이 apply 안 = _run_sd_mutation 의 mutation 안이다
        # (바깥에 두면 replay·rollback backstop 에서 유령 행 — _register_with_ledger 주석).
        _record_as_ledger(before_sd, sd)

    open_cycle = current_cycle(order.structured_data or {})
    reregistering = open_cycle is not None and cycle_status(open_cycle) in (
        AS_RECEIVED, AS_IN_PROGRESS)
    photos_only = reregistering and not as_content and source_screen == "erp_construction_dashboard"
    received_date = (photos_only and str(order.as_received_date or "").strip()) or today
    try:
        if reregistering:
            _run_sd_mutation(
                db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_REREGISTER,
                command_id="AS_REREGISTER", apply=_apply_reregistration, body=data,
            )
        else:
            register_as_cycle(
                db, order_id=order_id, actor_user_id=user_id, as_content=as_content,
                shipping_scheduled_date=shipping, source_screen=source_screen or None,
                received_date=today, as_worker_names=as_worker_names,
                recurrence=recurrence,
                scope_hash=_scope_hash("AS_REGISTER", order_id), request_hash=_request_hash(data),
                idempotency_key=_idempotency_key(data),
                sd_hook=_register_with_ledger,
                keep_workers=keep_workers,
            )
    except Exception as exc:  # noqa: BLE001 — 계약 위반은 409, 그 외 500 으로 분기
        return _as_error_response(db, exc)

    _audit_as(order, "AS_RECEIVED", user_id, note=f"접수일 {received_date}",
              extra={"received_date": str(received_date), "change_set": change_set_id})
    opened_round = None
    drawing_notices: list = []
    if captured_register.get("as_drawing") == "opened":
        db.refresh(order)
        sd_now = order.structured_data if isinstance(order.structured_data, dict) else {}
        opened_round = current_drawing_round(sd_now)
        if opened_round is not None:
            drawing_notices = notify_as_drawing(
                db, order,
                "registered" if opened_round.get("registered_as") else "request",
                round_no=drawing_round_no(sd_now, opened_round), actor=user,
                text=str(opened_round.get("memo") or ""),
            )
    db.commit()
    enqueue_as_drawing_push(db, drawing_notices)   # 흐름 1 부탁은 도면 담당 폰에도(커밋 뒤)
    _invalidate_shipment_asrec_caches("api_as_register")
    if opened_round is not None:
        _invalidate_drawing_dashboards()
    db.refresh(order)
    # 접수 창에서 고른 AS 기사에게 배정 알림(주문 화면 저장과 같은 길, 커밋 뒤).
    picked = as_worker_names if captured_register.get("new_cycle") and not keep_workers else []
    notify_installer_assigned(db, order, _names_to_notify(old_sd, order.structured_data or {}, picked),
                              actor_user_id=user_id)

    shipment = (order.structured_data or {}).get("shipment") or {}
    # 현재 건 순번(1-기반, 0=건 없음)·새 건 여부. 프런트가 "2번째 AS 접수됨" 안내와
    # "기존 접수 내용을 갱신했습니다"를 이 두 값으로 가른다(투영 SSOT = as_cycle_view).
    cycle_no = current_cycle_ordinal(order.structured_data or {})
    return jsonify({
        "success": True,
        "message": "AS 접수가 등록되었습니다.",
        "cycle_no": cycle_no,
        "is_new_cycle": not reregistering,
        "as_received_date": received_date,
        "new_status": order.status,
        "shipping_scheduled_date": getattr(order, "shipping_scheduled_date", None) or "",
        "construction_workers": shipment.get("construction_workers") or [],
        # 실제로 적힌 AS 기사(시공이 남은 단계면 고른 이름을 안 적으니 빈 목록) · 본 시공자 — 화면이 새로 고침 없이 바꾼다.
        "as_worker_names": last_assigned_names(current_cycle(order.structured_data or {})),
        "as_main_names": main_names(order.structured_data or {}),
        "as_history_line": build_history_line(order.structured_data or {}),
        "as_drawing": captured_register.get("as_drawing"),
        "as_drawing_round": drawing_round_view(
            order.structured_data or {}, current_drawing_round(order.structured_data or {})),
        "draft_cleared": draft_cleared,
        "reception_log_id": captured_register.get("reception_log_id") or "",
        "mutation_version": getattr(order, "mutation_version", None),
    })


@erp_orders_as_bp.route("/<int:order_id>/as/schedule", methods=["POST"])
@login_required
@erp_edit_required
def api_as_schedule(order_id):
    """AS 방문일 확정: current cycle 에 방문 날짜/시각 transition 기록(빈 날짜는 unschedule)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    visit_date = str(data.get("visit_date") or "").strip()
    visit_time = data.get("visit_time", "")
    user_id = session.get("user_id")

    if visit_date:
        try:
            # 저장 전 형식 검증. 검증 없이 두면 임의 문자열이 schedule.as_visit.date 와
            # 영구(append-only) 타임라인 문구로 함께 굳는다. 형식 오류는 400(409는 낙관/무결성).
            datetime.datetime.strptime(visit_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({
                "success": False, "message": "방문일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}), 400

    try:
        if not visit_date:
            unschedule_as_cycle(
                db, order_id=order_id, actor_user_id=user_id,
                reason=str(data.get("reason") or "방문일 취소"),
                cycle_id=data.get("cycle_id"),
                scope_hash=_scope_hash("AS_UNSCHEDULE", order_id),
                request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
                legacy_bridge=True,
            )
            message, result_date = "AS 방문일이 취소되었습니다.", ""
        else:
            schedule_as_cycle(
                db, order_id=order_id, actor_user_id=user_id, visit_date=visit_date,
                visit_time=visit_time, cycle_id=data.get("cycle_id"),
                scope_hash=_scope_hash("AS_SCHEDULE", order_id),
                request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
                sd_hook=lambda sd: append_system_log(sd, text=f"방문일 확정: {visit_date}"),
                legacy_bridge=True,
            )
            message, result_date = f"AS 방문일이 {visit_date}로 확정되었습니다.", visit_date
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_SCHEDULED" if result_date else "AS_SCHEDULE_CANCELED", user_id,
              note=str(result_date or ""), extra={"visit_date": result_date})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_schedule")
    return jsonify({"success": True, "message": message, "visit_date": result_date})


@erp_orders_as_bp.route("/<int:order_id>/as/unschedule", methods=["POST"])
@login_required
@erp_edit_required
def api_as_unschedule(order_id):
    """AS 방문일 취소: current cycle 방문 날짜/시각을 명시 transition 으로 clear(상태 불변)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    try:
        unschedule_as_cycle(
            db, order_id=order_id, actor_user_id=user_id,
            reason=str(data.get("reason") or "방문일 취소"), cycle_id=data.get("cycle_id"),
            scope_hash=_scope_hash("AS_UNSCHEDULE", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
            sd_hook=lambda sd: append_system_log(sd, text="방문일 취소"),
            legacy_bridge=True,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)
    _audit_as(order, "AS_SCHEDULE_CANCELED", user_id)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_unschedule")
    return jsonify({"success": True, "message": "AS 방문일이 취소되었습니다."})


@erp_orders_as_bp.route("/<int:order_id>/as/start", methods=["POST"])
@login_required
@erp_edit_required
def api_as_start(order_id):
    """AS 시작: current RECEIVED cycle 을 IN_PROGRESS 로 전이(사유/설명 기록)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    try:
        start_as_cycle(
            db, order_id=order_id, actor_user_id=user_id,
            reason=str(data.get("reason") or ""), description=str(data.get("description") or ""),
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("AS_START", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)
    _audit_as(order, "AS_STARTED", user_id, note=str(data.get("reason") or "") or None,
              extra={"reason": str(data.get("reason") or "") or None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_start")
    return jsonify({"success": True, "message": "AS가 시작되었습니다.", "new_status": order.status})


@erp_orders_as_bp.route("/<int:order_id>/as/complete", methods=["POST"])
@login_required
@erp_edit_required
def api_as_complete(order_id):
    """AS 완료: current IN_PROGRESS cycle 을 COMPLETED 로 종결(완료 메모·완료일 기록)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    try:
        complete_as_cycle(
            db, order_id=order_id, actor_user_id=user_id, note=str(data.get("note") or ""),
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("AS_COMPLETE", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
            sd_hook=lambda sd: append_system_log(sd, text="AS 완료"),
            legacy_bridge=True,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)
    _audit_as(order, "AS_COMPLETED", user_id, note=str(data.get("note") or "") or None)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_complete")
    return jsonify({"success": True, "message": "AS가 완료되었습니다.", "new_status": order.status})


@erp_orders_as_bp.route("/<int:order_id>/as/reopen", methods=["POST"])
@login_required
@erp_edit_required
def api_as_reopen(order_id):
    """AS 재개봉: 오완료된 current COMPLETED cycle 을 같은 cycle 로 RECEIVED 로 되돌린다."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    try:
        reopen_as_cycle(
            db, order_id=order_id, actor_user_id=user_id,
            reason=str(data.get("reason") or ""), cycle_id=data.get("cycle_id"),
            scope_hash=_scope_hash("AS_REOPEN", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
            sd_hook=lambda sd: append_system_log(sd, text="AS 완료 취소"),
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)
    _audit_as(order, "AS_REOPENED", user_id, note=str(data.get("reason") or "") or None,
              extra={"reason": str(data.get("reason") or "") or None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_reopen")
    return jsonify({"success": True, "message": "AS가 재개봉되었습니다.", "new_status": order.status})


@erp_orders_as_bp.route("/<int:order_id>/as/cancel", methods=["POST"])
@login_required
@erp_edit_required
def api_as_cancel(order_id: int):
    """AS 접수 취소: 잘못 접수한 현재 건(접수 상태)을 걷어 내고 주문을 접수 전 모습으로 되돌린다.

    설계서 2026-11-20-multi-item-split-schedule §4.4. 관리자 · CS 능력(회계팀 포함)만, 사유 필수.
    처리 중 · 완료된 AS, 열린 AS 도면 요청이 걸린 건, 접수 전 상태를 알 수 없는 건은 409 로 막는다.
    사유가 비었거나 500자를 넘으면 400. AS 방 · 협력사에는 알리지 않는다(M12).

    Args:
        order_id: 대상 주문 PK. 본문 ``{reason}``(필수) · ``cycle_id``(선택 — 현재 건과 같아야 한다).

    Returns:
        ``{success, data: {order_id, new_status, cycle_no, mutation_version}, error}``.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return jsonify({"success": False, "data": None, "error": "주문을 찾을 수 없습니다."}), 404
    data = request.get_json(silent=True) or {}
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    if not user_may_cancel_as(user):
        return jsonify({"success": False, "data": None, "error": CANCEL_FORBIDDEN_MESSAGE}), 403
    reason = str(data.get("reason") or "").strip()
    if not reason:
        return jsonify({"success": False, "data": None, "error": "취소 사유를 적어 주세요."}), 400
    if len(reason) > CANCEL_REASON_MAX:
        return jsonify({"success": False, "data": None,
                        "error": f"취소 사유는 {CANCEL_REASON_MAX}자까지 적을 수 있어요."}), 400
    try:
        cancel_as_cycle(
            db, order_id=order_id, actor_user_id=user_id, reason=reason,
            actor_name=(getattr(user, "name", None) or getattr(user, "username", None) or ""),
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("AS_CANCEL", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
        )
    except Exception as exc:  # noqa: BLE001 — 계약 위반은 409, 그 외 500 (다른 AS 명령과 같은 갈래)
        db.rollback()
        if isinstance(exc, (ValueError, RevisionError)):
            return jsonify({"success": False, "data": None, "error": str(exc)}), 409
        logger.error("AS cancel failed", exc_info=True)
        return jsonify({"success": False, "data": None, "error": str(exc)}), 500
    _audit_as(order, "AS_CANCELLED", user_id, note=reason, extra={"reason": reason})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_cancel")
    return jsonify({
        "success": True,
        "data": {
            "order_id": order_id,
            "new_status": order.status,
            "cycle_no": current_cycle_ordinal(order.structured_data or {}),
            "mutation_version": getattr(order, "mutation_version", None),
        },
        "error": None,
    })


@erp_orders_as_bp.route("/<int:order_id>/as/classification", methods=["POST"])
@login_required
@erp_edit_required
def api_as_classification(order_id):
    """AS 분류 토글: current cycle 의 as_pending/as_blueprint/sales_delivery 를 갱신(상태·main 불변)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    field = str(data.get("field") or "")
    value = bool(data.get("value"))
    try:
        set_as_classification(
            db, order_id=order_id, actor_user_id=user_id, field=field, value=value,
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("SET_AS_CLASSIFICATION", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)
    _audit_as(order, "AS_CATEGORY_CHANGED", user_id, note=f"{field}: {value}",
              extra={"field": field, "value": value})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_classification", record_only=True, shipment=True)
    shipment = (order.structured_data or {}).get("shipment") or {}
    return jsonify({
        "success": True,
        "message": "AS 분류가 업데이트되었습니다.",
        "field": field,
        "value": value,
        "as_pending": shipment.get("as_pending") is True,
        "as_blueprint": shipment.get("as_blueprint") is True,
        "sales_delivery": shipment.get("sales_delivery") is True,
    })


def _apply_billing_decision(sd: dict, *, data: dict, new_type: str, reason: str, user) -> dict:
    """잠긴 sd 에 판정을 확정하고 최초확정/전환 system 로그를 남긴다.

    기준은 **확정 여부**다. type 만 보면 register 가 심은 미확정 추정값이 "이전 판정"으로
    둔갑해 첫 확정이 전환으로 기록된다. 확정 상태에서의 동일 유형 재확정(금액만 변경 등)은
    무기록 — 타임라인이 노이즈로 찬다. 사유는 사용자 입력이지만 append_system_log 가
    생성 지점에서 escape·절단한다.

    Args:
        sd: 잠긴 row 의 structured_data 사본. data: 요청 payload. new_type: 확정 유형.
        reason: 판정 사유(빈 값 허용). user: actor.

    현재 건이 이미 **완료**됐다면 그 cycle 의 ``billing_snapshot`` 도 같은 tx 에서 새 판정으로
    다시 봉인한다 — 봉인은 완료 시점 값을 고정하지만 완료 뒤 정정은 그 건의 최종 판정이
    바뀐 것이고, 안 따라가면 다음 건 접수의 비용 재시드가 flat 값을 덮는 순간 정정값이
    화면·스냅샷 양쪽에서 사라진다(실매출 소실).

    Returns:
        ``{"billing": 갱신된 as_billing, "entry": append 된 system 항목 또는 None}``.
    """
    prev = (sd.get("shipment") or {}).get("as_billing")
    prev = prev if isinstance(prev, dict) else {}
    prev_type = str(prev.get("type") or "free")
    # amount 키가 없으면 기존 금액을 보존한다(reason 빈값 보존과 대칭). 금액 없이 재확정하는
    # 요청이 확정된 청구액을 지우면 안 된다. 명시적 {"amount": null}은 의도적 삭제로 허용.
    if new_type != "paid":
        amount = None
    elif "amount" in data:
        amount = _coerce_billing_amount(data["amount"])
    else:
        amount = prev.get("amount")

    billing = _write_as_billing(
        sd, billing_type=new_type, amount=amount, confirmed=True, reason=reason, user=user,
    )
    suffix = f": {reason}" if reason else ""
    if prev.get("confirmed") is not True:
        event = _AS_BILLING_FIRST_EVENTS[new_type]
    elif prev_type != new_type:
        event = (f"{_AS_BILLING_LABELS.get(prev_type, prev_type)}"
                 f"→{_AS_BILLING_LABELS[new_type]} 전환")
    else:
        event = ""
    entry = append_system_log(sd, text=f"{event}{suffix}") if event else None
    resync_completed_cycle_billing(sd)
    return {"billing": billing, "entry": entry}


@erp_orders_as_bp.route("/<int:order_id>/as/billing", methods=["POST"])
@login_required
@erp_edit_required
def api_as_billing(order_id: int):
    """AS 무상/유상 판정 확정·전환. 전환 시 reason 필수."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    # 확정 API는 관대한 폴백(_coerce_billing_type의 free 강등)을 쓰지 않는다.
    # 오타 하나가 조용히 "무상 확정"으로 굳으면 매출 판정이 바뀐다.
    new_type = str(data.get("type") or "").strip().lower()
    if new_type not in _AS_BILLING_TYPES:
        return jsonify({
            "success": False,
            "message": f"판정 유형이 올바르지 않습니다. ({'/'.join(_AS_BILLING_TYPES)} 중 하나)",
        }), 400
    reason = str(data.get("reason") or "").strip()
    prev = ((order.structured_data or {}).get("shipment") or {}).get("as_billing")
    prev = prev if isinstance(prev, dict) else {}
    if prev.get("confirmed") is True and str(prev.get("type") or "free") != new_type and not reason:
        return jsonify({"success": False, "message": "판정 전환 시 사유는 필수입니다."}), 400
    if new_type == "paid" and "amount" in data:
        try:
            # 입력 검증 실패는 400. 409는 낙관/무결성 전용(structured_data 로드 실패 등).
            _coerce_billing_amount(data["amount"])
        except ValueError as e:
            return jsonify({"success": False, "message": str(e)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: dict[str, Any] = {}

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_BILLING,
            command_id="AS_BILLING", body=data,
            apply=lambda sd, _order: captured.update(_apply_billing_decision(
                sd, data=data, new_type=new_type, reason=reason, user=user)),
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    billing = captured["billing"]
    # 응답 html은 낙관적 DOM 삽입용(재조회 금지). 렌더는 commit 앞 — append/patch와 같은 이유.
    entry_html = _render_as_log_entry(captured["entry"]) if captured.get("entry") else ""
    _audit_as(order, "AS_BILLING_DECIDED", user_id, note=new_type,
              extra={"billing_type": new_type, "reason": reason or None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_billing", record_only=True)
    return jsonify({
        "success": True,
        "billing": billing,
        "html": entry_html,          # 타임라인 낙관적 삽입용(없으면 빈 문자열)
        "badge_html": _render_as_billing_badge(billing),  # 상태 셀 배지 교체용
        "state_text": _as_billing_state_text(billing),    # 헤더 현재 판정 표기
    })


@erp_orders_as_bp.route("/<int:order_id>/as/upload-anchor", methods=["POST"])
@login_required
@erp_edit_required
def api_as_upload_anchor(order_id: int):
    """AS 공통첨부 결합 위치. 접수 줄 또는 주차 메모 id + 다음 sort_order.

    배치 업로드가 파일마다 주차 메모를 만들지 않도록 한 번 호출한다. 접수가 있으면
    그 id 만 읽고 mutation 하지 않는다.

    Args:
        order_id: 대상 주문 PK.

    Returns:
        200 ``{success, as_log_id, next_sort_order}`` / 404 주문 없음 / 409 뮤테이션 실패.
    """
    from foms.services.attachment_sort import next_attachment_sort_order

    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    try:
        as_log_id = ensure_as_upload_anchor_on_order(db, order, user)
    except (ValueError, RevisionError) as exc:
        return _as_error_response(db, exc)
    except DBAPIError as exc:
        db.rollback()
        if is_lock_wait_timeout(exc):
            logger.warning("AS upload anchor lock wait timeout (order_id=%s)", order_id, exc_info=True)
            return jsonify(lock_wait_timeout_payload()), 503
        logger.exception("AS upload anchor failed (order_id=%s)", order_id)
        return jsonify({"success": False, "message": SAVE_FAILED_MESSAGE}), 500
    _audit_as(order, "AS_UPLOAD_ANCHOR", user_id, extra={"as_log_id": as_log_id})
    db.commit()
    next_sort = next_attachment_sort_order(db, order_id, as_log_id)
    return jsonify({
        "success": True,
        "as_log_id": as_log_id,
        "next_sort_order": next_sort,
    })


@erp_orders_as_bp.route("/<int:order_id>/as/log", methods=["POST"])
@login_required
@erp_edit_required
def api_as_log_append(order_id: int):
    """AS 타임라인 항목 append. body {type, text}. ts·작성자는 서버가 정한다."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    try:
        log_type = coerce_client_log_type(data.get("type"))
        text = _clean_as_log_text(data.get("text"))
    except ValueError as ve:
        # 검증 실패는 400. 409는 낙관/무결성 전용(structured_data 로드 실패 등).
        return jsonify({"success": False, "message": str(ve)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: dict[str, Any] = {}

    def _append(sd: Dict[str, Any], _order: Order) -> None:
        """append_client_log 는 최초 append 시 legacy(as_content)를 as_log 로 영구화한다."""
        captured["entry"] = append_client_log(
            sd, log_type=log_type, text=text,
            by=(user.name if user else ""), by_id=(user.id if user else None))

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_LOG_APPEND,
            command_id="AS_LOG_APPEND", apply=_append, body=data,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_LOG_ADDED", user_id, extra={"log_type": log_type})
    # 렌더는 commit 앞에서 — 템플릿 오류가 "저장은 됐는데 500"이 되면
    # 클라 재시도가 append-only 리스트에 중복 항목을 남긴다.
    entry = captured["entry"]
    html = _render_as_log_entry(entry)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_log_append", record_only=True)
    return jsonify({"success": True, "entry": entry, "html": html})


@erp_orders_as_bp.route("/<int:order_id>/as/verdict", methods=["POST"])
@login_required
@erp_edit_required
def api_as_verdict(order_id: int):
    """회차 판정(완결/미결) append. body {verdict, text?}.

    T15 회차 규약 — 판정은 quick-add 가 아니라 이 전용 경로만 만든다(coerce 가 verdict
    유형을 400 으로 거부). 미결 판정이 저장되는 순간 current_as_round 파생값이 1 올라
    이후 기록이 자동으로 다음 회차 스탬프를 받는다(round+1, 별도 상태 없음). 판정의
    정정은 수정/삭제가 아니라 새 판정 append 다(_resolve_as_log_entry 가드와 대칭).

    Args:
        order_id: 대상 주문 PK.

    Returns:
        200 ``{'success', 'entry', 'html', 'current_round'}`` /
        400 검증 실패(verdict 값·본문 캡) / 404 주문 없음 / 409 낙관·무결성.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    verdict = str(data.get("verdict") or "").strip().lower()
    try:
        # 사유는 선택 — 빈 값 허용이라 _clean_as_log_text(빈 값 400)를 그대로 못 쓴다.
        _guard_as_log_raw_size(data.get("text"))
        text = sanitize_as_content_html(data.get("text"))
        if text and len(text) > AS_LOG_TEXT_MAX:
            raise ValueError("내용이 너무 깁니다.")
        if verdict not in ("resolved", "unresolved"):
            raise ValueError("판정은 완결(resolved)/미결(unresolved)만 허용됩니다.")
    except ValueError as ve:
        return jsonify({"success": False, "message": str(ve)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: dict[str, Any] = {}

    def _append(sd: Dict[str, Any], _order: Order) -> None:
        """append_verdict_log 가 판정 대상 회차 스탬프·값 검증을 소유한다."""
        case_closed = cycle_status(current_cycle(sd)) == AS_COMPLETED
        captured["entry"] = append_verdict_log(
            sd, verdict=verdict, text=text,
            by=(user.name if user else ""), by_id=(user.id if user else None))
        # 목록 미결 배지도 같이 바꾼다(ASINST-01 §5 — 폰 판정 경로와 같은 도우미).
        # 단 이미 끝난 AS 에 미결을 붙일 때는 배지를 다시 켜지 않는다(끝난 건이 미결 목록에 되살아나지 않게).
        if verdict == "resolved" or not case_closed:
            sync_as_pending_with_verdict(sd, verdict)
        captured["current_round"] = current_as_round(sd)

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_VERDICT,
            command_id="AS_VERDICT", apply=_append, body=data,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_ROUND_VERDICT", user_id, note=verdict, extra={"verdict": verdict})
    entry = captured["entry"]
    html = _render_as_log_entry(entry)  # commit 앞 렌더(append 와 동일 이유)
    db.commit()
    # 판정이 shipment.as_pending 투영을 바꾸므로 분류 토글처럼 출고 family 도 비운다(ASINST-01 §5).
    _invalidate_shipment_asrec_caches("api_as_verdict", record_only=True, shipment=True)
    return jsonify({
        "success": True, "entry": entry, "html": html,
        "current_round": captured["current_round"],
    })


@erp_orders_as_bp.route("/<int:order_id>/as/log/<log_id>", methods=["PATCH"])
@login_required
@erp_edit_required
def api_as_log_patch(order_id: int, log_id: str):
    """AS 타임라인 항목 본문 수정. 작성자 본인 · 관리자 · CS팀 · 회계팀."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    # legacy는 읽기 전용. 영구화 전(lazy) 항목도 같은 id로 노출되므로 조회 전에 막는다.
    if log_id.startswith("al_legacy_"):
        return jsonify({"success": False, "message": "이전 기록은 수정할 수 없습니다."}), 400

    data = request.get_json(silent=True) or {}
    try:
        text = _clean_as_log_text(data.get("text"))
    except ValueError as ve:
        return jsonify({"success": False, "message": str(ve)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    log = ((order.structured_data or {}).get("shipment") or {}).get("as_log") or []
    _target, perm_err = _resolve_as_log_entry(log, log_id, user, verb="수정")
    if perm_err:
        return jsonify({"success": False, "message": perm_err[0]}), perm_err[1]

    captured: dict[str, Any] = {}

    def _patch(sd: Dict[str, Any], _order: Order) -> None:
        """잠긴 사본에서 항목을 다시 찾아 본문·수정자를 갱신한다(위 검증과 같은 계약)."""
        entries = (sd.get("shipment") or {}).get("as_log") or []
        locked = next((e for e in entries if isinstance(e, dict) and e.get("id") == log_id), None)
        if locked is None:
            raise ValueError("항목을 찾을 수 없습니다.")
        locked["text"] = text
        locked["edited_at"] = now_utc_naive().isoformat()
        locked["edited_by"] = user.name if user else ""
        # 현재 건의 접수 원문을 고치면 화면 상단 "증상"(shipment.as_content)도 따라가야 한다 —
        # 안 그러면 기록은 고쳐졌는데 증상 줄은 처음 문구 그대로 남는다.
        if locked.get("type") == "reception" and locked.get("cycle_id") and (
                locked.get("cycle_id") == current_as_cycle_id(sd)):
            sd["shipment"]["as_content"] = text
        captured["entry"] = locked

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_LOG_PATCH,
            command_id=f"AS_LOG_PATCH:{log_id}", apply=_patch, body=data,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_LOG_UPDATED", user_id, extra={"log_id": str(log_id)})
    entry = captured["entry"]
    html = _render_as_log_entry(entry)  # commit 앞 렌더(append와 동일 이유)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_log_patch", record_only=True)
    return jsonify({"success": True, "entry": entry, "html": html})


@erp_orders_as_bp.route("/<int:order_id>/as/log/<log_id>/delete", methods=["POST"])
@login_required
@erp_edit_required
def api_as_log_delete(order_id: int, log_id: str):
    """AS 타임라인 항목 소프트 삭제. 작성자 본인 · 관리자 · CS팀 · 회계팀.

    DELETE 메서드·물리 삭제를 쓰지 않는 이유 — as_log 는 AS 분쟁 시 "언제 누가 뭘 했는지"의
    증거라 append-only 가 원칙이다(스펙 §8). 화면과 집계에서만 감추고 원문·작성자·시각은
    sd 에 그대로 남긴다. 감추기는 build_as_timeline_view 한 곳이 담당한다.

    상태축을 건드리지 않으므로 cycle 전이가 아니라 _run_sd_mutation(REV-00)으로 감싼다
    — append·patch 와 같은 계층이다. text 를 만지지 않으므로 sanitize 대상도 아니다.

    Args:
        order_id: 대상 주문 PK.
        log_id: 삭제할 as_log 항목 id.

    Returns:
        {'success': True, 'cell_html': PC 요약 셀 재렌더 HTML}.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    # legacy 는 영구화 전(lazy) 항목도 같은 id 로 노출되므로 조회 전에 막는다(PATCH 와 동일).
    if log_id.startswith("al_legacy_"):
        return jsonify({"success": False, "message": "이전 기록은 삭제할 수 없습니다."}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    log = ((order.structured_data or {}).get("shipment") or {}).get("as_log") or []
    target, perm_err = _resolve_as_log_entry(log, log_id, user, verb="삭제")
    if perm_err:
        return jsonify({"success": False, "message": perm_err[0]}), perm_err[1]
    if target.get("deleted") is True:
        # 멱등: 이미 지운 항목 재요청(연타·뒤늦은 재시도)은 성공으로 흘리고 셀만 다시 준다.
        # mutation 을 돌리지 않으므로 무변경에 REV bump·receipt 를 남기지 않는다.
        return jsonify({
            "success": True,
            "cell_html": _render_as_timeline_cell(order_id, order.structured_data or {}),
        })

    body = request.get_json(silent=True) or {}
    captured: dict[str, Any] = {}

    def _delete(sd: Dict[str, Any], _order: Order) -> None:
        """잠긴 사본에서 항목을 다시 찾아 삭제 플래그만 세운다(위 검증과 같은 계약)."""
        entries = (sd.get("shipment") or {}).get("as_log") or []
        locked = next((e for e in entries if isinstance(e, dict) and e.get("id") == log_id), None)
        if locked is None:
            raise ValueError("항목을 찾을 수 없습니다.")
        locked["deleted"] = True
        locked["deleted_at"] = now_utc_naive().isoformat()
        locked["deleted_by"] = user.name if user else ""
        # 현재 건의 접수 글을 지우면 화면 위 "증상"(shipment.as_content)도 따라가야 한다 — 수정
        # (_patch)과 같은 규칙. 안 그러면 글은 지웠는데 증상 줄 · 출고 표 · 지도에는 옛 글이
        # 그대로 남는다(운영 5687, 2026-11-20). 남은 접수 글이 있으면 그 글, 없으면 빈 값.
        if locked.get("type") == "reception" and locked.get("cycle_id") and (
                locked.get("cycle_id") == current_as_cycle_id(sd)):
            remaining = current_reception_entry(sd)
            sd["shipment"]["as_content"] = str(remaining.get("text") or "") if remaining else ""
        captured["sd"] = sd

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_LOG_DELETE,
            command_id=f"AS_LOG_DELETE:{log_id}", apply=_delete, body=body,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_LOG_DELETED", user_id, extra={"log_id": str(log_id)})
    cell_html = _render_as_timeline_cell(order_id, captured["sd"])  # commit 앞 렌더
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_log_delete", record_only=True)
    return jsonify({"success": True, "cell_html": cell_html})


# --------------------------------------------------------------------------- #
# AS 기준 일정 매칭 링크(schedule_link) — 매칭 / 재적용 / 무시 / 해제
# --------------------------------------------------------------------------- #
# 스펙: docs/specs/2026-07-30-as-schedule-link-drift-design.md §3·§4·§6.
# 판정·스키마는 순수 서비스(foms/services/orders/as_schedule_link.py)가 SSOT 고,
# 여기서는 검증·기준 주문 재조회·mutation 배선만 한다.
_SCHEDULE_LINK_ACTIONS = ("link", "relink", "ack", "unlink")
_SCHEDULE_LINK_ACTION_LABELS = {
    "link": "매칭", "relink": "재적용", "ack": "무시", "unlink": "해제",
}


def _ref_construction_date(ref: Order) -> str:
    """기준 주문의 **현재** 시공일(Ds). ``erp_construction_date`` 우선, 없으면 ``scheduled_date``.

    Args:
        ref: 기준 주문(활성 확인 완료).

    Returns:
        비어 있지 않은 날짜 문자열.

    Raises:
        ValueError: 두 값 모두 비어 있을 때 — 비교 기준선(D0)이 없으면 드리프트 판정
            자체가 성립하지 않으므로 링크를 만들지 않는다(호출부에서 400).
    """
    for value in (ref.erp_construction_date, ref.scheduled_date):
        text = str(value or "").strip()
        if text:
            return text
    raise ValueError("기준 주문에 시공일이 없어 일정을 매칭할 수 없습니다.")


def _resolve_schedule_link_ref(db: Session, raw_ref_id: object, *, as_order_id: int):
    """기준 주문 id 를 검증·로드하고 서버 기준의 현재 시공일까지 확정한다.

    클라이언트가 보낸 ``ref_date`` 는 채택하지 않는다 — 모달을 열어둔 사이 기준 주문의
    시공일이 바뀌었을 수 있어(stale) 링크의 D0 가 처음부터 틀어진다(스펙 §6).

    Args:
        db: 요청 세션.
        raw_ref_id: 기준 주문 id 원본(요청 body 또는 기존 링크에서 온 값).
        as_order_id: 요청 대상 AS 주문 id(자기 자신 매칭 차단용).

    Returns:
        ``((ref_order_id, ref_date), None)`` 또는 ``(None, (응답, 상태코드))``.
    """
    try:
        ref_id = int(raw_ref_id)
    except (TypeError, ValueError):
        return None, (jsonify({"success": False, "message": "기준 주문 id가 필요합니다."}), 400)
    if ref_id == as_order_id:
        return None, (
            jsonify({"success": False, "message": "자기 자신을 기준으로 매칭할 수 없습니다."}), 400)
    ref, err = _load_active_order(db, ref_id)
    # 읽을 수 없는 주문(프리랜서의 남의 주문 등)은 없는 주문과 같은 답 — 시공일 · 존재가 새지 않는다(D27 검토 2).
    if err or not can_read_ref_order(db, getattr(g, "current_user", None), ref_id):
        return None, (jsonify({"success": False, "message": "기준 주문을 찾을 수 없습니다."}), 404)
    try:
        return (ref_id, _ref_construction_date(ref)), None
    except ValueError as ve:
        return None, (jsonify({"success": False, "message": str(ve)}), 400)


def _plan_schedule_link(db: Session, order: Order, data: Dict[str, Any]):
    """요청을 검증해 실행 계획을 확정한다(쓰기 전 단계 — 잠금 없이 판단 가능한 것만).

    Args:
        db: 요청 세션. order: 대상 AS 주문. data: 요청 body.

    Returns:
        ``((action, ref_order_id, ref_date, 기존 링크), None)`` 또는 ``(None, (응답, 상태코드))``.
        ``unlink`` 는 기준 주문을 조회하지 않으므로 ref 두 값이 None 이다.
    """
    action = str(data.get("action") or "").strip()
    if action not in _SCHEDULE_LINK_ACTIONS:
        return None, (jsonify({"success": False, "message": "지원하지 않는 action 입니다."}), 400)
    existing = read_link(order.structured_data or {})
    if action in ("relink", "ack") and existing is None:
        return None, (jsonify({"success": False, "message": "연결된 기준 일정이 없습니다."}), 409)
    if action == "unlink":
        return (action, None, None, existing), None
    raw_ref = data.get("ref_order_id") if action == "link" else existing.get("ref_order_id")
    resolved, err = _resolve_schedule_link_ref(db, raw_ref, as_order_id=order.id)
    if err:
        return None, err
    return (action, resolved[0], resolved[1], existing), None


def _apply_schedule_link(
    sd: Dict[str, Any], *, action: str, ref_date: Optional[str], unlink_log: str = "기준 일정 매칭 해제",
) -> Dict[str, Any]:
    """잠긴 sd 에 링크 액션(``relink``/``ack``/링크만 해제)을 적용한다(``_run_sd_mutation`` 의 apply 본체).

    ``link``(매칭)는 여기를 타지 않는다 — 출고 [넣기]와 같은 서비스
    (:func:`apply_as_recommendation_and_commit`)로 간다. ``unlink`` 만 AS 타임라인에 system 항목을
    남긴다 — ``relink``/``ack`` 은 날짜 자체를 바꾸지 않고(방문일 쓰기는 update_order_field 소관)
    노이즈만 늘린다.

    Args:
        sd: 잠긴 주문 structured_data 사본.
        action: ``relink``|``ack``|``unlink``.
        ref_date: 서버가 재조회한 기준 주문 현재 시공일(unlink 는 None).
        unlink_log: 링크만 해제할 때 타임라인에 남길 문구.

    Returns:
        ``{'link': 갱신된 링크 or None, 'cleared': bool, 'as_visit_date': str|None}``.

    Raises:
        ValueError: relink/ack 인데 잠근 뒤 링크가 사라진 경우(경쟁) → 호출부에서 409.
    """
    cleared = False
    if action == "relink":
        if not relink(sd, ref_date):
            raise ValueError("연결된 기준 일정이 없습니다.")
    elif action == "ack":
        if not ack_link(sd, ref_date):
            raise ValueError("연결된 기준 일정이 없습니다.")
    else:
        cleared = clear_link(sd)
        if cleared:
            append_system_log(sd, text=unlink_log)
    return {"link": read_link(sd), "cleared": cleared, "as_visit_date": read_as_visit_date(sd)}


def _schedule_link_payload(
    *, action: str, link: Optional[dict], cleared: bool, ref_date: Optional[str],
    as_visit_date: Optional[str],
) -> Dict[str, Any]:
    """성공 응답 조립 — 링크 + 방금 확정한 기준일 기준의 드리프트 판정.

    Args:
        action: 수행한 액션. link: 갱신 후 링크(없으면 None). cleared: unlink 성사 여부.
        ref_date: 기준 주문의 현재 시공일(Ds). as_visit_date: AS 현재 방문일(Da).

    Returns:
        ``{'success', 'link', 'drift'}`` (+ unlink 는 ``'cleared'``).
    """
    payload: Dict[str, Any] = {
        "success": True,
        "link": link,
        "drift": evaluate_drift(link, ref_current_date=ref_date,
                                as_visit_date=as_visit_date, ref_missing=False),
    }
    if action == "unlink":
        payload["cleared"] = cleared
    return payload


_LINK_ERROR_TEXT = {
    "INVALID_SHIPMENT": "AS 건이나 삭제된 주문은 기준 일정으로 매칭할 수 없습니다.",
    "NO_SHIP_DATE": "기준 주문에 시공일이 없어 일정을 매칭할 수 없습니다.",
    "NO_AS_CYCLE": "접수된 AS 가 없어 일정을 매칭할 수 없습니다.",
    "AS_COMPLETED": "완료된 AS 는 일정을 매칭할 수 없습니다.",
}
# 연결 해제 때 방문일 · 담당을 되돌릴 수 없는 사정(수동 변경 등) — 이때는 연결만 풀고 날짜는 그대로 둔다.
def _safe_int(value: object) -> Optional[int]:
    """느슨한 int 변환(실패 시 None)."""
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _link_response_for_order(order: Order, *, action: str, restored: Optional[bool] = None,
                             message: Optional[str] = None) -> Dict[str, Any]:
    """커밋 뒤 AS 주문의 현재 링크 · 방문일로 성공 응답을 만든다(기준일은 링크에 적힌 값)."""
    sd = order.structured_data or {}
    link = read_link(sd)
    payload = _schedule_link_payload(
        action=action, link=link, cleared=(link is None),
        ref_date=(link or {}).get("ref_date"), as_visit_date=read_as_visit_date(sd))
    if restored is not None:
        payload["restored"] = restored
    if message:
        payload["message"] = message
    return payload


def _schedule_link_via_shipment_apply(db: Session, order: Order, ref_id: int, ref_date: str,
                                      data: Dict[str, Any], user_id: Any,
                                      previous: Optional[Dict[str, Any]] = None):
    """AS 탭 [매칭] — 출고 [넣기]와 같은 서비스로 방문일 · 담당 · 연결 기록을 한 번에 쓴다.

    기존 AS 방문일이 기준 시공일과 다르면 409 + ``code='AS_VISIT_CONFLICT'`` 로 돌려준다 —
    화면이 확인을 받은 뒤 ``force=true`` 로 다시 보낸다.
    """
    try:
        apply_as_recommendation_and_commit(
            db, shipment_order_id=ref_id, as_order_id=order.id, actor_user_id=user_id,
            force=bool(data.get("force")), source_screen="as_dashboard_schedule_link",
            system_log_text=f"기준 일정 매칭: 주문 #{ref_id} ({ref_date})",
            audit_label="AS 탭 기준 일정 매칭", cache_reason="api_as_schedule_link",
        )
    except ASRecommendationError as err:
        body: Dict[str, Any] = {
            "success": False, "code": err.error_code,
            "message": _LINK_ERROR_TEXT.get(err.error_code, str(err)),
        }
        if err.error_code == "AS_VISIT_CONFLICT":
            body["existing_visit_date"] = read_as_visit_date(order.structured_data)
            body["ref_date"] = ref_date
            body["message"] = "이미 다른 방문일이 있습니다. 기준 일정으로 바꿀지 확인이 필요합니다."
        return jsonify(body), err.status_code
    except Exception as exc:  # noqa: BLE001
        logger.warning("[AS-LINK] 기준 일정 매칭 실패 as=%s ship=%s", order.id, ref_id, exc_info=True)
        return _as_error_response(db, exc)
    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id, note=_SCHEDULE_LINK_ACTION_LABELS["link"],
              extra={"link_action": "link", "ref_order_id": ref_id, "ref_date": ref_date})
    db.commit()
    _detach_previous_shipment_link(db, order, previous, ref_id, user_id)
    return jsonify(_link_response_for_order(order, action="link"))


def _detach_previous_shipment_link(db: Session, order: Order, previous: Optional[Dict[str, Any]],
                                   new_ref_id: int, user_id: Any) -> None:
    """다른 시공 주문으로 매칭을 옮겼으면 옛 출고 주문에 남은 넣기 기록만 지운다(방문일 · 담당은 새 매칭 그대로).

    새 매칭이 이미 커밋된 뒤라 실패해도 응답은 성공이다 — 옛 기록은 출고 화면 [취소] 단추로도 지울 수 있다.
    """
    old_ref = _safe_int((previous or {}).get("ref_order_id"))
    if not old_ref or old_ref == int(new_ref_id) or (previous or {}).get("source") != SOURCE_SHIPMENT:
        return
    old_ship = db.get(Order, old_ref)
    if old_ship is None or not has_as_recommendation_snapshot(old_ship, order.id):
        return
    try:
        detach_as_recommendation_and_commit(
            db, shipment_order_id=old_ref, as_order_id=order.id, actor_user_id=user_id,
            audit_label="AS 탭 기준 일정 옮김 — 옛 출고 기록 지움",
        )
    except Exception:  # noqa: BLE001
        db.rollback()
        logger.exception("[AS-LINK] 옛 출고 넣기 기록 지우기 실패 as=%s ship=%s", order.id, old_ref)


def _schedule_unlink_link_only(db: Session, order: Order, data: Dict[str, Any], user_id: Any):
    """링크만 지운다(방문일 · 담당은 그대로). 출고 snapshot 이 없는 옛 가까운 일정 연결이 쓴다."""
    captured: Dict[str, Any] = {}
    try:
        _run_sd_mutation(
            db, order_id=order.id, actor_user_id=user_id,
            policy_id=POLICY_AS_SCHEDULE_LINK, command_id="AS_SCHEDULE_LINK", body=data,
            apply=lambda sd, _order: captured.update(_apply_schedule_link(
                sd, action="unlink", ref_date=None)),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("[AS-LINK] 연결만 해제 실패 as=%s", order.id, exc_info=True)
        return _as_error_response(db, exc)
    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id, note=_SCHEDULE_LINK_ACTION_LABELS["unlink"],
              extra={"link_action": "unlink", "ref_order_id": None, "ref_date": None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_schedule_link", record_only=True)
    payload = _schedule_link_payload(
        action="unlink", link=captured["link"], cleared=captured["cleared"],
        ref_date=None, as_visit_date=captured["as_visit_date"])
    payload["restored"] = False
    return jsonify(payload)


def _schedule_unlink(db: Session, order: Order, existing: Dict[str, Any], data: Dict[str, Any],
                     user_id: Any):
    """[연결 해제] — 출고 [넣기]로 만든 연결이면 출고 [취소]와 같은 서비스로 방문일 · 담당을 되돌린다.

    * 출고 snapshot 이 있으면 :func:`cancel_or_detach_as_recommendation_and_commit` (방문일 · 담당 복원 + 연결 해제).
    * 그 뒤 손으로 방문일 · 담당을 바꿨으면(409) 방문일은 두고 연결만 풀며 안내 문구를 돌려준다.
    * 옛 가까운 일정 연결(snapshot 없음)은 지금처럼 연결만 푼다.
    """
    ref_id = _safe_int(existing.get("ref_order_id"))
    ship = db.get(Order, ref_id) if ref_id else None
    if (ship is None or existing.get("source") != SOURCE_SHIPMENT
            or not has_as_recommendation_snapshot(ship, order.id)):
        return _schedule_unlink_link_only(db, order, data, user_id)
    try:
        result = cancel_or_detach_as_recommendation_and_commit(
            db, shipment_order_id=ref_id, as_order_id=order.id, actor_user_id=user_id,
            system_log_text="기준 일정 매칭 해제 (방문일 · 담당을 매칭 전으로 되돌림)",
            audit_label="AS 탭 기준 일정 매칭 해제", cache_reason="api_as_schedule_link",
            detach_system_log_text="기준 일정 매칭 해제 (방문일 · 담당은 그대로 둠)",
        )
    except ASRecommendationError as err:
        return jsonify({"success": False, "code": err.error_code, "message": str(err)}), err.status_code
    except Exception as exc:  # noqa: BLE001
        logger.warning("[AS-LINK] 매칭 해제 실패 as=%s ship=%s", order.id, ref_id, exc_info=True)
        return _as_error_response(db, exc)
    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id, note=_SCHEDULE_LINK_ACTION_LABELS["unlink"],
              extra={"link_action": "unlink", "ref_order_id": ref_id, "ref_date": None})
    db.commit()
    if not result["restored"]:
        return jsonify(_link_response_for_order(
            order, action="unlink", restored=False, message=result["message"]))
    payload = _link_response_for_order(order, action="unlink", restored=True)
    payload["cleared"] = True
    return jsonify(payload)


@erp_orders_as_bp.route("/<int:order_id>/as/schedule-link", methods=["POST"])
@login_required
@erp_edit_required
def api_as_schedule_link(order_id: int):
    """AS 기준 일정 링크 쓰기. body ``{action, ref_order_id?, force?}``.

    기준일(D0)은 서버가 기준 주문에서 다시 읽는다 — 클라이언트 ``ref_date`` 는 참고도
    하지 않는다(스펙 §6, stale 방지).

    * ``link``: 출고 탭 [넣기]와 같은 길(:func:`apply_as_recommendation_and_commit`) — 기준 시공일을
      방문일로, 기준 주문의 시공자를 담당으로 쓰고 출고 쪽에 추천 기록을 남긴다. 기존 방문일이 다르면
      409 ``AS_VISIT_CONFLICT``, ``force=true`` 로 덮는다.
    * ``unlink``: 출고 [넣기]로 만든 연결이면 [취소]와 같은 길로 방문일 · 담당을 되돌린다. 수동 변경이
      있으면 연결만 풀고 ``message`` 로 알린다. 옛 가까운 일정 연결은 연결만 푼다.

    Args:
        order_id: 대상 AS 주문 PK.

    Returns:
        200 ``{'success', 'link', 'drift'}`` (unlink 는 ``'cleared'``, ``'restored'``, 선택 ``'message'``) /
        400 검증 실패 / 404 기준 주문 없음·삭제됨 / 409 링크 없음·무결성·방문일 충돌.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    plan, plan_err = _plan_schedule_link(db, order, data)
    if plan_err:
        return plan_err
    action, ref_id, ref_date, existing = plan
    user_id = session.get("user_id")
    if action == "link":
        return _schedule_link_via_shipment_apply(db, order, ref_id, ref_date, data, user_id,
                                                previous=dict(existing) if existing else None)
    if action == "unlink":
        if existing is None:
            # 멱등: 이미 해제된 링크의 재요청에 REV bump·receipt·system 로그를 남기지 않는다
            # (as/log delete 선례 — 무변경에 mutation 을 돌리지 않는다).
            return jsonify(_schedule_link_payload(
                action=action, link=None, cleared=False, ref_date=None,
                as_visit_date=read_as_visit_date(order.structured_data)))
        return _schedule_unlink(db, order, existing, data, user_id)
    captured: Dict[str, Any] = {}
    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id,
            policy_id=POLICY_AS_SCHEDULE_LINK, command_id="AS_SCHEDULE_LINK", body=data,
            apply=lambda sd, _order: captured.update(_apply_schedule_link(
                sd, action=action, ref_date=ref_date)),
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_SCHEDULE_LINK_CHANGED", user_id,
              note=_SCHEDULE_LINK_ACTION_LABELS[action],
              extra={"link_action": action, "ref_order_id": ref_id, "ref_date": ref_date})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_schedule_link", record_only=True)
    return jsonify(_schedule_link_payload(
        action=action, link=captured["link"], cleared=captured["cleared"],
        ref_date=ref_date, as_visit_date=captured["as_visit_date"]))



# --------------------------------------------------------------------------- #
# AS 영업 전달 배정(sales_delivery) — 배정 / 재배정 / 확인 / 해제 / 전달 / 택배
# --------------------------------------------------------------------------- #
# 스펙: docs/specs/2026-09-09-as-sales-delivery-measurement-assignment-design.md §2·§5.
# 스키마·상태 판정은 순수 서비스(foms/services/orders/sales_delivery_link.py)가 SSOT 고,
# 여기서는 검증·기준 실측 주문 재조회·mutation 배선만 한다.
# `schedule.as_visit.schedule_link`(위 섹션)과 **다른 축**이다 — 서로 건드리지 않는다.
_SALES_DELIVERY_ACTIONS = (
    "assign", "reassign", "ack", "unassign", "deliver", "undeliver", "parcel", "parcel_cancel",
    "set_manager",
)
_SALES_DELIVERY_ACTION_LABELS = {
    "assign": "배정", "reassign": "재배정", "ack": "일정변경 확인", "unassign": "배정 해제",
    "deliver": "전달 완료", "undeliver": "전달 완료 취소",
    "parcel": "택배 전환", "parcel_cancel": "택배 전환 취소",
    "set_manager": "전달 담당 변경",
}
# 링크가 있어야만 성립하는 액션(없으면 409).
_SALES_DELIVERY_LINK_REQUIRED = ("reassign", "ack", "deliver", "undeliver", "set_manager")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _iso_date_text(value: Any) -> Optional[str]:
    """날짜 값에서 'YYYY-MM-DD' 모양만 통과시킨다(varchar 오염값 '미정' 차단).

    Args:
        value: 날짜 원본(str/date/datetime/None).

    Returns:
        ISO 날짜 문자열 또는 None.
    """
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.date().isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    text = str(value).strip()[:10]
    return text if _ISO_DATE_RE.match(text) else None


def _ref_measurement_date(ref: Order) -> Optional[str]:
    """기준 주문의 **현재** 실측일(Ds). ``order_schedule_dates`` 최솟값 우선.

    싱크 컬럼(``erp_measurement_date``)은 복수 실측 일정 중 첫 날짜만 담으므로 SSOT 가
    아니다. 행이 하나도 없을 때만 ``structured_data.schedule.measurement.date`` 를 읽고,
    거기 값이 리스트면 첫 날짜를 쓴다.

    Args:
        ref: 기준 실측 주문(활성 확인 완료).

    Returns:
        'YYYY-MM-DD' 문자열, 실측일이 하나도 없으면 None.
    """
    dates = sorted(
        value
        for value in (
            _iso_date_text(getattr(row, "date", None))
            for row in (getattr(ref, "schedule_dates", None) or [])
            if getattr(row, "kind", None) == "measurement"
        )
        if value
    )
    if dates:
        return dates[0]
    sd = ref.structured_data if isinstance(ref.structured_data, dict) else {}
    raw = ((sd.get("schedule") or {}).get("measurement") or {}).get("date")
    if isinstance(raw, (list, tuple)):
        raw = next((v for v in raw if _iso_date_text(v)), None)
    return _iso_date_text(raw)


def _ref_measurement_manager(ref: Order) -> Optional[str]:
    """기준 실측 주문의 담당자 표시명 스냅샷.

    ``structured_data.parties.manager`` 가 정본이고, 없으면 플랫 컬럼
    ``Order.manager_name`` 으로 폴백한다(둘 다 id 문자열일 수 있어 정규화한다).

    Args:
        ref: 기준 실측 주문.

    Returns:
        담당자 표시명, 없으면 None.
    """
    sd = ref.structured_data if isinstance(ref.structured_data, dict) else {}
    manager = (sd.get("parties") or {}).get("manager")
    raw = manager.get("name") if isinstance(manager, dict) else manager
    name = normalize_manager_name(raw, fallback=getattr(ref, "manager_name", "") or "")
    return name or None


def _current_measurement_date(db: Session, ref_order_id: Any) -> Optional[str]:
    """기준 주문 id 로 현재 실측일만 느슨하게 읽는다(없으면 None — 드리프트 판정용).

    ``ack``/``deliver`` 처럼 이미 걸린 링크를 다루는 액션은 기준 주문이 사라졌어도
    막지 않는다(그 상황의 정답은 해제이지 오류가 아니다). 그래서 여기서는 404 를
    만들지 않고 None 을 돌려 ``ref_gone`` 으로 흐르게 한다.

    Args:
        db: 요청 세션. ref_order_id: 링크에 적힌 기준 주문 id.

    Returns:
        'YYYY-MM-DD' 또는 None.
    """
    try:
        ref_id = int(ref_order_id)
    except (TypeError, ValueError):
        return None
    ref = db.get(Order, ref_id)
    if not ref or ref.status == "DELETED" or ref.deleted_at is not None:
        return None
    return _ref_measurement_date(ref)


def _resolve_sales_delivery_ref(db: Session, raw_ref_id: object, *, as_order_id: int):
    """기준 실측 주문을 검증·로드하고 실측일·담당자를 서버 기준으로 확정한다.

    클라이언트가 보낸 ``ref_date``/``ref_manager`` 는 채택하지 않는다 — 모달을 열어둔
    사이 실측일이 바뀌었을 수 있어 링크의 D0 가 처음부터 틀어진다(스펙 §5).

    Args:
        db: 요청 세션. raw_ref_id: 기준 주문 id 원본. as_order_id: 요청 대상 주문 id.

    Returns:
        ``((ref_order_id, ref_date, ref_manager), None)`` 또는 ``(None, (응답, 상태코드))``.
    """
    try:
        ref_id = int(raw_ref_id)
    except (TypeError, ValueError):
        return None, (jsonify({"success": False, "message": "기준 실측 주문 id가 필요합니다."}), 400)
    if ref_id == as_order_id:
        return None, (
            jsonify({"success": False, "message": "자기 자신에게 전달을 배정할 수 없습니다."}), 400)
    ref, err = _load_active_order(db, ref_id)
    # 읽을 수 없는 주문은 없는 주문과 같은 답 — 실측일 · 담당자 · 존재가 새지 않는다(D27 검토 2).
    if err or not can_read_ref_order(db, getattr(g, "current_user", None), ref_id):
        return None, (
            jsonify({"success": False, "message": "기준 실측 주문을 찾을 수 없습니다."}), 404)
    ref_date = _ref_measurement_date(ref)
    if not ref_date:
        return None, (
            jsonify({"success": False, "message": "기준 주문에 실측일이 없어 배정할 수 없습니다."}),
            400)
    ref_manager = _ref_measurement_manager(ref)
    if is_freelancer_name(db, ref_manager):
        return None, (
            jsonify({"success": False, "message": "프리랜서 실측 일정에는 태울 수 없습니다."}), 400)
    return (ref_id, ref_date, ref_manager), None


def _plan_sales_delivery(db: Session, order: Order, data: Dict[str, Any]):
    """요청을 검증해 실행 계획을 확정한다(쓰기 전 단계 — 잠금 없이 판단 가능한 것만).

    Args:
        db: 요청 세션. order: 대상 전달 건 주문. data: 요청 body.

    Returns:
        ``((action, ref_order_id, ref_date, ref_manager, ref_current_date, 기존 링크), None)``
        또는 ``(None, (응답, 상태코드))``.
    """
    action = str(data.get("action") or "").strip()
    if action not in _SALES_DELIVERY_ACTIONS:
        return None, (jsonify({"success": False, "message": "지원하지 않는 action 입니다."}), 400)
    existing = sdl.read_link(order.structured_data or {})
    if action in _SALES_DELIVERY_LINK_REQUIRED and existing is None:
        return None, (jsonify({"success": False, "message": "배정된 실측 일정이 없습니다."}), 409)
    if action in ("assign", "reassign"):
        raw_ref = data.get("ref_order_id")
        if raw_ref is None and existing is not None:
            raw_ref = existing.get("ref_order_id")
        resolved, err = _resolve_sales_delivery_ref(db, raw_ref, as_order_id=order.id)
        if err:
            return None, err
        ref_id, ref_date, ref_manager = resolved
        return (action, ref_id, ref_date, ref_manager, ref_date, existing), None
    ref_current = (
        _current_measurement_date(db, existing.get("ref_order_id")) if existing else None)
    if action == "set_manager":
        if existing.get("status") == sdl.STATUS_DELIVERED:
            return None, (
                jsonify({"success": False, "message": "이미 전달을 마친 건은 담당을 바꿀 수 없습니다."}), 409)
        picked = resolve_assignable_manager(db, data.get("manager_name"))
        if picked is None:
            return None, (jsonify({"success": False, "message": "고를 수 없는 담당입니다."}), 400)
        return (action, None, None, picked, ref_current, existing), None
    return (action, None, None, None, ref_current, existing), None


def _apply_sales_delivery(
    sd: Dict[str, Any], *, action: str, ref_order_id: Optional[int], ref_date: Optional[str],
    ref_manager: Optional[str], ref_current_date: Optional[str],
    user_id: Optional[int], user_name: str, carrier: Optional[str], tracking_no: Optional[str],
) -> Dict[str, Any]:
    """잠긴 sd 에 전달 배정 액션을 적용한다(``_run_sd_mutation`` 의 apply 본체).

    AS 타임라인 system 항목은 ``assign``·``unassign``·``deliver``·``parcel`` 4개와, 담당이 실제로
    바뀐 ``set_manager`` 만 남긴다 —
    ``ack``/``reassign``/``undeliver``/``parcel_cancel`` 은 정정·확인이라 노이즈만 늘린다
    (스펙 §5). 같은 액션을 두 번 눌러도 상태가 실제로 바뀔 때만 남긴다.

    Args:
        sd: 잠긴 주문 structured_data 사본. action: 9종 액션 중 하나.
        ref_order_id: 기준 실측 주문 id(assign/reassign 만). ref_date: 서버 재조회 실측일.
        ref_manager: 서버 재조회 담당자 스냅샷(set_manager 는 새 전달 담당). ref_current_date: ack 가 굳힐 현재 실측일.
        user_id: actor id. user_name: actor 표시명.
        carrier: 택배사(parcel). tracking_no: 송장번호(parcel).

    Returns:
        ``{'link': 갱신된 링크 or None, 'cleared': bool}``.

    Raises:
        ValueError: 잠근 뒤 링크가 사라진 경우(경쟁) → 호출부에서 409.
    """
    cleared = False
    # 스칼라로 떠 둔다 — read_link 는 sd 안의 **살아있는 dict** 를 돌려주므로 아래
    # mutate 후 다시 읽으면 "바뀌기 전 상태"가 이미 덮여 있다(로그 중복 판정 오염).
    existing_link = sdl.read_link(sd)
    had_link = existing_link is not None
    before_status = (existing_link or {}).get("status")
    if action in ("assign", "reassign"):
        sdl.write_link(sd, ref_order_id=ref_order_id, ref_date=ref_date, ref_manager=ref_manager,
                       actor_user_id=user_id, actor_name=user_name, now=now_utc_naive())
        if action == "assign":
            append_system_log(sd, text=f"전달 배정: 실측 주문 #{ref_order_id} ({ref_date})")
    elif action == "ack":
        if not sdl.ack_link(sd, ref_current_date):
            raise ValueError("배정된 실측 일정이 없습니다.")
    elif action == "unassign":
        cleared = sdl.clear_link(sd)
        if cleared:
            append_system_log(sd, text="전달 배정 해제")
    elif action == "deliver":
        if not sdl.mark_delivered(sd, at=now_utc_naive(), by=user_name):
            raise ValueError("배정된 실측 일정이 없습니다.")
        if before_status != sdl.STATUS_DELIVERED:
            append_system_log(sd, text="전달 완료")
    elif action == "undeliver":
        if sdl.read_link(sd) is None:
            raise ValueError("배정된 실측 일정이 없습니다.")
        sdl.unmark_delivered(sd)
    elif action == "set_manager":
        changed, before = sdl.set_ref_manager(sd, ref_manager)
        if changed:
            append_system_log(sd, text=f"전달 담당 변경: {before or '미정'} → {ref_manager}")
    elif action == "parcel":
        was_parcel = sdl.read_method(sd) == sdl.METHOD_PARCEL
        sdl.set_method(sd, sdl.METHOD_PARCEL,
                       parcel={"carrier": carrier, "tracking_no": tracking_no},
                       actor_name=user_name, now=now_utc_naive())
        cleared = had_link
        if not was_parcel:
            suffix = " ".join(t for t in (carrier, tracking_no) if t)
            append_system_log(sd, text=f"택배 전환: {suffix}" if suffix else "택배 전환")
    else:  # parcel_cancel
        sdl.set_method(sd, sdl.METHOD_SALES)
    return {"link": sdl.read_link(sd), "cleared": cleared}


def _sales_delivery_payload(sd: Optional[dict], ref_current_date: Optional[str]) -> Dict[str, Any]:
    """성공 응답 조립 — 링크·드리프트·표시 상태·전달 수단(읽기 SSOT 는 순수 서비스).

    Args:
        sd: 커밋 대상 structured_data. ref_current_date: 기준 주문의 현재 실측일(Ds).

    Returns:
        ``{'success', 'link', 'drift', 'display_state', 'method'}``.
    """
    return {
        "success": True,
        "link": sdl.read_link(sd),
        "drift": sdl.evaluate_drift(sd, ref_current_date),
        "display_state": sdl.derive_display_state(sd),
        "method": sdl.read_method(sd),
    }


def _sales_delivery_text(value: object, limit: int = 60) -> Optional[str]:
    """택배사/송장번호 같은 짧은 자유 입력을 정리한다(공백 제거 + 길이 상한).

    Args:
        value: 요청 body 값. limit: 최대 길이.

    Returns:
        정리된 문자열, 비었으면 None.
    """
    text = str(value or "").strip()
    return text[:limit] if text else None


@erp_orders_as_bp.route("/<int:order_id>/sales-delivery", methods=["POST"])
@login_required
@erp_edit_required
def api_as_sales_delivery(order_id: int):
    """AS 영업 전달 배정 쓰기. body ``{action, ref_order_id?, carrier?, tracking_no?, manager_name?}``.

    실측일(D0)·담당자는 서버가 기준 실측 주문에서 다시 읽는다 — 클라이언트가 보낸
    값은 참고도 하지 않는다(스펙 §5, stale 방지).

    Args:
        order_id: 대상 전달 건 주문 PK.

    Returns:
        200 ``{'success', 'link', 'drift', 'display_state', 'method'}`` /
        400 잘못된 action·ref 없음·자기참조·실측일 없음·프리랜서 실측 일정·고를 수 없는 담당 / 404 기준 주문 없음·삭제됨 /
        409 링크 없음·무결성.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    plan, plan_err = _plan_sales_delivery(db, order, data)
    if plan_err:
        return plan_err
    action, ref_id, ref_date, ref_manager, ref_current, existing = plan
    if action == "unassign" and existing is None:
        # 멱등: 이미 해제된 배정의 재요청에 REV bump·receipt·system 로그를 남기지 않는다
        # (schedule-link unlink 선례 — 무변경에 mutation 을 돌리지 않는다).
        return jsonify(_sales_delivery_payload(order.structured_data, None))
    if action == "set_manager" and existing.get("ref_manager") == ref_manager:
        # 멱등: 같은 사람으로 다시 보내면 REV bump·receipt·system 로그를 남기지 않는다.
        return jsonify(_sales_delivery_payload(order.structured_data, ref_current))
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: Dict[str, Any] = {}

    def _apply(sd: Dict[str, Any], _order: Order) -> None:
        """잠긴 sd 에 액션을 적용하고 응답 조립용 사본을 붙든다."""
        captured["sd"] = sd
        captured.update(_apply_sales_delivery(
            sd, action=action, ref_order_id=ref_id, ref_date=ref_date,
            ref_manager=ref_manager, ref_current_date=ref_current,
            user_id=user_id, user_name=(user.name if user else ""),
            carrier=_sales_delivery_text(data.get("carrier")),
            tracking_no=_sales_delivery_text(data.get("tracking_no"))))

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id,
            policy_id=POLICY_AS_SALES_DELIVERY, command_id="AS_SALES_DELIVERY", body=data,
            apply=_apply,
        )
    except Exception as exc:  # noqa: BLE001
        # 409(낙관적 경쟁·무결성)까지 포함해 남긴다 — 배정 실패는 화면에 조용히 묻히면
        # "눌렀는데 안 됐다" 로만 보고되어 재현 근거가 사라진다.
        logger.warning("[AS-SD] sales-delivery mutation failed (order=%s, action=%s)",
                       order_id, action, exc_info=True)
        return _as_error_response(db, exc)

    _audit_as(order, "AS_SALES_DELIVERY_CHANGED", user_id,
              note=_SALES_DELIVERY_ACTION_LABELS[action],
              extra={"delivery_action": action, "ref_order_id": ref_id, "ref_date": ref_date})
    payload = _sales_delivery_payload(captured["sd"], ref_current)  # commit 앞 조립
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_sales_delivery", record_only=True, shipment=True)
    return jsonify(payload)


__all__ = [
    "erp_orders_as_bp",
    "api_as_start",
    "api_as_complete",
    "api_as_register",
    "api_as_schedule",
    "api_as_unschedule",
    "api_as_reopen",
    "api_as_classification",
    "api_as_billing",
    "api_as_fault",
    "api_as_log_append",
    "api_as_verdict",
    "api_as_log_patch",
    "api_as_log_delete",
    "api_as_schedule_link",
    "api_as_sales_delivery",
    "api_as_upload_anchor",
    "get_today_kst",
]


# 시공 잘못 표시 API — 같은 Blueprint 에 등록(파일이 커져서 따로 둔 모듈, 아래 import 가 라우트를 붙인다).
from foms.api.cs.as_fault_routes import api_as_fault  # noqa: E402

# 시공팀 'AS 처리 완료' API — 같은 Blueprint 에 등록(완료 · 완료 글 고치기 · 완료 취소 세 길).
from foms.api.cs.as_installer_done import (  # noqa: E402,F401
    api_as_installer_done,
    api_as_installer_done_cancel,
    api_as_installer_done_patch,
)

# 기사님 폰 AS [완결] / [미결] API — 같은 Blueprint 에 등록(ASINST-01).
from foms.api.cs.as_installer_verdict import api_as_installer_verdict  # noqa: E402,F401

# AS 방문 없이 종료 API — 같은 Blueprint 에 등록(파일이 커서 따로 둠).
from foms.api.cs.as_close_no_visit_route import api_as_close_no_visit  # noqa: E402,F401
