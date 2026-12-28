"""확정 뒤 품목 하나 취소 (DRAWING-PARTIAL-CONFIRM 6단계, 설계서 2026-10-12 §10).

``POST /api/orders/<id>/items/<uid>/cancel`` ``{reason, note}`` — 도면 확정 뒤에만.
품목은 지우지 않고 ``items[].cancel`` 을 붙이고, 그 품목에만 묶인 최종 도면은
``drawing_excluded_files`` 로 옮긴다. REV-00 :func:`execute_order_mutation` 한 transaction
(ITEM_CANCEL 정책 + If-Match + version bump + idempotency + OrderEvent). 빠진 장의 열린 생산 작업 기록은 같은 tx 에서
'작업 멈춤'으로 닫는다(사장님 2026-12-02 답 230 ① — ``foms/services/production/item_cancel_stop.py``). 보안 기록(``security_logs``)
한 줄도 같은 tx 에 싣는다(답 244 (가) — 막히면 쓰기와 함께 되감겨 줄이 없다).
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging

from flask import Blueprint, g, jsonify, request
from sqlalchemy.orm.attributes import flag_modified

from db import get_db
# 감사 = log_access(대신 로그인 표지 · detail 정규화 · 감사 행만 되감는 savepoint). api → web 새 import 는 레이어 래칫이 막으므로
# 같은 패키지의 [수정 시작] · [수정 취소] API(erp_orders_drawing_fix.py)처럼 전달 API 모듈에서 가져온다.
from foms.api.drawing.erp_orders_drawing import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.notifications.realtime_notifications import emit_production_drawing_changed
from foms.services.orders.drawing_transfer import is_drawing_hotfix_stage
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.production_change import (
    apply_production_change_alert,
    finalize_production_change_alert,
)
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_confirm_partial import (
    CANCEL_SOURCE_AFTER_CONFIRM,
    PartialConfirmError,
    apply_partial_confirm,
    cancel_event_payload,
    plan_after_confirm_cancel,
)
from foms.services.orders.drawing_confirm_partial_view import _REASON_LABELS
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.revision import RevisionError, execute_order_mutation
from foms.services.production.item_cancel_stop import stop_excluded_sheets
from foms.services.production.item_cancel_tag import ITEM_CANCEL_EVENT
from foms.services.production.part_steps_sync import TRIGGER_ITEM_CANCEL, sync_steps_in_drawing_write
from foms.services.shipment.item_workers import normalize_item_workers
from models import Order, OrderEvent

logger = logging.getLogger(__name__)

# CS·SALES·DRAWING(설계서 2026-11-11-item-cancel-drawing-team) — 도면 작업실 버튼(can_cancel_items)과 같은 정책.
ITEM_CANCEL_POLICY_ID = "ITEM_CANCEL"

erp_orders_item_cancel_bp = Blueprint('erp_orders_item_cancel', __name__, url_prefix='/api/orders')


def _cancelled_item_names(sd: dict, at_iso: str) -> list[str]:
    """방금(at_iso) 취소 표시가 붙은 품목 이름 — 알림 본문용(F-13)."""
    names: list[str] = []
    for it in (sd.get("items") or []) if isinstance(sd, dict) else []:
        cancel = it.get("cancel") if isinstance(it, dict) else None
        if isinstance(cancel, dict) and str(cancel.get("at") or "") == at_iso:
            names.append(str(it.get("product_name") or it.get("name") or "품목").strip())
    return names


def _audit(sess, order: Order, user, payload: dict, note: str) -> None:
    """보안 기록 한 줄(사장님 2026-12-02 답 244 (가)) — 취소 쓰기와 같은 tx(호출자 세션을 넘겨 ``get_db()`` 를 새로 붙이지 않는다).

    글 = "주문 #번호 (고객명) — 확정 뒤 제품 취소: 품목 · 사유". 고객명까지만(``order_audit_context`` — 연락처 · 주소는 안 넣는다).
    detail = 주문 기록 사건 payload(취소 품목 · 빠진 도면) + 그 표기.
    """
    context = order_audit_context(order)
    log_access(describe_order_action(order_id=order.id, action=ITEM_CANCEL_EVENT, note=note, **context), user.id,
               auto_commit=False, action=ITEM_CANCEL_EVENT, target_type="order", target_id=int(order.id),
               detail={**payload, **context}, db=sess)


def _hashes(order_id: int, uid: str, reason: str, note: str) -> tuple[str, str]:
    scope = hashlib.sha256(f"ITEM_CANCEL:{order_id}:{uid}".encode()).hexdigest()
    body = json.dumps({"uid": uid, "reason": reason, "note": note}, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()


@erp_orders_item_cancel_bp.route('/<int:order_id>/items/<uid>/cancel', methods=['POST'])
def api_order_item_cancel_after_confirm(order_id: int, uid: str):
    """확정 뒤 품목 하나를 취소한다. 실패하면 아무것도 바꾸지 않는다."""
    # 사용자는 before_request(_set_current_user)가 읽어 둔 값 — 로그인 안 했으면 정책이 막는다.
    user = getattr(g, "current_user", None)
    if user is None:
        return jsonify({"success": False, "data": None, "error": "로그인이 필요해요."}), 401
    decision = evaluate_policy(POLICY_REGISTRY[ITEM_CANCEL_POLICY_ID], user)
    if not decision.allowed:
        return jsonify({"success": False, "data": None, "error": decision.reason, "code": decision.code}), decision.status

    payload = request.get_json(silent=True) or {}
    reason = str(payload.get("reason") or "").strip()
    note = str(payload.get("note") or "").strip()[:200]
    exclude_keys = payload.get("exclude_drawing_keys")  # None = 연결된 도면만 자동 제외
    if_match = (request.headers.get("If-Match") or "").strip().strip('"')
    expected = {order_id: int(if_match)} if if_match.isdigit() else None
    idem = (request.headers.get("Idempotency-Key") or "").strip() or None
    scope_hash, request_hash = _hashes(order_id, uid, reason, f"{note}|{json.dumps(exclude_keys, ensure_ascii=False)}")
    captured: dict = {}

    def _mutate(sess, locked):
        order = locked[0]
        sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
        plan = plan_after_confirm_cancel(sd, uid, reason, note, exclude_keys)
        at_iso = now_utc_naive().isoformat()
        summary = apply_partial_confirm(sd, plan, actor_user_id=user.id, at_iso=at_iso,
                                        source=CANCEL_SOURCE_AFTER_CONFIRM)
        # 품목마다 시공자를 나눈 주문이면 같은 저장 안에서 품목 칸을 맞춘다 — 취소 품목 이름이 합친 목록에서 빠진다
        # (제품별 시공자 §5.4). 품목 칸이 없는 주문은 아무것도 안 한다.
        normalize_item_workers(sd)
        # 남은 확정 도면으로 파트 공정 칸을 같은 사본에서 맞춘다(생산·시공 단계만, 설계서 §15.5 ②).
        sync_steps_in_drawing_write(sess, order, sd, actor_user_id=user.id, trigger=TRIGGER_ITEM_CANCEL)
        # 확정 도면에서 빠진 장의 열린 '작업 중' 기록은 같은 tx 에서 '작업 멈춤'으로 닫는다(사장님 2026-12-02 답 230 ①).
        dropped = [e["key"] for e in summary.get("excluded_drawings") or [] if e.get("key")]
        stopped = stop_excluded_sheets(sess, order, dropped, user)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        event_payload = cancel_event_payload(plan, summary)
        sess.add(OrderEvent(order_id=order.id, event_type=ITEM_CANCEL_EVENT, payload=event_payload, created_by_user_id=user.id))
        captured["summary"] = summary
        # 사유는 도면 작업실 화면과 같은 한글 표(고객 변심 · 기타 — 사장님 2026-12-02 답 217 ②, 옛 'customer_change'). 메모 글은 안 싣는다.
        names = _cancelled_item_names(sd, at_iso) or [f"{len(plan.cancels)}개"]
        word = _REASON_LABELS.get(reason, "")
        _audit(sess, order, user, event_payload, ", ".join(names) + (f" · {word}" if word else ""))
        # 생산 변경 알림(F-13, 설계서 §7 · 2026-11-09): 생산 단계면 CS·영업·생산 팀마다 row 1 + 폰 push.
        # merge=False — 60초 합치기가 같은 라벨 row 의 본문을 덧써 품목 2개 중 첫 이름이 사라지고 폰도 안 간다.
        detail = ", ".join(names) + " 취소" + (f" · {word}" if word else "")
        try:
            captured["prod_notif"] = apply_production_change_alert(
                sess, order, "item_cancel", detail,
                actor_user_id=user.id, actor_name=(getattr(user, "name", None) or getattr(user, "username", "") or ""),
                merge=False,
                count=len(plan.cancels),
                # 현장 알람은 이번 취소로 확정 도면에서 빠지는 장을 작업하던 사람에게(답 217 ① — 설계서 2026-11-28 현장 알람 §4-9 의 3).
                # 그 몫은 위에서 이미 닫혀 커밋 뒤 알람이 읽을 때는 작업 중이 아니다 — 닫힌 사람을 같이 넘긴다(답 230 ①).
                floor_material={"drawing_keys": dropped, "stopped": stopped},
            )
        except Exception:  # noqa: BLE001 - 알림 실패가 취소를 막으면 안 된다
            logger.warning("[ITEM_CANCEL] production change alert failed", exc_info=True)
            captured["prod_notif"] = ([], False)
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    db = get_db()
    try:
        execute_order_mutation(
            db, actor_user_id=user.id, policy_id=ITEM_CANCEL_POLICY_ID, order_ids=[order_id],
            expected_versions=expected, idempotency_key=idem,
            scope_hash=scope_hash, request_hash=request_hash, mutation=_mutate,
        )
        db.commit()
    except PartialConfirmError as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc), "code": exc.code}), 400
    except RevisionError as rev:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(rev), "code": rev.error_code}), rev.status_code
    except Exception as exc:  # noqa: BLE001 - 롤백 후 500
        db.rollback()
        logger.exception("[ITEM_CANCEL] order %s: %s", order_id, exc)
        return jsonify({"success": False, "data": None, "error": "제품을 취소하지 못했어요."}), 500

    prod_notif, prod_notif_created = captured.get("prod_notif") or ([], False)
    try:
        finalize_production_change_alert(db, prod_notif, created_new=prod_notif_created)
    except Exception:  # noqa: BLE001 - push·배지 실패는 취소 결과와 무관
        logger.warning("[ITEM_CANCEL] production change alert finalize failed", exc_info=True)

    order = db.get(Order, order_id)
    if order is not None and (captured.get("summary") or {}).get("excluded_drawings") and is_drawing_hotfix_stage(order):
        emit_production_drawing_changed(order_id)  # 확정 도면에서 장이 빠졌다 — 열린 생산 판의 그 카드도 바로 빠진다
    if order is not None:
        invalidate_order_dashboard_families(
            order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION))
    return jsonify({"success": True, "data": captured.get("summary") or {}, "error": None})
