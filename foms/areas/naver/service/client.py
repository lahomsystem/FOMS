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
    _header_int,
    _header_text,
    build_signature,
    default_token_cache,
)
from foms.areas.naver.service.client_claims import ClaimCalls
from foms.areas.naver.service.client_dispatch import DispatchCalls
from foms.areas.naver.service.client_orders import OrderCalls
from foms.areas.naver.service.client_settle import SettleCalls
from foms.core.cache import cache_name

logger = logging.getLogger("foms.services.integrations.naver_commerce.client")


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
        """자격증명은 인자 우선, 없으면 환경변수에서 읽는다(저장소에 두지 않는다).

        Args:
            client_id: 미지정 시 ``NAVER_COMMERCE_CLIENT_ID``.
            client_secret: 미지정 시 ``NAVER_COMMERCE_CLIENT_SECRET``.
            base_url: API 베이스(테스트 스텁용으로만 바꾼다).
            token_cache: 토큰 저장소. 기본은 Redis(없으면 메모리).
            transport: ``request(method, url, **kwargs)`` 를 가진 객체(기본 ``requests.Session``).
            timeout: 요청 타임아웃(초).
            max_retries: 재시도 횟수(첫 시도 제외).
            sleep: 백오프·간격 조절 대기 함수(테스트 주입용).
            claim_spacer: 클레임 호출 간격 조절기. 기본은 프로세스 전역
                :data:`CLAIM_CALL_SPACER`(테스트는 가짜 시계를 쓴 것을 넣는다).
        """
        self.client_id = client_id if client_id is not None else os.environ.get("NAVER_COMMERCE_CLIENT_ID", "")
        self._client_secret = (
            client_secret if client_secret is not None
            else os.environ.get("NAVER_COMMERCE_CLIENT_SECRET", "")
        )
        self.base_url = base_url.rstrip("/")
        self._cache = token_cache if token_cache is not None else default_token_cache()
        self._transport = transport
        self._timeout = timeout
        self._max_retries = max_retries
        self._sleep = sleep
        self._claim_spacer = claim_spacer if claim_spacer is not None else CLAIM_CALL_SPACER
        #: 마지막 응답의 시간당 할당 헤더(``gncp-gw-quota-limit``). **관측 전용**이다 —
        #: 값이 있으면 벌칙성 제한이 걸린 것이라 순회 호출자(정산 동기화)가 그 자리에서
        #: 멈추고 워터마크를 전진시키지 않는다. 헤더가 없는 응답이면 ``None`` 으로 돌아간다.
        self.last_quota_limit_header: Optional[str] = None

    @property
    def _cache_key(self) -> str:
        """client_id를 해시해 캐시 키를 만든다(원문을 Redis에 남기지 않는다)."""
        digest = hashlib.sha256(self.client_id.encode("utf-8")).hexdigest()[:16]
        return cache_name("naver_commerce", "token", digest)

    def get_access_token(self, *, force_refresh: bool = False) -> str:
        """유효한 액세스 토큰을 준다(캐시 히트면 발급하지 않는다).

        Args:
            force_refresh: True면 캐시를 무시하고 재발급한다(401 복구 경로).

        Returns:
            Bearer 토큰 문자열.

        Raises:
            NaverCommerceAuthError: 발급 응답에 ``access_token`` 이 없을 때.
            NaverCommerceConfigError: 자격증명 미설정·형식 오류.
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
        """토큰 발급 호출. ``(토큰, expires_in)`` 을 돌려준다."""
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
        """전송 객체를 준다(주입된 것이 있으면 그것, 없으면 requests 세션)."""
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
                    raise NaverCommerceError(f"{method} {url} 네트워크 실패: {exc}") from exc
                continue
            status = int(getattr(response, "status_code", 0))
            self.last_quota_limit_header = _header_text(response, QUOTA_LIMIT_HEADER)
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
        """클레임 호출 칸을 예약하고 그 칸까지 잔다(잠은 조절기 잠금 밖에서).

        Args:
            method: HTTP 메서드(로그 식별용).
            path: 호출 경로(로그 식별용).

        Returns:
            실제로 기다린 초(바로 나갔으면 0).
        """
        delay = self._claim_spacer.reserve()
        if delay > 0:
            logger.info("[NAVER] 클레임 호출 간격 조절 %.2fs 대기 (%s %s)", delay, method, path)
            self._sleep(delay)
        return delay

    def _log_rate_limit(self, response: Any, *, method: str, path: str,
                        status: int) -> None:
        """호출 한도 응답 헤더를 로그에 남긴다 — **관측 전용**(호출 동작은 바뀌지 않는다).

        헤더가 없으면 아무것도 남기지 않는다. 커머스API 밖(토큰 발급 등)이나 테스트용
        전송처럼 헤더를 안 싣는 응답에서 매 호출 잡음을 만들지 않기 위해서다.

        Args:
            response: 전송 계층 응답 객체.
            method: HTTP 메서드(로그 식별용).
            path: 호출 경로(로그 식별용).
            status: 응답 상태 코드 — 429 는 남은 값과 무관하게 경고로 남긴다.

        Returns:
            None. 헤더 추출이 실패해도 예외를 올리지 않는다(진단 로그가 본 호출을 막으면
            안 된다 — 실패 사실 자체는 debug 로 남긴다).
        """
        try:
            remaining = _header_int(response, RATE_LIMIT_REMAINING_HEADER)
            replenish = _header_int(response, RATE_LIMIT_REPLENISH_HEADER)
            burst = _header_int(response, RATE_LIMIT_BURST_HEADER)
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
        """지수 백오프 대기(상한 있음). 재시도 사유를 남긴다."""
        delay = min(BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)), BACKOFF_CAP_SECONDS)
        logger.warning("[NAVER] 재시도 %d회차 %.1fs 대기 (%s)", attempt, delay, reason)
        self._sleep(delay)

    @staticmethod
    def _parse_json(response: Any, url: str) -> dict:
        """2xx 응답 본문을 dict로 판다. 본문이 dict가 아니면 오류로 올린다."""
        try:
            payload = response.json()
        except Exception as exc:  # noqa: BLE001 — 본문 파싱 실패는 그대로 실패다
            raise NaverCommerceError(f"{url} 응답 JSON 파싱 실패: {exc}") from exc
        if not isinstance(payload, dict):
            raise NaverCommerceError(f"{url} 응답이 dict 가 아니다: {type(payload).__name__}")
        return payload

    @staticmethod
    def _body_text(response: Any) -> str:
        """오류 응답 본문을 문자열로 뽑는다(없으면 빈 문자열)."""
        try:
            return str(getattr(response, "text", "") or "")
        except Exception as exc:  # noqa: BLE001 — 진단 문자열 추출 실패가 오류 보고를 막지 않게
            logger.warning("[NAVER] 오류 본문 추출 실패(무시): %s", exc, exc_info=True)
            return ""
