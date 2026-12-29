"""Factory for composing the root Flask app without changing entry contracts."""

from __future__ import annotations

import logging
import os
import posixpath
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs

from datetime import timedelta

from flask import Flask, request_started
from flask_compress import Compress
from whitenoise import WhiteNoise

from foms.services.asset_urls import static_file_version
from foms.services.files.storage_paths import UPLOAD_FOLDER
from db import (
    close_db,
    engine as main_db_engine,
    mark_request_db_state,
    release_request_db_session,
    release_tx_before_upload_body,
)
from wdcalculator_db import close_wdcalculator_db

from . import area_switch
from .blueprints import register_blueprints
from .client_ip_trust import log_proxy_trust_config, resolve_trusted_proxy_hops, wrap_proxy_fix
from .db_leak_trace import install_db_leak_trace
from .http import register_http_bootstrap
from .logging_setup import configure_logging
from .order_hold_notice import install_hold_notice
from .order_hold_question import install_hold_question
from .realtime import init_realtime_bootstrap
from .sentry_setup import init_sentry
from .request_limits import FomsRequest, GLOBAL_BODY_CAP, register_request_limits

from foms.services.common.html_whitespace import install_html_indentation_trimmer
from foms.services.common.request_phase_profile import install_request_phase_profile
from foms.services.common.template_warm import names_to_warm, warm_skipped, warm_templates
from foms.services.context_processors import register_context_processors
from foms.services.rate_limit import init_limiter
from foms.services.request_write_guard import register_write_guard
from foms.services.orders.order_mutation_policy import register_order_mutation_policy
from foms.services.security.signing.signing_keys import (
    install_rotating_session_interface,
    resolve_legacy_secret,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AppFactoryResult:
    """Bundled runtime objects produced by the app factory."""

    app: Flask
    socketio: Any


def _add_static_response_headers(headers: Any, path: str, url: str) -> None:
    """Attach per-file headers to WhiteNoise-served static assets.

    Two concerns:

    1. PWA service worker (`/static/sw.js`) is registered with `scope: "/"` so it
       can control every ERP route, but its script lives under `/static/`. A
       browser only allows a scope above the script's own directory when the
       script response carries `Service-Worker-Allowed`. Without it the
       registration fails with "The path of the provided scope ('/') is not under
       the max scope allowed ('/static/')". Serving the header here is the
       spec-sanctioned fix and keeps the script URL (P2 gate) unchanged.

    2. Cache freshness. WhiteNoise serves every asset as 1-year immutable
       (`max_age`). That is correct only when the URL changes with the content.
       WhiteNoise calls this hook with the path alone, so it cannot see the
       `?v=` fingerprint that `asset_url` adds and cannot tell a current URL from
       a stale or bare one. CSS/JS (and the SW controller) therefore revalidate
       by default: `no-cache` forces an ETag conditional request (304 when
       unchanged, so still cheap) while guaranteeing every deploy reaches
       clients. `_versioned_static_cache_middleware` then gives a one-day cache
       to the requests whose `?v=` matches the file. Images/fonts keep the long
       immutable cache.

    Args:
        headers: WSGI ``Headers`` instance for the outgoing static response.
        path: Absolute filesystem path of the asset (unused).
        url: Request URL path for the asset, e.g. ``/static/sw.js``.
    """
    if url == "/static/sw.js":
        headers["Service-Worker-Allowed"] = "/"
        headers["Cache-Control"] = "no-cache"
        return
    if url.endswith("/manifest.json") or url.split("?", 1)[0].endswith("/manifest.json"):
        headers["Cache-Control"] = "no-cache"
        return
    if url.endswith(".css") or url.endswith(".js"):
        headers["Cache-Control"] = "no-cache"


def _weak_etag_revalidation_middleware(wsgi_app: Any) -> Any:
    """``If-None-Match`` 의 ``W/`` 접두어를 벗겨 **weak 비교**를 복원한다 (RFC 7232 §2.3.2).

    증상(2026-09-11 운영·스테이징 동일 실측): 브라우저가 받은 ETag 를 그대로 되돌려도
    304 가 아니라 200 + 전체 본문이 온다. ``W/`` 세 글자만 떼면 304 다.

    ```
    GET  /static/js/runtime/erp-shell.js        -> ETag: W/"6aa37651-9703"  (Content-Encoding: gzip)
    GET  + If-None-Match: W/"6aa37651-9703"     -> 200, 38,659 bytes
    GET  + If-None-Match:   "6aa37651-9703"     -> 304, 0 bytes
    ```

    압축은 ETag 를 **weak 변형**으로 만들므로 앞단(압축 계층·엣지)이 ``W/`` 를 붙이는 것은
    옳다. 틀린 쪽은 비교다 — ``If-None-Match`` 는 규격상 **weak 비교**라 ``W/"x"`` 가 ``"x"``
    와 일치해야 하는데, 정적 파일을 서빙하는 계층이 문자열을 그대로 견줘 영영 매치되지
    않는다. 그래서 **압축 응답을 받는 실제 브라우저는 재검증할 때마다 전량을 다시 받는다**
    (HEAD 로 ETag 를 모으면 압축이 안 걸려 strong 값이 오므로 이 결함이 안 보인다 — 측정
    함정이다).

    여기서 요청 헤더만 정규화한다. 응답 ETag 는 건드리지 않으므로 브라우저가 저장한 값과
    다음 요청은 그대로고, 바뀌는 것은 **서버가 같다고 인정하는가** 하나뿐이다.

    Args:
        wsgi_app: 감쌀 WSGI 앱.
    """
    def _app(environ: Any, start_response: Any) -> Any:
        header = environ.get("HTTP_IF_NONE_MATCH")
        if header and "W/" in header:
            environ["HTTP_IF_NONE_MATCH"] = header.replace('W/"', '"')
        return wsgi_app(environ, start_response)

    return _app


def _is_current_static_version(app: Flask, path_info: str, query_string: str) -> bool:
    """``?v=`` 값이 그 static 파일의 지금 내용 지문과 같은지.

    값이 없거나 여럿이거나, 경로가 곧은 꼴이 아니거나, 셈하다 오류가 나면 ``False``
    (하루 캐시만 안 주고 응답은 그대로 나간다). 지문은 ``asset_url`` 이 기억한 값을 쓴다.

    Args:
        app: static 폴더와 개발 모드 여부를 읽을 앱.
        path_info: WSGI ``PATH_INFO``(``/static/`` 으로 시작).
        query_string: WSGI ``QUERY_STRING``.
    """
    try:
        values = parse_qs(query_string).get("v", [])
        if len(values) != 1:
            return False
        rel_path = path_info.encode("iso-8859-1", "replace").decode("utf-8", "replace")[len("/static/"):]
        # "a//b" · "a/./b" 같은 변형마다 기억이 늘지 않게 곧은 경로만 본다. 폴더 밖은 safe_join 이 한 번 더 막는다.
        if "\\" in rel_path or rel_path.startswith(("/", "../")) or posixpath.normpath(rel_path) != rel_path:
            return False
        version = static_file_version(app.static_folder or "", rel_path, watch_mtime=bool(app.debug))
    except Exception:
        logger.warning("static 지문 확인 실패 — 하루 캐시 없이 내보낸다: %r", path_info, exc_info=True)
        return False
    return version is not None and values[0] == version


def _versioned_static_cache_middleware(wsgi_app: Any, app: Flask) -> Any:
    """``?v=`` 값이 파일 내용 지문과 같은 css/js 응답에만 하루 캐시를 부여한다.

    WhiteNoise는 파일 단위로 헤더를 미리 계산하므로 요청 쿼리(``?v=``)를 보지 못한다.
    그래서 거기서는 모든 css/js를 ``no-cache``로 둘 수밖에 없고, 그대로 내보내면
    브라우저가 **매 네비게이션마다** css/js를 재검증(304)한다 →
    적은 web 워커에서 정적 요청 폭주 → 탭전환 지연.

    이 미들웨어는 ``?v=``가 :func:`asset_url` 의 지문과 같은 css/js에 한해 응답의
    ``Cache-Control``을 ``max-age``로 바꾼다. 내용이 바뀌면 주소가 바뀌므로 캐시해도
    안전하다. 지문이 다르면(배포가 굴러가는 사이 옛 서버가 새 주소를 받은 때 포함)
    건드리지 않아 ``no-cache`` 로 나간다 — 옛 내용이 새 주소로 하루 박히지 않는다.

    **1시간 → 하루 (2026-09-11).** 사용자 신고 "수집 워크벤치 ↔ ERP 대시보드 탭 왕복이
    느리다"를 재니 대시보드 한 화면이 자산 84개를 싣고 그중 73개가 이 max-age 대상이었다
    (스테이징 실측). 1시간이 지나면 그 73개를 한꺼번에 재검증하는데, 오리진이 싱가포르라
    요청 하나가 왕복 약 0.15초다 — 브라우저 동시 연결 6개로 나눠도 1.8초가 얹힌다.
    하루로 늘리면 근무 시간 안에서는 재검증이 사라진다.

    Args:
        wsgi_app: 감쌀 WSGI 앱(여기서는 WhiteNoise).
        app: static 폴더와 개발 모드 여부를 읽을 앱.
    """
    _CACHE_VALUE = "public, max-age=86400"

    def _app(environ: Any, start_response: Any) -> Any:
        path = (environ.get("PATH_INFO") or "")
        qs = (environ.get("QUERY_STRING") or "")
        is_versioned_css_js = (
            path.startswith("/static/")
            and (path.endswith(".css") or path.endswith(".js"))
            and ("v=" in qs)
        )
        if not is_versioned_css_js:
            return wsgi_app(environ, start_response)

        def _start_response(status: Any, headers: Any, exc_info: Any = None) -> Any:
            # 파일을 내준 응답만 본다(404 주소는 지문을 셈하지도 기억하지도 않는다).
            if str(status)[:3] in ("200", "206", "304") and _is_current_static_version(app, path, qs):
                headers = [(k, v) for (k, v) in headers if k.lower() != "cache-control"]
                headers.append(("Cache-Control", _CACHE_VALUE))
            return start_response(status, headers, exc_info)

        return wsgi_app(environ, _start_response)

    return _app


def apply_proxy_fix(app: Flask) -> None:
    """Trust exactly ``FOMS_TRUSTED_PROXY_HOPS`` ``X-Forwarded-For`` hops.

    ProxyFix rewrites ``request.remote_addr`` to the address recorded ``hops``
    positions from the *right* of ``X-Forwarded-For``. Left-most entries outside
    that window are ignored, so a forged header cannot pick the rate-limit key.

    Args:
        app: The Flask app whose WSGI stack is wrapped in place.

    Returns:
        None. ``app.wsgi_app`` is replaced with the ProxyFix-wrapped callable.

    CLIENT-IP-01 (2026-10-19): hop parsing, the boot-time config log, the
    ``x_prefix=0`` hardening and the per-request "client IP looks untrusted"
    warning live in :mod:`foms.platform.client_ip_trust`. The hop count is still
    unmeasured on Railway — staging showed ``remote_addr`` changing on every
    request from one PC. See ``docs/specs/2026-10-19-client-ip-behind-proxy_SPEC.md``
    before changing the default.
    """
    hops, source = resolve_trusted_proxy_hops()
    app.wsgi_app = wrap_proxy_fix(app.wsgi_app, hops=hops)
    log_proxy_trust_config(hops, source)


def build_app(*, socketio_available: bool) -> AppFactoryResult:
    """Build the root Flask app while preserving the existing runtime order."""
    # AUDIT-LOG T1: gunicorn 경로(app.py → build_app)에는 지금까지 로깅 설정이
    # 없어 INFO가 전량 소실됐다. 멱등이라 run.py 선호출/재초기화와 안전하게 겹친다.
    configure_logging()
    # AUDIT-LOG T10: SENTRY_DSN env가 있을 때만 초기화(없으면 sentry_sdk import조차
    # 하지 않는 완전 no-op). FlaskIntegration은 Flask 시그널에 붙으므로 앱 생성 전
    # 초기화로 충분하다.
    init_sentry()

    app = Flask("app")

    # ERP 셸 fragment 조건부 304(erp_shell_http.apply_erp_shell_fragment_headers)는
    # 압축 응답에서 Flask-Compress의 ETag 재작성("abc"→"abc:br")+조건부 재평가에
    # 의존한다. 이 값이 꺼지면 하트비트 304가 소리 없이 영구 200(641KB 재전송)으로
    # 퇴화하므로 명시 고정한다.
    app.config["COMPRESS_EVALUATE_CONDITIONAL_REQUEST"] = True
    Compress(app)
    # HTML 줄 앞 들여쓰기 제거 — Flask 는 after_request 를 등록 역순으로 돌리므로
    # Compress 뒤에 등록해야 "트림 → 압축" 순서가 된다(압축 대상이 이미 줄어든다).
    install_html_indentation_trimmer(app)

    is_production = (
        os.environ.get("FLASK_ENV") == "production"
        or os.environ.get("RAILWAY_ENVIRONMENT") == "production"
    )
    app.wsgi_app = WhiteNoise(
        app.wsgi_app,
        root="static/",
        prefix="static/",
        autorefresh=not is_production,
        max_age=31536000 if is_production else 0,
        add_headers_function=_add_static_response_headers,
    )
    # 버전된(?v=) css/js는 매 네비게이션 재검증(304) 대신 단기 캐시 → 정적 요청 폭주 완화.
    app.wsgi_app = _versioned_static_cache_middleware(app.wsgi_app, app)
    # 재검증이 실제로 0바이트가 되게 한다 — 압축 응답의 weak ETag 가 strong 비교에 걸려
    # 지금까지 304 대신 200 전량이 나갔다(2026-09-11 실측). 캐시 만료 뒤 첫 요청의 비용이
    # 여기서 갈린다. **정적 캐시 미들웨어 바깥**에 둬 모든 경로의 요청 헤더를 덮는다.
    app.wsgi_app = _weak_etag_revalidation_middleware(app.wsgi_app)

    # P0-22: deployed(Railway/production) 에서 SECRET_KEY 가 absent/known-default/short 이면
    # 하드코딩 fallback 없이 기동을 막는다. 비-deployed dev 만 dev key 를 허용한다.
    is_railway = bool(os.environ.get("RAILWAY_ENVIRONMENT"))
    app.secret_key = resolve_legacy_secret(deployed=(is_production or is_railway))
    # SESSION-SIGNING-SECRET-01: 상태기계 기반 rotating session interface 배선. runtime 이
    # 아직 미engaged(FOMS_SIGNING_KEY_CURRENT 부재)이면 legacy raw-key 로 byte-identical 동작.
    install_rotating_session_interface(app)

    app.config["SESSION_COOKIE_NAME"] = "session_staging"
    if is_production or is_railway:
        app.config["SESSION_COOKIE_SECURE"] = True
        app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    session_days = int(os.environ.get("FOMS_SESSION_DAYS", "30") or "30")
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=max(1, session_days))
    # SESSION-COOKIE-01: 갱신 전용 Set-Cookie 를 끈다. permanent 세션에 이 값이 True 면
    # Flask 는 세션을 안 고친 응답에도 쿠키를 다시 쓰는데, 그 값은 그 요청이 시작될 때의
    # 스냅샷이다. 탭마다 도는 폴링(알림 배지 등)이 나중에 응답하면서 방금 심은 세션 값을
    # 덮어 지웠다(2026-09-09 CSRF seed 증발 → 저장 전부 403). 만료 슬라이딩은 LAST-SEEN-01
    # 터치(5분마다 세션 쓰기 → 쿠키 재발급)가 대신 유지한다.
    app.config["SESSION_REFRESH_EACH_REQUEST"] = False

    # 주문 저장 덮어쓰기 막기 스위치(기본 꺼짐). 이은 주소: PUT /api/orders/<id>/structured.
    app.config["REV_IF_MATCH_ENFORCED"] = (
        os.environ.get("REV_IF_MATCH_ENFORCED", "").strip().lower() in ("1", "true", "yes", "on")
    )

    trust_proxy = os.environ.get("TRUST_PROXY", "").lower() in ("1", "true", "yes")
    if trust_proxy or is_production:
        apply_proxy_fix(app)

    blueprint_bindings = register_blueprints(app)

    realtime_bindings = init_realtime_bootstrap(
        app,
        redis_url=os.environ.get("REDIS_URL"),
        socketio_available=socketio_available,
        init_limiter=init_limiter,
        register_realtime_socketio_handlers=blueprint_bindings.register_realtime_socketio_handlers,
    )

    app.config["TEMPLATES_AUTO_RELOAD"] = not (is_production or is_railway)
    app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
    # REQUEST-LIMIT-01 (P1-31): global body ceiling 50 MiB + 256 KiB overhead
    # (was 500 MiB) plus per-route pre-parse caps and leak-free form parsing.
    app.config["MAX_CONTENT_LENGTH"] = GLOBAL_BODY_CAP
    app.request_class = FomsRequest
    register_request_limits(app)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    register_http_bootstrap(
        app,
        get_user_by_id=blueprint_bindings.get_user_by_id,
        is_production=is_production,
        # RESP-HEADERS-01: HSTS 는 SESSION_COOKIE_SECURE 와 같은 기준(배포 환경)에서만.
        deployed=(is_production or is_railway),
        close_db=close_db,
        close_wdcalculator_db=close_wdcalculator_db,
        register_context_processors=register_context_processors,
    )
    install_hold_question(app)  # 위의 고리보다 먼저 돈다. 바꾼 답에도 요청 번호 · 보안 머리글이 붙는다
    install_hold_notice(app)
    # get_db() 를 안 부른 요청(로그인 없는 공유 링크 등)도 끝나면 DB 연결을 돌려놓는다(DB-LEAK 11-08).
    request_started.connect(mark_request_db_state, app)
    app.teardown_request(release_request_db_session)

    # WRITE-GUARD-01: 공용 CSRF+Origin before_request 가드 + csrf_token context processor.
    # (manifest 부재 시 여기서 loud fail — startup 차단.)
    register_write_guard(app)

    # AUTH-01: §2.1 권한 정책 before_request 가드 + policy_can template helper.
    # (URL-map manifest 부재 시 loud fail — startup 차단.)
    register_order_mutation_policy(app)

    # 파일 올리기는 권한 · CSRF · 정책 가드를 다 지난 뒤(= 앱 단위 before_request 맨 끝)에 연 트랜잭션을 닫고 본문을 읽는다.
    # 느린 회선의 업로드가 DB 연결을 'idle in transaction' 으로 붙잡지 않게 한다. 반드시 위 가드 등록 뒤여야 한다.
    app.before_request(release_tx_before_upload_body)

    # TEMPLATE-WARM-01: 무거운 템플릿을 미리 컴파일한다. Jinja 는 프로세스마다 첫 렌더에서
    # 한 번 컴파일하므로, 재배포 직후 각 프로세스의 **첫 방문자**가 그 값을 혼자 치른다
    # (2026-09-12 운영 실측 `wb_template` 594ms / 9ms / 551ms). dev 는 건너뛴다 —
    # TEMPLATES_AUTO_RELOAD 가 켜져 있어 파일을 고치면 어차피 다시 컴파일한다.
    # HTML 을 그리지 않는 WORKER 자식들도 건너뛴다(감독자가 SKIP_ENV 를 심는다).
    if (is_production or is_railway) and not warm_skipped():
        warm_templates(app, names_to_warm(area_switch.in_use(app)))

    # REQ-DIAG-01: 모든 요청의 공통 구간(before_request·컨텍스트 프로세서·렌더·템플릿 컴파일·
    # SQL·새 DB 연결·CPU·전체 GC)을 잰다. 400ms 넘는 요청의 req_duration 로그와 HTML 응답
    # 헤더에 실린다(진단 전용). 2026-09-09 부터 HTML 에만 생긴 꼬리를 가르기 위한 것이다.
    install_request_phase_profile(app, engine=main_db_engine)

    # DB-LEAK-01: 돌려놓지 않아 GC 가 치운 연결의 꺼낸 자리를 남긴다(기록 전용).
    # 2026-10-06 부터 운영 web 의 `QueuePool Exception during reset` 하루 1건꼴의 범인 찾기.
    install_db_leak_trace(main_db_engine)

    return AppFactoryResult(app=app, socketio=realtime_bindings.socketio)
