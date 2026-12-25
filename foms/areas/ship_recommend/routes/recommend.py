"""AS 일정 추천 주소(보기 · 미리 셈 · 붙이기 · 떼기)."""

from __future__ import annotations

import time
from typing import Any

from flask import g, jsonify, request, session

from foms.areas.ship_recommend.service.as_link import ASRecommendationError
from foms.areas.ship_recommend.service.as_link_commit import (
    apply_as_recommendation_and_commit,
    cancel_or_detach_as_recommendation_and_commit,
)
from foms.areas.ship_recommend.service.targets import (
    _compute_recommendation_payload,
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


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations():
    blocked = _construction_team_forbidden()
    if blocked:
        return blocked
    payload = request.get_json(silent=True) or {}
    raw_ids = payload.get("order_ids") or []
    selected_raw = payload.get("selected_date")
    selected_date: str | None = None
    if selected_raw is not None and str(selected_raw).strip():
        selected_date = str(selected_raw).strip()
    if not isinstance(raw_ids, list) or not raw_ids:
        return jsonify({"success": False, "message": "order_ids가 필요합니다."}), 400
    try:
        order_ids = sorted({int(x) for x in raw_ids})
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "order_ids 형식이 올바르지 않습니다."}), 400

    db = get_db()
    t0 = time.perf_counter()
    body = _compute_recommendation_payload(
        db=db,
        order_ids=order_ids,
        selected_date=selected_date,
        return_targets=True,
    )
    t_ser = time.perf_counter()
    response = jsonify(
        {
            "success": True,
            "per_target_limit": 2,
            "duration_limit_min": 30,
            "partial": body["partial"],
            "warnings": body["warnings"],
            "cache": body["cache"],
            "targets": body["targets"],
        }
    )
    _finish_asrec_response(
        response,
        route_id="shipment_asrec_batch",
        started=t0,
        serialize_started=t_ser,
        order_count=len(order_ids),
        cache=body["cache"],
    )
    return response


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations_prewarm():
    blocked = _construction_team_forbidden()
    if blocked:
        return blocked
    payload = request.get_json(silent=True) or {}
    raw_ids = payload.get("order_ids") or []
    selected_raw = payload.get("selected_date")
    selected_date: str | None = None
    if selected_raw is not None and str(selected_raw).strip():
        selected_date = str(selected_raw).strip()
    if not isinstance(raw_ids, list) or not raw_ids:
        return jsonify({"success": False, "message": "order_ids가 필요합니다."}), 400
    try:
        order_ids = sorted({int(x) for x in raw_ids})
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "order_ids 형식이 올바르지 않습니다."}), 400

    db = get_db()
    t0 = time.perf_counter()
    body = _compute_recommendation_payload(
        db=db,
        order_ids=order_ids,
        selected_date=selected_date,
        return_targets=False,
        singleflight=True,
    )
    warmed = int(body.get("targets_len") or 0)
    cache = dict(body["cache"])
    cache["prewarmed"] = True
    t_ser = time.perf_counter()
    response = jsonify({"success": True, "warmed_targets": warmed, **cache})
    _finish_asrec_response(
        response,
        route_id="shipment_asrec_prewarm",
        started=t0,
        serialize_started=t_ser,
        order_count=len(order_ids),
        cache=cache,
    )
    return response


def _finish_asrec_response(
    response: Any,
    *,
    route_id: str,
    started: float,
    serialize_started: float,
    order_count: int,
    cache: dict[str, Any],
) -> None:
    """구간 헤더(EPT-B7)와 캐시 통계 한 줄 로그를 남긴다(진단 전용, 실패 무시).

    추천·예열은 HTML 이 아니라 ``render_ms`` 자리에 JSON 직렬화 시간을 넣는다. 캐시 통계
    (``route_misses`` 등)는 응답 본문에만 있어 운영에서 볼 수 없었다 — 로그로도 남긴다.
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
    except Exception:  # noqa: BLE001 - 계측 실패가 응답을 깨선 안 된다
        logger.debug("[AS-REC] timing header skipped", exc_info=True)


def _shipment_edit_decision() -> tuple[Any, Any]:
    """SHIPMENT_ASSIGN(출고 배정 · AS 추천 쓰기) 권한을 in-handler 로 강제한다(가드 off 우회 차단)."""
    user = get_user_by_id(session.get("user_id"))
    return user, evaluate_policy(POLICY_REGISTRY["SHIPMENT_ASSIGN"], user)


def _policy_denied(decision: Any):
    """정책 거부 응답(JSON 401/403)."""
    return jsonify({
        "success": False, "data": None,
        "error": decision.reason, "message": decision.reason, "code": decision.code,
    }), decision.status


def _opt_int(value: Any) -> int | None:
    """optional 정수 파싱(None/빈 값/형식오류 → None)."""
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations_apply():
    """출고 시공일/작업자를 AS 건에 canonical command 로 반영한다(SHIPMENT-WRITER-01).

    권한(SHIPMENT_ASSIGN)·시공팀 차단 후 :func:`apply_as_recommendation` 오케스트레이터에
    위임한다: 두 Order ID 순 lock·If-Match·as_cycle_service schedule·crew replace·출고
    snapshot 을 한 tx 에 처리한다(name-array/AS info direct write·blind overwrite 없음).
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
        # AS 탭 [가까운 일정 찾기] 매칭도 같은 함수를 부른다(적용 · 감사 로그 · 커밋 · 캐시 무효화 한 벌).
        result = apply_as_recommendation_and_commit(
            db, shipment_order_id=shipment_order_id, as_order_id=as_order_id,
            actor_user_id=session.get("user_id"), cycle_id=(data.get("cycle_id") or None),
            shipment_version=_opt_int(data.get("shipment_version")),
            as_version=_opt_int(data.get("as_version")), force=bool(data.get("force")),
            source_screen="erp_shipment_dashboard",
        )
    except (ASRecommendationError, ASCycleError) as err:
        return jsonify({"success": False, "message": str(err)}), getattr(err, "status_code", 409)
    except Exception as exc:
        logger.exception("[AS-REC] apply 실패: %s", exc)
        return jsonify({"success": False, "message": str(exc)}), 500

    return jsonify({"success": True, "message": "AS 일정이 출고 일정에 추가되었습니다.", **result})


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_shipment_as_recommendations_cancel():
    """추천으로 반영한 AS 방문일/작업자를 이전 snapshot 으로 복원한다(SHIPMENT-WRITER-01).

    권한(SHIPMENT_ASSIGN)·시공팀 차단 후 :func:`cancel_as_recommendation` 오케스트레이터에
    위임한다: 출고 snapshot 을 찾아 후속 수동 변경이 없을 때만 typed compensation
    (as_cycle_service + crew replace)으로 복원하고 snapshot 을 제거한다. 수동 변경 · 완료 등으로
    복원이 거절되면 AS 탭 [연결 해제]처럼 연결 · 출고 기록만 풀고 ``restored=false`` 로 답한다.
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
        result = cancel_or_detach_as_recommendation_and_commit(
            db, shipment_order_id=shipment_order_id, as_order_id=as_order_id,
            actor_user_id=session.get("user_id"), cycle_id=(data.get("cycle_id") or None),
            recommendation_transition_id=_opt_int(data.get("recommendation_transition_id")),
            shipment_version=_opt_int(data.get("shipment_version")),
            as_version=_opt_int(data.get("as_version")),
        )
    except (ASRecommendationError, ASCycleError) as err:
        return jsonify({"success": False, "message": str(err)}), getattr(err, "status_code", 409)
    except Exception as exc:
        logger.exception("[AS-REC] cancel 실패: %s", exc)
        return jsonify({"success": False, "message": str(exc)}), 500

    # 연결만 풀었으면 result 의 message(한글 안내)가 기본 글을 덮는다.
    return jsonify({"success": True, "message": "AS 일정이 출고 일정에서 삭제되었습니다.", **result})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment.api_shipment_as_recommendations": api_shipment_as_recommendations,
    "erp_shipment.api_shipment_as_recommendations_prewarm": api_shipment_as_recommendations_prewarm,
    "erp_shipment.api_shipment_as_recommendations_apply": api_shipment_as_recommendations_apply,
    "erp_shipment.api_shipment_as_recommendations_cancel": api_shipment_as_recommendations_cancel,
}
