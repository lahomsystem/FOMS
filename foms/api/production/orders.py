"""
ERP 주문 생산(제작) API. (Phase 4-5f)
erp.py에서 분리: production/start, production/complete, production/steps.
"""

import copy
import datetime
import uuid
from foms.services.datetime_kst import now_utc_naive
from functools import wraps
from typing import Any, Callable

from flask import Blueprint, jsonify, request, session
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.web.auth import get_user_by_id, log_access, login_required
from foms.services.orders.remake_state import remake_block_body
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.erp_permissions import erp_edit_required  # noqa: F401  # AUTH-01(P0-9): start/complete/rework 는 _production_steps_edit_required 로 전환됐으나 namespace surface 계약이 재노출을 요구해 유지
from db import get_db
from models import Order, OrderEvent, OrderMutationReceipt, ProductionRun, User
from foms.services.erp_display import _ensure_dict
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.order_hold.factory import HOLD_ERRORS, hold_from_factory, refuse_hold
from foms.services.order_hold.gate import pass_hold
from foms.services.order_hold.settle import stay_on_hold
from foms.services.orders.hold_axis_release import reproject_legacy_status
from foms.services.orders.order_transition_service import (
    COMMAND_REGISTRY,
    TransitionCommand,
    TransitionError,
    transition_order,
)
from foms.services.orders.revision import (
    IDEMPOTENCY_REPLAY_WINDOW,
    READ_RECEIPT_TTL,
    RevisionError,
    execute_order_mutation,
    lock_order_row,
)
from foms.services.orders.confirm_drawing_gate import (
    confirm_exit_block,
    production_block_reason,
    revision_in_flight_block,
)
from foms.services.orders.final_drawing_gate import final_drawing_block
from foms.services.orders.assignment import active_assignee_ids
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.state_axes import (
    AXIS_MAIN,
    open_as_outranks_main_status_write,
    read_logistics,
    read_main_stage,
)
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.order_mutation_policy import (
    POLICY_REGISTRY,
    evaluate_policy,
)
from foms.services.production.part_access import (CANCEL_LEAD_ONLY_MESSAGE, COMPLETE_LEAD_ONLY_MESSAGE, HOLD_LEAD_ONLY_MESSAGE,
                                                  RELEASE_LEAD_ONLY_MESSAGE, REWORK_LEAD_ONLY_MESSAGE, START_LEAD_ONLY_MESSAGE,
                                                  UNCOMPLETE_LEAD_ONLY_MESSAGE, can_complete_order, can_revert_completed,
                                                  steps_lock)
from foms.api.production.revert_gate import lead_or_admin_required
from foms.services.production.write_access import (
    PRODUCTION_ACK_DENIED_MESSAGE,
    PRODUCTION_WRITE_DENIED_MESSAGE,
    PRODUCTION_WRITE_TEAMS,
    can_ack_production_change,
    can_write_production,
)
from foms.services.production.steps import (
    PRODUCTION_STEP_DEFS,
    PRODUCTION_STEP_KEYS,
    VIEW_ONLY_STEP_KEYS,
    STEP_VIA_SHEET,
    ensure_production_steps,
    normalize_production_steps,
    set_production_step,
)
from foms.services.orders.drawing_fix import confirm_extras
from foms.services.production.part_mark_gates import GateRefusal, step_cell_gate
from foms.services.production.part_marks_query import order_marks
from foms.services.production.part_progress import complete_block_body, complete_ready, step_api_extras  # noqa: F401  # complete_block_body = 판정 한 곳 재노출(위치 고정 시험)
from foms.services.production.complete_order import clear_factory_marks, complete_production, reopen_after_uncomplete
from foms.services.production.date_complete import clear_dates_for_keys
from foms.services.production.date_groups import clear_date_done
from foms.services.production.factory_home import factory_step_fields
from foms.services.production.factory_scope import order_factory_gate
from foms.services.production import floor_alarm  # 알람 거는 줄(설계서 2026-11-28 §2-11) — 커밋 전 note · 커밋 바로 뒤 flush
from foms.services.production import defect_write  # 불량 한 건 새 표 한 줄(설계서 2026-12-01 불량 모아 보기 §3-4)
from foms.services.production.defect_board import request_key as _defect_request_key
from foms.services.notifications import production_defect_notice as defect_notice  # 불량 영업 담당 · 관리자 알림(같은 설계서 §5)
from foms.api.notifications import invalidate_badge_cache_for_user_ids  # 위 알림 받는 사람 종 배지(API 층 캐시)
from foms.services.error_logging import log_handled_exception
from foms.services.production.rework_sheets import ReworkRefusal, apply_pick, read_pick
from foms.services.production.uncomplete_pick import apply_uncomplete_pick, read_uncomplete_pick, wants_pick
from foms.services.orders.drawing_factory import has_second_factory
from foms.services.production.order_write_helpers import (  # noqa: F401  # 옮긴 조각 — 옛 이름 그대로 다시 내보냄(시험 · 다른 생산 API)
    PRODUCTION_HOLD_HISTORY_CAP as _PRODUCTION_HOLD_HISTORY_CAP,
    _append_hold_history,
    _close_current_production_run,
    _enrich_production_completed_event,
    _is_rework_completion,
    _steps_incomplete_block,
    _current_production_run,
    _hold_active,
    _hold_block_response,
    _idempotency_receipt_exists, _replay_from,
    _merge_event_payload,
    _punch_or_return,
    _release_hold_in_sd,
    _request_hash,
    _scope_hash,
    _stage_quest_block,
    _supersede_production_run,
    _transition_error_response,
)
from foms.services.production.start_run import (
    START_NOTE,
    append_stage_history,
    cancelled_event_values,
    mint_current_production_run,
    start_run_in_sd,
    started_event,
)

erp_orders_production_bp = Blueprint("erp_orders_production", __name__, url_prefix="/api/orders")


# --- 생산 쓰기 권한 ------------------------------------------------------------------
# 쓰는 사람 = 관리자 + 생산팀(설계서 2026-11-21-production-pc-viewer §13 결정 2 — CS · 영업은 보기만). 판정은 한 곳
# ``foms/services/production/write_access.can_write_production`` 이고, 문지기 정책 PRODUCTION_EDIT(gate)와 아래 데코레이터 ·
# 화면 단추가 같은 함수를 본다. ``_PRODUCTION_STEPS_EDIT_TEAMS`` 는 옛 이름(시험 · 주석이 읽는다) — 값은 그 팀 목록과 같다.
_PRODUCTION_STEPS_EDIT_TEAMS = PRODUCTION_WRITE_TEAMS

# 생산 공정 4단계 정의 · 읽기 정규화 · 칸 만들기는 한 곳(``foms/services/production/steps.py``)에 둔다 — 지금 공정 API 와
# 파트 카드 동기화(설계서 §15.5)가 같은 함수로 칸을 바꾼다. 옛 이름은 이 모듈을 import 하는 시험·화면을 위해 남긴다.
_PRODUCTION_STEP_DEFS = PRODUCTION_STEP_DEFS
_PRODUCTION_STEP_KEYS = PRODUCTION_STEP_KEYS
_normalize_production_steps = normalize_production_steps
_ensure_production_steps = ensure_production_steps

# 생산 불량 보고 사유 화이트리스트(시트 칩과 1:1)과 이력 캡(최근 20건 유지).
_PRODUCTION_DEFECT_REASONS = ("자재 불량", "가공 오류", "파손", "기타")
_PRODUCTION_DEFECTS_CAP = 20



def _can_edit_production_steps(user: Any) -> bool:
    """생산 쓰기 가능 여부(관리자 또는 생산팀) — :func:`can_write_production` 의 옛 이름."""
    return can_write_production(user)


def _production_steps_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """생산 쓰기 API 여덟의 권한 데코레이터 — 관리자 · 생산팀만, 그 밖은 403(문지기 PRODUCTION_EDIT 와 같은 함수)."""

    @wraps(f)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "error": "로그인이 필요해요."}), 401
        if _can_edit_production_steps(user):
            return f(*args, **kwargs)
        return jsonify({"success": False, "error": PRODUCTION_WRITE_DENIED_MESSAGE}), 403

    return wrapped


def _production_change_ack_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """[확인했어요](change-ack) 권한 데코레이터 — 생산 화면을 보는 사람 모두, 그 밖은 403(문지기 PRODUCTION_ACK 와 같은 함수).

    확인은 주문을 바꾸지 않는 개인 기록이라 쓰기 팀보다 넓다(설계서 2026-11-21-production-pc-viewer §13 결정 5).
    """

    @wraps(f)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "error": "로그인이 필요해요."}), 401
        if can_ack_production_change(user):
            return f(*args, **kwargs)
        return jsonify({"success": False, "error": PRODUCTION_ACK_DENIED_MESSAGE}), 403

    return wrapped


def _apply_production_hold_gate(
    sd: dict[str, Any],
    *,
    release_hold: bool,
    via: str,
    order: Order,
    user_id: int | None,
    released_by: str | None,
    db: Any,
    actor: Any = None,
) -> tuple[tuple[Any, int] | None, bool]:
    """수정 제작(rework) 전 보류 게이트 — ``(막는 응답 또는 None, 정본 보류 축을 풀었는지)``.

    ``sd['production']['hold']['active']`` 가 truthy 면 주문이 보류 중이다:
      - ``release_hold`` 가 True 가 아니면 409 HOLD_ACTIVE 응답 튜플을 반환한다
        (호출부가 즉시 return — 전이 미진행, sd 불변).
      - ``release_hold`` 가 True 면 같은 sd 안에서 :func:`_release_hold_in_sd`(네 길이 같이 쓰는 도우미 —
        ``production.hold`` · ``workflow.hold`` 둘 다, ``PRODUCTION_HOLD_TOGGLED``(via))로 풀고 None 을 반환한다(전이 진행).
        둘째 값이 True 면 호출부가 ``sd`` 를 주문에 넣은 뒤 ``order.status`` 를 축에서 다시 계산한다(사장님 답 76).
    주문 보류 기능이 켜져 있으면 여기서 막거나 풀지 않는다. 다시 만들 것까지 고른 뒤에 :func:`pass_hold` 가 묻는다.
    보류가 없으면(또는 active 아님) 아무것도 하지 않고 None 을 반환한다 —
    ``release_hold`` 가 True 여도 무해하며 정상 전이한다.

    sd 는 호출부의 작업 dict(전이 흐름이 이후 ``copy.deepcopy(sd)`` 로 저장)이며,
    여기서의 hold 갱신은 그 deepcopy 에 포함되어 함께 커밋된다.

    :param sd: 수정 대상 structured_data(전이 흐름의 작업 dict).
    :param release_hold: body ``release_hold`` 플래그(True 여야 해제).
    :param via: 이벤트 payload ``via`` 값("release_on_start"|"release_on_complete"|"release_on_rework").
    :param order: 대상 주문(OrderEvent 기록 · 보류 축 판정용).
    :param user_id: 해제자 user id(OrderEvent created_by).
    :param released_by: 해제자 이름(hold_history 보존용, ``user.name`` 또는 None).
    :param db: DB 세션(OrderEvent add).
    :return: (409 응답 튜플(보류·미해제) 또는 None(전이 진행), 정본 보류 축을 풀었는지).
    """
    production = sd.get("production")
    hold = production.get("hold") if isinstance(production, dict) else None
    if not (isinstance(hold, dict) and hold.get("active")) or asks_before_moving():
        return None, False  # 보류 없음 → 정상 전이.

    if not release_hold:
        message = "보류 중인 주문이에요."
        reason = hold.get("reason")
        if reason:
            message += f" (사유: {reason})"
        return (
            jsonify(
                {"success": False, "code": "HOLD_ACTIVE", "message": message, "hold": hold}
            ),
            409,
        ), False

    # 해제 후 전이 — 네 길과 같은 도우미 한 곳(이력 보존 · 생산 배지 · 정본 보류 축 · 토글 이벤트).
    hold_axis_released = _release_hold_in_sd(sd, db, order, user_id, via, released_by)
    floor_alarm.note(db, "hold_released", order.id, actor)
    return None, hold_axis_released


# --- STATE-PROD-01: 생산 start/complete 전이 배선 ---------------------------------
# 상태 전이(CONFIRM→PRODUCTION→CONSTRUCTION)는 order_transition_service(STATE-CORE-00)
# 엔진을 **단일 경로**로 경유한다: expected-from·actual-before row lock·mutation_version++·
# idempotency receipt·legacy OrderEvent parity·tx내 outbox 를 원자 보장한다. 아래 두 command
# 를 registry 에 additive 로 등록한다(엔진 파일은 import 만 — 무편집). 전이 후 same-tx 로
# history·보류 해제·production run 정합을 반영해 357d8803 드리프트 가드(hold/steps/rework)를
# non-atomic 잔존 없이 흡수한다.
_POLICY_PRODUCTION_START = "STATE_PRODUCTION_START"
_POLICY_PRODUCTION_COMPLETE = "STATE_PRODUCTION_COMPLETE"

# 되돌리기 2종(제작 취소·완료 취소) — 후진이라 보류 게이트는 걸지 않는다(보류는 전진만
# 막는다). 완료 취소는 같은 엔진 경유(CONSTRUCTION→PRODUCTION). 제작 취소는 2026-09-17 부터
# **단계를 옮기지 않는다**(PRODUCTION 유지 + current run 만 SUPERSEDED → 보드 버킷이
# 제작대기로 돌아간다) — TransitionCommand 가 아니라 execute_order_mutation(REV-00) 으로
# 감싸고, 아래 문자열은 그 receipt 의 policy scope 로만 쓴다. 직접 order.status/workflow.stage
# 대입을 신설하지 않으므로 STATE-GUARD-01 EXTERNAL 잔여가 늘지 않는다.
_POLICY_PRODUCTION_CANCEL = "STATE_PRODUCTION_CANCEL"
_POLICY_PRODUCTION_UNCOMPLETE = "STATE_PRODUCTION_UNCOMPLETE"

# --- STATE-PROD-ACTIONS-01: step/defect(version++ mutation)·ACK(Order 불변 receipt) ---
# 아래는 REV-00 receipt idempotency scope 식별자(free-form string)일 뿐이다. AUTH 게이트는
# order_mutation_policy PRODUCTION_EDIT 를 그대로 재사용하며(이 파일에서 재분류 없음), 여기
# 문자열은 POLICY_REGISTRY 와 무관하다(transition 의 STATE_PRODUCTION_* 와 동일 관례).
_POLICY_PRODUCTION_STEP = "PRODUCTION_STEP_CHECK"
_POLICY_PRODUCTION_DEFECT = "PRODUCTION_DEFECT_REPORT"
_POLICY_PRODUCTION_ACK = "PRODUCTION_CHANGE_ACK"

for _command in (
    TransitionCommand(
        command_id="PRODUCTION_START", policy_id=_POLICY_PRODUCTION_START,
        axis=AXIS_MAIN, from_values=("CONFIRM",), to_values=("PRODUCTION",),
        event_type="PRODUCTION_STARTED", effect_type="STAGE_NOTIFICATION",
    ),
    TransitionCommand(
        command_id="PRODUCTION_COMPLETE", policy_id=_POLICY_PRODUCTION_COMPLETE,
        axis=AXIS_MAIN, from_values=("PRODUCTION",), to_values=("CONSTRUCTION",),
        event_type="PRODUCTION_COMPLETED", effect_type="STAGE_NOTIFICATION",
    ),
    TransitionCommand(
        command_id="PRODUCTION_UNCOMPLETE", policy_id=_POLICY_PRODUCTION_UNCOMPLETE,
        axis=AXIS_MAIN, from_values=("CONSTRUCTION",), to_values=("PRODUCTION",),
        event_type="PRODUCTION_COMPLETE_REVERTED", effect_type="STAGE_NOTIFICATION",
    ),
):
    COMMAND_REGISTRY.setdefault(_command.command_id, _command)
del _command


def _idempotency_key(body: dict[str, Any]) -> str | None:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None(중복제거 안 함)."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _record_immutable_ack_receipt(
    db: Any, actor_user_id: Any, order_id: int, idem_key: str,
    body: dict[str, Any], response_body: dict[str, Any],
) -> None:
    """Order 불변 ack 의 idempotency receipt 1건을 기록한다(mutation_version bump 없음).

    execute_order_mutation 은 version 을 무조건 bump 하므로 ack(Order 불변)에는 쓸 수 없다.
    대신 REV-00 receipt 만 receipt-only 경로로 남겨 same-token 재요청을 replay(event 0)로
    수렴시킨다. resulting_versions 는 빈 dict(변경 order 없음)로 둔다.

    (actor, PRODUCTION_CHANGE_ACK, key) unique 제약이 same-token 동시 요청을 막는다 — 두
    번째 insert 는 flush 에서 IntegrityError 를 던져 호출부가 rollback→replay 하게 한다.

    :param db: business 트랜잭션 세션(호출부가 commit 소유).
    :param actor_user_id: 요청 actor(receipt 소유자·idempotency scope).
    :param order_id: 대상 주문 id(scope_hash 구성).
    :param idem_key: idempotency key(≤64자, None 아님 — 호출부가 존재 확인 후 전달).
    :param body: 요청 payload(request_hash 계산).
    :param response_body: replay 시 돌려줄 저장 응답 body.
    """
    now = now_utc_naive()
    db.add(
        OrderMutationReceipt(
            read_receipt_id=str(uuid.uuid4()),
            actor_user_id=actor_user_id,
            policy_id=_POLICY_PRODUCTION_ACK,
            idempotency_key=idem_key,
            scope_hash=_scope_hash("PRODUCTION_CHANGE_ACK", order_id),
            request_hash=_request_hash(body),
            response_status=200,
            response_body=response_body,
            resulting_versions={},  # Order 불변 — bump 없음.
            read_expires_at=now + READ_RECEIPT_TTL,
            expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
        )
    )
    db.flush()


def _drawing_block_response(db: Any, order: Order, sd: dict[str, Any], predicate: Callable[[Any], Any]):
    """도면 게이트(2a-2)에 막히면 409 DRAWING_STATUS 튜플(생산팀용 문구), 아니면 None.

    ``predicate`` 는 ``confirm_drawing_gate`` 의 판정 함수 — CONFIRM 호환 (b) 는 허용 목록
    (:func:`confirm_exit_block`), 생산 단계 run 시작 (a) 는 수정 진행 중(:func:`revision_in_flight_block`).
    영업 담당 이름은 막힐 때만 조회한다(쿼리 1회).
    """
    block = predicate(sd)
    if block is None:
        return None
    # 정본은 배정 표 — 배정 행이 없는 옛 주문만 structured_data 담당 id 로 물러선다.
    ids = active_assignee_ids(db, int(order.id), "SALES") or get_assignee_ids(order, "SALES_DOMAIN")
    names = [n for (n,) in db.query(User.name).filter(User.id.in_(ids)).limit(20).all()] if ids else []
    return jsonify({
        "success": False, "code": block.code,
        "message": production_block_reason(block, names), "drawing_status": block.drawing_status,
    }), 409


def _final_drawing_block_response(order: Order, sd: dict[str, Any]):
    """최종 도면을 다 올리기 전이면 409 FINAL_DRAWING_PENDING 튜플, 아니면 None(2026-12-15 — 넘기기 승인과 같은 판정)."""
    block = final_drawing_block(order, sd=sd)
    if block is None:
        return None
    return jsonify({
        "success": False, "code": block.code, "message": block.reason, "drawing_status": block.drawing_status,
    }), 409


# 회차 열기 · 단계 기록은 첫 카드 맡기(§4-8)와 같이 쓰려고 ``foms/services/production/start_run.py`` 로 옮겼다 — 옛 이름은 남긴다.
_mint_current_production_run = mint_current_production_run
_append_stage_history = append_stage_history


def _reopen_last_production_run(db: Any, order_id: int, sd: dict[str, Any]) -> None:
    """완료 취소용: 마지막으로 닫힌 run 이 COMPLETED 면 다시 current IN_PROGRESS 로 연다.

    닫힌 run 이 없거나(레거시 no-run 주문) 마지막 run 이 SUPERSEDED 면 새 run 을 발급한다
    (:func:`_mint_current_production_run`). current run 이 이미 있으면 no-op(부분 유니크 보호).
    """
    if _current_production_run(db, order_id) is not None:
        return
    last = (
        db.query(ProductionRun)
        .filter(ProductionRun.order_id == order_id, ProductionRun.is_current.is_(False))
        .order_by(ProductionRun.created_at.desc())
        .first()
    )
    if last is not None and last.status == "COMPLETED":
        last.status = "IN_PROGRESS"
        last.is_current = True
        return
    _mint_current_production_run(db, order_id, sd)


def _audit_production(
    order: Order,
    action: str,
    user_id: Any,
    note: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """생산 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)


def _apply_start_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                              release_hold: bool, hold_was_active: bool) -> None:
    """PRODUCTION_START 전이 후 same-tx side-effect: 보류해제 · history · run 발급(``start_run_in_sd``) · 감사 기록."""
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    hold_axis_released = False
    if hold_was_active and not _hold_active(sd)[0]:  # 넘기기 전에 물어 이미 풀었다. 현장에 알리기만 한다
        floor_alarm.note(db, "hold_released", order.id, user)
    elif release_hold and hold_was_active:
        hold_axis_released = _release_hold_in_sd(sd, db, order, user_id, "release_on_start",
                                                 user.name if user else None)
        floor_alarm.note(db, "hold_released", order.id, user)
    start_run_in_sd(db, order, sd, user, note=START_NOTE)
    if hold_axis_released:
        reproject_legacy_status(order)  # 보류 축을 풀었으니 ON_HOLD 대신 축에서 다시 계산(사장님 답 76)
    _audit_production(order, "PRODUCTION_STARTED", user_id,
                      extra={"hold_released": hold_was_active and not _hold_active(sd)[0]})


def _apply_cancel_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                               reason: str, run_id: Any) -> None:
    """제작 취소 mutation 안의 same-tx side-effect(단계 무변경): history·진행 플래그 정리·event.

    단계 축은 PRODUCTION 그대로다 — 되돌리는 것은 current run 뿐이라 history 도 stage
    "PRODUCTION" 으로 남기고, ``PRODUCTION_CANCELLED`` OrderEvent 를 직접 add 한다(전이 엔진을
    타지 않으므로 STAGE_NOTIFICATION 오발송이 없다). 깨끗한 되돌림(F-1b): ``rework.active``
    해제(count·reason·at 보존)와 active hold 해제(:func:`_release_hold_in_sd` — 이력 보존 · 정본 보류 축 · 상태 다시 계산)를
    수행하고, 정리 여부를 event payload 에 ``rework_cleared``/``hold_released`` 로 남긴다.

    :param run_id: 이 취소가 SUPERSEDED 로 종결한 run id(없었으면 None).
    """
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    note = "제작 취소 (제작대기 복귀)"
    if reason:
        note += f" — {reason}"
    _append_stage_history(sd, "PRODUCTION", note, user)

    production = sd.get("production")
    rework_cleared = False
    hold_released = hold_axis_released = False
    if isinstance(production, dict):
        rework = production.get("rework")
        if isinstance(rework, dict):
            rework_cleared = bool(rework.get("active"))
            rework["active"] = False  # count·reason·at 보존
        if _hold_active(sd)[0] and not asks_before_moving():  # 주문 보류를 켜면 되돌려도 보류는 남는다. 보류 풀기는 네 길과 같은 도우미 한 곳 — 사건은 아래 PRODUCTION_CANCELLED 의 hold_released 칸에만
            hold_axis_released = _release_hold_in_sd(sd, db, order, user_id, None, user.name if user else None)
            hold_released = True
            floor_alarm.note(db, "hold_released", order.id, user)
    clear_factory_marks(sd)  # 2공장: 공장 완료 표지도 모두 지움(주문 통째 다시 — 설계서 2026-11-23 §4-14 되돌리기)
    clear_date_done(sd)  # 날짜 나눔 주문: 날짜 완료 표시도 모두 지움(주문 통째 다시)

    order.structured_data = sd
    flag_modified(order, "structured_data")
    if hold_axis_released:
        reproject_legacy_status(order)  # 보류 축을 풀었으니 ON_HOLD 대신 축에서 다시 계산(사장님 답 76)
    sync_erp_flat_columns(order, sd)
    db.add(OrderEvent(**cancelled_event_values(  # 이벤트 줄 값은 한 곳 — 도면 시작 취소 되돌리기(start_rollback)와 같이 쓴다
        order.id, user_id, run_id=run_id, reason=reason, rework_cleared=rework_cleared, hold_released=hold_released)))
    _audit_production(order, "PRODUCTION_START_CANCELED", user_id,
                      extra={"reason": reason or None, "rework_cleared": rework_cleared,
                             "hold_released": hold_released})


def _apply_uncomplete_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                                   event_id: Any, requested_factories: Any = None, pick: Any = None) -> None:
    """PRODUCTION_UNCOMPLETE 전이 후 same-tx side-effect: history·재제작 복원·event 보강.

    직전 완료가 재제작 완료였으면(``rework.completed_at`` 존재 + ``active`` False) rework 를
    다시 활성으로 복원하고 완료 시각 표식을 제거한다(count 불변). production run 은
    :func:`_reopen_last_production_run` 으로 다시 연다(마지막 COMPLETED run 을 current
    IN_PROGRESS 로, 없으면 신규 발급) — 버킷 = 단계 + run 이라 run 없이는 제작대기로 떨어진다.

    2공장(설계서 2026-11-23 §4-14 · §19 여섯째): 섞인 주문은 누른 사람 공장 표지만 지운다(관리자는 몸 ``factories`` 로 고름 — 기본
    둘 다). 다른 공장은 완료 그대로 남는다. 다시 열린 공장이 없으면 있는 공장을 모두 연다(막다른 길 막기). 한 공장 주문은 그대로.

    고른 도면(``pick`` — 사장님 2026-12-10 "골라서 취소")이 있으면 그 도면의 검수만 미정으로, 나머지는 완료로 남기고 공장 표지도 고른
    도면이 있는 공장만 지운다(:mod:`foms.services.production.uncomplete_pick`).

    날짜 나눔 주문(설계서 2026-12-17 §7): 고른 도면이 있으면 그 도면이 완료 조건에 드는 날 표시만, 안 고르면 모든 날 표시를 지운다
    (:func:`~foms.services.production.date_complete.clear_dates_for_keys`). 지운 날은 이벤트 ``dates_reopened`` 에 남는다.
    """
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    _append_stage_history(sd, "PRODUCTION", f"완료 취소 (도면 {', '.join(map(str, pick.numbers))}번 · 제작 중 복귀)"
                          if pick is not None else "완료 취소 (제작중 복귀)", user)
    if pick is not None:
        if not isinstance(sd.get("production"), dict):
            sd["production"] = {}
        apply_uncomplete_pick(db, order, sd, pick, user)
        reopened = list(pick.factories) if has_second_factory(sd) else []
    else:
        reopened = reopen_after_uncomplete(user, sd, requested_factories)
    dates_reopened = clear_dates_for_keys(sd, pick.keys if pick is not None else None)

    production = sd.get("production") if isinstance(sd.get("production"), dict) else None
    rework = production.get("rework") if isinstance(production, dict) else None
    rework_restored = False
    if isinstance(rework, dict) and rework.get("completed_at") and not rework.get("active"):
        rework["active"] = True
        rework.pop("completed_at", None)
        rework_restored = True

    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    _merge_event_payload(db, event_id, {
        "domain": "PRODUCTION_DOMAIN", "action": "PRODUCTION_COMPLETE_REVERTED",
        "rework_restored": rework_restored, **({"factories_reopened": reopened} if reopened else {}),
        **({"keys": list(pick.keys), "numbers": list(pick.numbers)} if pick is not None else {}),
        **({"dates_reopened": dates_reopened} if dates_reopened else {}),
    })
    _reopen_last_production_run(db, order.id, sd)
    _audit_production(order, "PRODUCTION_COMPLETE_CANCELED", user_id,
                      extra={"rework_restored": rework_restored})


@erp_orders_production_bp.route("/<int:order_id>/production/start", methods=["POST"])
@login_required
@_production_steps_edit_required
@lead_or_admin_required(START_LEAD_ONLY_MESSAGE)  # 주문 전체 단추 = 반장 · 관리자(2026-11-29 답 54, 첫 카드 시작은 카드 쓰기 길)
def api_production_start(order_id):
    """제작 시작 — 제작대기(단계 + run 없음) 주문에 current IN_PROGRESS run 을 연다.

    2026-09-17 부터 고객 컨펌 승인이 단계를 CONFIRM→PRODUCTION 으로 넘기므로 제작대기 =
    "PRODUCTION 이면서 current run 없음" 이 기본이다. 단계별 경로:

    (a) PRODUCTION·run 없음 — 단계는 그대로, ``execute_order_mutation``(REV-00) 안에서
        history("제작 시작")·보류 해제·run 발급·감사 + ``PRODUCTION_STARTED`` OrderEvent 직접
        add. mutation_version +1, ``order.status`` 무변경. 응답에 ``run_started: True``.
        current run 이 이미 있으면 409 INVALID_STAGE("이미 제작 중인 주문이에요.").
    (b) CONFIRM(호환 — 승인이 단계를 못 넘긴 옛 주문) — 기존 그대로 CONFIRM quest 게이트 뒤
        ``transition_order(PRODUCTION_START, CONFIRM→PRODUCTION)`` + 같은 side-effect.
    (c) 그 밖 — 409 INVALID_STAGE("제작 대기일 때만 제작을 시작할 수 있어요.").

    공통 게이트 순서: 존재(404) → team 권한(데코레이터 403) → 단계(409) → 보류(HOLD_ACTIVE
    409, release_hold 예외) → [(b) 만] CONFIRM quest 완료(QUEST_INCOMPLETE 409 — CONFIRM quest
    없음도 409, reason QUEST_MISSING; 2026-09-20 F2). same-key
    (idempotency) 재요청은 두 경로 모두 저장된 성공을 replay 한다(side-effect 없음).
    """
    db = get_db()
    try:
        # 첫 조회부터 행 잠금 — 보류·퀘스트·도면 게이트를 모두 잠금 아래 sd 로 판정한다(2a-2).
        order = lock_order_row(db, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        release_hold = body.get("release_hold") is True
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_start", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []

        sd = _ensure_dict(order.structured_data)
        hold_was_active = _hold_active(sd)[0]
        stage = order.erp_stage_code
        from_stage = read_main_stage(order)
        run_only_path = stage in ("생산", "PRODUCTION")

        # replay(같은 key 저장 receipt 존재) 가 아니면 전제 게이트를 검사한다.
        if not _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_START, idem_key):
            if run_only_path:
                # 중복 run 발급은 권한 문제가 아니라 잘못된 데이터다 — 관리자도 못 뚫는다.
                if _current_production_run(db, order_id) is not None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "이미 제작 중인 주문이에요."}), 409
                blocked = _punch_or_return(
                    _hold_block_response(sd, release_hold), "HOLD_ACTIVE", override, punched)
                if blocked is not None:
                    return blocked
                # Q2(2a-2): 제작 대기인데 도면 수정 중(RETURNED·TRANSFERRED)이면 막는다.
                blocked = _punch_or_return(
                    _drawing_block_response(db, order, sd, revision_in_flight_block),
                    "DRAWING_STATUS", override, punched)
                if blocked is not None:
                    return blocked
            elif stage in ("고객컨펌", "CONFIRM"):
                blocked = _punch_or_return(
                    _hold_block_response(sd, release_hold), "HOLD_ACTIVE", override, punched)
                if blocked is not None:
                    return blocked
                blocked = _punch_or_return(
                    _stage_quest_block(sd, "CONFIRM", "고객컨펌", require_quest=True),
                    "QUEST_INCOMPLETE", override, punched)
                if blocked is not None:
                    return blocked
                # C21(2a-2): 고객컨펌 → 생산은 도면 고객컨펌 완료(CONFIRMED)일 때만(허용 목록).
                blocked = _punch_or_return(
                    _drawing_block_response(db, order, sd, confirm_exit_block),
                    "DRAWING_STATUS", override, punched)
                if blocked is not None:
                    return blocked
                # 확정 뒤 최종 도면을 다 올려야 넘긴다(2026-12-15 — 넘기기 승인과 같은 게이트, 알림은 없다).
                blocked = _punch_or_return(
                    _final_drawing_block_response(order, sd), "FINAL_DRAWING_PENDING", override, punched)
                if blocked is not None:
                    return blocked
            elif override is None:
                return jsonify({"success": False, "code": "INVALID_STAGE",
                                "message": "제작 대기일 때만 제작을 시작할 수 있어요."}), 409
            else:
                # 단계 전제를 뚫었으면 고객컨펌 호환 경로와 같은 게이트를 돌되 함께 건너뛴다.
                punched.append("INVALID_STAGE")
                _punch_or_return(
                    _hold_block_response(sd, release_hold), "HOLD_ACTIVE", override, punched)
                _punch_or_return(
                    _stage_quest_block(sd, "CONFIRM", "고객컨펌", require_quest=True),
                    "QUEST_INCOMPLETE", override, punched)
                _punch_or_return(
                    _drawing_block_response(db, order, sd, confirm_exit_block),
                    "DRAWING_STATUS", override, punched)
                _punch_or_return(
                    _final_drawing_block_response(order, sd), "FINAL_DRAWING_PENDING", override, punched)

        if run_only_path:
            # (a) 단계 무변경 — run 발급만 mutation 으로 감싼다(row lock·version++·receipt).
            def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
                target = orders[0]
                pass_hold(sess, target, "PRODUCTION", user_id)  # 단계는 그대로여도 제작을 시작하는 일이라 묻는다
                _apply_start_side_effects(sess, target, user, user_id, release_hold, hold_was_active)
                sess.add(started_event(order_id, user_id))
                return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

            try:
                execute_order_mutation(
                    db, actor_user_id=user_id, policy_id=_POLICY_PRODUCTION_START,
                    order_ids=[order_id], scope_hash=_scope_hash("PRODUCTION_START", order_id),
                    request_hash=_request_hash(body), idempotency_key=idem_key,
                    mutation=_mutate,
                )
            except RevisionError as exc:
                db.rollback()
                return _transition_error_response(exc)
            if override is not None and punched:
                record_admin_override_event(
                    db, order, override=override, gates=punched,
                    route="erp_orders_production.api_production_start", axis="MAIN",
                    from_value="", to_value="")
            db.commit()
            floor_alarm.flush(db)
            return jsonify({"success": True, "message": "제작이 시작됐어요.",
                            "new_status": "PRODUCTION", "run_started": True})

        # (b) CONFIRM 호환 경로 — 엔진 전이 CONFIRM→PRODUCTION + same-tx side-effect.
        try:
            result = transition_order(
                db, command_id="PRODUCTION_START", order_id=order_id,
                actor_user_id=user_id, expected_from=from_stage, target_value="PRODUCTION",
                scope_hash=_scope_hash("PRODUCTION_START", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                emergency_override=bool(override),
                reason=(override.reason if override is not None else None),
                drawing_gate_waived=("DRAWING_STATUS" in punched or "FINAL_DRAWING_PENDING" in punched),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        if not result.replayed:
            _apply_start_side_effects(db, order, user, user_id, release_hold, hold_was_active)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_start", axis="MAIN",
                from_value=from_stage, to_value="PRODUCTION")
        db.commit()
        floor_alarm.flush(db)
        return jsonify({"success": True, "message": "제작이 시작됐어요.", "new_status": "PRODUCTION"})
    except Exception:  # noqa: BLE001 - 최종 방어(구체 전이 예외는 위에서 매핑)
        log_handled_exception("production-start")
        db.rollback()
        return jsonify({"success": False, "message": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


@erp_orders_production_bp.route("/<int:order_id>/production/complete", methods=["POST"])
@login_required
@_production_steps_edit_required
@lead_or_admin_required(COMPLETE_LEAD_ONLY_MESSAGE, allow=can_complete_order)  # + 검수 파트 계정(도면 카드 "제작 완료할까요?" 길)
def api_production_complete(order_id):
    """제작 완료 (제작중/PRODUCTION → CONSTRUCTION), transition_order(PRODUCTION_COMPLETE) 경유.

    6단계 하드 게이트: 존재(404) → team 권한(데코레이터 403) → 제작중 stage(INVALID_STAGE 409)
    → 보류(HOLD_ACTIVE 409, release_hold 예외) → 현재 stage quest 완료(QUEST_INCOMPLETE 409)
    → **검수까지 끝남**(STEPS_INCOMPLETE 409 — 공정 4칸 재단 · 엣지 · 조립 · 검수가 모두 켜져야 한다.
    사용자 결정 2026-11-21 "검수까지 끝나기 전엔 막는다 — 서버도 막기, 모든 화면 같은 규칙").
    판정은 :func:`foms.services.production.part_progress.complete_ready` 하나 — 작업 시트 회색 단추와 같은 함수다
    (카드를 쓴 주문은 표시 줄로, 2026-11-23 §4-3).
    칸이 없는 옛 주문도 막힌다(4칸 모두 꺼짐). 비상구: 공정 칸 켜기(작업 시트 · 옆 시트 · 폰 공정 시트 · 첫 화면
    내 공정 탭), ADMIN ``admin_override``(사유) 로 이 게이트 뚫기, ADMIN/MANAGER 단계 강제 변경(이 규칙을 타지 않음).
    same-key 재요청은 전이/side-effect 없이 replay. 전이 후 same-tx 로 history·재제작 표식 해제·
    보류해제·PRODUCTION_COMPLETED event 보강·current run 종결(COMPLETED)을 반영한다. 불량 보고(defect)는
    완료 게이트가 아니다.
    """
    # 본문은 서비스 한 곳(foms/services/production/complete_order.complete_production — 공장 완료 API 와 같이 쓴다, 2026-11-23
    # §4-14). 게이트 순서: 존재 → 제작중 → 보류 → 승인 → 검수까지(판정 = complete_block_body 한 곳).
    body = request.get_json(silent=True) or {}
    user_id = session.get("user_id")
    return complete_production(get_db(), order_id, get_user_by_id(user_id), user_id, body, _idempotency_key(body),
                               audit=_audit_production, route="erp_orders_production.api_production_complete")


def _pass_rework_hold(db: Any, order: Order, user: Any, user_id: Any) -> bool:
    """수정 제작 앞에서 보류를 묻는다. 풀었으면 현장에 알리고, 보류한 채면 True 를 준다."""
    was_held = _hold_active(_ensure_dict(order.structured_data))[0]
    stays_held = pass_hold(db, order, "PRODUCTION", user_id)
    if was_held and not _hold_active(_ensure_dict(order.structured_data))[0]:
        floor_alarm.note(db, "hold_released", order.id, user)
    return stays_held


@erp_orders_production_bp.route("/<int:order_id>/production/rework", methods=["POST"])
@login_required
@_production_steps_edit_required
@lead_or_admin_required(REWORK_LEAD_ONLY_MESSAGE)
def api_production_rework(order_id: int):
    """수정 제작 시작 (제작완료 → PRODUCTION 되돌림).

    제작완료(시공/CONSTRUCTION) 상태의 주문을 다시 제작중(PRODUCTION)으로 되돌린다.
    재제작 회차(count)를 누적하고 ``sd['production']['rework']`` 에 활성 표식을 남긴다
    (완료 시 ``api_production_complete`` 가 active=False 로 해제하며 count 는 보존).
    단계 쓰기 뒤 새 회차 current run 을 발급한다(버킷 = 단계 + run → 제작중).
    가드는 start/complete 와 동일 순서: 404 → INVALID_STAGE(제작완료가 아니면 409) →
    보류 게이트(HOLD_ACTIVE / release_hold, via="release_on_rework") → 고른 것(2026-11-28 — 400 REWORK_PICK_REQUIRED ·
    409 DRAWING_NOT_CURRENT · 403 OTHER_FACTORY, :mod:`foms.services.production.rework_sheets`). 고른 도면만 네 파트 미정 · 고른 칸만 끈다.

    :param order_id: 대상 주문 id.
    :param keys: (body) 다시 만들 도면 key 들 — 도면이 1장 이상인 주문은 꼭(한 장 이상).
    :param steps: (body) 다시 할 공정 key 들 — 도면이 0장인 주문은 꼭(한 칸 이상).
    :param reason: (body) 수정 제작 사유(선택, trim). 빈 값 허용.
    :param release_hold: (body) 보류 해제 후 진행 여부(선택, bool).
    :return: ``{success, message, new_status}`` 또는 오류 JSON(에러 키 = message).
    """
    db = get_db()
    try:
        # 첫 조회부터 행 잠금 — 도면·보류 게이트를 잠금 아래 sd 로 판정한다(제작 시작과 같다).
        order = lock_order_row(db, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        release_hold = body.get("release_hold") is True
        reason_raw = body.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_rework", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []
        from_stage = read_main_stage(order)

        blocked = remake_block_body(order, "rework")   # 재시공 열린 주문은 주문 전체를 되돌리지 않는다
        if blocked is not None:
            return jsonify(blocked), 409

        # 전이 전제조건: 제작완료(시공/CONSTRUCTION) 에서만 수정 제작 허용. 레거시 한글 값 포함.
        if order.erp_stage_code not in ("시공", "CONSTRUCTION"):
            if override is None:
                return (
                    jsonify(
                        {
                            "success": False,
                            "code": "INVALID_STAGE",
                            "message": "제작 완료일 때만 수정 제작을 시작할 수 있어요.",
                        }
                    ),
                    409,
                )
            punched.append("INVALID_STAGE")

        sd = _ensure_dict(order.structured_data)

        # 사용자 결정(2026-09-29): 수정 제작도 도면이 수정 중(RETURNED·TRANSFERRED)이면 막는다 —
        # 옛 도면으로 다시 만들지 않게. [제작 시작] (a) 와 같은 판정. 보류 해제(쓰기)보다 먼저 본다.
        drawing_gate = _punch_or_return(
            _drawing_block_response(db, order, sd, revision_in_flight_block),
            "DRAWING_STATUS", override, punched)
        if drawing_gate is not None:
            return drawing_gate

        hold_block, hold_axis_released = _apply_production_hold_gate(
            sd,
            release_hold=release_hold,
            via="release_on_rework",
            order=order,
            user_id=user_id,
            released_by=user.name if user else None,
            db=db,
            actor=user,
        )
        hold_gate = _punch_or_return(hold_block, "HOLD_ACTIVE", override, punched)
        if hold_gate is not None:
            return hold_gate

        # 고른 도면 · 공정(설계서 2026-11-28 §2-3) — 한 장도(한 칸도) 안 고른 요청 · 값 없는 옛 화면은 여기서 400. 관리자 뚫기 대상이
        # 아니다. 보류를 풀며 온 요청이면 그 풀기도 같이 되감는다(아무것도 안 바뀜).
        try:
            pick = read_pick(user, sd, body)
        except ReworkRefusal as refusal:
            db.rollback()
            return jsonify(refusal.body()), refusal.status

        try:
            stays_held = _pass_rework_hold(db, order, user, user_id)
        except RevisionError as exc:
            db.rollback()
            return _transition_error_response(exc)
        sd = _ensure_dict(order.structured_data)  # 보류를 풀었으면 문서가 새것이다

        wf = sd.get("workflow") or {}
        wf["stage"] = "PRODUCTION"
        wf["stage_updated_at"] = now_utc_naive().isoformat()
        wf["stage_updated_by"] = user.name if user else "Unknown"

        note = "수정 제작 시작"
        if reason:
            note += f" — {reason}"
        hist = wf.get("history") or []
        hist.append(
            {
                "stage": "PRODUCTION",
                "updated_at": wf["stage_updated_at"],
                "updated_by": wf["stage_updated_by"],
                "note": note,
            }
        )
        wf["history"] = hist
        sd["workflow"] = wf

        production = sd.get("production")
        if not isinstance(production, dict):
            production = {}
            sd["production"] = production
        prev_rework = production.get("rework")
        prev_count = prev_rework.get("count") if isinstance(prev_rework, dict) else 0
        count = (prev_count or 0) + 1
        production["rework"] = {
            "active": True,
            "reason": reason,
            "count": count,
            "at": now_utc_naive().isoformat(),
            "by_name": user.name if user else None,
            **pick.record(),
        }
        # 고른 도면만 네 파트 미정 · 고른 칸만 끔 · 공장 완료 표지는 고른 도면이 있는 공장만 지움(서비스 한 곳 — rework_sheets)
        apply_pick(db, order, sd, pick, user, count=count)
        # 날짜 나눔 주문(설계서 2026-12-17 §7): 고른 도면이 든 날 표시만 · 공정을 골랐으면(도면 없는 주문) 모든 날 표시를 지운다
        clear_dates_for_keys(sd, pick.keys if pick.entries else None)

        order.structured_data = copy.deepcopy(sd)
        flag_modified(order, "structured_data")
        # 열린 AS(접수 · 처리 중)가 걸린 주문은 단계만 생산으로 옮기고 status 의 AS 표시는 둔다(STATE-AS-01).
        if not open_as_outranks_main_status_write(order, "PRODUCTION"):
            order.status = "PRODUCTION"
        if hold_axis_released:
            reproject_legacy_status(order)  # 보류 축을 풀었으니 ON_HOLD 대신 축에서 다시 계산(사장님 답 76)
        if stays_held:
            stay_on_hold(order)  # 상태 글을 바로 썼으니 전체 보류면 다시 보류로 둔다
        sync_erp_flat_columns(order, sd)
        # 버킷 = 단계 + run: 새 회차 run 을 열어야 보드가 제작중으로 잡는다(있으면 멱등 skip).
        _mint_current_production_run(db, order_id, sd)

        db.add(
            OrderEvent(
                order_id=order_id,
                event_type="PRODUCTION_REWORK_STARTED",
                payload={
                    "reason": reason,
                    "count": count,
                    "domain": "PRODUCTION_DOMAIN",
                    "action": "PRODUCTION_REWORK_STARTED",
                    **pick.event_extra(),
                },
                created_by_user_id=user_id,
            )
        )
        _audit_production(order, "PRODUCTION_REWORK_STARTED", user_id,
                          note=reason or None, extra={"reason": reason or None, "count": count, **pick.record()})
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_rework", axis="MAIN",
                from_value=from_stage, to_value="PRODUCTION")
        floor_alarm.note(db, "rework", order_id, user, **pick.alarm())
        db.commit()
        floor_alarm.flush(db)
        return jsonify(
            {"success": True, "message": pick.message(), "new_status": order.status}
        )
    except Exception:
        log_handled_exception("production-rework")
        db.rollback()
        return jsonify({"success": False, "message": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


@erp_orders_production_bp.route("/<int:order_id>/production/cancel", methods=["POST"])
@login_required
@_production_steps_edit_required
@lead_or_admin_required(CANCEL_LEAD_ONLY_MESSAGE)
def api_production_cancel(order_id: int):
    """제작 취소 (제작중 → 제작대기 복귀) — 단계는 PRODUCTION 그대로, current run 만 닫는다.

    제작 취소 ≠ 컨펌 취소(2026-09-17). 단계 축은 움직이지 않고 current run 을 SUPERSEDED·
    ``is_current=False`` 로 종결하면 보드 버킷(단계 + run)이 제작대기로 돌아간다. 후진이므로
    **보류 게이트를 적용하지 않는다** — 보류는 전진(시작·완료·수정 제작)만 막는 배지이며,
    되돌리기는 보류가 걸린 채로도 허용한다(단, 아래처럼 정리한다). 가드는 404 →
    INVALID_STAGE(제작중이 아니면 409) → INVALID_STAGE(current run 없으면 409, "제작 시작 전
    주문은 취소할 수 없어요.") 순서. transition_order 를 타지 않고
    ``execute_order_mutation``(REV-00) 으로 감싸 row lock·mutation_version++·idempotency
    receipt 를 보장하며, ``PRODUCTION_CANCELLED`` OrderEvent 는 직접 add 한다(단계 축이
    안 움직이므로 STAGE_NOTIFICATION 오발송 없음). 응답 ``new_status`` 는 "PRODUCTION".

    **깨끗한 되돌림(F-1)**: 취소는 진행 자체를 되돌리므로 진행 플래그를 정리한다(이력 보존).
    ``sd['production']`` 이 dict 면 (1) ``rework`` dict 의 ``active`` 를 False 로(count·reason·at
    보존), (2) ``hold`` 가 active 면 이력에 보존한 뒤 hold 초기화(정본 보류 축 ``workflow.hold`` · 상태도 같이 — 사장님 답 76).
    이렇게 하면 제작대기로 복귀한 카드/시트에 재제작·보류 배지가 잔존하지 않는다.
    (완료 취소 ``uncomplete`` 는 제작중 복귀라 rework 를 **복원**하므로 여기와 반대다.)

    :param order_id: 대상 주문 id.
    :param reason: (body) 취소 사유(선택, trim). 빈 값 허용.
    :return: ``{success, message, new_status}`` 또는 오류 JSON(에러 키 = message).
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        reason_raw = body.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_cancel", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []

        # replay(같은 key 저장 receipt 존재) 가 아니면 전제 게이트를 검사한다.
        # 전제조건: 제작중(생산/PRODUCTION + current run) 에서만 취소 허용. 레거시 한글 값 포함.
        if not _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_CANCEL, idem_key):
            if order.erp_stage_code not in ("생산", "PRODUCTION"):
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "제작 중일 때만 제작 시작을 취소할 수 있어요."}), 409
                punched.append("INVALID_STAGE")
            if _current_production_run(db, order_id) is None:
                # 닫을 run 이 없는 것은 권한 문제가 아니라 없는 일을 되돌리라는 요청이다 —
                # 관리자도 못 뚫는다(중복 발급 계열과 같은 축).
                return jsonify({"success": False, "code": "INVALID_STAGE",
                                "message": "제작 시작 전 주문은 취소할 수 없어요."}), 409

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            target = orders[0]
            run_id = _supersede_production_run(_current_production_run(sess, order_id))  # 회차 닫기 한 곳(도면 길과 같이 씀)
            _apply_cancel_side_effects(sess, target, user, user_id, reason, run_id)
            return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

        try:
            execute_order_mutation(
                db, actor_user_id=user_id, policy_id=_POLICY_PRODUCTION_CANCEL,
                order_ids=[order_id], scope_hash=_scope_hash("PRODUCTION_CANCEL", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                mutation=_mutate,
            )
        except RevisionError as exc:
            db.rollback()
            return _transition_error_response(exc)
        if override is not None and punched:
            # 취소는 단계 축을 움직이지 않는다(run 만 닫는다) — from/to 는 빈 문자열이다.
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_cancel", axis="MAIN",
                from_value="", to_value="")
        db.commit()
        floor_alarm.flush(db)
        return jsonify({
            "success": True,
            "message": "제작을 취소했어요. (제작 대기 복귀)",
            "new_status": "PRODUCTION",
        })
    except Exception:  # noqa: BLE001 - 최종 방어(구체 전이 예외는 위에서 매핑)
        log_handled_exception("production-cancel")
        db.rollback()
        return jsonify({"success": False, "message": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


@erp_orders_production_bp.route("/<int:order_id>/production/uncomplete", methods=["POST"])
@login_required
@_production_steps_edit_required
@lead_or_admin_required(UNCOMPLETE_LEAD_ONLY_MESSAGE)
def api_production_uncomplete(order_id: int):
    """완료 취소 (제작완료 → 제작중/PRODUCTION 되돌림), transition_order(PRODUCTION_UNCOMPLETE) 경유.

    제작완료(시공/CONSTRUCTION) 상태의 주문을 다시 제작중(PRODUCTION)으로 되돌린다.
    후진 전이이므로 **보류 게이트를 적용하지 않는다**(cancel 참조 — 보류는 유지된다).
    가드는 404 → INVALID_STAGE(제작완료가 아니면 409) 순서. 상태 변이는 canonical 엔진
    경유이며, 전이 후 same-tx 로 history·재제작 복원·run 재개(마지막 COMPLETED run 을 current
    로, 없으면 신규 발급 — 버킷 = 단계 + run)·SecurityLog 를 반영한다.

    **재제작 복원**: 직전 완료가 재제작 완료였다면(``rework`` dict 에 ``completed_at`` 가 있고
    ``active`` 가 False) 완료를 되돌리며 rework 를 ``active=True`` 로 복원하고 ``completed_at``
    키를 제거한다(회차 count 는 불변). 재제작 완료가 아니었으면 rework 는 건드리지 않는다.

    :param order_id: 대상 주문 id.
    :return: ``{success, message, new_status}`` 또는 오류 JSON(에러 키 = message).
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_uncomplete", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []
        from_stage = read_main_stage(order)
        pick = None
        if wants_pick(body):  # 고른 도면만(사장님 2026-12-10) — 잘못 고른 것은 업무 문이 아니라 잘못된 요청(관리자 뚫기 없음)
            try:
                pick = read_uncomplete_pick(user, order.structured_data, body)
            except ReworkRefusal as refusal:
                return jsonify(refusal.body()), refusal.status

        # 전이 전제조건: 제작완료(시공/CONSTRUCTION) 에서만 완료 취소 허용. 레거시 한글 값 포함.
        if not (replay := _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_UNCOMPLETE, idem_key)):
            if order.erp_stage_code not in ("시공", "CONSTRUCTION"):
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "제작 완료일 때만 완료 취소할 수 있어요."}), 409
                punched.append("INVALID_STAGE")

        try:
            result = transition_order(
                db, command_id="PRODUCTION_UNCOMPLETE", order_id=order_id,
                # 하드코딩 문자열 대신 **요청 직전에 읽은 실제 축 값**을 넘긴다(계약 C5) — 같은 키 다시 보내기만 출발 단계(답 78 replay).
                # 잠금 아래 expected_from 재확인은 그대로 돌아야 동시 편집을 덮지 않는다.
                actor_user_id=user_id, expected_from=_replay_from("PRODUCTION_UNCOMPLETE", from_stage, replay), target_value="PRODUCTION",
                scope_hash=_scope_hash("PRODUCTION_UNCOMPLETE", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                emergency_override=bool(override),
                reason=(override.reason if override is not None else None),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        if not result.replayed:
            _apply_uncomplete_side_effects(db, order, user, user_id, result.event_id, body.get("factories"), pick)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_uncomplete", axis="MAIN",
                from_value=from_stage, to_value="PRODUCTION")
        db.commit()
        return jsonify({
            "success": True,
            "message": (f"도면 {len(pick.entries)}장의 완료를 취소했어요. 검수만 다시 해요." if pick is not None
                        else "완료를 취소했어요. (제작 중 복귀)"),
            "new_status": "PRODUCTION",
        })
    except Exception:  # noqa: BLE001 - 최종 방어(구체 전이 예외는 위에서 매핑)
        log_handled_exception("production-uncomplete")
        db.rollback()
        return jsonify({"success": False, "message": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


@erp_orders_production_bp.route("/<int:order_id>/production/change-ack", methods=["POST"])
@login_required
@_production_change_ack_required
def api_production_change_ack(order_id: int):
    """생산 변경 확인(ack). 카드/시트 변경 스트립·묘비 [확인] 버튼이 호출한다.

    **Order 불변**(structured_data·상태·mutation_version 무변경) — ``PRODUCTION_CHANGE_ACK``
    OrderEvent 1건과 (idempotency key 가 있으면) REV-00 receipt 1건만 기록한다. 이 ack 시각이
    변경 감지 윈도를 리셋하므로 이후 대시보드 재조회 시 해당 주문의 변경 스트립이 사라진다.
    **삭제(취소)된 주문에도 허용**한다 — 묘비 카드 확인용이라 존재 여부만 확인한다.

    **idempotent**: body/헤더 idempotency key 를 주면 same-token 재요청은 event/receipt 를
    재기록하지 않고 저장 응답을 replay 한다(event 0). key 가 없으면 dedupe 하지 않는다(레거시
    묘비 재확인·매 요청 기록 — 기존 동작 보존).

    권한: 생산 화면을 보는 사람 모두(관리자 · CS · 회계 · 영업 · 생산 · 도면 · 시공 · 출고, ``can_ack_production_change``,
    문지기 정책 PRODUCTION_ACK). ack 는 "사람마다" 남기는 확인 기록이라 주문을 바꾸는 쓰기(관리자 · 생산팀)보다 넓다 —
    PC 보기 전용에서도 누른다(설계서 2026-11-21-production-pc-viewer §13 결정 5). 조회 전용 · 팀 없음 · 협력사는 403.

    :param order_id: 대상 주문 id.
    :return: ``{success, data:{order_id}}`` 또는 오류 JSON.
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if order is None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        response_body = {"success": True, "data": {"order_id": order_id}}

        # idempotent: 같은 token 재요청은 event/receipt 재기록 없이 저장 응답을 replay 한다.
        if _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_ACK, idem_key):
            return jsonify(response_body)

        payload = {"source": "tablet_kanban"}
        if order.deleted_at is not None:
            # 묘비 확인: 이 삭제 시점을 마커로 고정한다(시계 비교 없이 동등성으로 판정).
            # 복구 후 재삭제되면 deleted_at 값이 달라져 묘비가 다시 나타난다(의도된 동작).
            payload["deleted_at"] = str(order.deleted_at)
        db.add(
            OrderEvent(
                order_id=order_id,
                event_type="PRODUCTION_CHANGE_ACK",
                payload=payload,
                created_by_user_id=user_id,
            )
        )

        # Order 는 건드리지 않는다(version bump 없음) — receipt 만 same-token idempotency 를 건다.
        if idem_key is not None:
            try:
                _record_immutable_ack_receipt(db, user_id, order_id, idem_key, body, response_body)
            except IntegrityError:
                db.rollback()  # 동시 same-token → event/receipt 0, replay 로 수렴.
                return jsonify(response_body)
        _audit_production(order, "PRODUCTION_CHANGE_ACKNOWLEDGED", user_id,
                          extra={"source": "tablet_kanban"})
        db.commit()
        return jsonify(response_body)
    except Exception:
        log_handled_exception("production-change-ack")
        db.rollback()
        return jsonify({"success": False, "message": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


@erp_orders_production_bp.route("/<int:order_id>/production/steps", methods=["POST"])
@login_required
@_production_steps_edit_required
def api_production_steps(order_id: int):
    """생산 공정 스텝 체크 토글. body {key, done(bool)[, idempotency_key]}.

    최초 접근 시 기본 4단계(cut/edge/assemble/inspect)를 생성한 뒤 해당 key의
    done 상태를 반영한다(체크 시 at=UTC iso, by_name 기록). 스텝 변경은
    execute_order_mutation(REV-00) 경유로 Order.mutation_version++ 와 PRODUCTION_STEP_CHECKED
    OrderEvent 를 한 트랜잭션에 원자 기록한다(JSONB 는 deepcopy+flag_modified). idempotency
    key 를 주면 same-token 재요청은 replay(중복 bump/event 0)한다 — 없으면 dedupe 안 함.
    """
    db = get_db()
    try:
        user = get_user_by_id(session.get("user_id"))
        lock = steps_lock(user)  # 파트 계정 = 도면 카드 동기화만(§15.4 · D53) · 반장 아닌 생산팀 = 못 체크('승인 때 고친 것' 5)
        if lock is not None:
            return jsonify({"success": False, "data": {"code": lock.code}, "error": lock.message}), 403
        payload = request.get_json(silent=True) or {}
        key = payload.get("key")
        done = payload.get("done")
        if key not in _PRODUCTION_STEP_KEYS or not isinstance(done, bool):
            return jsonify({"success": False, "error": "key 또는 done 값이 올바르지 않아요."}), 400
        if key in VIEW_ONLY_STEP_KEYS:  # 엣지는 보기만(사장님 2026-12-10) — 칸에 단추가 없다. 낡은 화면 · 직접 요청만 닿는다
            return jsonify({"success": False, "data": {"code": "STEP_VIEW_ONLY"},
                            "error": "엣지는 보기만 하는 공정이에요. 누르지 않아도 다음 공정으로 넘어가요."}), 403

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        user_id = session.get("user_id")
        captured: dict[str, Any] = {}

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            o = orders[0]
            sd = copy.deepcopy(_ensure_dict(o.structured_data))
            marks = order_marks(sess, o.id)  # 잠금 아래 — 카드를 쓴 파트는 카드가 기준(§4-2 B5′, +1)
            # 장이 모두 남의 공장인 주문 = 도면 칸과 같은 403(비평 C02 — 반장도 자기 공장만, 섞인 주문은 지금 규칙 · 판결 A)
            gate = order_factory_gate(user, sd) or step_cell_gate(sd, marks, key, done, lead=can_revert_completed(user))
            if gate is not None:
                raise GateRefusal(gate)  # 쓰기 · 이벤트 없음(부르는 쪽이 되감는다)
            name = user.name if user else None
            # 옛 '막힌 도면만 빼고 풀어 쓰기'(2026-11-25 §3-6 ①)는 지웠다 — 켜기는 도면이 1장이라도 있으면 위 문(STEP_PER_SHEET)이 먼저
            # 막아(사장님 2026-11-27) 그 길에 닿는 주문이 없었다. 여기 오는 켜기는 도면 0장 주문뿐이다.
            now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
            steps = set_production_step(sd, key, done, by_name=name, at_iso=now_iso, via=STEP_VIA_SHEET)
            sess.add(OrderEvent(order_id=o.id, event_type="PRODUCTION_STEP_CHECKED", created_by_user_id=user_id,
                                payload={"key": key, "done": done, "domain": "PRODUCTION_DOMAIN",
                                         "action": "PRODUCTION_STEP_CHECKED", "via": STEP_VIA_SHEET, "by_name": name}))
            o.structured_data = sd
            flag_modified(o, "structured_data")
            captured["steps"] = steps
            captured["complete_ready"] = complete_ready(sd, marks)
            captured["extras"] = {**step_api_extras(sd, marks), **factory_step_fields(sd, marks),  # 공장 단추 다시 그리기(섞인 주문만)
                                  **confirm_extras(sd)}  # 막힌 도면이 있으면 확인 창 본문 재료(fix)
            return {o.id: []}

        try:
            execute_order_mutation(
                db,
                actor_user_id=user_id,
                policy_id=_POLICY_PRODUCTION_STEP,
                order_ids=[order_id],
                scope_hash=_scope_hash("PRODUCTION_STEP", order_id),
                request_hash=_request_hash(payload),
                mutation=_mutate,
                idempotency_key=_idempotency_key(payload),
            )
        except RevisionError as exc:
            db.rollback()
            return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code
        except GateRefusal as refusal:  # OTHER_FACTORY(403) · PART_USES_CARDS(+left) · STEP_PER_SHEET · STEP_SET_BY_CARDS
            db.rollback()
            return jsonify(refusal.gate.body()), refusal.gate.status

        _audit_production(order, "PRODUCTION_STEP_CHECKED", user_id,
                          note=f"{key}: {'완료' if done else '해제'}",
                          extra={"step": key, "done": bool(done)})
        db.commit()
        steps = _normalize_production_steps(captured["steps"])  # 옛 주문의 paint 는 응답에서 뺀다(D15)
        done_count = sum(1 for s in steps if s.get("done"))
        # complete_ready = 제작 완료 API 와 같은 한 함수 — 작업 시트 JS 가 [제작 완료] 단추 색을 이 값으로 바꾼다.
        data = {"steps": steps, "done_count": done_count, "total": len(steps),
                "complete_ready": captured["complete_ready"], **captured["extras"]}
        return jsonify({"success": True, "data": data})
    except Exception:
        log_handled_exception("production-steps")
        db.rollback()
        return jsonify({"success": False, "error": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


@erp_orders_production_bp.route("/<int:order_id>/production/defect", methods=["POST"])
@login_required
@_production_steps_edit_required
def api_production_defect(order_id: int):
    """생산 불량 보고. body {reason, memo?, attachment_id?}.

    memo · attachment_id 는 알리기 창 스위치(``FOMS_PRODUCTION_DEFECT_EXTRA``)를 켰을 때만 받는다(꺼짐에 오면 400 DISABLED) — 새 표 줄에만
    쓰고 사건 · 감사에는 has_memo · has_photo 만 싣는다. 첨부는 주문 잠금 아래에서 검사한다(설계서 2026-12-01 불량 모아 보기 §4-1 · §4-3).
    알림 스위치(``FOMS_PRODUCTION_DEFECT_NOTIFY``)를 켰으면 그 주문 영업 담당 · 관리자에게 알림 줄 하나(커밋 전) + 종 · 폰(커밋 뒤) —
    같은 열쇠로 다시 온 요청은 알림을 또 만들지 않는다(같은 설계서 §5).

    reason 은 화이트리스트(_PRODUCTION_DEFECT_REASONS)로 검증한다. 통과 시
    sd['production']['defects'] 에 {reason, at(UTC iso), by_name} 를 append 하고
    최근 _PRODUCTION_DEFECTS_CAP(20)건만 유지한다. defect 보고는 execute_order_mutation(REV-00)
    경유로 Order.mutation_version++ 와 PRODUCTION_DEFECT_REPORTED OrderEvent 를 한 트랜잭션에
    원자 기록한다(JSONB 는 deepcopy+flag_modified). idempotency key 를 주면 same-token 재요청은
    replay(중복 bump/event 0)한다 — 없으면 dedupe 안 함.

    :param order_id: 대상 주문 id.
    :return: {success, data:{defects, latest, total}} 또는 오류 JSON.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        reason = payload.get("reason")
        if reason not in _PRODUCTION_DEFECT_REASONS:
            return jsonify({"success": False, "error": "불량 사유 값이 올바르지 않아요."}), 400
        extra, refused = defect_write.read_extra(payload)  # ③ 메모 · 사진(스위치 꺼짐에 오면 400 — 설계서 2026-12-01 §4-1)
        if refused is not None:
            return jsonify(refused.body()), refused.status

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        user = get_user_by_id(session.get("user_id"))
        user_id = session.get("user_id")
        idem_key = _idempotency_key(payload)
        defect_key = _defect_request_key(user_id, idem_key)  # 같은 요청이 다시 오면 새 표 줄을 찾는 열쇠(열쇠 없는 옛 요청은 None)
        captured: dict[str, Any] = {}

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            o = orders[0]
            sd = copy.deepcopy(_ensure_dict(o.structured_data))
            production = sd.get("production")
            if not isinstance(production, dict):
                production = {}
                sd["production"] = production
            defects = production.get("defects")
            if not isinstance(defects, list):
                defects = []
            photo_refused = defect_write.photo_gate(sess, o.id, extra.attachment_id, user_id)  # 잠금 아래 — 쓰기 · 사건 없음
            if photo_refused is not None:
                raise GateRefusal(photo_refused)
            now = datetime.datetime.now(datetime.timezone.utc)
            row = defect_write.record(sess, o, user, reason, defect_key, now.replace(tzinfo=None), extra)  # 새 표 한 줄(§3-4 의 1)
            entry = {"reason": reason, "at": now.isoformat(), "by_name": (user.name if user else None), "defect_id": row.id}
            defects.append(entry)
            if len(defects) > _PRODUCTION_DEFECTS_CAP:
                defects = defects[-_PRODUCTION_DEFECTS_CAP:]
            production["defects"] = defects
            o.structured_data = sd
            flag_modified(o, "structured_data")
            event = OrderEvent(
                order_id=o.id,
                event_type="PRODUCTION_DEFECT_REPORTED",
                payload={
                    "reason": reason,
                    "domain": "PRODUCTION_DOMAIN",
                    "action": "PRODUCTION_DEFECT_REPORTED",
                    "defect_id": row.id,
                    **extra.flags(),  # has_memo · has_photo 만(메모 글은 안 싣는다 — §3-4)
                },
                created_by_user_id=user_id,
            )
            sess.add(event)
            defect_write.link_event(sess, row, event)  # 사건 번호를 줄에 — 사건 줄은 다시 고치지 않는다
            captured.update(defects=defects, entry=entry, defect_id=row.id)
            floor_alarm.note(sess, "defect", o.id, user, label=reason)
            return {o.id: []}

        try:
            result = execute_order_mutation(
                db,
                actor_user_id=user_id,
                policy_id=_POLICY_PRODUCTION_DEFECT,
                order_ids=[order_id],
                scope_hash=_scope_hash("PRODUCTION_DEFECT", order_id),
                request_hash=_request_hash(payload),
                mutation=_mutate,
                idempotency_key=idem_key,
            )
        except RevisionError as exc:
            db.rollback()
            return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code
        except GateRefusal as refusal:  # PHOTO_BAD(남의 주문 · 다른 분류 · 지운 · 남이 올린 · 이미 붙은 첨부)
            db.rollback()
            return jsonify(refusal.gate.body()), refusal.gate.status
        if result.replayed:  # 같은 열쇠로 다시 옴 — 줄 · 사건 · 감사 · 알람 0, 처음 줄 번호 그대로(설계서 §4-2)
            db.rollback()
            return jsonify({"success": True, "data": _defect_replay_data(db, order_id, defect_key)})

        _audit_production(order, "PRODUCTION_DEFECT_REPORTED", user_id,
                          note=reason, extra={"reason": reason, **extra.flags()})
        notice = defect_notice.prepare(db, order, user, reason)  # ④ 알림 줄 + 받는 사람 상태(스위치 꺼짐 = None · 쿼리 0)
        db.commit()
        floor_alarm.flush(db)
        defect_notice.announce(db, notice, invalidate_badge_cache_for_user_ids)  # 커밋 뒤 종 배지 · 폰 · 종 숫자 실시간
        defects = captured["defects"]
        return jsonify({"success": True, "data": {"defects": defects, "latest": captured["entry"], "total": len(defects),
                                                  "defect_id": captured["defect_id"]}})
    except Exception:
        log_handled_exception("production-defect")
        db.rollback()
        return jsonify({"success": False, "error": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


def _defect_replay_data(db: Any, order_id: int, key: str | None) -> dict[str, Any]:
    """같은 열쇠로 다시 온 불량 알리기의 답 — 처음 응답과 같은 꼴(주문 안 기록 · 그 줄 항목 · 수 · 새 표 줄 번호).

    엔진 영수증에는 업무 응답이 없어(``mutation_receipt`` · ``resources``) 지금 값을 다시 읽는다(주문 1 · 줄 1). 처음 요청이 이 표가
    생기기 전이라 줄이 없으면 ``defect_id`` 는 None, ``latest`` 는 마지막 항목이다.
    """
    row = defect_write.find_by_request(db, key)
    order = db.get(Order, order_id)
    production = _ensure_dict(order.structured_data if order else None).get("production")
    defects = production.get("defects") if isinstance(production, dict) else None
    defects = defects if isinstance(defects, list) else []
    defect_id = row.id if row is not None else None
    latest = next((d for d in reversed(defects) if isinstance(d, dict) and defect_id and d.get("defect_id") == defect_id),
                  defects[-1] if defects else None)
    return {"defects": defects, "latest": latest, "total": len(defects), "defect_id": defect_id}


def _mirror_workflow_hold_to_production(order: Order, active: bool, reason: str, user: Any) -> dict[str, Any]:
    """전이기(transitional) dual-write: canonical ``workflow.hold`` 를 legacy ``production.hold`` 배지로 미러.

    HOLD_ORDER/RELEASE_HOLD 전이는 canonical ``workflow.hold`` 축을 소유하지만, STATE-PROD-01
    게이트(:func:`_hold_active` 가 ``production.hold.active`` 를 읽음)와 생산 칸반 배지가 아직
    ``production.hold`` 를 읽는다. 따라서 전이 직후 **같은 tx** 에서 ``production.hold`` 를
    canonical 상태로 동기화해 게이트·배지를 무회귀로 보존한다. ``at`` 은 canonical
    ``workflow.hold.held_at`` 을 그대로 재사용해 두 저장소의 시각을 일치시킨다.

    ponytail: transitional mirror. 완전 통합(``production.hold`` → read-only projection, 게이트
    reader 를 ``workflow.hold`` 로 이관, backfill 마이그레이션)은 후속 packet(SSOT §350) 소관이며
    그때 이 미러를 제거한다. 영구 해법으로 위장하지 말 것.

    :param order: 전이가 ``workflow.hold`` 를 이미 쓴 주문(같은 tx, uncommitted).
    :param active: True 면 보류 활성(HELD), False 면 해제(NONE).
    :param reason: 보류 사유(active 일 때만 의미).
    :param user: 요청 actor(``by_name`` 표기용).
    :return: 미러된 ``production.hold`` dict(응답 body 용).
    """
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    wf_hold = workflow.get("hold") if isinstance(workflow.get("hold"), dict) else {}
    production = sd.get("production")
    if not isinstance(production, dict):
        production = {}
        sd["production"] = production
    hold = {
        "active": active,
        "reason": reason if active else "",
        "at": wf_hold.get("held_at") if active else None,
        "by_name": (user.name if user else None) if active else None,
    }
    # 해제 미러 시 초기화 직전 active hold 를 이력에 보존한다(완료 후 사유 소실 방지).
    if not active:
        _append_hold_history(production, user.name if user else None)
    production["hold"] = hold
    order.structured_data = sd
    flag_modified(order, "structured_data")
    return hold


def _change_hold(db: Any, order: Order, user: Any, active: bool, reason: str, payload: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """보류를 걸거나 풀고 (화면이 받을 보류 값, 같은 키로 다시 온 요청인지)를 준다. 주문 보류를 켜면 새 보류 규칙을 쓴다."""
    if asks_before_moving():
        return hold_from_factory(db, order, user, active, reason), False
    command_id = "HOLD_ORDER" if active else "RELEASE_HOLD"
    result = transition_order(
        db, command_id=command_id, order_id=order.id,
        actor_user_id=session.get("user_id"),
        expected_from="NONE" if active else "HELD",
        target_value="HELD" if active else "NONE",
        scope_hash=_scope_hash(command_id, order.id),
        request_hash=_request_hash(payload),
        idempotency_key=_idempotency_key(payload),
        reason=reason if active else None,
    )
    if result.replayed:
        return _hold_active(_ensure_dict(order.structured_data))[1] or {
            "active": active, "reason": reason if active else "", "at": None, "by_name": None,
        }, True
    return _mirror_workflow_hold_to_production(order, active, reason, user), False


@erp_orders_production_bp.route("/<int:order_id>/production/hold", methods=["POST"])
@login_required
@_production_steps_edit_required
@lead_or_admin_required(lambda body: HOLD_LEAD_ONLY_MESSAGE if body.get("active") else RELEASE_LEAD_ONLY_MESSAGE)
def api_production_hold(order_id: int):
    """생산 보류 토글 — canonical HOLD_ORDER/RELEASE_HOLD 전이(STATE-OVERLAY-01).

    body ``{active(bool), reason(str, optional), idempotency_key(optional)}``. active=True 는
    ``HOLD_ORDER``(NONE→HELD), active=False 는 ``RELEASE_HOLD``(HELD→NONE) 전이를
    :func:`transition_order` 로 실행한다 — canonical ``workflow.hold`` 축 소유 + mutation_version++
    + idempotency receipt + legacy ``OrderEvent``(ORDER_HELD/ORDER_HOLD_RELEASED) + 같은 tx
    outbox(HOLD_NOTIFICATION)를 원자 기록한다. 보류는 overlay 라 **main stage
    (erp_stage_code/workflow.stage)는 불변**이며, legacy ``order.status`` 는 projection 규칙
    (ON_HOLD>logistics>main)상 HELD 동안 ``ON_HOLD`` 로 파생된다.

    전이 후 같은 tx 에서 ``production.hold`` 배지를 canonical 상태로 미러한다(전이기 dual-write,
    :func:`_mirror_workflow_hold_to_production`). 해제(active=False) 미러 시에는 초기화 직전의
    active hold 를 ``production.hold_history`` 에 보존한다(완료 후 이력 소실 방지,
    :func:`_append_hold_history` — 전이 게이트 release 경로와 같은 헬퍼). 권한은 생산 팀
    (PRODUCTION_EDIT: 관리자 또는 생산팀, ``can_write_production``). 이미 보류/해제 상태에서 같은 방향을 다시
    호출하면 전이 엔진이 409 로 거부한다(상태 불변). same idempotency_key 재요청은 전이 1회 후
    저장된 응답을 replay 한다.

    :param order_id: 대상 주문 id.
    :return: ``{success, data:{hold}}`` 또는 오류 JSON.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        active = payload.get("active")
        if not isinstance(active, bool):
            return jsonify({"success": False, "error": "active 값(bool)이 올바르지 않아요."}), 400
        reason_raw = payload.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        try:
            hold, replayed = _change_hold(db, order, user, active, reason, payload)
        except HOLD_ERRORS as exc:
            db.rollback()
            return refuse_hold(exc)
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)
        if not replayed:
            floor_alarm.note(db, "hold" if active else "hold_released", order_id, user, reason=reason)
        _audit_production(
            order,
            "PRODUCTION_HOLD_SET" if active else "PRODUCTION_HOLD_RELEASED",
            user_id, note=reason or None, extra={"active": bool(active), "reason": reason or None},
        )
        db.commit()
        floor_alarm.flush(db)
        return jsonify({"success": True, "data": {"hold": hold}})
    except Exception:
        log_handled_exception("production-hold")
        db.rollback()
        return jsonify({"success": False, "error": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500


@erp_orders_production_bp.route("/<int:order_id>/logistics", methods=["POST"])
@login_required
def api_set_logistics_status(order_id: int):
    """물류 상태 전이 — canonical SET_LOGISTICS_STATUS(STATE-OVERLAY-01).

    body ``{status, idempotency_key(optional)}``. ``shipment.logistics_status`` overlay 축을
    :func:`transition_order` 로 전이한다(enum NONE|MEASURED|REGIONAL_MEASURED|SCHEDULED|
    SHIPPED_PENDING). overlay 라 **main stage 불변**이며 mutation_version++·idempotency receipt·
    legacy ``OrderEvent``(LOGISTICS_STATUS_CHANGED)·같은 tx outbox(LOGISTICS_NOTIFICATION)를
    원자 기록한다. 현재 값을 expected-from 으로 읽어 낙관적으로 전이한다(동시 변경 시 409).

    권한은 출고/물류 팀(SHIPMENT_EDIT: ADMIN/MANAGER 또는 STAFF+CS/SALES/SHIPMENT)을 policy
    SSOT 로 인라인 판정한다(TESTING 에서도 강제). generic status write 는 이 엔드포인트가 아니라
    STATE-LEGACY-01 소관이며, 여기선 typed 물류 enum 만 받는다(enum 밖이면 전이 엔진이 거부).

    :param order_id: 대상 주문 id.
    :return: ``{success, data:{logistics_status}}`` 또는 오류 JSON.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        target = payload.get("status")
        if not isinstance(target, str) or not target.strip():
            return jsonify({"success": False, "error": "status 값이 올바르지 않아요."}), 400
        target = target.strip()

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        decision = evaluate_policy(POLICY_REGISTRY["SHIPMENT_EDIT"], user)
        if not decision.allowed:
            return jsonify({"success": False, "code": decision.code, "message": decision.reason}), decision.status

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        try:
            transition_order(
                db, command_id="SET_LOGISTICS_STATUS", order_id=order_id,
                actor_user_id=user_id,
                expected_from=read_logistics(order),
                target_value=target,
                scope_hash=_scope_hash("SET_LOGISTICS_STATUS", order_id),
                request_hash=_request_hash(payload),
                idempotency_key=_idempotency_key(payload),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        _audit_production(order, "LOGISTICS_STATUS_CHANGED", user_id, note=target,
                          extra={"logistics_status": target})
        db.commit()
        return jsonify({"success": True, "data": {"logistics_status": target}})
    except Exception:
        log_handled_exception("logistics-status")
        db.rollback()
        return jsonify({"success": False, "error": "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."}), 500
