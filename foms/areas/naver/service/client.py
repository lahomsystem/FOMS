"""네이버 커머스 API 를 부르는 한 문. 토큰을 챙기고, 요청을 보내고, 다시 보낼지 정한다."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import os
import time
from typing import Any, Optional

import requests

from foms.areas.naver.service.client_base import (
    BACKOFF_BASE_SECONDS,
    BACKOFF_CAP_SECONDS,
    BASE_URL,
    CHECK_FIRST,
    CLAIM_CALL_SPACER,
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT_SECONDS,
    QUOTA_LIMIT_HEADER,
    RATE_LIMIT_BURST_HEADER,
    RATE_LIMIT_REMAINING_HEADER,
    RATE_LIMIT_REPLENISH_HEADER,
    RATE_LIMIT_RETRY_DELAY_SECONDS,
    RATE_LIMIT_WARN_REMAINING,
    RETRYABLE_STATUS,
    TOKEN_REFRESH_MARGIN_SECONDS,
    CallSpacer,
    NaverCommerceAuthError,
    NaverCommerceError,
    NaverCommerceHTTPError,
    TokenCache,
    header_int,
    header_text,
    build_signature,
    default_token_cache,
)
from foms.areas.naver.service.client_claims import ClaimCalls
from foms.areas.naver.service.client_dispatch import DispatchCalls
from foms.areas.naver.service.client_orders import OrderCalls
from foms.areas.naver.service.client_settle import SettleCalls
from foms.core.cache import cache_name

logger = logging.getLogger("foms.services.integrations.naver_commerce.client")

_CUT_OFF = f"네이버와 연결이 끊겼습니다. {CHECK_FIRST}"
_UNREADABLE = f"네이버의 답을 읽지 못했습니다. {CHECK_FIRST}"


@dataclasses.dataclass
class _Tries:
    """요청 하나를 몇 번 다시 보냈는지, 더 보내도 되는지."""

    retry: bool
    token_left: bool
    rate_limit_left: bool
    attempt: int = 0


class NaverCommerceClient(OrderCalls, DispatchCalls, ClaimCalls, SettleCalls):
    """네이버 커머스 API 클라이언트. 모든 호출이 :meth:`_request` 하나를 거쳐 나간다.

    네이버가 허락한 IP 에서 도는 WORKER 에서만 만든다. 스레드 여럿이 한 개를 나눠 쓰지 않는다.
    """

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        *,
        base_url: str = BASE_URL,
        token_cache: Optional[TokenCache] = None,
        transport: Optional[Any] = None,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        sleep: Any = time.sleep,
        claim_spacer: Optional[CallSpacer] = None,
    ) -> None:
        """인증 값은 인자로 받은 것을 먼저 쓰고, 없으면 환경변수에서 읽는다. 저장소에는 두지 않는다.

        Args:
            client_id: 없으면 ``NAVER_COMMERCE_CLIENT_ID``.
            client_secret: 없으면 ``NAVER_COMMERCE_CLIENT_SECRET``.
            base_url: API 주소의 앞부분. 테스트할 때만 바꾼다.
            token_cache: 토큰 저장소. 기본은 Redis(없으면 메모리).
            transport: ``request(method, url, **kwargs)`` 를 가진 객체(기본 ``requests.Session``).
            timeout: 답을 기다리는 시간(초).
            max_retries: 다시 보내는 횟수. 처음 보낸 것은 세지 않는다.
            sleep: 다시 보내기 전이나 간격을 벌릴 때 쉬는 함수. 테스트에서 바꿔 넣는다.
            claim_spacer: 클레임 호출 간격 조절기. 없으면 프로세스가 함께 쓰는
                :data:`CLAIM_CALL_SPACER`. 테스트는 가짜 시계로 만든 것을 넣는다.
        """
        self.client_id = (
            client_id if client_id is not None
            else os.environ.get("NAVER_COMMERCE_CLIENT_ID", "")  # noqa: FOMS1 — 회사 표에 아직 네이버 열쇠 칸이 없다
        )
        self._client_secret = (
            client_secret if client_secret is not None
            else os.environ.get("NAVER_COMMERCE_CLIENT_SECRET", "")  # noqa: FOMS1 — 회사 표에 아직 네이버 열쇠 칸이 없다
        )
        self.base_url = base_url.rstrip("/")
        self._cache = token_cache if token_cache is not None else default_token_cache()
        self._transport = transport
        self._timeout = timeout
        self._max_retries = max_retries
        self._sleep = sleep
        self._claim_spacer = claim_spacer if claim_spacer is not None else CLAIM_CALL_SPACER
        #: 마지막 응답의 시간당 할당 헤더(``gncp-gw-quota-limit``). 이 클래스는 적어 두기만 한다.
        #: 값이 있으면 벌칙으로 제한이 걸린 것이라, 여러 번 이어 부르는 정산 동기화가 이 값을 보고
        #: 바로 멈춘다. 헤더가 없는 응답을 받으면 다시 ``None`` 이 된다.
        self.last_quota_limit_header: Optional[str] = None

    @property
    def _cache_key(self) -> str:
        """client_id 를 해시해 캐시 키를 만든다. 원래 값은 Redis 에 남기지 않는다."""
        digest = hashlib.sha256(self.client_id.encode("utf-8")).hexdigest()[:16]
        return cache_name("naver_commerce", "token", digest)

    def get_access_token(self, *, force_refresh: bool = False) -> str:
        """쓸 수 있는 액세스 토큰을 준다. 캐시에 있으면 새로 받지 않는다.

        Args:
            force_refresh: True 면 캐시를 보지 않고 새로 받는다. 401 을 받았을 때 쓴다.

        Returns:
            Bearer 토큰 문자열.

        Raises:
            NaverCommerceAuthError: 발급 응답에 ``access_token`` 이 없을 때.
            NaverCommerceConfigError: 인증 값이 없거나 형식이 틀렸을 때.
        """
        if not force_refresh:
            cached = self._cache.get(self._cache_key)
            if cached:
                return cached
        token, expires_in = self._issue_token()
        ttl = max(60, int(expires_in) - TOKEN_REFRESH_MARGIN_SECONDS)
        self._cache.set(self._cache_key, token, ttl)
        return token

    def _issue_token(self) -> tuple[str, int]:
        """토큰을 새로 받아 ``(토큰, 유효한 초)`` 로 돌려준다."""
        timestamp_ms = int(time.time() * 1000)
        form = {
            "client_id": self.client_id,
            "timestamp": timestamp_ms,
            "client_secret_sign": build_signature(self.client_id, self._client_secret, timestamp_ms),
            "grant_type": "client_credentials",
            "type": "SELF",
        }
        payload = self._request(
            "POST", "/v1/oauth2/token",
            data=form,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            authenticated=False,
        )
        token = payload.get("access_token")
        if not token:
            raise NaverCommerceAuthError(
                f"토큰 발급 응답에 access_token 이 없다: {json.dumps(payload, ensure_ascii=False)[:300]}"
            )
        return str(token), int(payload.get("expires_in") or 3600)

    def _session(self) -> Any:
        """요청을 보낼 객체를 준다. 넘겨받은 것이 없으면 requests 세션을 만든다."""
        if self._transport is None:
            self._transport = requests.Session()
        return self._transport

    def _request(self, method: str, path: str, *, params: Optional[dict] = None,
                 data: Optional[dict] = None, json_body: Optional[dict] = None,
                 headers: Optional[dict] = None, authenticated: bool = True,
                 retry: bool = True, throttle: bool = False) -> dict:
        """API 를 한 번 부르고 답을 dict 로 돌려준다. 다시 보낼지는 :meth:`_send_again` 이 정한다.

        ``retry=False`` 는 되돌릴 수 없는 클레임 호출에 쓴다. 답을 못 받았어도 네이버는 이미
        처리했을 수 있어, 그대로 다시 보내면 클레임이 두 번 생긴다.
        ``throttle=True`` 면 보낼 때마다(다시 보낼 때도) :class:`CallSpacer` 에서 차례를 받아
        앞 클레임 호출과 간격을 벌린다.

        Raises:
            NaverCommerceHTTPError: 다시 보내도 안 되거나 다시 보낼 수 없는 오류 응답.
            NaverCommerceAuthError: 토큰을 다시 받은 뒤에도 401.
        """
        url = f"{self.base_url}{path}"
        request_headers = dict(headers or {})
        tries = _Tries(retry=retry, token_left=authenticated, rate_limit_left=not retry)
        while True:
            if authenticated:
                request_headers["Authorization"] = f"Bearer {self.get_access_token()}"
            if throttle:
                self._wait_for_claim_slot(method, path)
            try:
                response = self._session().request(
                    method, url, params=params, data=data, json=json_body,
                    headers=request_headers, timeout=self._timeout,
                )
            except Exception as exc:  # noqa: BLE001 — 끊김 · 시간 초과를 우리 오류로 바꾼다
                if not self._retry_later(tries, reason=str(exc)):
                    logger.warning("[NAVER] %s %s 네트워크 실패: %s", method, url, exc)
                    raise NaverCommerceError(_CUT_OFF) from exc
                continue
            status = int(getattr(response, "status_code", 0))
            self.last_quota_limit_header = header_text(response, QUOTA_LIMIT_HEADER)
            self._log_rate_limit(response, method=method, path=path, status=status)
            if 200 <= status < 300:
                return self._parse_json(response, url)
            body = self._body_text(response)
            if self._send_again(tries, status, method=method, path=path):
                continue
            if status == 401:
                raise NaverCommerceAuthError(f"{method} {url} 인증 실패(401): {body[:300]}")
            raise NaverCommerceHTTPError(status, body, url=url)

    def _send_again(self, tries: _Tries, status: int, *, method: str, path: str) -> bool:
        """오류 응답을 받은 요청을 다시 보낼지 정하고, 보낼 것이면 필요한 만큼 쉰다.

        401 은 토큰을 새로 받아 한 번만 다시 보낸다. 429 는 네이버가 처리하기 전에 돌려보낸
        것이라 ``retry=False`` 인 호출도 한 번은 다시 보낸다.
        """
        if status == 401 and tries.token_left:
            tries.token_left = False
            logger.info("[NAVER] 401 — 토큰 강제 재발급 후 1회 재시도")
            self.get_access_token(force_refresh=True)
            return True
        if status == 429 and tries.rate_limit_left:
            tries.rate_limit_left = False
            logger.warning(
                "[NAVER] 429 rate limit — %.1fs 쉬고 1회만 재전송 (%s %s)",
                RATE_LIMIT_RETRY_DELAY_SECONDS, method, path)
            self._sleep(RATE_LIMIT_RETRY_DELAY_SECONDS)
            return True
        return status in RETRYABLE_STATUS and self._retry_later(tries, reason=f"HTTP {status}")

    def _retry_later(self, tries: _Tries, *, reason: str) -> bool:
        """재시도 횟수가 남았으면 쉬고 ``True`` 를 준다."""
        if not tries.retry or tries.attempt >= self._max_retries:
            return False
        tries.attempt += 1
        self._backoff(tries.attempt, reason=reason)
        return True

    def _wait_for_claim_slot(self, method: str, path: str) -> float:
        """클레임을 보낼 차례를 받고 그때까지 쉰다. 쉬는 동안 조절기를 잠가 두지 않는다.

        Args:
            method: 로그에 적을 HTTP 메서드.
            path: 로그에 적을 호출 경로.

        Returns:
            기다린 초. 바로 보냈으면 0.
        """
        delay = self._claim_spacer.reserve()
        if delay > 0:
            logger.info("[NAVER] 클레임 호출 간격 조절 %.2fs 대기 (%s %s)", delay, method, path)
            self._sleep(delay)
        return delay

    def _log_rate_limit(self, response: Any, *, method: str, path: str,
                        status: int) -> None:
        """응답 헤더에 실려 온 호출 한도를 로그에 남긴다. 호출 동작은 바꾸지 않는다.

        토큰 발급이나 테스트처럼 한도 헤더가 없는 응답도 있다. 그때마다 쓸모없는 로그가 쌓이지
        않도록, 헤더가 없으면 아무것도 남기지 않는다. 헤더를 읽다가 실패해도 예외를 올리지 않고
        debug 로그만 남긴다. 로그 때문에 본 호출이 막히면 안 된다.

        Args:
            response: 받은 응답.
            method: 로그에 적을 HTTP 메서드.
            path: 로그에 적을 호출 경로.
            status: 응답 상태 코드. 429 는 남은 횟수와 상관없이 경고로 남긴다.
        """
        try:
            remaining = header_int(response, RATE_LIMIT_REMAINING_HEADER)
            replenish = header_int(response, RATE_LIMIT_REPLENISH_HEADER)
            burst = header_int(response, RATE_LIMIT_BURST_HEADER)
        except Exception as exc:  # noqa: BLE001 — 진단 실패가 API 호출을 깨지 않게
            logger.debug("[NAVER] 한도 헤더 추출 실패(무시): %s", exc, exc_info=True)
            return
        if remaining is None and replenish is None and burst is None:
            return
        line = "[NAVER] 호출 한도 %s %s status=%d 남음=%s 초당배정=%s 버스트=%s"
        args = (method, path, status,
                "?" if remaining is None else remaining,
                "?" if replenish is None else replenish,
                "?" if burst is None else burst)
        if status == 429 or (remaining is not None and remaining <= RATE_LIMIT_WARN_REMAINING):
            logger.warning(line, *args)
        else:
            logger.debug(line, *args)

    def _backoff(self, attempt: int, *, reason: str) -> None:
        """다시 보내기 전에 쉰다. 횟수마다 두 배로 길어지되 상한이 있고, 까닭을 로그에 남긴다."""
        delay = min(BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)), BACKOFF_CAP_SECONDS)
        logger.warning("[NAVER] 재시도 %d회차 %.1fs 대기 (%s)", attempt, delay, reason)
        self._sleep(delay)

    @staticmethod
    def _parse_json(response: Any, url: str) -> dict:
        """성공한 응답의 본문을 dict 로 읽는다. dict 가 아니면 오류를 낸다."""
        try:
            payload = response.json()
        except Exception as exc:  # noqa: BLE001 — 본문 파싱 실패는 그대로 실패다
            logger.warning("[NAVER] %s 응답 JSON 파싱 실패: %s", url, exc)
            raise NaverCommerceError(_UNREADABLE) from exc
        if not isinstance(payload, dict):
            logger.warning("[NAVER] %s 응답이 dict 가 아니다: %s", url, type(payload).__name__)
            raise NaverCommerceError(_UNREADABLE)
        return payload

    @staticmethod
    def _body_text(response: Any) -> str:
        """오류 응답의 본문을 문자열로 준다. 없으면 빈 문자열."""
        try:
            return str(getattr(response, "text", "") or "")
        except Exception as exc:  # noqa: BLE001 — 진단 문자열 추출 실패가 오류 보고를 막지 않게
            logger.warning("[NAVER] 오류 본문 추출 실패(무시): %s", exc, exc_info=True)
            return ""
