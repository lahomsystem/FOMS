"""들어온 요청이 주문을 바꿔도 되는지 문 앞에서 가린다."""

from __future__ import annotations

import json
import os
from typing import Any, Optional

from flask import Flask, current_app, g, jsonify, redirect, request, session

from db import db_session
from foms.areas.order_rules.service.assignment import active_assignee_ids
from foms.areas.order_rules.service.policy import (
    Decision,
    POLICY_REGISTRY,
    Policy,
    _WRITE_METHODS,
    _int_or_none,
    evaluate_policy,
)
from foms.services.audit_writer import record_access_denied
from foms.web.auth import get_user_by_id

# --------------------------------------------------------------------------- #
# route → policy_id manifest (URL-map inventory)
# --------------------------------------------------------------------------- #
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

_MANIFEST_PATH = os.path.join(
    _REPO_ROOT, "docs", "harness", "foms_order_mutation_policy_manifest.json"
)

#: register 시 채워지는 endpoint → policy_id (``"__EXEMPT__"`` 포함).
_ROUTE_POLICY: dict[str, str] = {}

#: manifest 미등재 endpoint 의 런타임 fail-safe 정책(static gate 가 미등재를 red 로 잡으므로
#: 정상 배포에선 도달하지 않지만, 도달 시 VIEWER deny + STAFF 허용으로 보수적 처리).
_FALLBACK_POLICY = POLICY_REGISTRY["STAFF_MUTATION"]
_EXEMPT = "__EXEMPT__"


def load_policy_manifest() -> dict[str, Any]:
    """route→policy_id manifest(JSON)를 로드.

    Returns:
        manifest dict(``routes`` 등).

    Raises:
        OSError: 파일 부재.
        ValueError: JSON 파싱 실패.
    """
    with open(_MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def policy_id_for_endpoint(endpoint: Optional[str]) -> Optional[str]:
    """endpoint 의 policy_id 를 반환(exempt 는 ``"__EXEMPT__"``, 미등재는 ``None``)."""
    if not endpoint:
        return None
    return _ROUTE_POLICY.get(endpoint)


# --------------------------------------------------------------------------- #
# UI policy context (같은 policy_id 로 control 숨김; backend 대체 아님)
# --------------------------------------------------------------------------- #
def user_can(policy_id: str, user: Any, *, active_assignee_ids: Optional[list[int]] = None) -> bool:
    """UI 은닉용: 사용자가 policy_id command 를 (assignment 무관) 수행 가능한지.

    같은 policy_id 로 backend guard 와 UI 를 일치시킨다(§2.1 line 150). assignment 는
    order 별이라 기본 미조회(control 노출 판정용); 실제 enforcement 는 backend 가 한다.

    Args:
        policy_id: :data:`POLICY_REGISTRY` 키.
        user: 현재 사용자.
        active_assignee_ids: 넘기면 assignment 까지 반영.

    Returns:
        허용 예상이면 True. 미등록 policy_id 는 False(fail-safe).
    """
    policy = POLICY_REGISTRY.get(policy_id)
    if policy is None:
        return False
    return evaluate_policy(policy, user, active_assignee_ids=active_assignee_ids).allowed


# --------------------------------------------------------------------------- #
# before_request 가드
# --------------------------------------------------------------------------- #
def _policy_active() -> bool:
    """이 요청에서 정책 가드를 적용할지(config ``AUTH_POLICY_ENABLED``, 미지정=``not TESTING``)."""

    cfg = current_app.config
    if "AUTH_POLICY_ENABLED" in cfg:
        return bool(cfg["AUTH_POLICY_ENABLED"])
    return not cfg.get("TESTING", False)


def _is_json_namespace(path: str) -> bool:
    """``/api``·``/erp/api`` namespace 여부(권한 실패 시 403 JSON, redirect 0 — P1-13/18)."""
    return path.startswith("/api/") or path.startswith("/erp/api/") or path == "/api"


def _current_user() -> Any:
    """현재 요청의 사용자. ``g.current_user`` 가 있으면 그걸 쓰고, 없을 때만 조회한다.

    ``_set_current_user`` before_request(``foms/platform/http.py``)가 요청마다 이미
    같은 행을 읽어 ``g.current_user`` 에 넣는다. 여기서 다시 조회하면 **같은 요청 안에서
    users 를 두 번 읽는다** — ``policy_can`` 이 공용 서브내비에 실리면서 그 중복이
    ERP 페이지 전 표면의 렌더 비용이 됐다.

    Returns:
        User 또는 None(미인증·세션 없음).
    """

    user = getattr(g, "current_user", None)
    if user is not None:
        return user
    return get_user_by_id(session.get("user_id"))


def _order_id_from_request() -> Optional[int]:
    """route view_args 에서 order_id 추출(assignment 조회용)."""
    args = request.view_args or {}
    return _int_or_none(args.get("order_id"))


def _active_ids_for(policy: Policy) -> Optional[list[int]]:
    """policy.assignment domain 의 active 배정 ID(없으면 ``None``)."""
    if not policy.assignment:
        return None
    order_id = _order_id_from_request()
    if order_id is None:
        return None

    # 배정 조회 실패는 삼키지 않는다(auth 경로 fail-open 금지 — §4). 존재하지 않는 order 는
    # active_assignee_ids 가 예외 없이 [] 를 반환하므로 team capability 폴백이 자연히 적용된다.
    return active_assignee_ids(db_session, order_id, policy.assignment)


def _deny_response(decision: Decision) -> Any:
    """거부 응답: JSON namespace 는 JSON, HTML 은 redirect(§2.1 line 149)."""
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
    실행 전 403 이라 본 트랜잭션 commit 이 없어(스펙 §3-3) 동승 insert 는 소실된다.
    dedupe 는 헬퍼가 (user or IP, endpoint, action) 60초 창으로 처리한다.
    """

    user_id = _int_or_none(session.get("user_id"))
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
        # T8 구조화: 자유 텍스트 파싱 없이 "어느 endpoint 가 왜 막았나"를 SQL 로 묻는다.
        structured_action="ACCESS_DENIED",
        detail={"endpoint": request.endpoint, "reason": decision.code},
    )


def enforce_order_mutation_policy() -> Any:
    """공용 before_request 가드: state-changing route 의 §2.1 정책 enforce.

    non-mutating method, 가드 비활성(테스트), 미라우팅(``endpoint is None``), exempt
    endpoint 는 통과시킨다. 그 외는 manifest 의 policy_id(미등재는 fail-safe fallback)로
    :func:`evaluate_policy` 를 적용하고, 거부 시 handler 실행 전에 403(JSON)/redirect(HTML)
    을 반환한다(DB/상태 변화 0).

    Returns:
        차단 시 응답, 통과 시 ``None``.
    """
    if request.method not in _WRITE_METHODS:
        return None
    if not _policy_active():
        return None
    endpoint = request.endpoint
    if endpoint is None:  # 404/미라우팅
        return None
    policy_id = _ROUTE_POLICY.get(endpoint)
    if policy_id == _EXEMPT:
        return None
    policy = POLICY_REGISTRY.get(policy_id, _FALLBACK_POLICY) if policy_id else _FALLBACK_POLICY

    user = _current_user()
    decision = evaluate_policy(policy, user, active_assignee_ids=_active_ids_for(policy))
    if not decision.allowed:
        return _deny_response(decision)
    return None


def register_order_mutation_policy(app: Flask) -> None:
    """앱에 정책 가드를 배선한다(app_factory 에서 1회 호출).

    startup 에 manifest 를 로드해 endpoint→policy_id 를 확정하고 before_request 가드와
    ``policy_can`` template helper 를 등록한다. manifest 부재/파손은 여기서 예외를 일으켜
    앱 부팅을 막는다(per-request 로 조용히 degrade 하지 않음).

    Args:
        app: 대상 Flask 앱.
    """
    global _ROUTE_POLICY
    manifest = load_policy_manifest()
    mapping: dict[str, str] = {}
    for ep, meta in manifest.get("routes", {}).items():
        if not isinstance(meta, dict):
            continue
        if meta.get("mode") == "exempt":
            mapping[ep] = _EXEMPT
        else:
            mapping[ep] = meta["policy_id"]
    _ROUTE_POLICY = mapping
    app.before_request(enforce_order_mutation_policy)
    app.context_processor(lambda: {"policy_can": _template_policy_can})


def _template_policy_can(policy_id: str) -> bool:
    """template context: 현재 세션 사용자가 policy_id command 를 할 수 있는지(UI 은닉)."""
    return user_can(policy_id, _current_user())
