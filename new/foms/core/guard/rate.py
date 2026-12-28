"""한 사람이 짧은 동안 너무 많이 부르면 막는다.

횟수는 ``REDIS_URL`` 이 있으면 Redis 에, 없으면 프로세스 메모리에 센다. Redis 가 끊기면 메모리로 옮겨 세고
요청은 그대로 받는다. 횟수를 못 센다고 화면이 멈추면 안 되기 때문이다. 대신 옮겨 간 사실을 로그와 Sentry 에 한 번 알린다.
"""

from __future__ import annotations

import hashlib
import logging
import os
from typing import Any

from flask import request, session
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from foms.core.login.lock_keys import sign_rate_bucket
from foms.core.login.lockout import login_bucket_key

__all__ = ["init_limiter"]
logger = logging.getLogger("foms.services.rate_limit")

# 한도마다 환경변수를 두었다. 아침에 로그인이 몰리는 것처럼 현장에서만 드러나는 일이 있어, 배포하지 않고도 넓힐 수 있어야 한다.

#: 로그인 한도. 사람이 잘못 치고 다시 누르는 것은 1분에 10번이면 넉넉하고, 비밀번호를 맞혀 보는 프로그램은 여기서 막힌다.
#: 1시간 100번은 천천히 맞혀 보는 것까지 막는다.
LOGIN_RATE_LIMIT_ENV = "FOMS_LOGIN_RATE_LIMIT"
DEFAULT_LOGIN_RATE_LIMIT = "10 per minute;100 per hour"

#: AI 상담팀원 PC 가 켜고 끄는 스위치를 읽는 주소. PC 하나가 몇 초마다 물어도 1분에 30번 안이다.
PC_SWITCH_RATE_LIMIT_ENV = "FOMS_CS_PC_SWITCH_RATE_LIMIT"
DEFAULT_PC_SWITCH_RATE_LIMIT = "30 per minute"
PC_SWITCH_ENDPOINT = "cs_agent_pc.cs_agent_pc_switch"

#: 고객이 공유 링크에서 도면을 한 장으로 모아 받는 주소. 큰 원본을 읽어 줄이느라 서버의 메모리와 계산을 많이 쓴다.
#: 그래서 링크마다, 또 손님 주소마다 센다. 매장이나 통신사 주소는 여러 고객이 함께 쓰므로 주소 쪽을 더 넉넉하게 둔다.
SHARE_SHEET_RATE_LIMIT_ENV = "FOMS_SHARE_SHEET_RATE_LIMIT"
DEFAULT_SHARE_SHEET_RATE_LIMIT = "10 per minute;100 per hour"
SHARE_SHEET_IP_RATE_LIMIT_ENV = "FOMS_SHARE_SHEET_IP_RATE_LIMIT"
DEFAULT_SHARE_SHEET_IP_RATE_LIMIT = "30 per minute;300 per hour"
SHARE_SHEET_ENDPOINT = "share_view.download_shared_drawings_sheet"

#: 배포한 서버가 살아 있는지 Railway 가 물어보는 주소.
HEALTHZ_ENDPOINT = "health.healthz"

#: 로그인에 성공하면 다른 화면으로 보낸다(302). 실패하면 로그인 화면을 다시 그리거나(200) 잠겼다고 답한다(429).
_LOGIN_SUCCESS_STATUS = 302

#: flask-limiter 가 쓰는 로거 이름. 꾸러미를 올렸을 때 이름이 바뀌면 저장소 장애를 알 수 없게 되므로 시험이 이 값으로 확인한다.
FLASK_LIMITER_LOGGER_NAME = "flask-limiter"


def _capture_sentry_event(message: str, storage_scheme: str) -> bool:
    """Sentry 가 켜져 있으면 알림을 하나 보내고 True 를 답한다. 비밀값이 든 저장소 주소는 싣지 않는다."""
    try:
        import sentry_sdk  # noqa: PLC0415 — Sentry 를 쓰지 않는 곳에서는 꾸러미가 없어도 돌아야 한다
    except ImportError:
        return False
    try:
        if not sentry_sdk.get_client().is_active():
            return False
        # 따로 범위를 열지 않으면 이 꼬리표가 뒤에 나가는 다른 알림에도 붙는다.
        with sentry_sdk.new_scope() as scope:
            scope.set_tag("rate_limit_storage", storage_scheme)
            sentry_sdk.capture_message(message, level="warning")
    except (AttributeError, TypeError, ValueError):
        # Sentry 꾸러미의 판이 달라 부르는 법이 안 맞을 때다. 알림을 못 보내도 요청은 받아야 한다.
        logger.warning("Sentry 이벤트 전송 실패 — 로그만 남는다", exc_info=True)
        return False
    return True


class _StorageFallbackAlert(logging.Handler):
    """횟수를 세던 Redis 가 끊겨 메모리로 옮겨 가는 순간을 한 번만 알린다.

    메모리로 옮겨 가면 서버마다 따로 세어 한도가 사실상 풀리는데, flask-limiter 는 제 로그에만 적는다.
    그래서 그 로거에 귀를 달아 둔다. flask-limiter 는 로그를 먼저 적고 나서 ``_storage_dead`` 를 켠다.
    로그가 왔는데 아직 꺼져 있으면 방금 옮겨 간 것이고, 켜져 있으면 이미 알린 장애다. 저장소가 살아나면 스스로
    꺼지므로 다음 장애 때 다시 알린다. 로그 글은 견주지 않는다. 꾸러미가 글을 바꿔도 알림은 나가야 한다.
    """

    def __init__(self, limiter: Any, storage_scheme: str) -> None:
        super().__init__(level=logging.WARNING)
        self._limiter = limiter
        self._storage_scheme = storage_scheme

    def emit(self, record: logging.LogRecord) -> None:
        if getattr(self._limiter, "_storage_dead", False):
            return
        logger.warning(
            "레이트리미터 저장소 장애 — 인메모리 폴백으로 떨어졌다(한도가 replica 별로 쪼개진다). "
            "storage=%s detail=%s",
            self._storage_scheme,
            str(record.msg),
        )
        _capture_sentry_event(
            f"rate limiter fell back to in-memory storage (storage={self._storage_scheme})",
            self._storage_scheme,
        )


def _install_storage_fallback_alert(limiter: Any, storage_scheme: str) -> None:
    """저장소 장애 알림을 flask-limiter 의 로거에 단다.

    로거는 프로세스에 하나라, 앱을 다시 만들 때 먼저 단 것을 떼지 않으면 같은 장애를 여러 번 알린다.
    """
    target = getattr(limiter, "logger", None)
    if target is None:
        return
    for existing in list(target.handlers):
        if isinstance(existing, _StorageFallbackAlert):
            target.removeHandler(existing)
            existing.close()
    target.addHandler(_StorageFallbackAlert(limiter, storage_scheme))


def _limit_from_env(name: str, default: str) -> str:
    return (os.environ.get(name) or "").strip() or default


def _login_attempt_failed(response: Any) -> bool:
    """로그인에 실패한 답인가. 실패한 것만 한도에서 깎는다.

    비밀번호를 맞혀 보면 실패가 쌓인다. 성공까지 세면 태블릿 하나를 여럿이 돌아가며 쓰는 현장에서 멀쩡한 로그인이 막힌다.
    """
    return getattr(response, "status_code", 0) != _LOGIN_SUCCESS_STATUS


def _bind_login_rate_limit(app: Any, limiter: Any) -> None:
    """로그인 한도를 건다. 아이디와 손님 주소로 센다.

    로그인 전에는 쿠키를 마음대로 바꿔 보낼 수 있다. 공용 한도처럼 쿠키로 세면 쿠키를 갈아 끼울 때마다 0 부터 다시 센다.
    """
    view = app.view_functions.get("auth.login")
    if view is None:
        return
    app.view_functions["auth.login"] = limiter.limit(
        _limit_from_env(LOGIN_RATE_LIMIT_ENV, DEFAULT_LOGIN_RATE_LIMIT),
        methods=["POST"],
        key_func=login_bucket_key,
        deduct_when=_login_attempt_failed,
    )(view)


def _bind_pc_switch_rate_limit(app: Any, limiter: Any) -> None:
    """PC 스위치 주소에 한도를 건다. 로그인 없이 부르는 주소라, 로그인 한도와 같은 까닭으로 손님 주소로만 센다.

    따로 건 한도는 공용 한도를 대신한다. 몇 초마다 묻는 PC 가 하루 한도에 걸리지 않는다.
    """
    view = app.view_functions.get(PC_SWITCH_ENDPOINT)
    if view is None:
        return
    limit = _limit_from_env(PC_SWITCH_RATE_LIMIT_ENV, DEFAULT_PC_SWITCH_RATE_LIMIT)
    app.view_functions[PC_SWITCH_ENDPOINT] = limiter.limit(limit, key_func=get_remote_address)(view)


def share_sheet_token_rate_key() -> str:
    """공유 링크마다 세는 이름. 링크만 알면 도면을 볼 수 있으므로 토큰은 해시로 바꿔 적는다."""
    token = str((request.view_args or {}).get("token") or "")
    if not token:
        return f"share-sheet-tok:none:{get_remote_address()}"
    return "share-sheet-tok:" + hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


def share_sheet_ip_rate_key() -> str:
    """공유 링크를 여는 손님 주소마다 세는 이름."""
    return f"share-sheet-ip:{get_remote_address()}"


def _bind_share_sheet_rate_limit(app: Any, limiter: Any) -> None:
    """도면을 한 장으로 모아 주는 주소에 한도 둘을 건다. 하나라도 넘으면 막는다."""
    view = app.view_functions.get(SHARE_SHEET_ENDPOINT)
    if view is None:
        return
    token_limit = _limit_from_env(SHARE_SHEET_RATE_LIMIT_ENV, DEFAULT_SHARE_SHEET_RATE_LIMIT)
    ip_limit = _limit_from_env(SHARE_SHEET_IP_RATE_LIMIT_ENV, DEFAULT_SHARE_SHEET_IP_RATE_LIMIT)
    limited = limiter.limit(token_limit, key_func=share_sheet_token_rate_key)(view)
    limited = limiter.limit(ip_limit, key_func=share_sheet_ip_rate_key)(limited)
    app.view_functions[SHARE_SHEET_ENDPOINT] = limited


def _exempt_liveness_probe(app: Any, limiter: Any) -> None:
    """살아 있는지 물어보는 주소는 세지 않는다.

    Railway 는 늘 같은 주소에서 물어 하루 한도가 금세 찬다. 한도가 차면 새로 올린 서버가 429 를 받아
    죽은 것으로 여겨지고, 그날 배포가 모두 실패한다. 이 주소는 DB 도 로그인도 보지 않으니 막을 까닭이 없다.
    """
    view = app.view_functions.get(HEALTHZ_ENDPOINT)
    if view is not None:
        limiter.exempt(view)


def _visitor_key(app: Any) -> str:
    """공용 한도를 누구 몫으로 셀지 정한다. 로그인한 사람, 세션 쿠키, 손님 주소 차례로 본다."""
    try:
        user_id = session.get("user_id")
        if user_id:
            return f"user:{user_id}"
    except Exception:  # noqa: BLE001, S110 — 누구인지 못 읽어도 다음 것으로 세면 된다
        pass  # failopen: intentional: 누구인지 못 읽으면 쿠키로 센다
    try:
        raw_cookie = request.cookies.get(app.config.get("SESSION_COOKIE_NAME", "session"), "").strip()
        if raw_cookie:
            return f"sess:{hashlib.sha1(raw_cookie.encode('utf-8')).hexdigest()[:16]}"
    except Exception:  # noqa: BLE001, S110 — 쿠키를 못 읽어도 손님 주소로 세면 된다
        pass  # failopen: intentional: 쿠키를 못 읽으면 손님 주소로 센다
    # X-Forwarded-For 머리글은 직접 읽지 않는다. 손님이 앞쪽에 아무 주소나 적어 남의 몫으로 셀 수 있다.
    # 여기 오는 주소는 믿는 중계 서버의 수만큼만 되짚어 ProxyFix 가 정한 것이다.
    return get_remote_address()


def _default_limits() -> list[str]:
    raw = os.environ.get("FLASK_DEFAULT_RATE_LIMITS", "5000 per day,1200 per hour")
    limits = [value.strip() for value in raw.split(",") if value.strip()]
    return limits or ["5000 per day", "1200 per hour"]


def _report_limiter_storage(storage_scheme: str) -> None:
    """횟수를 어디에 세는지 서버가 켜질 때 로그에 남긴다.

    로그인 잠금도 같은 저장소를 쓴다. 배포한 서버가 메모리에 세면 프로세스마다 따로 세어, 여러 번 틀려도
    잠기지 않는다. 그래서 그때는 경고로 적는다.
    """
    deployed = bool(os.environ.get("RAILWAY_ENVIRONMENT")) or os.environ.get("FLASK_ENV") == "production"
    if deployed and storage_scheme == "memory":
        logger.warning(
            "레이트리미터·로그인 잠금 저장소가 프로세스 메모리다 — 워커마다 카운터가 따로라 "
            "잠금과 한도가 사실상 꺼진다. REDIS_URL 을 확인하라. storage=%s",
            storage_scheme,
        )
        return
    logger.info("레이트리미터·로그인 잠금 저장소 storage=%s", storage_scheme)


def init_limiter(app: Any) -> Limiter:
    """앱에 요청 한도를 건다. 주소마다 따로 거는 한도는 화면을 모두 등록한 뒤라야 걸리므로 맨 나중에 부른다."""
    redis_url = os.environ.get("REDIS_URL")

    def rate_limit_key() -> str:
        return sign_rate_bucket(_visitor_key(app))

    limiter = Limiter(
        rate_limit_key,
        app=app,
        storage_uri=redis_url or "memory://",
        default_limits=_default_limits(),
        # 기다리는 시간을 정하지 않으면 Redis 가 답이 없을 때 모든 요청이 함께 멈춘다.
        storage_options={"socket_connect_timeout": 2, "socket_timeout": 2} if redis_url else {},
        swallow_errors=True,
        in_memory_fallback_enabled=True,
    )

    # 주소 앞의 종류만 남긴다. 주소에는 비밀번호가 들어 있다.
    storage_scheme = redis_url.split("://", 1)[0] if redis_url else "memory"
    _install_storage_fallback_alert(limiter, storage_scheme)
    _report_limiter_storage(storage_scheme)
    _bind_login_rate_limit(app, limiter)
    _bind_pc_switch_rate_limit(app, limiter)
    _bind_share_sheet_rate_limit(app, limiter)
    _exempt_liveness_probe(app, limiter)
    return limiter
