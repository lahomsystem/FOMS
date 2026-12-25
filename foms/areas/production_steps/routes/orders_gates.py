"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

import copy
from functools import wraps
from typing import Any, Callable

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service.complete_order import reopen_after_uncomplete
from foms.areas.production_base.service.date_complete import clear_dates_for_keys
from foms.areas.production_base.service.order_write_helpers import (
    _hold_active,
    _merge_event_payload,
    _release_hold_in_sd,
)
from foms.areas.production_base.service.start_run import (
    START_NOTE,
    append_stage_history,
    cancelled_event_values,
    start_run_in_sd,
)
from foms.areas.production_base.service.steps import (
    PRODUCTION_STEP_DEFS,
    PRODUCTION_STEP_KEYS,
    ensure_production_steps,
    normalize_production_steps,
)
from foms.areas.production_base.service.uncomplete_pick import apply_uncomplete_pick
from foms.areas.production_base.service.write_access import (
    PRODUCTION_ACK_DENIED_MESSAGE,
    PRODUCTION_WRITE_DENIED_MESSAGE,
    PRODUCTION_WRITE_TEAMS,
    can_ack_production_change,
    can_write_production,
)
from foms.areas.production_steps.queries.orders import _audit_production, _reopen_last_production_run
from foms.services.erp_display import _ensure_dict
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.drawing_factory import has_second_factory
from foms.services.orders.final_drawing_gate import final_drawing_block
from foms.services.orders.hold_axis_release import reproject_legacy_status
from foms.services.production import floor_alarm
from foms.services.production.complete_order import clear_factory_marks
from foms.services.production.date_groups import clear_date_done
from foms.web.auth import get_user_by_id
from models import Order, OrderEvent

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
    if not (isinstance(hold, dict) and hold.get("active")):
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


def _idempotency_key(body: dict[str, Any]) -> str | None:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None(중복제거 안 함)."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _final_drawing_block_response(order: Order, sd: dict[str, Any]):
    """최종 도면을 다 올리기 전이면 409 FINAL_DRAWING_PENDING 튜플, 아니면 None(2026-12-15 — 넘기기 승인과 같은 판정)."""
    block = final_drawing_block(order, sd=sd)
    if block is None:
        return None
    return jsonify({
        "success": False, "code": block.code, "message": block.reason, "drawing_status": block.drawing_status,
    }), 409


_append_stage_history = append_stage_history


def _apply_start_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                              release_hold: bool, hold_was_active: bool) -> None:
    """PRODUCTION_START 전이 후 same-tx side-effect: 보류해제 · history · run 발급(``start_run_in_sd``) · 감사 기록."""
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    hold_axis_released = False
    if release_hold and hold_was_active:
        hold_axis_released = _release_hold_in_sd(sd, db, order, user_id, "release_on_start",
                                                 user.name if user else None)
        floor_alarm.note(db, "hold_released", order.id, user)
    start_run_in_sd(db, order, sd, user, note=START_NOTE)
    if hold_axis_released:
        reproject_legacy_status(order)  # 보류 축을 풀었으니 ON_HOLD 대신 축에서 다시 계산(사장님 답 76)
    _audit_production(order, "PRODUCTION_STARTED", user_id,
                      extra={"hold_released": bool(release_hold and hold_was_active)})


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
        if _hold_active(sd)[0]:  # 보류 풀기는 네 길과 같은 도우미 한 곳 — 사건은 아래 PRODUCTION_CANCELLED 의 hold_released 칸에만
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
