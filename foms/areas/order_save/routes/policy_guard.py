"""들어온 요청이 자료를 바꿔도 되는지 문 앞에서 가린다."""

from __future__ import annotations

from typing import Any, Optional

from flask import Flask, current_app, g, jsonify, redirect, request, session

from foms.areas.order_rules.service.assignment import active_assignee_ids
from foms.areas.order_rules.service.policy import (
    Decision,
    POLICY_REGISTRY,
    Policy,
    WRITE_METHODS,
    int_or_none,
    evaluate_policy,
)
from foms.areas.order_rules.service.policy_request import EXEMPT, ROUTE_POLICIES, policy_id_for_endpoint, user_can
from foms.core.access import get_user_by_id
from foms.core.db import get_db
from foms.services.audit_writer import record_access_denied

#: 표에 없는 주소가 따르는 정책. 검사 시험이 빠진 주소를 막으니 보통은 쓰이지 않지만,
#: 쓰이게 되면 조회 전용 계정은 막고 직원은 지나보낸다.
_FALLBACK_POLICY = POLICY_REGISTRY["STAFF_MUTATION"]


def _policy_active() -> bool:
    """이 요청의 권한을 따질지. ``AUTH_POLICY_ENABLED`` 설정을 따르고, 없으면 시험할 때만 따지지 않는다."""
    cfg = current_app.config
    if "AUTH_POLICY_ENABLED" in cfg:
        return bool(cfg["AUTH_POLICY_ENABLED"])
    return not cfg.get("TESTING", False)


def _is_json_namespace(path: str) -> bool:
    """``/api``·``/erp/api`` namespace 여부(권한이 없을 때 옮겨 가지 않고 403 JSON 을 준다)."""
    return path.startswith("/api/") or path.startswith("/erp/api/") or path == "/api"


def _current_user() -> Any:
    """지금 요청을 보낸 사용자. ``g.current_user`` 가 있으면 그것을 쓰고, 없을 때만 DB 에서 읽는다.

    요청이 들어올 때 ``foms/platform/http.py`` 가 이미 읽어 ``g.current_user`` 에 넣어 둔다. 여기서 또 읽으면
    화면마다 사용자를 두 번 읽게 된다(``policy_can`` 을 위쪽 메뉴에서 쓴다).
    """
    user = getattr(g, "current_user", None)
    if user is not None:
        return user
    return get_user_by_id(session.get("user_id"))


def _order_id_from_request() -> Optional[int]:
    """route view_args 에서 order_id 추출(assignment 조회용)."""
    args = request.view_args or {}
    return int_or_none(args.get("order_id"))


def _active_ids_for(policy: Policy) -> Optional[list[int]]:
    """policy.assignment domain 의 active 배정 ID(없으면 ``None``)."""
    if not policy.assignment:
        return None
    order_id = _order_id_from_request()
    if order_id is None:
        return None
    # 배정 조회 실패는 삼키지 않는다 — 권한 확인이 실패했는데 지나가면 안 된다. 존재하지 않는 order 는
    # active_assignee_ids 가 예외 없이 [] 를 반환하므로 team capability 폴백이 자연히 적용된다.
    return active_assignee_ids(get_db(), order_id, policy.assignment)


def _deny_response(decision: Decision) -> Any:
    """거부 응답: JSON namespace 는 JSON, HTML 은 redirect."""
    _audit(decision)
    if _is_json_namespace(request.path):
        resp = jsonify({
            "success": False,
            "data": None,
            # 이관 호환: error(문자열)+message 동시 제공(readApiError 대비).
            "error": decision.reason,
            "message": decision.reason,
            "code": decision.code,
        })
        resp.status_code = decision.status
        resp.headers["X-Auth-Policy"] = "denied"
        return resp
    # HTML page: redirect 허용
    if decision.status == 401:
        return redirect("/login")
    return redirect("/")


def _audit(decision: Decision) -> None:
    """거부 사유를 앱 로거 + ``security_logs`` 에 기록(request context 내 호출).

    로거는 기존대로 유지하고, DB 감사는 **독립 커밋 헬퍼**를 쓴다 — 이 경로는 handler
    실행 전에 막아 본 트랜잭션 commit 이 없으니, 거기에 얹으면 기록이 사라진다.
    dedupe 는 헬퍼가 (user or IP, endpoint, action) 60초 창으로 처리한다.
    """
    user_id = int_or_none(session.get("user_id"))
    current_app.logger.warning(
        "auth-policy blocked: endpoint=%s code=%s path=%s user=%s",
        request.endpoint, decision.code, request.path, user_id,
    )
    record_access_denied(
        f"권한 거부(주문 정책): {request.method} {request.path} "
        f"endpoint={request.endpoint} code={decision.code}",
        user_id=user_id,
        ip=request.remote_addr,
        endpoint=request.endpoint,
        action=f"policy:{decision.code}",
        # 글을 뜯어보지 않고도 "어느 endpoint 가 왜 막았나"를 SQL 로 묻는다.
        structured_action="ACCESS_DENIED",
        detail={"endpoint": request.endpoint, "reason": decision.code},
    )


def enforce_order_mutation_policy() -> Any:
    """자료를 바꾸는 주소마다, 주소 함수가 돌기 전에 권한을 따진다.

    읽기만 하는 요청, 검사를 끈 때(시험), 없는 주소, 검사에서 뺀 주소는 그냥 보낸다. 나머지는 주소 목록에 적힌
    정책으로 :func:`evaluate_policy` 를 부르고, 목록에 없으면 더 엄한 기본 정책을 쓴다. 막을 때는 JSON 요청에
    403, 화면 요청에 다른 화면으로 보내기를 답하며 DB 는 바뀌지 않는다.

    Returns:
        막으면 그 답, 지나가면 ``None``.
    """
    if request.method not in WRITE_METHODS:
        return None
    if not _policy_active():
        return None
    endpoint = request.endpoint
    if endpoint is None:  # 404/미라우팅
        return None
    policy_id = policy_id_for_endpoint(endpoint)
    if policy_id == EXEMPT:
        return None
    policy = POLICY_REGISTRY.get(policy_id or "", _FALLBACK_POLICY)

    user = _current_user()
    decision = evaluate_policy(policy, user, active_assignee_ids=_active_ids_for(policy))
    if not decision.allowed:
        return _deny_response(decision)
    return None


def register_order_mutation_policy(app: Flask) -> None:
    """앱에 권한 검사를 붙인다. 앱을 만들 때 한 번 부른다.

    켤 때 주소 목록을 읽어 주소마다 정책을 정하고, 요청 전 검사와 템플릿에서 쓰는 ``policy_can`` 을 등록한다.
    목록이 없거나 깨졌으면 여기서 예외가 나 앱이 켜지지 않는다. 검사 없이 조용히 도는 일을 막으려는 것이다.

    Args:
        app: 대상 Flask 앱.
    """
    ROUTE_POLICIES.load()
    app.before_request(enforce_order_mutation_policy)
    app.context_processor(lambda: {"policy_can": _template_policy_can})


def _template_policy_can(policy_id: str) -> bool:
    """template context: 현재 세션 사용자가 policy_id command 를 할 수 있는지(UI 은닉)."""
    return user_can(policy_id, _current_user())
