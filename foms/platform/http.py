"""HTTP/bootstrap helpers for the root Flask app entrypoint."""

from __future__ import annotations

import json
import os
import time
import uuid
from typing import Any, Callable

from werkzeug.exceptions import HTTPException

from foms.platform.area_return import count_noted
from foms.platform.security_headers import apply_security_headers
from foms.services.auth.freelancer_scope import freelancer_gate
from foms.services.auth.partner_scope import partner_gate
from foms.services.common.ept_b7_profile import format_phases
from foms.services.common.release_watch import attach_release_header
from foms.services.common.request_phase_profile import HEADER_REQ_DIAG, format_request_diag
from foms.services.construction.as_installer import account_as_installer
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.datetime_kst import get_today_kst
from foms.services.error_logging import install_protected_logging
from foms.services.production.home_access import PRODUCTION_VIEW_PATH_PREFIXES
from foms.services.security.session_guard import impersonator_ok, session_is_current
from foms.services.user_activity import touch_last_seen, write_last_seen

from flask import Flask, current_app, g, jsonify, redirect, request, session, url_for

# Fixed, non-leaking message for any unexpected 500 (API-ERROR-01 / P1-28).
_INTERNAL_ERROR_MESSAGE = "요청을 처리하는 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."


def _current_request_id() -> str:
    """Return this request's id, assigning one if the before_request hook missed it."""
    rid = getattr(g, "request_id", None)
    if not rid:
        rid = uuid.uuid4().hex
        g.request_id = rid
    return rid


def _contained_error_payload(request_id: str) -> dict[str, Any]:
    """Build the safe INTERNAL_ERROR JSON body (no str(e)/traceback/path/SQL).

    화면마다 ``message`` 와 ``error`` 가운데 하나를 골라 그대로 띄운다. 그래서 둘 다 글로 싣는다.
    ``error`` 에 묶음을 실으면 화면에 "[object Object]" 가 뜬다. 제 말투가 따로 있는 화면의 주소는
    요청이 들어올 때 ``g.failure_words`` 에 글을 정해 둔다.
    """
    words = g.get("failure_words") or _INTERNAL_ERROR_MESSAGE
    return {
        "success": False,
        "message": words,
        "error": words,
        "error_code": "INTERNAL_ERROR",
        "request_id": request_id,
    }


def _wants_json() -> bool:
    """Whether the current request should receive a JSON (vs HTML) error."""
    path = request.path or ""
    if path.startswith("/api") or "/api/" in path or path.startswith("/erp/api"):
        return True
    if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accept = request.accept_mimetypes
    return accept["application/json"] > 0 and accept["application/json"] >= accept["text/html"]

# Inline HTML for global 404/500 (spec: no templates/errors or templates/partials/http_errors).
_INLINE_ERROR_THEME_SCRIPT = """<script>(function(){try{var k='foms-theme',s=localStorage.getItem(k),d=(s==='dark'||(s!=='light'&&window.matchMedia('(prefers-color-scheme:dark)').matches));if(d){document.documentElement.setAttribute('data-theme','dark');document.documentElement.style.colorScheme='dark';}}catch(e){}})();</script>"""

_INLINE_ERROR_STYLE = """
        :root {
            --err-page-bg: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            --err-card-bg: #ffffff;
            --err-code: #667eea;
            --err-title: #333333;
            --err-body: #666666;
            --err-btn: #667eea;
            --err-btn-hover: #5568d3;
            --err-btn-text: #ffffff;
        }

        [data-theme='dark'] {
            --err-page-bg: #0a0c10;
            --err-card-bg: #14171c;
            --err-code: #7882f0;
            --err-title: #f7f8fa;
            --err-body: #9aa3af;
            --err-btn: #5a67d8;
            --err-btn-hover: #7882f0;
            --err-btn-text: #ffffff;
        }

        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: var(--err-page-bg);
            color: var(--err-title);
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            margin: 0;
            padding: 20px;
        }

        .error-container {
            background: var(--err-card-bg);
            padding: 40px;
            border-radius: 12px;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.2);
            text-align: center;
            max-width: 500px;
        }

        .error-code {
            font-size: 72px;
            font-weight: bold;
            color: var(--err-code);
            margin: 0;
        }

        .error-message {
            font-size: 24px;
            color: var(--err-title);
            margin: 10px 0 20px;
        }

        .error-description {
            color: var(--err-body);
            margin-bottom: 30px;
            line-height: 1.6;
        }

        .btn-home {
            display: inline-block;
            padding: 12px 30px;
            background: var(--err-btn);
            color: var(--err-btn-text);
            text-decoration: none;
            border-radius: 6px;
            transition: background 0.3s;
        }

        .btn-home:hover {
            background: var(--err-btn-hover);
        }
"""

_INLINE_HTML_404 = f"""<!DOCTYPE html>
<html lang="ko">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>페이지를 찾을 수 없습니다 - FOMS</title>
    {_INLINE_ERROR_THEME_SCRIPT}
    <style>{_INLINE_ERROR_STYLE}
    </style>
</head>

<body>
    <div class="error-container">
        <h1 class="error-code">404</h1>
        <h2 class="error-message">페이지를 찾을 수 없습니다</h2>
        <p class="error-description">
            요청하신 페이지가 삭제되었거나, 잘못된 주소입니다.<br>
            입력하신 주소가 정확한지 다시 한번 확인해 주세요.
        </p>
        <a href="/" class="btn-home">홈으로 돌아가기</a>
    </div>
</body>

</html>"""

_INLINE_HTML_500 = f"""<!DOCTYPE html>
<html lang="ko">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>서버 오류 - FOMS</title>
    {_INLINE_ERROR_THEME_SCRIPT}
    <style>{_INLINE_ERROR_STYLE}
    </style>
</head>

<body>
    <div class="error-container">
        <h1 class="error-code">500</h1>
        <h2 class="error-message">서버 오류가 발생했습니다</h2>
        <p class="error-description">
            죄송합니다. 요청을 처리하는 중 문제가 발생했습니다.<br>
            잠시 후 다시 시도해 주세요.
        </p>
        <a href="/" class="btn-home">홈으로 돌아가기</a>
    </div>
</body>

</html>"""


def _clean_up_after_requests(app: Flask, *closers: Callable[..., Any]) -> None:
    """요청이 끝나면 할 일을 단다.

    정리 함수는 등록한 차례의 거꾸로 돈다. 접속 시각을 적는 일과 새 코드의 오류를 세는 일은 ``closers`` 가 DB 연결을
    돌려준 뒤에 해야 하므로 먼저 등록한다.
    """
    for work in (write_last_seen, count_noted, *closers):
        app.teardown_appcontext(work)


def register_http_bootstrap(
    app: Flask,
    *,
    get_user_by_id: Callable[..., Any],
    is_production: bool,
    deployed: bool = False,
    close_db: Callable[..., Any],
    close_wdcalculator_db: Callable[..., Any],
    register_context_processors: Callable[[Flask], None],
) -> None:
    """Register app-wide request hooks, routes, handlers, and teardown wiring.

    ``deployed`` 는 app_factory 의 ``is_production or is_railway`` 와 같은 기준이다 —
    HSTS 를 배포 환경에서만 붙인다(RESP-HEADERS-01).
    """

    install_protected_logging(app)

    @app.before_request
    def _assign_request_id() -> None:
        g.request_id = uuid.uuid4().hex

    @app.before_request
    def _record_request_start() -> None:
        g._request_start = time.perf_counter()

    @app.before_request
    def _set_current_user() -> None:
        g.current_user = None
        user_id = session.get("user_id")
        if user_id:
            user = get_user_by_id(user_id)
            if user is None or not user.is_active:
                # INACTIVE-SESSION-01: 없거나 비활성(퇴사 처리)된 계정의 세션은 여기서 끊는다.
                # 장식·핸들러 안 확인·정책 가드가 모두 g.current_user 를 보므로 한 곳이면 된다.
                # 승인 대기(PENDING)는 login_required 처럼 보지 않는다(로그인 단계에서 막힌다).
                # 세션을 쓰는 것은 이 경우뿐이다 — 활성 사용자는 아래 SESSION-COOKIE-01 그대로.
                session.clear()
                return
            # SESSION-REVOKE-01: 로그아웃한 세션·비밀번호/역할이 바뀐 계정의 옛 세션을 끊는다.
            if not session_is_current(session, user) or not impersonator_ok(session):
                session.clear()
                return
            # SESSION-COOKIE-01: 이미 permanent 면 다시 쓰지 않는다. ``session.permanent = True``
            # 는 대입일 뿐이어도 세션을 modified 로 만들어 **모든 응답이 Set-Cookie 를 다시
            # 쓰게** 했다. 그 값은 요청 시작 시점 스냅샷이라, 폴링 응답 하나가 방금 심은
            # 세션 값을 지운다(2026-09-09 CSRF seed 증발 사고).
            if not session.get("_permanent"):
                session.permanent = True
            g.current_user = user

    # PARTNER-01: 외부 협력사 계정은 허용 목록 endpoint 만(기본 거부). _set_current_user 바로 뒤여야 한다.
    app.before_request(partner_gate)
    # FCOMM-01 겹 1: 켜진 프리랜서 영업 계정도 허용 목록 endpoint 만(기본 거부). partner_gate 바로 뒤여야 한다 —
    # 둘 다 _set_current_user 가 채운 g.current_user 를 읽고, 협력사 계정은 앞 문지기가 먼저 맡는다.
    app.before_request(freelancer_gate)

    @app.before_request
    def _touch_last_seen() -> None:
        """Keep `User.last_login` following the user's real activity (LAST-SEEN-01).

        Sessions are permanent and refresh on every request, so the login route
        alone leaves the admin user list months stale. Writes are throttled per
        session, and static assets never trigger one. This only marks the
        request; `write_last_seen` writes once its DB connection is free again.
        """
        path = request.path or ""
        if path.startswith("/static/") or request.method == "OPTIONS":
            return
        user = getattr(g, "current_user", None)
        if user is None:
            return
        touch_last_seen(user)

    @app.before_request
    def _erp_construction_team_restrict() -> Any | None:
        """Restrict construction-team access to shipment/construction dashboards.

        이 가드는 **페이지 이동 제한**이지 인가 경계가 아니다 — API 네임스페이스는 제외한다.
        ``/api``·``/erp/api`` 는 권한 실패도 302 가 아니라 403 JSON 이어야 한다는 불변식이
        이미 있고(P1-13/P1-18, :func:`~foms.services.orders.order_mutation_policy` 참조),
        여기서 302 를 돌려주면 fetch 가 HTML 로그인/대시보드 문서를 받아 ``JSON.parse`` 로
        죽는다. 실제로 CONSTRUCTION 팀은 벨 알림 목록·배지·읽음처리와 **웹 푸시 구독**
        (``/erp/api/notifications/push/subscribe``)이 전부 이 302 에 막혀 무음이었다.
        각 엔드포인트는 자체 권한 가드를 그대로 유지한다(send=ADMIN/MANAGER 403,
        urgent-*=``user_can_read_order``, notifications=본인 ``user_states`` scope).
        """
        path = (request.path or "").strip()
        if (
            path.startswith("/static/")
            or path.startswith("/login")
            or path.startswith("/logout")
            or path.startswith("/register")
            or path.startswith("/api/")
            or path.startswith("/erp/api/")
        ):
            return None
        user = getattr(g, "current_user", None)
        if not user or getattr(user, "team", None) != "CONSTRUCTION":
            return None
        if (
            path.startswith("/erp/shipment")
            or path.startswith("/erp/construction")
            or path.startswith("/erp/completion")
            or path.startswith("/erp/history")
            # 기사님 폰 명세서(설계서 2026-12-09-installer-pay §5.6.4 ④) — 기사님 계정은 시공팀이라 이 문을 지나야 본다.
            # 화면이 본인(시공비 설정에 붙은 계정) · 마감한 달만 따로 가린다.
            or path.startswith("/erp/my-installer-pay")
            # 생산 보기 화면(첫 화면 · 작업 시트 · 인쇄 · 카드 그림) — 시공팀도 보기만(설계서 2026-11-21-production-pc-viewer
            # §9-1 · §13 결정 5). 그 화면 문지기(can_view_production_home)가 따로 본다. 옛 보드 주소는 라우트째 지웠다
            # (2026-11-27) — 이 목록 밖 /erp/ 주소라 시공팀은 아래에서 출고로 간다(없는 주소와 같은 답).
            or path.startswith(PRODUCTION_VIEW_PATH_PREFIXES)
        ):
            return None
        # AS 담당 기사님(ASINST-01, 설계서 2026-12-16-as-installer-as-tab §2) — AS 탭(/erp/as)과 그 아래 보기 조각
        # (card-detail · timeline)만 더 연다. 쓰기 API 는 각자 권한 가드가 그대로 막는다.
        if (path == "/erp/as" or path.startswith("/erp/as/")) and account_as_installer(user):
            return None
        # 일반 기사님도 본인에게 걸린 AS 가 있으면 AS 탭 첫 화면 · 본인 건 상세만(사장님 12-17 "본인 것만").
        if (path == "/erp/as" or path.startswith("/erp/as/installer-detail/")) and account_sees_as_tab(user):
            return None
        if path.startswith("/erp/"):
            return redirect(
                url_for(
                    "erp_shipment_page.erp_shipment_dashboard",
                    date=get_today_kst().strftime("%Y-%m-%d"),
                )
            )
        if (
            path == "/"
            or path.startswith("/?")
            or path.startswith("/trash")
            or path.startswith("/wdcalculator")
            or path.startswith("/storage_dashboard")
            or path.startswith("/regional_dashboard")
            or path.startswith("/self_measurement_dashboard")
            or path.startswith("/metropolitan_dashboard")
            or path.startswith("/admin")
        ):
            return redirect(
                url_for(
                    "erp_shipment_page.erp_shipment_dashboard",
                    date=get_today_kst().strftime("%Y-%m-%d"),
                )
            )
        return None

    @app.after_request
    def _contain_error_responses(response: Any) -> Any:
        """Attach X-Request-ID and scrub any JSON 500 body at the boundary.

        This is the single choke point that neutralises the P1-28 leak: every
        handler that returns ``str(e)`` in a 500 body (handled or not) is
        replaced here with the fixed INTERNAL_ERROR payload. Domain 4xx and
        non-JSON responses are untouched, so expected mappings are preserved.
        """
        rid = getattr(g, "request_id", None)
        if rid:
            response.headers.setdefault("X-Request-ID", rid)
        if (
            response.status_code == 500
            and response.mimetype == "application/json"
            and not response.direct_passthrough
        ):
            payload = _contained_error_payload(rid or _current_request_id())
            response.set_data(json.dumps(payload, ensure_ascii=False))
        return response

    @app.after_request
    def _attach_security_headers(response: Any) -> Any:
        # RESP-HEADERS-01: 표준 보안 헤더를 앱 전역 한 곳에서 붙인다. 앞단(Railway 엣지)이
        # 붙여 주지 않는다. 이미 정한 값(공유 화면 no-referrer 등)은 덮어쓰지 않는다.
        return apply_security_headers(response, request.path or "", hsts=deployed)

    @app.after_request
    def _attach_release_header(response: Any) -> Any:
        # STALE-TAB-01: 열어 둔 탭이 새 배포를 알아채게 HTML · 셸 조각(304 포함)에 지금 릴리스를 싣는다
        # (foms/services/common/release_watch.py · static/js/runtime/foms-release-watch.js).
        return attach_release_header(response)

    @app.after_request
    def _log_request_duration(response: Any) -> Any:
        # REQ-DIAG-01: 공통 구간 한 줄(foms/services/common/request_phase_profile.py). HTML 은
        # 헤더로도 싣는다 — 스테이징에서 로그 없이 읽기 위한 진단 전용 값이다. 폴링 같은
        # 빠른 JSON 응답에서는 문자열을 만들지도 않는다.
        is_html = response.mimetype == "text/html"
        duration_ms = (
            (time.perf_counter() - g._request_start) * 1000 if hasattr(g, "_request_start") else None
        )
        diag = format_request_diag() if (is_html or (duration_ms or 0) > 400) else ""
        if diag and is_html:
            response.headers[HEADER_REQ_DIAG] = diag
        if duration_ms is not None:
            endpoint = request.endpoint or request.path
            # PERF-GATE-ST: 인증된 응답에만 서버 처리시간을 싣는다. 게이트가 네트워크 RTT
            # 잡음 없이 이 값으로 판정한다(무인증 요청에는 내부 시간을 노출하지 않는다).
            if getattr(g, "current_user", None) is not None:
                timing = f"app;dur={duration_ms:.1f}"
                prior = response.headers.get("Server-Timing")
                response.headers["Server-Timing"] = f"{prior}, {timing}" if prior else timing
            if duration_ms > 400:
                # 앞 세 칸(endpoint·duration_ms·status)은 기존 파서가 읽는 순서 그대로 둔다.
                current_app.logger.info(
                    "req_duration endpoint=%s duration_ms=%s status=%s diag=%s phases=%s",
                    endpoint,
                    int(duration_ms),
                    response.status_code,
                    diag or "-",
                    format_phases() or "-",
                )
        return response

    def _handle_internal_error(error: Any) -> Any:
        """Log the unexpected exception once (protected, with stack) and return
        the contained response. Never exposes str(e)/traceback/path/SQL."""
        rid = _current_request_id()
        exc = getattr(error, "original_exception", None)
        current_app.logger.error(
            "unhandled exception request_id=%s endpoint=%s",
            rid,
            request.endpoint or request.path,
            exc_info=exc or True,
        )
        if _wants_json():
            response = jsonify(_contained_error_payload(rid))
            response.status_code = 500
            return response
        marker = '<a href="/" class="btn-home">홈으로 돌아가기</a>'
        html = _INLINE_HTML_500.replace(
            marker,
            f'{marker}\n        <p style="margin-top:16px;color:var(--err-body);'
            f'font-size:12px;">오류 코드: {rid}</p>',
        )
        return html, 500

    @app.errorhandler(500)
    def internal_error(error):
        return _handle_internal_error(error)

    @app.errorhandler(Exception)
    def unhandled_exception(error):
        # Preserve expected domain mappings (400/403/404/409/422, ...): let
        # Flask render the HTTPException as-is; only truly unexpected
        # (non-HTTP) exceptions get the contained 500 treatment.
        if isinstance(error, HTTPException):
            return error
        return _handle_internal_error(error)

    @app.errorhandler(404)
    def not_found_error(error):
        return _INLINE_HTML_404, 404

    @app.route("/favicon.ico")
    def favicon():
        """공용 favicon 자산을 반환한다."""
        return current_app.send_static_file("favicon.png")

    @app.get("/__build")
    def build_info():
        return jsonify(
            {
                "build": "20260215-uxfix-03",
                "cwd": os.getcwd(),
                "template": "templates/orders/layout.html+partials/shared/*",
            }
        )

    _clean_up_after_requests(app, close_db, close_wdcalculator_db)
    register_context_processors(app)
