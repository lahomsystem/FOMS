"""AS 일정 추천 주소(보기 · 미리 셈 · 붙이기 · 떼기)."""

from __future__ import annotations

import time
from typing import Any, Callable

from flask import g, jsonify, render_template, request, session

from foms.areas.ship_recommend.service.as_link import ASRecommendationError
from foms.areas.ship_recommend.service.as_link_commit import (
    apply_as_recommendation_and_commit,
    cancel_or_detach_as_recommendation_and_commit,
)
from foms.areas.ship_recommend.service.targets import (
    compute_recommendation_payload,
    logger,
)
from foms.core.auth import get_user_by_id, login_required, role_required
from foms.core.db import get_db
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.erp_permissions import shipment_edit_required
from foms.services.orders.as_cycle_service import ASCycleError
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy


def _construction_team_forbidden() -> Any | None:
    user = getattr(g, "current_user", None)
    if user and getattr(user, "team", None) == "CONSTRUCTION":
        return jsonify(
            {"success": False, "message": "시공팀은 출고 데이터를 수정할 수 없습니다."}
        ), 403
    return None


def _requested_orders() -> tuple[list[int], str | None, Any | None]:
    """요청에서 출고 주문 번호와 기준일을 읽는다. 세 번째 값이 있으면 그 답으로 거절한다."""
    payload = request.get_json(silent=True) or {}
    raw_ids = payload.get("order_ids") or []
    selected_raw = payload.get("selected_date")
    selected_date = str(selected_raw).strip() if selected_raw is not None else ""
    if not isinstance(raw_ids, list) or not raw_ids:
        return [], None, (jsonify({"success": False, "message": "order_ids가 필요합니다."}), 400)
    try:
        order_ids = sorted({int(x) for x in raw_ids})
    except (TypeError, ValueError):
        return [], None, (jsonify({"success": False, "message": "order_ids 형식이 올바르지 않습니다."}), 400)
    return order_ids, selected_date or None, None


def _answer_recommendations(
    build_answer: Callable[[dict[str, Any]], dict[str, Any]], *, route_id: str, **options: Any
) -> Any:
    """보기와 미리 셈의 같은 앞뒤. 권한과 요청 값을 보고 추천을 셈해 답으로 바꾼다.

    ``build_answer`` 는 셈한 결과로 답의 칸을 만들고, ``options`` 는 셈하는 함수에 그대로 넘긴다.
    """
    blocked = _construction_team_forbidden()
    if blocked:
        return blocked
    order_ids, selected_date, refusal = _requested_orders()
    if refusal:
        return refusal

    db = get_db()
    started = time.perf_counter()
    body = compute_recommendation_payload(
        db=db, order_ids=order_ids, selected_date=selected_date, **options
    )
    serialize_started = time.perf_counter()
    response = jsonify(build_answer(body))
    _finish_asrec_response(
        response,
        route_id=route_id,
        started=started,
        serialize_started=serialize_started,
        order_count=len(order_ids),
        cache=body["cache"],
    )
    return response


def _recommendations_answer(body: dict[str, Any]) -> dict[str, Any]:
    """추천 보기의 답."""
    return {
        "success": True,
        "per_target_limit": 2,
        "duration_limit_min": 30,
        "partial": body["partial"],
        "warnings": body["warnings"],
        "cache": body["cache"],
        "targets": body["targets"],
    }


def _prewarm_answer(body: dict[str, Any]) -> dict[str, Any]:
    """미리 셈의 답. 추천은 싣지 않고 몇 줄을 셈했는지만 알린다."""
    return {
        "success": True,
        "warmed_targets": int(body.get("targets_len") or 0),
        **body["cache"],
        "prewarmed": True,
    }


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations():
    """출고 주문마다 가까운 AS 일정을 추천한다."""
    return _answer_recommendations(
        _recommendations_answer, route_id="shipment_asrec_batch", return_targets=True, render=render_template
    )


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations_prewarm():
    """추천을 미리 셈해 저장해 둔다."""
    return _answer_recommendations(
        _prewarm_answer, route_id="shipment_asrec_prewarm", return_targets=False, singleflight=True
    )


def _finish_asrec_response(
    response: Any,
    *,
    route_id: str,
    started: float,
    serialize_started: float,
    order_count: int,
    cache: dict[str, Any],
) -> None:
    """단계마다 걸린 시간을 답의 머리글에 싣고, 저장해 둔 추천을 얼마나 다시 썼는지 로그에 남긴다.

    느려진 까닭을 찾을 때만 쓰므로 실패해도 추천은 그대로 답한다. HTML 이 아니라 JSON 을 주는
    주소라서 ``render_ms`` 자리에는 JSON 으로 바꾸는 시간을 넣는다.
    """
    try:
        now = time.perf_counter()
        apply_ept_b7_render_headers(
            response, route_id=route_id, render_ms=(now - serialize_started) * 1000.0
        )
        logger.info(
            "[AS-REC] route=%s orders=%d total_ms=%.0f pool_hit=%s candidates=%s "
            "target_hits=%s target_misses=%s inflight_skips=%s route_hits=%s route_misses=%s",
            route_id,
            order_count,
            (now - started) * 1000.0,
            cache.get("candidate_pool_hit"),
            cache.get("candidate_count"),
            cache.get("target_hits"),
            cache.get("target_misses"),
            cache.get("target_inflight_skips"),
            cache.get("route_hits"),
            cache.get("route_misses"),
        )
    except Exception:  # noqa: BLE001 — 걸린 시간을 못 재도 답은 나가야 한다
        logger.debug("[AS-REC] timing header skipped", exc_info=True)


def _shipment_edit_decision() -> tuple[Any, Any]:
    """출고 배정을 고칠 수 있는 사람인지 본다. 주소의 권한 꾸밈이 꺼져 있어도 막힌다."""
    user = get_user_by_id(session.get("user_id"))
    return user, evaluate_policy(POLICY_REGISTRY["SHIPMENT_ASSIGN"], user)


def _policy_denied(decision: Any):
    """권한이 없다는 답(401 이나 403)."""
    return jsonify({
        "success": False, "data": None,
        "error": decision.reason, "message": decision.reason, "code": decision.code,
    }), decision.status


def _opt_int(value: Any) -> int | None:
    """정수로 바꾼다. 비었거나 숫자가 아니면 None 이다."""
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _answer_link_change(
    change: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]], *,
    done_message: str, failed_message: str, failed_log: str,
) -> Any:
    """붙이기와 떼기의 같은 앞뒤. 권한과 요청 값을 본 뒤 ``change`` 를 부르고 결과를 답으로 바꾼다.

    ``change`` 는 두 쪽에 똑같이 넘길 값과 요청 본문을 받는다. 결과에 ``message`` 가 있으면
    ``done_message`` 대신 그 글이 나간다. 뜻밖의 실패면 ``failed_message`` 를 보이고 까닭은 기록에만 남긴다.
    """
    blocked = _construction_team_forbidden()
    if blocked:
        return blocked
    _, decision = _shipment_edit_decision()
    if not decision.allowed:
        return _policy_denied(decision)
    data = request.get_json(silent=True) or {}
    try:
        shipment_order_id = int(data.get("shipment_order_id"))
        as_order_id = int(data.get("as_order_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "요청 본문이 올바르지 않습니다."}), 400

    db = get_db()
    try:
        result = change(
            {
                "session": db, "shipment_order_id": shipment_order_id, "as_order_id": as_order_id,
                "actor_user_id": session.get("user_id"), "cycle_id": data.get("cycle_id") or None,
                "shipment_version": _opt_int(data.get("shipment_version")),
                "as_version": _opt_int(data.get("as_version")),
            },
            data,
        )
    except (ASRecommendationError, ASCycleError) as err:
        return jsonify({"success": False, "message": str(err)}), getattr(err, "status_code", 409)
    except Exception as exc:  # noqa: BLE001 — 뜻밖의 실패도 화면이 읽을 수 있는 답으로 바꾼다
        logger.exception(failed_log, exc)
        return jsonify({"success": False, "message": failed_message}), 500
    return jsonify({"success": True, "message": done_message, **result})


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations_apply():
    """출고 시공일과 작업자를 AS 에 반영한다."""
    return _answer_link_change(
        lambda common, data: apply_as_recommendation_and_commit(
            **common, force=bool(data.get("force")), source_screen="erp_shipment_dashboard"
        ),
        done_message="AS 일정이 출고 일정에 추가되었습니다.",
        failed_message="AS 일정을 출고 일정에 넣지 못했습니다. 잠시 뒤 다시 해 주세요.",
        failed_log="[AS-REC] apply 실패: %s",
    )


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations_cancel():
    """AS 를 붙이기 전으로 되돌린다. 손으로 바꾼 것이 있어 되돌릴 수 없으면 연결만 푼다."""
    return _answer_link_change(
        lambda common, data: cancel_or_detach_as_recommendation_and_commit(
            **common, recommendation_transition_id=_opt_int(data.get("recommendation_transition_id"))
        ),
        done_message="AS 일정이 출고 일정에서 삭제되었습니다.",
        failed_message="AS 일정을 출고 일정에서 빼지 못했습니다. 잠시 뒤 다시 해 주세요.",
        failed_log="[AS-REC] cancel 실패: %s",
    )


#: 옛 주소 이름마다 부를 새 함수.
NEW_VIEWS = {
    "erp_shipment.api_shipment_as_recommendations": api_shipment_as_recommendations,
    "erp_shipment.api_shipment_as_recommendations_prewarm": api_shipment_as_recommendations_prewarm,
    "erp_shipment.api_shipment_as_recommendations_apply": api_shipment_as_recommendations_apply,
    "erp_shipment.api_shipment_as_recommendations_cancel": api_shipment_as_recommendations_cancel,
}
