"""주문 한 건의 단계를 바꾼다."""

from __future__ import annotations

from typing import Any, Callable

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.cs_complete import complete_order_as_cs
from foms.areas.order_rules.service.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.areas.order_rules.service.logistics_overlay import should_canonicalize_logistics_status
from foms.areas.order_rules.service.mutation import RevisionError
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.stage_moves import (
    MAIN_PIPELINE_CODES,
    current_stage_for_order,
    normalize_main_stage,
)
from foms.areas.order_rules.service.state_axes import (
    as_overlay_outranks_status_write,
    open_as_outranks_main_status_write,
    read_main_stage,
    read_state_axes,
)
from foms.areas.order_rules.service.status_constants import (
    STATUS,
    STATUS_WRITE_PRESERVE_WORKFLOW_STAGE,
    is_logistics_board_status,
)
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.areas.order_rules.service.transition import transition_order
from foms.areas.order_rules.service.transition_commands import TransitionError
from foms.areas.order_stage.queries.status import find_order
from foms.areas.order_stage.service.admin_override import Answer, record_admin_override_event
from foms.areas.order_stage.service.status_common import (
    _idempotency_key,
    _request_hash,
    _scope_hash,
    _transition_error_response,
)
from foms.areas.order_stage.service.status_gates import (
    StatusWrite,
    gate_refusal,
    override_or_refusal,
)
from foms.areas.order_stage.service.status_logistics import (
    apply_canonical_logistics,
    close_logistics_or_error,
    completed_logistics_response,
)
from foms.core.auth import get_user_by_id, log_access
from foms.services.audit_message_display import describe_field_change
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from models import Order, OrderEvent

# --- STATE-LEGACY-01: generic 메인 파이프라인 전이 canonical command 등록 -------------
# ``SET_MAIN_STAGE`` 는 generic status 라우트(단건 update_order_status / 벌크
# bulk_update_order_status / field_update field=status)의 **순수 메인 파이프라인** 전이를
# 담는 canonical command 다. STATE-PROD-01 과 동일하게 registry 에 additive 로 등록한다
# (엔진 파일은 import 만 — 무편집). event_type=STAGE_CHANGED 로 두어 기존 소비자
# (production_change_alerts / order_timeline_v3 / order_event_display: payload from/to 사용)를
# 무회귀로 보존한다. policy_id 는 REV-00 receipt idempotency scope 문자열일 뿐이며
# POLICY_REGISTRY 와 무관하다(STATE-PROD 관례; auth 게이트는 STAFF_MUTATION before_request).
_POLICY_SET_MAIN_STAGE = "STATE_SET_MAIN_STAGE"


def _bulk_audit(order, old_status, new_status, user_id) -> None:
    """벌크 상태 변경 1건을 구조화 감사로 남긴다(문장은 표시 SSOT 가 만든다).

    벌크 경로는 커밋을 한 번에 하므로 ``auto_commit=False`` 로 같은 트랜잭션에 싣는다.

    :param order: 대상 :class:`~models.Order`.
    :param old_status: 변경 전 상태 코드.
    :param new_status: 변경 후 상태 코드.
    :param user_id: 행위자 user id.
    """
    context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field="status", before=old_status, after=new_status,
            has_before=True, **context,
        ) + " (일괄 작업)",
        user_id,
        auto_commit=False,
        action="ORDER_STATUS_CHANGED", target_type="order", target_id=int(order.id),
        detail={"field": "status", "before": old_status, "after": new_status,
                "bulk": True, **context},
    )


def _single_audit(order, old_status, new_status, user_id) -> None:
    """단건 상태 변경 1건을 구조화 감사로 남긴다(벌크와 같은 문장 SSOT·같은 action).

    뚫기(관리자 강제 진행)로 완료된 분기도 평소 분기와 **같은 감사행**을 남겨야 한다 —
    한쪽만 남기면 강제 진행 건이 감사 원장에서 통째로 빠진다.

    :param order: 대상 :class:`~models.Order`.
    :param old_status: 변경 전 상태 코드.
    :param new_status: 변경 후 상태 코드.
    :param user_id: 행위자 user id.
    """
    context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field="status", before=old_status, after=new_status,
            has_before=True, **context,
        ),
        user_id,
        action="ORDER_STATUS_CHANGED", target_type="order", target_id=int(order.id),
        detail={"field": "status", "before": old_status, "after": new_status,
                **context},
    )


def should_canonicalize_main_status(order: Order, new_status: str) -> bool:
    """generic status write 를 canonical ``SET_MAIN_STAGE`` 전이로 보낼지 판정한다.

    canonical 대상은 **순수 메인 파이프라인 전이**뿐이다: ERP 주문이고, 타깃이 물류 보드
    코드(``COMPLETED``/``SCHEDULED``/``AS_*``/``ON_HOLD``/``DELETED``)가 아닌 메인 파이프라인
    코드이며, 주문의 canonical 축이 overlay(logistics/hold/AS/delete) 없이 메인에 깨끗이
    올라와 있어야 한다. overlay 가 있으면 :func:`legacy_status_projection` 이 overlay 를
    우선 파생하므로 main 축으로 이관 시 ``order.status`` 가 타깃과 어긋난다 — 그 경우 legacy
    경로를 보존한다(overlay 축은 STATE-OVERLAY/STATE-AS/DELETE 소관).

    Args:
        order: 대상 주문(ORM).
        new_status: 목표 상태 코드(``STATUS`` 키).

    Returns:
        canonical 전이 대상이면 True.
    """
    if not is_erp_order_record(order):
        return False
    if is_logistics_board_status(new_status):
        return False
    if normalize_main_stage(new_status) not in MAIN_PIPELINE_CODES:
        return False
    axes = read_state_axes(order)
    return (
        axes.main in MAIN_PIPELINE_CODES
        and axes.logistics == "NONE"
        and axes.hold == "NONE"
        and axes.as_status == "NONE"
        and axes.deleted == "NONE"
    )


def apply_canonical_main_stage(
    db: Any,
    order: Order,
    target_main: str,
    *,
    actor_user_id: Any,
    body: dict[str, Any],
    idempotency_key: str | None,
) -> Answer | None:
    """``SET_MAIN_STAGE`` canonical 전이를 실행한다(commit 은 호출부 소유).

    성공 시 ``None`` 을 반환하고, 전이/REV 계약 위반 시 세션을 rollback 하고
    ``(본문, 상태 번호)`` 를 반환한다. ``order.status``/``workflow.stage`` 직접 배정 없이 엔진이 canonical
    write + projection + version++ + receipt + ``STAGE_CHANGED`` event + outbox 를 기록한다.

    Args:
        db: business 트랜잭션 세션(호출부가 commit 소유).
        order: 대상 주문(actual-before 는 엔진이 row lock 아래 재확인).
        target_main: 목표 메인 파이프라인 코드(``SET_MAIN_STAGE.to_values`` 안).
        actor_user_id: 요청 actor(receipt 소유자·event author).
        body: 요청 payload(request_hash 계산).
        idempotency_key: 요청에서 꺼낸 열쇠. 없으면 None(중복을 거르지 않는다).

    Returns:
        성공이면 ``None``, 실패면 ``(본문, 상태 번호)``.
    """
    try:
        transition_order(
            db,
            command_id="SET_MAIN_STAGE",
            order_id=order.id,
            actor_user_id=actor_user_id,
            expected_from=read_main_stage(order),
            target_value=target_main,
            scope_hash=_scope_hash("SET_MAIN_STAGE", order.id),
            request_hash=_request_hash(body),
            idempotency_key=idempotency_key,
        )
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return _transition_error_response(exc)
    return None


def _sync_erp_stage(order: Order, new_status: str, user_id: Any, db: Any, *, bulk: bool) -> None:
    """ERP 주문의 workflow.stage 동기화 + STAGE_CHANGED 이벤트 기록 (단건/벌크 legacy 공용).

    비ERP 주문이나 structured_data 가 dict 가 아니면 아무것도 하지 않는다.
    STATE-LEGACY-01 이후 이 경로는 물류 보드/overlay 타깃(canonical 대상 아님) 전용이다
    (순수 메인 파이프라인 전이는 :func:`apply_canonical_main_stage` 가 담당). workflow 는
    dict() 셸 복사 패턴을 유지한다(기존 동작 보존).

    :param order: status 가 이미 갱신된 주문 ORM 객체.
    :param new_status: 새 상태 코드(STATUS 키).
    :param user_id: STAGE_CHANGED 기록용 사용자 id(없으면 None).
    :param db: 활성 DB 세션(commit 은 호출부 소관).
    :param bulk: STAGE_CHANGED payload 의 bulk 플래그(단건 False, 벌크 True).
    """
    structured_data = getattr(order, "structured_data", None)
    if not (is_erp_order_record(order) and isinstance(structured_data, dict) and structured_data):
        return
    workflow = structured_data.get("workflow") or {}
    old_stage = (workflow.get("stage") or "").strip()
    # AS overlay 는 본공정 stage 를 덮지 않는다(STATE-AS-01). AS 완료 전이가 stage 를
    # 되돌리지 않아 한 번 덮이면 고착하고, 그 주문이 도면·생산·시공 큐에서 빠진다
    # '보류' · 물류 넷도 같다. 이벤트는 남기고 write 만 건너뛴다.
    stage_write_skipped = new_status in STATUS_WRITE_PRESERVE_WORKFLOW_STAGE
    if new_status in STATUS and not stage_write_skipped:
        workflow = dict(workflow)
        workflow["stage"] = new_status
        workflow["stage_updated_at"] = now_utc_naive().isoformat()
        structured_data["workflow"] = workflow
        # 생산 밖으로 나가면 도면팀 [수정 시작] 표시도 같은 쓰기에서 지운다.
        release_on_stage_exit(db, order.id, structured_data, from_stage=old_stage, to_stage=new_status, user_id=user_id,
                              at=workflow["stage_updated_at"] + "Z")
        setattr(order, "structured_data", structured_data)
        flag_modified(order, "structured_data")
        sync_erp_flat_columns(order, structured_data)
    db.add(
        OrderEvent(
            order_id=order.id,
            event_type="STAGE_CHANGED",
            payload={
                "from": old_stage,
                "to": new_status,
                "manual": True,
                "bulk": bulk,
                "stage_write_skipped": stage_write_skipped,
            },
            created_by_user_id=user_id,
        )
    )


def _answer_without_writing(order: Order | None, new_status: str) -> Answer | None:
    """아무것도 쓰지 않고 바로 줄 답. 주문이 없거나, 저장 전 초안이거나, AS 표시를 지켜야 할 때다."""
    if not order:
        return {"success": False, "message": "주문을 찾을 수 없습니다."}, 404
    # 저장 전 초안의 status 를 쓰면 표식만 남은 숨은 주문이 된다. 관리자 뚫기 판정보다 먼저 막아
    # 뚫기로도 못 넘는다. 저장이 유일한 길이다.
    if is_unpromoted_draft(order):
        return draft_not_promoted_body(order.id), 409
    # 열린 AS 건이면 물류 목표는 status 를 덮지 않는다(칸 고치기와 같은 규칙).
    if as_overlay_outranks_status_write(order, new_status):
        old_status = getattr(order, "status", None) or ""
        return {
            "success": True,
            "old_status": old_status,
            "new_status": old_status,
            "message": "AS 접수 중인 주문이라 상태를 유지했습니다.",
        }, 200
    return None


def _complete(db: Any, write: StatusWrite) -> Answer | None:
    """관리자가 뚫은 완료. 실패하면 ``(본문, 상태 번호)``, 되면 None.

    뚫어도 완료는 CS 완료 서비스 한 길만 쓴다. 시공 기록을 닫고 이력을 남기는 일까지 함께 해서
    "상태만 COMPLETED 이고 뒤가 빈" 주문이 생기지 않는다.
    """
    return complete_order_as_cs(
        db, write.order, actor_user=write.user, actor_user_id=write.user_id, body=write.body,
        idempotency_key=write.idempotency_key, override=write.override, punched=write.punched,
    )


def _write_as_is(db: Any, write: StatusWrite, today: Callable[[], Any]) -> None:
    """정식 전환 대상이 아닌 쓰기(AS · 보류 · 표시가 겹친 주문 · 비 ERP). status 를 바로 쓴다.

    열린 AS 는 본 흐름 목표 쓰기를 이긴다. 단계만 옮기고 status 의 AS 표시는 두며, 그 값을 ``as_kept`` 에 남긴다.
    """
    order = write.order
    write.as_kept = open_as_outranks_main_status_write(order, write.new_status)
    if not write.as_kept:
        order.status = write.new_status
    if write.new_status == "AS_RECEIVED" and not getattr(order, "as_received_date", None):
        setattr(order, "as_received_date", today().strftime("%Y-%m-%d"))
    _sync_erp_stage(order, write.new_status, write.user_id, db, bulk=False)


def _move_stage(db: Any, write: StatusWrite, today: Callable[[], Any]) -> Answer | None:
    """완료가 아닌 단계 쓰기. 물류 · 본 단계는 정식 전환으로, 나머지는 바로 쓴다. 막히면 ``(본문, 상태 번호)``."""
    order, new_status = write.order, write.new_status
    # 완료된 주문에 물류 값을 다시 찍지 않는다. 찍으면 완료 탭에서 또 빠진다.
    refusal = completed_logistics_response(order, new_status)
    if refusal is None:
        # 본 단계 쓰기 앞에서 물류 표시를 닫는다. 남기면 다음 계산에서 '설치예정'이 되살아난다.
        refusal = close_logistics_or_error(db, order, new_status, actor_user_id=write.user_id)
    if refusal is not None:
        return refusal
    if should_canonicalize_logistics_status(order, new_status):
        return apply_canonical_logistics(
            db, order, new_status, actor_user_id=write.user_id, body=write.body,
            idempotency_key=write.idempotency_key,
        )
    if should_canonicalize_main_status(order, new_status):
        return apply_canonical_main_stage(
            db, order, normalize_main_stage(new_status), actor_user_id=write.user_id, body=write.body,
            idempotency_key=write.idempotency_key,
        )
    _write_as_is(db, write, today)
    return None


def _commit_and_answer(db: Any, write: StatusWrite) -> Answer:
    """뚫은 문이 있으면 기록을 싣고 커밋한 뒤, 감사 줄을 남기고 성공 답을 만든다."""
    if write.override is not None and write.punched:
        record_admin_override_event(
            db, write.order, override=write.override, gates=write.punched,
            route="orders.update_order_status", axis="MAIN",
            from_value=write.from_stage, to_value=write.new_status,
        )
    db.commit()
    # 실제 저장값을 싣는다. AS 표시를 지켰으면 단계는 옮겼고 상태 글은 AS 그대로다.
    saved = write.as_kept or write.new_status
    _single_audit(write.order, write.old_status, saved, write.user_id)
    payload = {
        "success": True,
        "old_status": write.old_status,
        "new_status": saved,
        "status_display": STATUS.get(saved, saved),
    }
    if write.as_kept:
        payload.update(
            stage=write.new_status, as_overlay_kept=write.as_kept,
            message="단계를 바꿨습니다. AS 표시는 그대로 남습니다.",
        )
    return payload, 200


def update_order_status_response(
    db: Any,
    *,
    user_id: Any,
    read_payload: Callable[[], Any],
    idempotency_header: str | None,
    get_today_kst_func: Callable[[], Any],
) -> Answer:
    """주문 한 건의 단계를 바꾸고 ``(본문, 상태 번호)`` 를 준다. 예외가 나면 되감기는 부르는 쪽 몫이다.

    Args:
        db: 이 요청의 세션.
        user_id: 요청한 사람.
        read_payload: 요청 본문을 읽는 함수. 깨진 본문의 예외도 부르는 쪽이 받게 여기서 읽는다.
        idempotency_header: ``Idempotency-Key`` 머리글 값.
        get_today_kst_func: 오늘 날짜(AS 접수일).
    """
    data = read_payload() or {}
    order_id, new_status = data.get("order_id"), data.get("status")
    if not order_id or not new_status:
        return {"success": False, "message": "필수 파라미터가 누락되었습니다."}, 400
    if new_status not in STATUS:
        return {"success": False, "message": "유효하지 않은 상태입니다."}, 400
    order = find_order(db, order_id)
    answer = _answer_without_writing(order, new_status)
    if answer is not None:
        return answer

    from_stage = current_stage_for_order(order)
    user = get_user_by_id(user_id)
    refusal, override = override_or_refusal(db, order, order_id, user, data)
    if refusal is not None:
        return refusal
    write = StatusWrite(
        order=order, new_status=new_status, old_status=getattr(order, "status", None) or "", from_stage=from_stage,
        user=user, user_id=user_id, body=data, override=override,
        idempotency_key=_idempotency_key(idempotency_header, data),
    )
    refusal = gate_refusal(db, write)
    if refusal is None:
        refusal = _complete(db, write) if write.completes else _move_stage(db, write, get_today_kst_func)
    return refusal if refusal is not None else _commit_and_answer(db, write)
