"""여러 주문의 단계를 한꺼번에 바꾼다."""

from __future__ import annotations

from typing import Any, Callable

from flask import current_app, jsonify, request, session

from foms.api.orders.status_logistics import completed_logistics_block, should_canonicalize_logistics_status
from foms.areas.order_stage.service.admin_override import (
    GATE_STEPS_INCOMPLETE,
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.areas.order_stage.service.status import (
    _bulk_audit,
    _sync_erp_stage,
    apply_canonical_main_stage,
    should_canonicalize_main_status,
)
from foms.areas.order_stage.service.status_common import _idempotency_key
from foms.areas.order_stage.service.status_logistics import apply_canonical_logistics, close_logistics_or_error
from foms.core.auth import get_user_by_id, log_access
from foms.core.db import get_db
from foms.services.erp_display import get_today_kst
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.complete_path_policy import rejects_completed_field_write
from foms.services.orders.cs_complete_service import complete_order_as_cs
from foms.services.orders.draft_guard import is_unpromoted_draft
from foms.services.orders.items_construction_gate import items_gate_blocks_locked
from foms.services.orders.order_mutation_policy import user_can
from foms.services.orders.revision import RevisionError
from foms.services.orders.stage_override import (
    AS_OVERLAY_BLOCK_MESSAGE,
    AS_OVERLAY_STATUSES,
    OVERRIDE_BLOCK_MESSAGE,
    as_overlay_status,
    current_stage_for_order,
    normalize_main_stage,
    requires_dedicated_command,
    requires_privileged_override,
)
from foms.services.orders.state_axes import open_as_outranks_main_status_write
from foms.services.orders.status_constants import BULK_ACTION_STATUS, STATUS
from foms.services.orders.trash_mirror import invalidate_trash_caches, soft_delete_with_trash_mirror
from foms.services.production.complete_move import production_complete_move_block
from foms.services.production.part_marks_query import marks_by_order
from models import Order


def _parse_expected_versions(data: dict[str, Any]) -> dict[int, int]:
    """요청 body 의 per-order If-Match version 맵을 파싱한다({order_id: expected_version}).

    JSON 객체 키는 문자열이므로 int 로 정규화한다. int 로 해석되지 않는 항목은 건너뛴다
    (해당 주문은 precondition 없이 삭제 — 하위호환: ``versions`` 미지정이면 전부 무검증).

    Args:
        data: 요청 JSON body. ``versions`` 키(dict)를 읽는다.

    Returns:
        order_id(int) → expected ``mutation_version``(int) 매핑(없으면 빈 dict).
    """
    raw = data.get("versions")
    if not isinstance(raw, dict):
        return {}
    parsed: dict[int, int] = {}
    for key, value in raw.items():
        try:
            parsed[int(key)] = int(value)
        except (TypeError, ValueError):
            continue
    return parsed


def _bulk_soft_delete_response(
    db: Any,
    order_ids: list[int],
    expected_versions: dict[int, int],
    *,
    actor_user_id: Any,
    actor_user: Any,
):
    """주문 대량 삭제를 canonical soft-delete + all-or-none 로 처리한다.

    각 주문에 :func:`soft_delete_order` 를 적용해 delete projection(``deleted_at``) set +
    ``mutation_version`` bump + ``ORDER_SOFT_DELETED`` event 를 기록하고(hard delete 없음),
    **하나라도** 권한/version/존재 실패면 전체 롤백한다(부분 삭제 0·단일 tx). 삭제 권한은
    AUTH-01 ``MANAGER_MUTATION`` 정책(ADMIN/MANAGER 전용; STAFF/VIEWER 403)을 재사용한다.

    **전이기(transitional) dual-write**: trash 서브시스템(:mod:`foms.web.orders.trash` 의
    list/restore/purge)이 아직 ``status=='DELETED'`` 술어에 의존하므로, canonical
    ``deleted_at`` 과 함께 legacy ``status='DELETED'`` + ``original_status`` 를 같은 tx 에서
    미러해 trash 가시성·restore 를 무회귀로 보존한다. 완전 canonical화(trash 술어→
    ``deleted_at``, restore→:func:`restore_order`, 이 status 미러 제거)는 DELETE-TRASH-01 소관.

    Args:
        db: 활성 DB 세션(이 함수가 commit/rollback 소유).
        order_ids: 삭제 대상 order id(정규화된 int 목록).
        expected_versions: order_id → If-Match ``mutation_version``(없으면 precondition 없음).
        actor_user_id: 삭제 actor user id(event/receipt 소유자).
        actor_user: 권한 판정용 User 객체(``MANAGER_MUTATION`` 평가; None 이면 거부).

    Returns:
        Flask ``(json, status_code)`` 응답 튜플. 권한 실패 403, version 충돌 409, 미존재 404,
        성공 200.
    """
    if not user_can("MANAGER_MUTATION", actor_user):
        return (
            jsonify({
                "success": False,
                "code": "FORBIDDEN",
                "message": "대량 삭제는 관리자(ADMIN/MANAGER) 권한이 필요합니다.",
            }),
            403,
        )
    try:
        deleted = 0
        for order_id in order_ids:
            if soft_delete_with_trash_mirror(
                db,
                order_id=order_id,
                actor_user_id=actor_user_id,
                expected_version=expected_versions.get(order_id),
                bulk=True,
                # 접근 로그는 api 층 소유다(services 는 foms.web 을 import 하지 않는다).
                audit_sink=log_access,
            ):
                deleted += 1
        db.commit()
        # 삭제 즉시 반영: 대시보드 캐시 무효화는 commit 뒤에만 1회.
        invalidate_trash_caches("order_bulk_delete")
    except RevisionError as exc:
        # version 충돌/미존재 등 → 전체 롤백(부분 삭제 0). exc.status_code 로 HTTP 매핑.
        db.rollback()
        return (
            jsonify({
                "success": False,
                "code": exc.error_code,
                "message": str(exc),
            }),
            exc.status_code,
        )
    return (
        jsonify({
            "success": True,
            "updated": deleted,
            "new_status": "DELETED",
            "status_display": STATUS.get("DELETED", "DELETED"),
        }),
        200,
    )


def bulk_update_order_status_response(
    *,
    get_today_kst_func: Callable[[], Any] = get_today_kst,
):
    """Handle the bulk order-status mutation and ERP Beta workflow sync."""
    try:
        data = request.get_json() or {}
        order_ids = data.get("order_ids")
        new_status = (data.get("status") or "").strip()

        if not order_ids or not isinstance(order_ids, list):
            return jsonify({"success": False, "message": "order_ids(배열)가 필요합니다."}), 400
        if not new_status:
            return jsonify({"success": False, "message": "status가 필요합니다."}), 400

        is_delete = new_status == "DELETED"
        if not is_delete and new_status not in BULK_ACTION_STATUS:
            return jsonify({"success": False, "message": "유효한 status가 필요합니다."}), 400

        db = get_db()
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        # ADMIN-OVERRIDE-01 C1: 권한 축 판정은 주문 루프보다 먼저 돌린다(최상위 키 1회).
        err = admin_override_error(user, data)
        if err is not None:
            # 일괄도 단건과 같은 모양으로 거부를 남긴다(주문 id 는 최상위 키라 없다).
            log_admin_override_denied(
                db, order_id=None, gate=err[0].get("code", ""),
                route="orders.bulk_update_order_status", user=user,
            )
            return jsonify(err[0]), err[1]
        override = resolve_admin_override(user, data)
        updated = 0
        blocked_override_required: list[int] = []
        blocked_as_orders: list[dict[str, Any]] = []
        # C-B2: 완료는 cs/complete 한 길만 쓴다 — 일괄 경로는 막고 200 으로 보고한다.
        blocked_use_cs_complete: list[int] = []
        # Q1(2a-2): 전용 버튼만 하는 인접 전진(DRAWING→CONFIRM·CONFIRM→PRODUCTION).
        blocked_command_required: list[int] = []
        # 승격 전 초안(draft_guard) — 뚫기와 무관하게 건너뛴다.
        blocked_unpromoted_draft: list[int] = []
        # 생산 → 시공(= 제작 완료)인데 검수(공정 4칸) 전 — [제작 완료] 단추와 같은 규칙(2026-11-21).
        blocked_steps_incomplete: list[int] = []
        # 열린 AS 라 단계만 옮기고 상태 글(AS 표시)은 그대로 둔 주문.
        as_overlay_kept: list[int] = []
        # 남은 제품 시공이 있어 CS · 완료로 넘기지 않은 주문(2단계 7절 — 뚫기와 무관하게 건너뛴다).
        blocked_items_construction_open: list[int] = []
        # 이미 완료된 주문에 물류 값을 다시 찍으려 한 건(사장님 답 2026-12-21 ① — 그 건만 실패).
        blocked_completed: list[int] = []

        valid_ids = []
        for order_id in order_ids:
            try:
                valid_ids.append(int(order_id))
            except (TypeError, ValueError):
                continue
        if not valid_ids:
            return jsonify({"success": False, "message": "유효한 주문 ID가 없습니다."}), 400

        if is_delete:
            # 대량 삭제 = canonical soft-delete + all-or-none(권한/version/존재 실패→전체 롤백).
            # trash route(status='DELETED' 직접 저장·original_status)와 혼합하지 않는다.
            return _bulk_soft_delete_response(
                db,
                valid_ids,
                _parse_expected_versions(data),
                actor_user_id=user_id,
                actor_user=get_user_by_id(user_id),
            )

        include_as = data.get("include_as") is True
        orders = db.query(Order).filter(Order.id.in_(valid_ids)).all()  # perf-ok: request bulk order id batch
        # 생산 → 시공 판정이 볼 표시 줄 — 시공으로 옮기는 일괄만 한 번(order_id IN, 주문 수와 무관 · N+1 없음, §4-3)
        to_construction = normalize_main_stage(new_status) == "CONSTRUCTION"
        bulk_marks = marks_by_order(db, [o.id for o in orders]) if to_construction else {}
        for order in orders:
            if is_unpromoted_draft(order):
                blocked_unpromoted_draft.append(int(order.id))
                continue
            old_status = getattr(order, "status", None) or ""
            overlay = as_overlay_status(order)
            if overlay and not include_as and new_status not in AS_OVERLAY_STATUSES:
                # AS 접수/완료를 비AS 상태로 일괄 변경하면 AS 대시보드에서 통째로 사라진다
                # (2026-08-14 사고). 일괄 경로는 기본 제외하고 include_as 로만 명시 포함.
                blocked_as_orders.append({"order_id": int(order.id), "status": overlay})
                continue
            if completed_logistics_block(order, new_status) is not None:
                blocked_completed.append(int(order.id))
                continue
            from_stage = current_stage_for_order(order)
            if items_gate_blocks_locked(db, order, new_status):  # 잠근 최신 값 · 지금 단계로(E2-5)
                blocked_items_construction_open.append(int(order.id))
                continue
            punched: list[str] = []
            if is_erp_order_record(order) and requires_privileged_override(from_stage, new_status):
                if override is None:
                    blocked_override_required.append(int(order.id))
                    continue
                punched.append("OVERRIDE_BLOCK")
            if is_erp_order_record(order) and requires_dedicated_command(from_stage, new_status):
                if override is None:
                    blocked_command_required.append(int(order.id))
                    continue
                punched.append("COMMAND_REQUIRED")
            if production_complete_move_block(order, from_stage, new_status,
                                              marks=bulk_marks.get(order.id)) is not None:
                if override is None:
                    blocked_steps_incomplete.append(int(order.id))
                    continue
                punched.append(GATE_STEPS_INCOMPLETE)

            # 단건 라우트와 같은 술어 — 메인 파이프라인 주문의 COMPLETED 직접 저장만 걸린다.
            if rejects_completed_field_write(order, new_status):
                if override is None:
                    blocked_use_cs_complete.append(int(order.id))
                    continue
                # 뚫어서 완료할 때도 완료는 CS 완료 서비스 한 길만 쓴다(C4).
                # 한 건이라도 실패하면 **전체 롤백**이다(확장 목표 일괄과 같은 모양) —
                # 전이 실패는 세션 전체를 이미 되감으므로, 여기서 continue 하면 앞 건의
                # 변경이 사라진 채 updated 만 올라가 실제 커밋 건수와 어긋난다.
                punched.append("USE_CS_COMPLETE")
                failed = complete_order_as_cs(
                    db, order, actor_user=user, actor_user_id=user_id,
                    body={"order_id": order.id, "status": new_status},
                    idempotency_key=None, override=override, punched=punched,
                )
                if failed is not None:
                    db.rollback()
                    return failed
                record_admin_override_event(
                    db, order, override=override, gates=punched,
                    route="orders.bulk_update_order_status", axis="MAIN",
                    from_value=from_stage, to_value=new_status, bulk=True,
                )
                _bulk_audit(order, old_status, new_status, user_id)
                updated += 1
                continue

            # 본 단계 쓰기 앞에서 물류 표시를 닫는다(단건과 같은 규칙). 실패는 세션을 되감았다 — 전체 중단.
            err = close_logistics_or_error(db, order, new_status, actor_user_id=user_id)
            if err is not None:
                return jsonify(err[0]), err[1]
            if should_canonicalize_logistics_status(order, new_status):
                # 물류 값 → 정식 전환(일괄은 키를 나눠 쓰지 않는다 · 같은 값이면 아무것도 안 함).
                err = apply_canonical_logistics(
                    db, order, new_status, actor_user_id=user_id,
                    body={"order_id": order.id, "status": new_status}, idempotency_key=None,
                )
                if err is not None:
                    return jsonify(err[0]), err[1]
                _bulk_audit(order, old_status, new_status, user_id)
                updated += 1
                continue

            if should_canonicalize_main_status(order, new_status):
                # 순수 메인 파이프라인 전이 → canonical 엔진 경유(머리글에 열쇠가 있으면 묶음이
                # 그 열쇠를 함께 쓴다. scope_hash 는 주문마다 다르다).
                err = apply_canonical_main_stage(
                    db, order, normalize_main_stage(new_status),
                    actor_user_id=user_id,
                    body={"order_id": order.id, "status": new_status},
                    idempotency_key=_idempotency_key(request.headers.get("Idempotency-Key"), {}),
                )
                if err is not None:
                    return jsonify(err[0]), err[1]
                if override is not None and punched:
                    record_admin_override_event(
                        db, order, override=override, gates=punched,
                        route="orders.bulk_update_order_status", axis="MAIN",
                        from_value=from_stage, to_value=new_status, bulk=True,
                    )
                _bulk_audit(order, old_status, new_status, user_id)
                updated += 1
                continue

            # 열린 AS 는 본 흐름 목표 쓰기를 이긴다(단건과 같은 규칙) — 단계만 옮긴다.
            as_kept = open_as_outranks_main_status_write(order, new_status)
            if as_kept:
                as_overlay_kept.append(int(order.id))
            else:
                setattr(order, "status", new_status)
            if new_status == "AS_RECEIVED" and not getattr(order, "as_received_date", None):
                setattr(order, "as_received_date", get_today_kst_func().strftime("%Y-%m-%d"))

            # 기존 동작 보존: ERP 주문의 dict 아닌 truthy sd 는 집계/로그 제외(continue).
            structured_data = getattr(order, "structured_data", None)
            if is_erp_order_record(order) and structured_data and not isinstance(structured_data, dict):
                continue
            _sync_erp_stage(order, new_status, user_id, db, bulk=True)

            if override is not None and punched:
                record_admin_override_event(
                    db, order, override=override, gates=punched,
                    route="orders.bulk_update_order_status", axis="MAIN",
                    from_value=from_stage, to_value=new_status, bulk=True,
                )
            _bulk_audit(order, old_status, as_kept or new_status, user_id)
            updated += 1

        db.commit()
        success = updated > 0 or not (
            blocked_override_required or blocked_as_orders or blocked_command_required
            or blocked_unpromoted_draft or blocked_steps_incomplete
            or blocked_items_construction_open or blocked_completed
        )
        message = None
        if blocked_override_required and updated == 0:
            success = False
            message = OVERRIDE_BLOCK_MESSAGE
        elif blocked_override_required:
            message = (
                f"{len(blocked_override_required)}건은 역행/건너뛰기로 차단됨. "
                "「단계 강제 변경」을 사용하세요."
            )
        if blocked_as_orders:
            as_note = f"AS 상태 {len(blocked_as_orders)}건 제외 — " + AS_OVERLAY_BLOCK_MESSAGE
            message = f"{message} {as_note}" if message else as_note
        if blocked_use_cs_complete:
            cs_note = (
                f"{len(blocked_use_cs_complete)}건은 완료 경로가 달라 제외 — "
                "주문의 [완료] 버튼(CS 완료)으로 처리하세요."
            )
            message = f"{message} {cs_note}" if message else cs_note
        if blocked_command_required:
            cmd_note = (
                f"{len(blocked_command_required)}건은 전용 버튼으로만 넘길 수 있어 바꾸지 않았습니다."
            )
            message = f"{message} {cmd_note}" if message else cmd_note
        if blocked_steps_incomplete:
            steps_note = (
                f"{len(blocked_steps_incomplete)}건은 검수까지 끝나지 않아 바꾸지 않았습니다"
                " — 공정(재단 · 조립 · 검수)을 먼저 체크해 주세요."
            )
            message = f"{message} {steps_note}" if message else steps_note
        if blocked_unpromoted_draft:
            draft_note = (
                f"{len(blocked_unpromoted_draft)}건은 아직 저장하지 않은 초안이라 바꾸지 않았습니다."
            )
            message = f"{message} {draft_note}" if message else draft_note
        if blocked_items_construction_open:
            items_note = (
                f"{len(blocked_items_construction_open)}건은 남은 제품 시공이 있어 바꾸지 않았습니다."
            )
            message = f"{message} {items_note}" if message else items_note
        if blocked_completed:
            done_note = f"{len(blocked_completed)}건은 이미 완료된 주문이라 바꾸지 않았습니다."
            message = f"{message} {done_note}" if message else done_note
        if as_overlay_kept:
            kept_note = f"AS 접수 중인 {len(as_overlay_kept)}건은 단계만 바꿨습니다. AS 표시는 그대로 남습니다."
            message = f"{message} {kept_note}" if message else kept_note
        payload: dict[str, Any] = {
            "success": success,
            "updated": updated,
            "new_status": new_status,
            "status_display": STATUS.get(new_status, new_status),
            "blocked_override_required": blocked_override_required,
            "blocked_as_orders": blocked_as_orders,
            "blocked_use_cs_complete": blocked_use_cs_complete,
            "blocked_command_required": blocked_command_required,
            "blocked_unpromoted_draft": blocked_unpromoted_draft,
            "blocked_steps_incomplete": blocked_steps_incomplete,
            "blocked_items_construction_open": blocked_items_construction_open,
            "blocked_completed": blocked_completed,
            "as_overlay_kept": as_overlay_kept,
        }
        if message:
            payload["message"] = message
        status_code = 200 if success else 403
        if (not success and (blocked_command_required or blocked_unpromoted_draft or blocked_steps_incomplete
                             or blocked_items_construction_open or blocked_completed)
                and not blocked_override_required):
            status_code = 409  # 경로 충돌 · 업무 전제지 권한 문제가 아니다(전용 버튼·승격 전 초안·검수 전·남은 제품)
        return jsonify(payload), status_code
    except Exception as exc:
        db = get_db()
        if db:
            db.rollback()
        current_app.logger.error(f"bulk_update_order_status 실패: {str(exc)}")
        return (
            jsonify({"success": False, "message": f"오류 발생: {str(exc)}"}),
            500,
        )
