"""ERP 주문 시공 API — canonical construction attempt 전이 (STATE-CONST-CS-01).

시공 시작/증빙/완료/재작업을 :class:`~models.OrderConstructionAttempt`
(CONSTRUCTION-BACKFILL-00) 상태기계로 정본화한다:

* **시공 시작**: 새 UUID attempt(``IN_PROGRESS``·``is_current``)를 발급한다. 새 attempt 는
  빈 evidence 로 시작하고 시공 evidence 블록(``construction.evidence``)도 초기화해 **이전
  attempt evidence 혼입 0**(격리)을 보장한다.
* **시공 완료**: live evidence 블록을 현재 attempt 의 스냅샷으로 봉인하고 그 attempt 를 ``COMPLETED``
  (``is_current=False``)로 닫으며 main stage 를 ``CONSTRUCTION→COMPLETED`` 로 바로 옮긴다(2026-12-14 사장님
  "workflow >cs 확인은 빼자 / 시공팀이 완료 하면 완료"). CS 승인은 보지 않고 보류 · 열린 AS 만 막는다.
* **재작업(시공 불가)**: 현재 attempt 를 ``REWORKED``(``is_current=False``·terminal)로 봉인하고
  사유별 이전 단계로 되돌린다. 과거 attempt 는 **immutable**(is_current attempt 만 write 대상)
  이고, 재작업은 다음 시공 시작이 **새 attempt 를 append** 한다(override 0).

version/receipt/event 는 REV-00 :func:`execute_order_mutation` (시작/재작업/증빙)과 STATE-CORE
:func:`transition_order` (완료의 main advance)로 한 tx 원자 보장한다(commit 은 route 소유).
models·마이그레이션은 건드리지 않고 import 만 한다.
"""

import copy
import datetime
import hashlib
import json
import uuid
from typing import Any, Optional

from foms.services.datetime_kst import now_utc_naive

from flask import Blueprint, jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.web.auth import get_user_by_id, log_access, login_required
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.gate_helpers import idempotency_receipt_exists as _idempotency_receipt_exists
from foms.services.erp_display import _ensure_dict
from foms.services.error_logging import log_handled_exception
from foms.services.feature_flags import env_bool
from foms.services.construction import undo as undo_log
from foms.services.construction.photo_products import forget_photo, remember_photo
from db import get_db
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.order_transition_service import (
    COMMAND_REGISTRY,
    StageConflictError,
    TransitionCommand,
    TransitionError,
    transition_order,
)
from foms.services.orders.construction_schedule import reschedule_text_after_fail
from foms.services.orders.construction_finish_service import (
    POLICY_CONSTRUCTION_COMPLETE,
    finish_gate_code,
    finish_gate_response,
)
from foms.services.orders.construction_visit import split_flow_active, split_production_start_allowed
from foms.services.orders.cs_complete_service import apply_cs_complete_side_effects
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.remake_service import close_on_complete as close_remake_on_complete
from foms.services.orders.remake_state import (
    REMAKE_GATE_CODE,
    remake_block_body,
)
from foms.services.orders.remake_state import complete_gate_message as remake_complete_gate
from foms.services.orders.revision import RevisionError, execute_order_mutation, lock_order_row
from foms.services.orders.state_axes import AXIS_MAIN, read_main_stage
from foms.services.notifications.installer_notices import done_installer_names, notify_construction_done
from foms.services.partners.notify import notify_partner_construction_done
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from models import (
    Order,
    OrderAttachment,
    OrderConstructionAttempt,
    OrderEvent,
)

erp_orders_construction_bp = Blueprint("erp_orders_construction", __name__, url_prefix="/api/orders")

# REV-00 receipt idempotency scope 식별자(POLICY_REGISTRY 와 무관 — STATE-PROD/AS 관례).
_POLICY_CONSTRUCTION_START = "STATE_CONSTRUCTION_START"
_POLICY_CONSTRUCTION_COMPLETE = POLICY_CONSTRUCTION_COMPLETE
_POLICY_CONSTRUCTION_REWORK = "STATE_CONSTRUCTION_REWORK"

_CONSTRUCTION_STAGES = ("시공", "CONSTRUCTION")

# 시공 완료 = main CONSTRUCTION→COMPLETED(2026-12-14 사장님 "시공팀이 완료 하면 완료"). 명령 등록과 보류 · AS 게이트는
# 서비스 층 정본(construction_finish_service)에 있다 — AS 접수 · AS 닫힘 · 정리 스크립트도 같은 명령을 쓴다.

# 시공 불가(재작업) = main CONSTRUCTION→사유별 이전 단계. 사유별 command 를 쪼개지 않고
# to_values 다중 1개로 둔다 — 캐시 무효화 family 는 엔진이 실제 before/after 로 만들고,
# policy_id 를 기존 문자열 그대로 써야 영수증·멱등 이력이 끊기지 않는다. site_issue 는
# CONSTRUCTION→CONSTRUCTION 자기 전이라 expected_from 과 target 이 같다(정상).
COMMAND_REGISTRY.setdefault(
    "CONSTRUCTION_REWORK",
    TransitionCommand(
        command_id="CONSTRUCTION_REWORK",
        policy_id=_POLICY_CONSTRUCTION_REWORK,
        axis=AXIS_MAIN,
        from_values=("CONSTRUCTION",),
        to_values=("DRAWING", "MEASURE", "PRODUCTION", "CONSTRUCTION"),
        event_type="CONSTRUCTION_REWORKED",
        effect_type="STAGE_NOTIFICATION",
        extra_families=(),
    ),
)


# --------------------------------------------------------------------------- #
# REV-00 조립 헬퍼(idempotency/scope/receipt) — STATE-PROD-01 관례 복제(파일 로컬)
# --------------------------------------------------------------------------- #
def _idempotency_key(body: dict[str, Any]) -> Optional[str]:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(receipt 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def _request_hash(body: dict[str, Any]) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용)."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _transition_error_response(exc: Exception):
    """전이 엔진/REV helper 예외를 route JSON 오류로 매핑(stage 불일치는 INVALID_STAGE)."""
    code = "INVALID_STAGE" if isinstance(exc, StageConflictError) else getattr(exc, "error_code", "TRANSITION_ERROR")
    status = getattr(exc, "status_code", 409)
    return jsonify({"success": False, "code": code, "message": str(exc)}), status


# --------------------------------------------------------------------------- #
# construction attempt 헬퍼(OrderConstructionAttempt DB registry)
# --------------------------------------------------------------------------- #
def _current_attempt(db: Any, order_id: int) -> Optional[OrderConstructionAttempt]:
    """주문의 current(is_current) construction attempt(없으면 None)."""
    return (
        db.query(OrderConstructionAttempt)
        .filter(
            OrderConstructionAttempt.order_id == order_id,
            OrderConstructionAttempt.is_current.is_(True),
        )
        .first()
    )


def _fresh_evidence() -> dict[str, Any]:
    """새 attempt 의 빈 evidence 블록(격리 — 이전 attempt evidence 미상속)."""
    return {"before": [], "after": []}


def _live_evidence(sd: dict[str, Any]) -> dict[str, Any]:
    """live 시공 evidence 블록(``construction.evidence``)의 deepcopy 스냅샷(없으면 빈 블록)."""
    construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    evidence = construction.get("evidence") if isinstance(construction.get("evidence"), dict) else {}
    snapshot = copy.deepcopy(evidence)
    snapshot.setdefault("before", [])
    snapshot.setdefault("after", [])
    return snapshot


def _scheduled_date(sd: dict[str, Any]) -> Optional[str]:
    """``schedule.construction.date`` 시공 예정일 스냅샷(없으면 None)."""
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    value = construction.get("date")
    return str(value) if value else None


def _evidence_gate_missing(order: Order) -> list[str]:
    """완료 게이트 미충족 항목(after<2·signature 없음). live evidence 블록 기준."""
    sd = _ensure_dict(order.structured_data)
    evidence = ((sd.get("construction") or {}).get("evidence")) or {}
    missing: list[str] = []
    if len(evidence.get("after") or []) < 2:
        missing.append("after")
    if not evidence.get("signature_att_id"):
        missing.append("signature")
    return missing


@erp_orders_construction_bp.route("/<int:order_id>/construction/start", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_construction_start(order_id):
    """시공 시작 — 새 UUID attempt(IN_PROGRESS·is_current) 발급 + evidence 격리.

    시공중(CONSTRUCTION) 단계이고 현재 열린 attempt 가 없어야 한다(있으면 409 ALREADY_STARTED
    — 새 attempt override 금지). 새 attempt 는 빈 evidence 로 발급하고 live evidence 블록도
    초기화해 이전(재작업) attempt evidence 혼입을 0으로 만든다. version/receipt/event 는 REV-00
    execute_order_mutation 이 원자 보장한다. same-key 재요청은 replay(중복 발급 0).
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if (
            not order
            or getattr(order, "status", None) == "DELETED"
            or getattr(order, "deleted_at", None) is not None
        ):
            return jsonify({"success": False, "message": "Order not found"}), 404

        body = request.get_json(silent=True) or {}
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_construction.api_construction_start", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []

        # 제품마다 '시공 끝'(N3): 나눠 시공하는 주문은 생산 단계에서도 먼저 시공하는 제품의 방문을 연다(단계 그대로).
        production_visit = split_production_start_allowed(order)
        if not _idempotency_receipt_exists(db, user_id, _POLICY_CONSTRUCTION_START, idem_key):
            if order.erp_stage_code not in _CONSTRUCTION_STAGES and not production_visit:
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "시공 대기 상태에서만 시공을 시작할 수 있습니다."}), 409
                punched.append("INVALID_STAGE")
            # 중복 attempt 발급은 권한 문제가 아니라 잘못된 데이터다 — 관리자도 못 뚫는다.
            if _current_attempt(db, order_id) is not None:
                return jsonify({"success": False, "code": "ALREADY_STARTED",
                                "message": "이미 진행 중인 시공 attempt 가 있습니다."}), 409

        captured: dict[str, Any] = {}

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            o = orders[0]
            before = undo_log.capture(sess, o)
            now = now_utc_naive()
            sd = copy.deepcopy(_ensure_dict(o.structured_data))
            # 이전 attempt evidence 격리: live 블록을 새 attempt 기준으로 초기화.
            construction = sd.get("construction")
            if not isinstance(construction, dict):
                construction = {}
                sd["construction"] = construction
            construction["evidence"] = undo_log.start_evidence(construction, _fresh_evidence())
            wf = sd.get("workflow") or {}
            hist = wf.get("history") or []
            hist.append({"stage": "PRODUCTION" if production_visit else "CONSTRUCTION",
                         "updated_at": now.isoformat(),
                         "updated_by": user.name if user else "Unknown", "note": "시공 시작"})
            wf["history"] = hist
            sd["workflow"] = wf
            o.structured_data = sd
            flag_modified(o, "structured_data")

            attempt = OrderConstructionAttempt(
                id=str(uuid.uuid4()), order_id=o.id, status="IN_PROGRESS", is_current=True,
                evidence=_fresh_evidence(), started_at=now,
                started_by=user.name if user else None, scheduled_date=_scheduled_date(sd),
            )
            sess.add(attempt)
            sess.add(OrderEvent(
                order_id=o.id, event_type="CONSTRUCTION_STARTED",
                payload={"attempt_id": attempt.id, "domain": "CONSTRUCTION_DOMAIN",
                         "action": "CONSTRUCTION_STARTED"},
                created_by_user_id=user_id,
            ))
            undo_log.record(sess, o, before, action=undo_log.START, user_id=user_id, attempt_id=attempt.id)
            captured["attempt_id"] = attempt.id
            return {o.id: []}

        try:
            execute_order_mutation(
                db, actor_user_id=user_id, policy_id=_POLICY_CONSTRUCTION_START,
                order_ids=[order_id], scope_hash=_scope_hash("CONSTRUCTION_START", order_id),
                request_hash=_request_hash(body), mutation=_mutate, idempotency_key=idem_key,
            )
        except RevisionError as exc:
            db.rollback()
            return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code

        _audit_construction(order, "CONSTRUCTION_STARTED", user_id)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_construction.api_construction_start", axis="CONSTRUCTION",
                from_value="", to_value="")
        db.commit()
        return jsonify({"success": True, "message": "시공이 시작되었습니다.",
                        "attempt_id": captured.get("attempt_id")})
    except Exception:
        log_handled_exception("construction-start")
        db.rollback()
        return jsonify({"success": False, "message": "시공을 시작하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


def _audit_construction(
    order: Order,
    action: str,
    user_id: Any,
    note: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """시공 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)


def _apply_complete_side_effects(db: Any, order: Order, user: Any, user_id: Any, completion_note: str,
                                 visit: Optional[dict[str, Any]] = None) -> None:
    """CONSTRUCTION_COMPLETE 전이 후 same-tx: 증빙 봉인 + 차수 COMPLETED 로 닫기 + history · sync · 감사.

    차수 닫기 · 진행 기록(COMPLETED) · 평면 칸 · SecurityLog 는 CS 완료와 같은 함수
    (:func:`apply_cs_complete_side_effects`)로 남긴다. ``visit`` 은 나눠 시공 주문의 마지막 방문
    ``{date, item_uids}`` — 봉인 스냅샷과 감사에 함께 남긴다.
    """
    attempt = _current_attempt(db, order.id)
    if attempt is not None:
        snapshot = _live_evidence(_ensure_dict(order.structured_data))  # live evidence 를 attempt 스냅샷으로 봉인.
        if visit:
            snapshot["visit"] = dict(visit)
        attempt.evidence = snapshot
        attempt.completed_at = now_utc_naive()
        attempt.completed_by = user.name if user else None
        if completion_note:
            attempt.completion_note = completion_note
    note = "시공 완료 -> 최종 완료" + ((" | 코멘트: " + completion_note[:100]) if completion_note else "")
    apply_cs_complete_side_effects(db, order, user, user_id, note=note)
    extra: dict[str, Any] = {"new_stage": "COMPLETED", "completion_note": completion_note or None}
    if visit:
        extra["visit"] = dict(visit)
    _audit_construction(order, "CONSTRUCTION_COMPLETED", user_id, note=completion_note or None, extra=extra)


#: 시공 완료 성공 글(일반 · 나눠 시공 마지막 방문 같이 쓴다).
COMPLETE_SUCCESS_MESSAGE = "시공을 끝내고 주문을 완료했습니다."


# 제품마다 '시공 끝' 갈래 — 그 모듈이 위 헬퍼(시도 줄 · 증빙 · 감사 · 해시)를 가져다 쓰므로 그것들을 다 정의한 뒤
# 여기서 가져온다(순서 고정). 같은 Blueprint 에 "오늘 끝낸 제품" 목록 GET 도 이때 붙는다.
from foms.api.construction import item_done as _item_done  # noqa: E402


@erp_orders_construction_bp.route("/<int:order_id>/construction/complete", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_construction_complete(order_id):
    """시공 완료 — main CONSTRUCTION→COMPLETED + 현재 attempt 를 COMPLETED 로 닫는다.

    시공중 stage 에서만 완료할 수 있다. CS 단계 · CS 승인은 거치지 않고(2026-12-14 사장님 결정) 보류 · 열린 AS 만
    막는다(409 ``HOLD_ACTIVE`` · ``AS_ACTIVE`` — 관리자는 뚫을 수 있다). live evidence(after≥2·signature) 요건은
    **기본 on** 이다 — 끄려면 ``FOMS_CONSTRUCTION_GATE_ENABLED`` 를 명시적으로 false 로 둔다. 전이는 STATE-CORE
    transition_order 로 원자 실행하고, 전이 후 same-tx 로 증빙 봉인 · 차수 닫기 · history · 감사를 남긴다.
    """
    db = get_db()
    try:
        order = lock_order_row(db, order_id)  # 잠그고 읽는다 — [취소]에 쓸 앞 값에서 그사이 남이 고친 시공일이 빠지지 않는다
        if not order or getattr(order, "status", None) == "DELETED" or getattr(order, "deleted_at", None) is not None:
            return jsonify({"success": False, "message": "Order not found"}), 404

        # 본문 파싱이 증빙 게이트보다 먼저다 — 관리자가 그 게이트를 뚫으려면 본문의
        # ``admin_override`` 를 먼저 읽어야 한다.
        body = request.get_json(silent=True) or {}
        completion_note = (body.get("completion_note") or "").strip()
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_construction.api_construction_complete", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []
        from_stage = read_main_stage(order)

        # 재시공이 열려 있으면 재방문 날짜 · 시공자가 잡혀 있어야 완료된다(관리자도 못 뚫는다 — 설계서 2026-12-16 §5).
        gate_msg = remake_complete_gate(order.structured_data, get_today_kst().isoformat())
        if gate_msg:
            return jsonify({"success": False, "data": None, "code": REMAKE_GATE_CODE,
                            "message": gate_msg, "error": gate_msg}), 409

        # 제품마다 '시공 끝'(설계서 5.3): 스위치가 켜진 나눠 시공 주문은 "오늘 끝낸 제품"(done_item_uids)으로
        # 부분 방문 / 완료를 가른다. 아니면 이 값은 무시하고 아래 지금 흐름 그대로다.
        if split_flow_active(order.structured_data):
            return _item_done.split_complete_response(
                db, order_id, body=body, user=user, user_id=user_id, override=override)

        if env_bool("FOMS_CONSTRUCTION_GATE_ENABLED", default=True):
            missing = _evidence_gate_missing(order)
            if missing:
                if override is None:
                    return (
                        jsonify({"success": False, "error": "완료 요건 미충족",
                                 "message": "완료 요건 미충족", "data": {"missing": missing}}),
                        400,
                    )
                punched.append("EVIDENCE_MISSING")

        if not _idempotency_receipt_exists(db, user_id, _POLICY_CONSTRUCTION_COMPLETE, idem_key):
            if order.erp_stage_code not in _CONSTRUCTION_STAGES:
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "시공중 상태에서만 시공을 완료할 수 있습니다."}), 409
                punched.append("INVALID_STAGE")
            gate = finish_gate_code(order)
            if gate is not None:
                if override is None:
                    return finish_gate_response(gate)
                punched.append(gate)

        before = undo_log.capture(db, order)
        try:
            result = transition_order(
                db, command_id="CONSTRUCTION_COMPLETE", order_id=order_id,
                actor_user_id=user_id, expected_from=from_stage, target_value="COMPLETED",
                scope_hash=_scope_hash("CONSTRUCTION_COMPLETE", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                emergency_override=bool(override),
                reason=(override.reason if override is not None else None),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        if not result.replayed:
            _apply_complete_side_effects(db, order, user, user_id, completion_note)
            close_remake_on_complete(order, actor_user_id=user_id)
            undo_log.record(db, order, before, action=undo_log.COMPLETE, user_id=user_id)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_construction.api_construction_complete", axis="MAIN",
                from_value=from_stage, to_value="COMPLETED")
        db.commit()
        notify_partner_construction_done(db, order)  # PARTNER-FOMS 6-2: 협력사 주문이면 협력사 직원 웹 푸시
        if not result.replayed:  # 기사님이 누른 시공 완료 — 출고 · CS · 회계 · 그 주문 영업 담당(설계서 2026-12-17 §3)
            notify_construction_done(db, order, done_installer_names(order, user), actor_user_id=user_id)
        return jsonify({"success": True, "message": COMPLETE_SUCCESS_MESSAGE,
                        "new_status": "COMPLETED", "data": {"new_status": "COMPLETED"}, "error": None})
    except Exception:
        log_handled_exception("construction-complete")
        db.rollback()
        return jsonify({"success": False, "message": "시공 완료로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


@erp_orders_construction_bp.route("/<int:order_id>/construction/evidence", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_construction_evidence(order_id):
    """시공 완료 증빙(before/after 사진·서명) 참조 등록. (B5 완료 게이트)

    이미 업로드된 첨부(category=construction)를 live ``construction.evidence`` 블록에 분류
    참조로 연결한다. 이 블록은 현재 attempt 의 live evidence 이며, 시공 완료/재작업 시 그 attempt
    의 스냅샷으로 봉인되고 다음 시공 시작이 블록을 초기화한다(attempt 별 격리).

    Args:
        order_id: 대상 주문 id (URL path).

    Request JSON:
        kind: 'before' | 'after' | 'signature'.
        attachment_id: 이 주문 소속 + category=construction 인 첨부 id.
        item_ref: 공동 시공에서 사진을 올린 제품 칸(제품 uid 또는 'shared'). 없어도 된다.

    Returns:
        (flask.Response, int): 성공 시 200 ``{success, data: evidence}``,
        검증 실패 시 400/404, 서버 오류 시 500.
    """
    db = get_db()
    try:
        # 먼저 잠근 최신 행을 읽는다 — 잠그기 전 값을 deepcopy 해 되쓰면 그사이 커밋된 부분 방문의
        # '시공 끝' 표시 · history 가 지워진다(lost update).
        order = lock_order_row(db, order_id)
        if (
            not order
            or getattr(order, "status", None) == "DELETED"
            or getattr(order, "deleted_at", None) is not None
        ):
            return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404

        payload = request.get_json(silent=True) or {}
        kind = (payload.get("kind") or "").strip()
        if kind not in ("before", "after", "signature"):
            return jsonify({"success": False, "error": "kind 값이 올바르지 않습니다."}), 400
        try:
            attachment_id = int(payload.get("attachment_id"))
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "attachment_id 가 필요합니다."}), 400

        attachment = db.get(OrderAttachment, attachment_id)
        if (
            not attachment
            or attachment.order_id != order_id
            or (attachment.category or "") != "construction"
        ):
            return (
                jsonify({"success": False, "error": "유효한 시공 첨부가 아닙니다."}),
                400,
            )
        # 제품마다 '시공 끝': 나눠 시공 주문은 지난 방문에 봉인된 사진 · 서명을 이번 방문 증빙으로 받지 않는다.
        if _visit_fail.evidence_reuse_blocked(db, order, attachment_id):
            return jsonify({"success": False, "error": "이전 방문 사진이에요", "code": "PREVIOUS_VISIT_PHOTO"}), 400

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        sd = copy.deepcopy(_ensure_dict(order.structured_data))
        construction = sd.get("construction") or {}
        evidence = construction.get("evidence") or {}
        before = list(evidence.get("before") or [])
        after = list(evidence.get("after") or [])

        if kind == "before":
            if attachment_id not in before:
                before.append(attachment_id)
        elif kind == "after":
            if attachment_id not in after:
                after.append(attachment_id)
        else:  # signature
            evidence["signature_att_id"] = attachment_id
            evidence["signed_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            evidence["signed_by_name"] = user.name if user else "Unknown"

        evidence["before"] = before
        evidence["after"] = after
        construction["evidence"] = evidence
        if kind == "after":
            remember_photo(construction, sd, attachment_id, payload.get("item_ref"))
        sd["construction"] = construction

        setattr(order, "structured_data", sd)
        flag_modified(order, "structured_data")

        db.add(
            OrderEvent(
                order_id=order_id,
                event_type="CONSTRUCTION_EVIDENCE_ADDED",
                payload={"kind": kind, "attachment_id": attachment_id},
                created_by_user_id=user_id,
            )
        )
        _audit_construction(order, "CONSTRUCTION_EVIDENCE_UPDATED", user_id, note=kind,
                            extra={"kind": kind, "attachment_id": attachment_id})
        db.commit()
        return jsonify({"success": True, "data": evidence})
    except Exception:
        log_handled_exception("construction-evidence")
        db.rollback()
        return jsonify({"success": False, "error": "사진과 서명을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


@erp_orders_construction_bp.route("/<int:order_id>/construction/evidence", methods=["DELETE"])
@login_required
@erp_construction_edit_required
def api_construction_evidence_remove(order_id):
    """시공 완료 준비 시트의 사진 한 장 빼기(썸네일 x 뱃지).

    live ``construction.evidence`` 의 before/after 목록에서 그 첨부 id 만 뺀다. 첨부 파일 삭제는
    화면이 기존 첨부 삭제 API 로 따로 부른다(권한 · 휴지통 규칙을 그쪽이 맡는다).

    Request JSON:
        kind: 'before' | 'after'.
        attachment_id: 뺄 첨부 id.

    Returns:
        (flask.Response, int): 200 ``{success, data: evidence}``, 잘못된 값 400, 주문 없음 404.
    """
    db = get_db()
    try:
        order = lock_order_row(db, order_id)
        if not order or getattr(order, "status", None) == "DELETED" or getattr(order, "deleted_at", None) is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404
        payload = request.get_json(silent=True) or {}
        kind = (payload.get("kind") or "").strip()
        if kind not in ("before", "after"):
            return jsonify({"success": False, "error": "kind 값이 올바르지 않습니다."}), 400
        try:
            attachment_id = int(payload.get("attachment_id"))
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "attachment_id 가 필요합니다."}), 400

        user_id = session.get("user_id")
        sd = copy.deepcopy(_ensure_dict(order.structured_data))
        construction = sd.get("construction") or {}
        evidence = construction.get("evidence") or {}
        evidence["before"] = list(evidence.get("before") or [])
        evidence["after"] = list(evidence.get("after") or [])
        if attachment_id in evidence[kind]:
            evidence[kind] = [x for x in evidence[kind] if x != attachment_id]
            construction["evidence"] = evidence
            forget_photo(construction, attachment_id)
            sd["construction"] = construction
            setattr(order, "structured_data", sd)
            flag_modified(order, "structured_data")
            db.add(OrderEvent(order_id=order_id, event_type="CONSTRUCTION_EVIDENCE_REMOVED",
                              payload={"kind": kind, "attachment_id": attachment_id},
                              created_by_user_id=user_id))
            _audit_construction(order, "CONSTRUCTION_EVIDENCE_UPDATED", user_id, note="remove_" + kind,
                                extra={"kind": kind, "attachment_id": attachment_id, "removed": True})
        db.commit()
        return jsonify({"success": True, "data": evidence})
    except Exception:
        db.rollback()
        log_handled_exception("construction evidence remove")
        return jsonify({"success": False, "error": "사진을 빼지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


def _apply_fail_side_effects(db: Any, order: Order, user: Any, user_id: Any, reason: str,
                             detail: str, reschedule_date: Any, keep_stage: Optional[str] = None) -> Optional[int]:
    """CONSTRUCTION_REWORK 전이 후 same-tx 부수효과(단계·status 는 절대 쓰지 않는다).

    현재 attempt 를 REWORKED 로 봉인하고, 시공 불가 이력·workflow 이력·재예약을 남긴다.
    main stage 는 전이 엔진이 소유하므로 여기서는 읽기만 한다(이중 쓰기 0).

    :param reason: 사유 코드(``drawing_error`` 등).
    :param detail: 사유 상세(자유 문장).
    :param reschedule_date: 재예약 시공일(없으면 None).
    :param keep_stage: 나눠 시공 주문의 생산 단계 방문만 닫을 때 그 단계(전이 없음 — 이력에 그 단계를
        적고 재작업 사유는 남기지 않으며, 다음 방문에 섞이지 않게 사진 · 서명 칸을 비운다).
    :returns: 봉인한 attempt id(열린 attempt 가 없으면 None).
    """
    now = now_utc_naive()
    new_stage = keep_stage or _REWORK_STAGE_MAP.get(reason, "CONSTRUCTION")
    sd = copy.deepcopy(_ensure_dict(order.structured_data))

    # 현재(열린) attempt 만 REWORKED 로 봉인 — 과거 terminal attempt 는 손대지 않는다.
    attempt = _current_attempt(db, order.id)
    attempt_id = None
    if attempt is not None:
        attempt.evidence = _live_evidence(sd)
        attempt.status = "REWORKED"
        attempt.is_current = False
        attempt.fail_reason = reason
        attempt.fail_detail = detail
        attempt_id = attempt.id
    if keep_stage:  # 방문만 닫음 — 다음 [시공 시작] 전에도 이 방문 사진이 남은 칸에 남지 않게 비운다.
        construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
        construction["evidence"] = _fresh_evidence()
        sd["construction"] = construction

    fail_info = sd.get("construction_fail_history") or []
    fail_info.append({
        "id": len(fail_info) + 1, "failed_at": now.isoformat(),
        "failed_by": user.name if user else "Unknown", "reason": reason,
        "detail": detail, "reschedule_date": reschedule_date, "previous_stage": keep_stage or "CONSTRUCTION",
    })
    sd["construction_fail_history"] = fail_info

    wf = sd.get("workflow") or {}
    actor = user.name if user else "Unknown"
    if not keep_stage:  # 단계를 옮기지 않으면 단계 바꾼 사람 · 재작업 사유도 쓰지 않는다.
        wf["stage_updated_by"] = actor
        wf["rework_reason"] = reason
    hist = wf.get("history") or []
    label = _REWORK_LABELS.get(reason, reason)
    hist.append({
        "stage": new_stage,
        "updated_at": now.isoformat() if keep_stage else (wf.get("stage_updated_at") or now.isoformat()),
        "updated_by": actor,
        "note": f"시공 불가 (단계 그대로) → {label}: {detail}" if keep_stage else f"시공 불가 → {label}: {detail}",
    })
    wf["history"] = hist
    sd["workflow"] = wf

    if reschedule_date:
        # 스위치가 켜져 있으면 그 방문 날 하나만 새 날로 옮긴다(설계서 2026-11-21 8절 — 꺼져 있으면 지금처럼 통째로).

        schedule = sd.get("schedule") or {}
        construction = schedule.get("construction") or {}
        construction["date"] = reschedule_text_after_fail(
            sd, reschedule_date, getattr(attempt, "started_at", None))
        construction["rescheduled"] = True
        construction["reschedule_reason"] = reason
        schedule["construction"] = construction
        sd["schedule"] = schedule

    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    return attempt_id


_REWORK_STAGE_MAP = {
    "drawing_error": "DRAWING",
    "measurement_error": "MEASURE",
    "product_defect": "PRODUCTION",
    "site_issue": "CONSTRUCTION",
}
_REWORK_LABELS = {
    "drawing_error": "도면 오류",
    "measurement_error": "실측 오류",
    "product_defect": "제품 불량",
    "site_issue": "현장 문제",
}

# 제품마다 '시공 끝' — 지난 방문 사진 막기 · 생산 단계 방문의 [시공 불가]. 위 헬퍼를 다 정의한 뒤 가져온다(순서 고정).
from foms.api.construction import visit_fail as _visit_fail  # noqa: E402


@erp_orders_construction_bp.route("/<int:order_id>/construction/fail", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_construction_fail(order_id):
    """시공 불가(재작업) — 현재 attempt REWORKED 봉인 + 사유별 이전 단계 되돌림.

    현재 attempt 를 ``REWORKED``(``is_current=False``·terminal)로 봉인하고 live evidence 를 그
    attempt 스냅샷으로 남긴다. 과거 attempt 는 immutable(is_current attempt 만 write 대상)이므로
    재작업은 override 가 아니라 다음 시공 시작이 **새 attempt 를 append** 한다. main stage 는 사유
    (drawing/measurement/product/site)별 이전 단계로 되돌리며, 그 전이는 STATE-CORE
    :func:`transition_order` 한 경로만 탄다(``execute_order_mutation`` 중첩 금지 — 이중 영수증·
    이중 버전 방지). 시공중이 아니면 엔진이 단계 충돌 409(``INVALID_STAGE``)를 돌려준다.
    """
    db = get_db()
    try:
        order = lock_order_row(db, order_id)  # 잠그고 읽는다 — [취소]에 쓸 앞 값에서 그사이 남이 고친 시공일이 빠지지 않는다
        if (
            not order
            or getattr(order, "status", None) == "DELETED"
            or getattr(order, "deleted_at", None) is not None
        ):
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

        data = request.get_json() or {}
        reason = data.get("reason", "site_issue")
        detail = data.get("detail", "")
        reschedule_date = data.get("reschedule_date")
        idem_key = _idempotency_key(data)
        new_stage = _REWORK_STAGE_MAP.get(reason, "CONSTRUCTION")

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        reason_label = _REWORK_LABELS.get(reason, reason)
        # 사유 상세는 전이 이벤트 payload 의 reason 에 함께 싣는다 — 타임라인에서
        # "무엇 때문에 되돌렸는가" 를 이벤트 하나만 보고 알 수 있어야 한다.
        transition_reason = f"{reason_label}: {detail}" if detail else reason_label

        blocked = remake_block_body(order, "fail")   # 재시공이 열린 주문은 단계를 되돌리지 않는다
        if blocked is not None:
            return jsonify(blocked), 409

        # 제품마다 '시공 끝': 나눠 시공 주문의 생산 단계 방문은 방문만 닫는다(단계 · 상태 그대로, 사유별 되돌림 없음).
        if _visit_fail.production_visit_fail_applies(db, order, user_id, idem_key):
            return _visit_fail.visit_fail_response(
                db, order_id, data=data, user=user, user_id=user_id, reason=reason, detail=detail,
                reschedule_date=reschedule_date)

        before = undo_log.capture(db, order)
        try:
            result = transition_order(
                db, command_id="CONSTRUCTION_REWORK", order_id=order_id,
                actor_user_id=user_id, expected_from="CONSTRUCTION", target_value=new_stage,
                scope_hash=_scope_hash("CONSTRUCTION_REWORK", order_id),
                request_hash=_request_hash(data), idempotency_key=idem_key,
                reason=transition_reason, source_screen="erp_construction_dashboard",
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        # 단계·status 는 전이가 소유한다 — 부수효과는 전이 뒤 같은 tx 에서만.
        # replay(같은 Idempotency-Key 재전송)면 전이가 아무것도 다시 쓰지 않으므로
        # 이력·attempt 봉인도 다시 남기지 않는다(시공 완료·CS 완료와 같은 모양).
        if not result.replayed:
            attempt_id = _apply_fail_side_effects(
                db, order, user, user_id, reason, detail, reschedule_date)
            undo_log.record(db, order, before, action=undo_log.FAIL, user_id=user_id)
            _audit_construction(
                order, "CONSTRUCTION_REWORK_REQUESTED", user_id,
                note=reason_label,
                extra={"reason": reason, "detail": detail or None, "new_stage": new_stage,
                       "attempt_id": attempt_id},
            )
        db.commit()
        return jsonify({
            "success": True,
            "message": f"시공 불가로 처리되었습니다. {reason_label}로 인해 {new_stage} 단계로 이동합니다.",
            "new_status": new_stage,
            "reason": reason,
        })
    except Exception:
        log_handled_exception("construction-fail")
        db.rollback()
        return jsonify({"success": False, "message": "시공 불가로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500
