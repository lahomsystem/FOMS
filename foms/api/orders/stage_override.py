"""의도적 워크플로 단계 강제 변경 API (역행·건너뛰기).

STATE-FORM-01: 명시적 단계 override 는 REV-00 :func:`execute_order_mutation` 을 경유해
If-Match(mutation_version) 낙관 잠금 · ``FOR UPDATE`` 직렬화 · version bump · idempotency
receipt 를 한 transaction 에 원자화한다(stale tab 방어). 실제 단계 write·``STAGE_OVERRIDE``
audit 이벤트는 :func:`apply_stage_override` 가 lock 아래에서 수행한다(폼 저장과 분리).

ADMIN-OVERRIDE-01: 목표가 AS 3종·``DELETED``·``COMPLETED`` 면 이 라우트는 배선만 하고
:mod:`foms.api.orders.stage_override_admin` 이 각 축 서비스를 태운다 — 그 서비스들이
자기 mutation 을 소유하므로 ``execute_order_mutation`` 으로 겹쳐 감싸지 않는다.
권한 축(``admin_override``, ADMIN 전용)은 업무 게이트보다 **먼저** 판정한다.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, List, Mapping, Optional

from flask import current_app, jsonify, request, session
from sqlalchemy.orm import Session

from db import get_db
from foms.services.orders.revision import (
    MAX_RESOURCES,
    RevisionError,
    execute_order_mutation,
)
from foms.services.audit_message_display import describe_field_change
from foms.services.error_logging import words_for_screen
from foms.services.order_hold.ask import all_held_body, set_aside
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.services.orders.drawing_fix_marks import release_on_stage_exit  # 생산 밖이면 [수정 시작] 표시도 같은 쓰기에서 지움(서비스는 import 가 돌아 잠금 콜백에서)
from foms.api.orders.stage_override_admin import (
    extended_bulk_response,
    extended_single_response,
    parse_bulk_ids,
    parse_if_match,
)
from foms.api.orders.stage_override_targets import (
    BAD_TARGET_MESSAGE,
    KIND_MAIN,
    classify_override_target,
    split_override_targets,
)
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    resolve_admin_override,
)
from foms.services.orders.items_construction_gate import (
    ItemsConstructionOpen, items_gate_blocks, items_open_bulk_body, items_open_response, order_stage,
)
from foms.services.orders.logistics_overlay import close_logistics_before_main
from foms.services.orders.stage_override import (
    AS_OVERLAY_BLOCK_MESSAGE,
    OVERRIDE_ALLOWED_ROLES,
    apply_stage_override,
)
from foms.web.auth import log_access
from models import Order, User

#: override mutation 의 receipt idempotency scope 문자열(POLICY_REGISTRY 무관 — REV-00 receipt
#: scope 구성요소일 뿐; auth 게이트는 아래 role 검사가 담당).
STAGE_OVERRIDE_POLICY_ID = "STAGE_OVERRIDE"
_NOT_CHANGED = "단계를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요."


def stage_override_response(order_id: int):
    """POST /api/orders/<id>/workflow/stage-override 핸들러."""
    db = get_db()
    try:
        user_id = session.get("user_id")
        user = db.query(User).filter(User.id == user_id).first() if user_id else None
        if not user:
            return jsonify({"success": False, "error": "로그인이 필요합니다."}), 401
        role = str(getattr(user, "role", "") or "").strip().upper()
        if role not in OVERRIDE_ALLOWED_ROLES:
            return _json_error("단계 강제 변경은 ADMIN/MANAGER만 가능합니다.", 403)

        data = request.get_json(silent=True) or {}
        if data.get("confirm") is not True:
            return _json_error("confirm: true 가 필요합니다.", 400)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 정확한 오답(403)을 받는다.
        err = admin_override_error(user, data)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code", ""),
                route="orders.stage_override", user=user,
            )
            return err
        override = resolve_admin_override(user, data)

        to_stage = str(data.get("to_stage") or "")
        reason = str(data.get("reason") or "")

        # optional If-Match(mutation_version) 낙관 잠금 — 형식 오류는 삼키지 않고 400.
        expected_version, if_match_ok = parse_if_match(request.headers.get("If-Match"))
        if not if_match_ok:
            return jsonify({"success": False, "error": "If-Match 형식이 올바르지 않습니다."}), 400
        expected_versions: Optional[Mapping[int, int]] = (
            {order_id: expected_version} if expected_version is not None else None
        )

        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404
        if order.deleted_at is not None or str(order.status or "") == "DELETED":
            # 삭제된 주문은 강제 변경으로도 되살아나지 않는다(휴지통에서 조용히 사라진다).
            return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404
        if is_unpromoted_draft(order):
            # 승격 전 초안은 어느 목표로도 못 바꾼다(관리자 뚫기 포함) — 저장(승격)이 먼저다.
            return jsonify(draft_not_promoted_body(order_id)), 409

        # AS·삭제·완료 목표는 각자 mutation 을 소유한 서비스가 처리한다(중첩 금지).
        to_code, kind = classify_override_target(to_stage)
        if kind is None:
            return jsonify({"success": False, "error": BAD_TARGET_MESSAGE}), 400
        if kind != KIND_MAIN or to_code == "COMPLETED":
            return extended_single_response(
                db, order, kind=kind, to_code=to_code, override=override,
                expected_version=expected_version, data=data, user=user, user_id=user_id,
                audit_sink=log_access,
            )

        scope_hash = hashlib.sha256(
            f"{STAGE_OVERRIDE_POLICY_ID}:{order_id}".encode("utf-8")
        ).hexdigest()
        request_hash = hashlib.sha256(
            json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
        captured: dict[str, Any] = {}

        def _mutate(sess: Session, orders: List[Order]) -> Mapping[int, List[str]]:
            """FOR UPDATE 락 아래(REV-00 세션 · 잠긴 단건)에서 단계 override 를 적용하고 order_id → 무효화할 cache family 를 돌려준다."""
            o = orders[0]
            # 물류 표시를 먼저 정식 전환으로 닫는다 — 남기면 다음 계산에서 '설치예정'이 되살아난다(2026-12-21).
            close_logistics_before_main(sess, o, to_stage, actor_id=user_id)
            payload = apply_stage_override(
                order=o,
                to_stage=to_stage,
                reason=reason,
                user_id=user_id,
                db=sess,
                # 남은 제품 문지기(2단계 N4) — 화면이 확인을 받고 다시 보낼 때만 켠다.
                close_remaining_items=data.get("close_remaining_items") is True,
                user_name=str(getattr(user, "name", "") or ""),
            )
            release_on_stage_exit(sess, o.id, o.structured_data, from_stage=payload.get("from"), to_stage=payload.get("to"), user_id=user_id, by_name=str(getattr(user, "name", "") or "") or None)
            captured["payload"] = payload
            captured["status"] = o.status
            captured["order"] = o
            return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}

        try:
            outcome = execute_order_mutation(
                db,
                actor_user_id=user_id,
                policy_id=STAGE_OVERRIDE_POLICY_ID,
                order_ids=[order_id],
                expected_versions=expected_versions,
                scope_hash=scope_hash,
                request_hash=request_hash,
                mutation=_mutate,
            )
            _audit_stage_override_status(
                [{"order_id": order_id, "order": captured.get("order"), **captured["payload"]}],
                user_id,
            )
            db.commit()
        except ItemsConstructionOpen as exc:
            db.rollback()
            return items_open_response(exc)
        except ValueError as exc:
            # apply_stage_override 검증 실패(무효 전이/빈 사유/동일 단계)는 400.
            db.rollback()
            return jsonify({"success": False, "error": words_for_screen(exc, _NOT_CHANGED, "stage_override")}), 400
        except RevisionError as rev:
            # stale tab(If-Match 불일치) → 409, 미존재 → 404 등.
            db.rollback()
            return (
                jsonify({"success": False, "error": str(rev), "code": rev.error_code}),
                rev.status_code,
            )

        payload = captured["payload"]
        resources = outcome.body.get("resources") or [{}]
        # 열린 AS 는 단계만 옮기고 order.status 의 AS 표시를 그대로 둔다(잘못 접수한 AS 는 [AS 접수 취소]로 지운다).
        # 사용자가 "AS 표시가 지워졌다"고 여기지 않게 그 사실을 문장 · 응답으로 남긴다.
        overlay_kept = str(payload.get("as_overlay_kept") or "").strip()
        log_access(
            f"주문 #{order_id} 단계 강제 변경({payload['mode']}): "
            f"{payload['from']} → {payload['to']} ({payload['reason']})"
            + (f" · AS 표시 유지({overlay_kept})" if overlay_kept else ""),
            user_id,
        )
        resp = jsonify(
            {
                "success": True,
                "data": {
                    "order_id": order_id,
                    "from": payload["from"],
                    "to": payload["to"],
                    "mode": payload["mode"],
                    "reason": payload["reason"],
                    "status": captured["status"],
                    "mutation_version": resources[0].get("resulting_version"),
                    "mutation_receipt": outcome.read_receipt_id,
                    "as_overlay_kept": overlay_kept or None,
                },
            }
        )
        for header, value in outcome.headers.items():
            resp.headers[header] = value
        return resp
    except Exception as exc:
        db.rollback()
        current_app.logger.error("stage_override 실패: %s", exc, exc_info=True)
        return (
            jsonify({"success": False, "error": _NOT_CHANGED}),
            500,
        )


def _json_error(message: str, status: int):
    """표준 실패 JSON을 반환한다."""
    return jsonify({"success": False, "error": message}), status


def _override_user(db) -> tuple[Optional[User], Optional[tuple]]:
    """ADMIN/MANAGER 액터를 확인한다. 실패 시 (None, response)."""
    user_id = session.get("user_id")
    user = db.query(User).filter(User.id == user_id).first() if user_id else None
    if not user:
        return None, _json_error("로그인이 필요합니다.", 401)
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role not in OVERRIDE_ALLOWED_ROLES:
        return None, _json_error("단계 강제 변경은 ADMIN/MANAGER만 가능합니다.", 403)
    return user, None


def _parse_override_payload(data: Mapping[str, Any]) -> tuple[str, str, Optional[tuple]]:
    """confirm/to_stage/reason 을 파싱한다. 실패 시 세 번째가 response."""
    if data.get("confirm") is not True:
        return "", "", _json_error("confirm: true 가 필요합니다.", 400)
    return str(data.get("to_stage") or ""), str(data.get("reason") or ""), None


def _audit_stage_override_status(results: list[dict[str, Any]], user_id: Any) -> None:
    """단계 강제 변경으로 바뀐 status 를 SQL 조회 가능한 감사행으로 남긴다.

    ``STAGE_OVERRIDE`` 이벤트만으로는 ``payload.from`` 이 workflow.stage 라 실제 status
    이전값이 남지 않았다(2026-08-14 사고에서 복구 근거가 부족했던 지점). 호출부의
    ``db.commit()`` 에 함께 실린다(``auto_commit=False``).

    Args:
        results: :func:`apply_stage_override` payload + ``order_id``/``order`` 목록.
        user_id: 행위자 user id.
    """
    for item in results:
        order = item.get("order")
        before = str(item.get("from_status") or "")
        after = str(getattr(order, "status", "") or item.get("to") or "")
        context = order_audit_context(order) if order is not None else {}
        detail = {
            "field": "status", "before": before, "after": after,
            "stage_override": True, "mode": item.get("mode"),
            "reason": item.get("reason"), **context,
        }
        if item.get("as_overlay_kept"):
            detail["as_overlay_kept"] = item["as_overlay_kept"]
        log_access(
            describe_field_change(
                order_id=item["order_id"], field="status", before=before, after=after,
                has_before=True, **context,
            ) + " (단계 강제 변경)",
            user_id,
            auto_commit=False,
            action="ORDER_STATUS_CHANGED", target_type="order",
            target_id=int(item["order_id"]), detail=detail,
        )


def _apply_locked_overrides(
    sess: Session,
    orders: List[Order],
    *,
    to_stage: str,
    reason: str,
    user_id: int,
    captured: dict[str, Any],
    close_items: bool = False,
    user_name: str = "",
) -> Mapping[int, List[str]]:
    """FOR UPDATE 락 아래 주문마다 apply_stage_override 를 적용한다(한 건이라도 막히면 전체 되감기)."""
    families: dict[int, list[str]] = {}
    results: list[dict[str, Any]] = []
    for order in orders:
        close_logistics_before_main(sess, order, to_stage, actor_id=user_id)  # 단건과 같은 규칙(2026-12-21)
        payload = apply_stage_override(
            order=order, to_stage=to_stage, reason=reason, user_id=user_id, db=sess,
            close_remaining_items=close_items, user_name=user_name,
        )
        release_on_stage_exit(sess, order.id, order.structured_data, from_stage=payload.get("from"), to_stage=payload.get("to"), user_id=user_id, by_name=user_name or None)
        results.append({"order_id": int(order.id), "order": order, **payload})
        families[int(order.id)] = [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]
    captured["results"] = results
    return families


def _execute_bulk_override(
    db,
    *,
    user_id: int,
    change_ids: list[int],
    to_stage: str,
    reason: str,
    data: Mapping[str, Any],
    captured: dict[str, Any],
    user_name: str = "",
):
    """잠금 아래 일괄 apply_stage_override. 성공 시 outcome, 실패 시 (None, response)."""
    scope_key = f"{STAGE_OVERRIDE_POLICY_ID}:bulk:{','.join(str(i) for i in sorted(change_ids))}"
    scope_hash = hashlib.sha256(scope_key.encode("utf-8")).hexdigest()
    request_hash = hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()
    try:
        outcome = execute_order_mutation(
            db,
            actor_user_id=user_id,
            policy_id=STAGE_OVERRIDE_POLICY_ID,
            order_ids=change_ids,
            scope_hash=scope_hash,
            request_hash=request_hash,
            mutation=lambda sess, orders: _apply_locked_overrides(
                sess, orders, to_stage=to_stage, reason=reason,
                user_id=user_id, captured=captured,
                close_items=data.get("close_remaining_items") is True, user_name=user_name,
            ),
        )
        _audit_stage_override_status(captured.get("results") or [], user_id)
        db.commit()
    except ItemsConstructionOpen as exc:
        db.rollback()
        return None, items_open_response(exc, bulk=True)
    except ValueError as exc:
        db.rollback()
        return None, _json_error(words_for_screen(exc, _NOT_CHANGED, "stage_override"), 400)
    except RevisionError as rev:
        db.rollback()
        return None, (
            jsonify({"success": False, "error": str(rev), "code": rev.error_code}),
            rev.status_code,
        )
    return outcome, None


def _bulk_override_success(
    outcome, results: list[dict[str, Any]], skipped_same: list[int], not_found: list[int],
    reason: str, user_id: int, skipped_as: list[dict[str, Any]] | None = None,
    skipped_draft: list[int] | None = None, blocked_hold: list[dict[str, Any]] | None = None,
):
    """일괄 강제 변경 성공 JSON + no-store 헤더."""
    to_code = results[0]["to"] if results else ""
    skipped_as = skipped_as or []
    log_access(
        f"주문 {len(results)}건 단계 강제 변경: → {to_code} ({str(reason or '').strip()})"
        + (f" · AS 상태 {len(skipped_as)}건 제외" if skipped_as else ""),
        user_id,
    )
    body: dict[str, Any] = {
        "updated": len(results),
        "to": to_code,
        "reason": str(reason or "").strip(),
        # order ORM 은 응답에 싣지 않는다(감사용 내부 참조).
        "results": [{k: v for k, v in item.items() if k != "order"} for item in results],
        "skipped_same": skipped_same,
        "skipped_as": skipped_as,
        "skipped_draft": list(skipped_draft or []),
        "not_found": not_found,
        "mutation_receipt": outcome.read_receipt_id,
    }
    if skipped_as:
        body["warning"] = AS_OVERLAY_BLOCK_MESSAGE
    if blocked_hold:
        body["blocked_hold"] = blocked_hold
    resp = jsonify({"success": True, "data": body})
    for header, value in outcome.headers.items():
        resp.headers[header] = value
    return resp


def bulk_stage_override_response():
    """POST /api/orders/workflow/stage-override/bulk 핸들러."""
    db = get_db()
    user, auth_err = _override_user(db)
    if auth_err is not None:
        return auth_err
    data = request.get_json(silent=True) or {}
    to_stage, reason, payload_err = _parse_override_payload(data)
    if payload_err is not None:
        return payload_err
    err = admin_override_error(user, data)
    if err is not None:
        log_admin_override_denied(
            db, order_id=None, gate=err[0].get_json().get("code", ""),
            route="orders.bulk_stage_override", user=user,
        )
        return err
    override = resolve_admin_override(user, data)
    to_code, kind = classify_override_target(to_stage)
    if kind is None:
        return _json_error(BAD_TARGET_MESSAGE, 400)
    order_ids = parse_bulk_ids(data.get("order_ids"))
    if not order_ids:
        return _json_error("order_ids(배열)가 필요합니다.", 400)
    if len(order_ids) > MAX_RESOURCES:
        return _json_error(f"한 번에 {MAX_RESOURCES}건까지 변경할 수 있습니다.", 400)
    found = db.query(Order).filter(Order.id.in_(order_ids)).all()  # perf-ok: request bulk id batch
    # 삭제된 주문은 대상에서 제외해 not_found 로 흘린다(강제 변경으로 되살아나면 안 된다).
    found_map = {
        int(order.id): order
        for order in found
        if order.deleted_at is None and str(order.status or "") != "DELETED"
    }
    not_found = [oid for oid in order_ids if oid not in found_map]
    # 승격 전 초안은 일괄에서 빼고 번호만 알린다(일괄 전체를 깨지 않는다, draft_guard).
    skipped_draft = [
        oid for oid in order_ids if oid in found_map and is_unpromoted_draft(found_map[oid])
    ]
    ordered = [found_map[oid] for oid in order_ids if oid in found_map and oid not in skipped_draft]
    change, skipped_same, skipped_as = split_override_targets(
        ordered, to_code, kind, include_as=data.get("include_as") is True,
    )
    change, blocked_hold = set_aside(change, to_code, user)
    if not change:
        if blocked_hold:
            return jsonify(all_held_body(blocked_hold)), 409
        if skipped_as:
            return _json_error(AS_OVERLAY_BLOCK_MESSAGE, 400)
        if skipped_same and not not_found:
            return _json_error("현재와 동일한 단계로는 변경할 수 없습니다.", 400)
        if skipped_draft:
            return jsonify(draft_not_promoted_body(skipped_draft[0])), 409
        return _json_error("주문을 찾을 수 없습니다.", 404)
    user_id = int(user.id)
    # 남은 제품 문지기(2단계 N4 · 검수 E2-2): 묶음 전체를 먼저 훑어 막힌 주문을 **모두** 알린다 — 화면이
    # 그 목록을 보여 주고 동의를 받아야 close_remaining_items 로 다시 보낸다(첫 건만 알리면 나머지는 모른 채 찍힌다).
    if data.get("close_remaining_items") is not True:
        items_open = [o for o in change if items_gate_blocks(o.structured_data, to_code, current=order_stage(o))]
        if items_open:
            return jsonify(items_open_bulk_body(items_open)), 409
    if kind != KIND_MAIN or to_code == "COMPLETED":
        return extended_bulk_response(
            db, change, kind=kind, to_code=to_code, override=override, data=data,
            user=user, user_id=user_id, skipped_same=skipped_same,
            skipped_as=skipped_as, not_found=not_found, audit_sink=log_access,
            skipped_draft=skipped_draft, blocked_hold=blocked_hold,
        )
    captured: dict[str, Any] = {"results": []}
    outcome, mut_err = _execute_bulk_override(
        db,
        user_id=user_id,
        change_ids=[int(order.id) for order in change],
        to_stage=to_stage,
        reason=reason,
        data=data,
        captured=captured,
        user_name=str(getattr(user, "name", "") or ""),
    )
    if mut_err is not None:
        return mut_err
    return _bulk_override_success(
        outcome, captured["results"], skipped_same, not_found, reason, user_id,
        skipped_as=skipped_as, skipped_draft=skipped_draft, blocked_hold=blocked_hold,
    )


__all__ = [
    "STAGE_OVERRIDE_POLICY_ID",
    "bulk_stage_override_response",
    "stage_override_response",
]
