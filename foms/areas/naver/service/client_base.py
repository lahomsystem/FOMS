"""네이버 커머스 API 를 부를 때 쓰는 값 · 오류 · 토큰 보관 · 서명."""

from __future__ import annotations

import logging

import base64
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterator, Optional, Protocol

import bcrypt

logger = logging.getLogger(__name__)


BASE_URL = "https://api.commerce.naver.com/external"
KST = timezone(timedelta(hours=9))

#: 변경분 조회 구간 상한. API 제약은 24시간이지만 경계에서 400을 맞지 않도록 1분 여유를 둔다
#: (2026-08-13 실호출은 23h59m 구간으로 성공했다).
MAX_WINDOW = timedelta(hours=23, minutes=59)

#: 상세 조회 1회 배치 크기. 네이버 문서 상한(300)보다 보수적으로 잡아 타임아웃 위험을 줄인다.
DETAIL_BATCH_SIZE = 100

#: 변경분 조회 1회 응답 상한. 문서(2026-09-01)상 기본·상한 모두 300 이고, 300 을 넘겨 보내도
#: 300 으로 캡된다. 명시해서 보내는 이유는 기본값이 바뀌어도 우리 페이징 계산이 안 흔들리게.
LAST_CHANGED_LIMIT = 300

#: 한 시간창에서 이어받기(more)를 돌 최대 쪽수. 300 * 50 = 15,000건/창 — 하루치로 넉넉하다.
#: 상한이 필요한 이유는 서버가 진척 없는 ``more`` 를 계속 돌려줄 때 무한 루프가 되지 않게.
LAST_CHANGED_MAX_PAGES = 50

#: 만료 이 시간 전이면 토큰을 새로 받는다(경계에서 401 맞지 않게).
TOKEN_REFRESH_MARGIN_SECONDS = 300

#: 재시도 대상 HTTP 상태. 429=rate limit, 5xx=서버측 일시 오류.
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

#: 커머스API 호출 한도 응답 헤더(2026-08-31 조사). 게이트웨이가 매 응답에 실어 준다.
#: 한도는 **앱당·API당 초당 호출수**(Token Bucket)이고, 자사 스토어 애플리케이션은 전 API
#: 2 RPS 고정이다. 넘으면 429 로 **처리되지 않고** 실패한다.
#:
#: 이 헤더를 로그로 남기는 이유: 일괄 발송처리처럼 호출이 연달아 나가는 경로에서 "한도에
#: 얼마나 붙어 있었나"를 사후에 알 창이 여기밖에 없다. 429 를 맞고 나서야 아는 것과
#: 여유가 줄어드는 것을 미리 보는 것은 다르다.
RATE_LIMIT_REPLENISH_HEADER = "GNCP-GW-RateLimit-Replenish-Rate"
RATE_LIMIT_REMAINING_HEADER = "GNCP-GW-RateLimit-Remaining"
RATE_LIMIT_BURST_HEADER = "GNCP-GW-RateLimit-Burst-Capacity"

#: 남은 호출이 이 값 이하로 떨어지면 경고로 올린다(0 = 다음 호출이 429).
RATE_LIMIT_WARN_REMAINING = 1

#: 시간당 호출 할당(Quota) 응답 헤더. 자사 스토어 앱은 원칙적으로 Quota 미적용이지만,
#: 토큰 발급 규격을 어기면 **벌칙성 제한**이 걸리면서 이 헤더와 429 ``GW.QUOTA_LIMIT`` 가
#: 같이 온다(커머스API Discussions #3709/#3751 실증, 2026-09-02 조사).
#: 정산 순회처럼 호출이 길게 이어지는 경로는 이 헤더가 보이면 그 자리에서 멈춰야 한다 —
#: 벌칙 구간을 끝까지 태우면 다음 정상 주기까지 통째로 막힌다.
QUOTA_LIMIT_HEADER = "gncp-gw-quota-limit"

#: 정산 조회 페이지 크기 상한(문서 5종 공통: "페이지 크기(1000 이하)").
SETTLE_MAX_PAGE_SIZE = 1000

#: 건별 정산·수수료 상세 조회의 기본 기간 기준 — 정산 예정일.
DEFAULT_SETTLE_PERIOD_TYPE = "SETTLE_CASEBYCASE_SETTLE_SCHEDULE_DATE"
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_RETRIES = 3

#: 지수 백오프 기본 간격(초). 재시도 n회차 대기 = BACKOFF_BASE * 2**(n-1).
BACKOFF_BASE_SECONDS = 1.0
BACKOFF_CAP_SECONDS = 30.0

#: 커머스API 게이트웨이 호출 한도(초당). 자사 스토어 앱은 전 API 2 RPS 고정이다
#: (앱·API 단위 Token Bucket — 위 ``RATE_LIMIT_*`` 헤더 설명 참고).
RATE_LIMIT_RPS = 2.0

#: 429 를 맞은 **불가역 클레임 호출**이 한 번 더 보내기 전에 쉬는 시간(초).
#: 지수 백오프가 아니라 고정값인 이유: 게이트웨이 한도가 2 RPS 고정이라 창 하나가 1초다
#: (:data:`RATE_LIMIT_RPS`). 그 창 하나를 통째로 비우면 되고, 그보다 길게 쉬면 담당자가
#: 버튼 앞에서 기다린다.
RATE_LIMIT_RETRY_DELAY_SECONDS = 1.0

#: 클레임 호출(취소·반품의 요청·승인·거부 5종)이 **미리** 지키는 초당 호출 수(성능 원장 P3-7).
#: 집 하나의 상품주문 여러 건을 돌며 같은 클레임 API 를 연달아 부르면 한도를 넘겨 429 를
#: 맞았다(운영 2건, 그중 반품 승인 실패 1건). 429 뒤 1회 재전송은 사후 복구이고, 이것은
#: 그 전에 간격을 벌려 두는 사전 조절이다. 게이트웨이 한도와 같은 값을 쓴다.
CLAIM_CALLS_PER_SECOND = RATE_LIMIT_RPS


class CallSpacer:
    """프로세스 전역 호출 간격 조절기 — 다음 호출이 나갈 수 있는 가장 이른 시각을 **예약**한다.

    초당 ``calls_per_second`` 회를 넘지 않도록 호출 사이를 ``1 / calls_per_second`` 초 벌린다.
    게이트웨이의 Token Bucket 은 버스트를 조금 허용하지만 그 크기에 기대지 않는다 — 고른
    간격은 버스트가 1이어도 한도 안이다.

    스레드·gevent 안전: 잠금 안에서는 시각 계산만 하고 **잠은 잠금 밖에서** 잔다
    (:meth:`reserve` 는 기다릴 초만 돌려준다). 그래서 기다리는 쪽이 잠금을 쥔 채 다른
    스레드·greenlet 을 막지 않고, 동시에 들어온 호출은 서로 다른 칸을 받는다.

    프로세스 전역이라는 범위: rq 는 잡마다 fork 하므로 한 잡(집 하나의 클레임 처리) 안의
    연속 호출을 조절한다. 다른 프로세스(수집 루프·다른 잡)와는 나누지 않는다 — 그쪽은
    429 뒤 1회 재전송(:meth:`NaverCommerceClient._request`)이 그대로 받친다.
    """

    def __init__(self, calls_per_second: float, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """조절기를 만든다.

        Args:
            calls_per_second: 초당 최대 호출 수(0보다 커야 한다).
            clock: 단조 시계(테스트는 가짜 시계를 넣는다).

        Raises:
            ValueError: ``calls_per_second`` 가 0 이하일 때.
        """
        rate = float(calls_per_second)
        if rate <= 0:
            raise ValueError(f"초당 호출 수는 0보다 커야 합니다(받은 값: {calls_per_second!r}).")
        self.interval = 1.0 / rate
        self._clock = clock
        self._lock = threading.Lock()
        self._next_at: Optional[float] = None

    def reserve(self) -> float:
        """다음 칸을 예약하고, 그 칸까지 기다려야 할 초를 돌려준다(바로 나가도 되면 0).

        Returns:
            0 이상의 대기 초. 호출자가 그만큼 잔 뒤 요청을 보낸다.
        """
        with self._lock:
            now = self._clock()
            slot = now if self._next_at is None or self._next_at <= now else self._next_at
            self._next_at = slot + self.interval
        return max(0.0, slot - now)


#: 클레임 호출이 공유하는 프로세스 전역 조절기. 클라이언트 인스턴스가 잡·호출마다 새로
#: 만들어져도 같은 프로세스 안에서는 이 하나를 나눠 쓴다.
CLAIM_CALL_SPACER = CallSpacer(CLAIM_CALLS_PER_SECOND)


class NaverCommerceError(Exception):
    """네이버 커머스API 연동 실패의 최상위 예외."""


class NaverCommerceConfigError(NaverCommerceError):
    """자격증명 미설정·형식 오류 — 재시도해도 소용없는 설정 문제."""


class NaverCommerceAuthError(NaverCommerceError):
    """토큰 발급 실패 또는 갱신 후에도 401."""


class NaverCommerceHTTPError(NaverCommerceError):
    """재시도를 소진했거나 재시도 대상이 아닌 HTTP 오류."""

    def __init__(self, status: int, body: str, *, url: str = "") -> None:
        super().__init__(f"HTTP {status} {url}: {body[:300]}")
        self.status = status
        self.body = body
        self.url = url


class TokenCache(Protocol):
    """토큰 저장소 인터페이스(Redis / 프로세스 메모리 공용)."""

    def get(self, key: str) -> Optional[str]:
        ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        ...


class MemoryTokenCache:
    """프로세스 메모리 토큰 캐시.

    Redis가 없거나 죽었을 때의 폴백이다. replica마다 따로 발급받게 되지만 토큰 발급은
    idempotent라 기능상 문제가 없다 — Redis 장애가 수집 전체를 멈추게 두지 않는 쪽이 낫다.
    """

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float]] = {}

    def get(self, key: str) -> Optional[str]:
        """만료되지 않은 값만 돌려준다(만료분은 즉시 버린다)."""
        hit = self._store.get(key)
        if not hit:
            return None
        value, expires_at = hit
        if expires_at <= time.time():
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """TTL과 함께 저장한다."""
        self._store[key] = (value, time.time() + max(1, ttl_seconds))


class RedisTokenCache:
    """Redis 토큰 캐시(replica 공용). 모든 오류는 삼키고 캐시 미스로 취급한다.

    스토어 의존 경로의 fail-open 규율이다 — Redis가 죽었다고 주문 수집이 멈추면 안 된다.
    """

    def __init__(self, client: Any) -> None:
        self._client = client

    def get(self, key: str) -> Optional[str]:
        """캐시 조회. Redis 오류는 미스로 강등한다."""
        try:
            raw = self._client.get(key)
        except Exception as exc:  # noqa: BLE001 - fail-open (로그는 남긴다)
            logger.warning("[NAVER] token cache get 실패(메모리 폴백): %s", exc)
            return None
        if raw is None:
            return None
        return raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """캐시 저장. Redis 오류는 무시한다(다음 호출이 재발급하면 그만)."""
        try:
            self._client.setex(key, max(1, ttl_seconds), value)
        except Exception as exc:  # noqa: BLE001 - fail-open
            logger.warning("[NAVER] token cache set 실패(무시): %s", exc)


def default_token_cache() -> TokenCache:
    """REDIS_URL이 있으면 Redis 캐시, 없거나 연결 실패면 메모리 캐시를 준다."""
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        return MemoryTokenCache()
    try:
        from redis import Redis

        return RedisTokenCache(Redis.from_url(redis_url, socket_timeout=2))
    except Exception as exc:  # noqa: BLE001 - fail-open
        logger.warning("[NAVER] Redis 토큰 캐시 초기화 실패(메모리 폴백): %s", exc)
        return MemoryTokenCache()


def build_signature(client_id: str, client_secret: str, timestamp_ms: int) -> str:
    """커머스API 전자서명을 만든다.

    ``client_secret`` 이 bcrypt **salt** 로 쓰인다(일반적인 HMAC 서명과 다른 부분이라
    틀리기 쉽다). PowerShell 큰따옴표가 ``$2a`` 를 변수로 치환해 시크릿이 깨지는 사고가
    실제로 있었으므로, salt 형식이 아니면 여기서 명확히 실패시킨다.

    Args:
        client_id: 커머스API센터 애플리케이션 ID.
        client_secret: 애플리케이션 시크릿(bcrypt salt, ``$2`` 로 시작).
        timestamp_ms: 서명 시각(epoch 밀리초). 토큰 요청의 ``timestamp`` 와 같아야 한다.

    Returns:
        base64 인코딩된 서명 문자열.

    Raises:
        NaverCommerceConfigError: 시크릿이 bcrypt salt 형식이 아닐 때.
    """
    if not client_id or not client_secret:
        raise NaverCommerceConfigError(
            "NAVER_COMMERCE_CLIENT_ID / NAVER_COMMERCE_CLIENT_SECRET 가 설정되지 않았다."
        )
    if not client_secret.startswith("$2"):
        raise NaverCommerceConfigError(
            "시크릿 형식 오류: bcrypt salt($2a$04$... 형식)여야 한다. "
            f"받은 값 길이={len(client_secret)}. "
            "PowerShell 큰따옴표는 $2a 를 변수로 치환하므로 작은따옴표를 써야 한다."
        )
    hashed = bcrypt.hashpw(f"{client_id}_{timestamp_ms}".encode("utf-8"),
                           client_secret.encode("utf-8"))
    return base64.b64encode(hashed).decode("utf-8")


def iter_time_windows(start: datetime, end: datetime,
                      max_window: timedelta = MAX_WINDOW) -> Iterator[tuple[datetime, datetime]]:
    """``[start, end]`` 를 API 구간 상한 이하 조각으로 잘라 순서대로 내놓는다.

    워터마크가 24시간보다 뒤처졌을 때(장기 중단 후 재가동) 한 번에 조회하면 400이 난다.
    조각은 앞에서부터 만들며, 마지막 조각의 끝은 항상 ``end`` 다.

    Args:
        start: 구간 시작(포함).
        end: 구간 끝(포함).
        max_window: 조각 하나의 최대 길이.

    Yields:
        ``(구간시작, 구간끝)`` 튜플. ``start >= end`` 면 아무것도 내놓지 않는다.
    """
    if start >= end:
        return
    cursor = start
    while cursor < end:
        chunk_end = min(cursor + max_window, end)
        yield (cursor, chunk_end)
        cursor = chunk_end


def _format_ts(value: datetime) -> str:
    """API가 받는 밀리초 정밀도 ISO-8601(타임존 포함) 문자열로 만든다."""
    aware = value if value.tzinfo else value.replace(tzinfo=KST)
    return aware.astimezone(KST).isoformat(timespec="milliseconds")


def _header_text(response: Any, name: str) -> Optional[str]:
    """응답 헤더 하나를 문자열로 읽는다 — 없으면 ``None``.

    대소문자를 가리지 않는다. ``requests`` 의 헤더는 대소문자 무시 매핑이지만 주입 전송
    (테스트·다른 구현)은 보통 그냥 dict 라, 정확한 철자에만 걸리면 이 조회가 조용히
    빈 값이 된다.

    Args:
        response: 전송 계층 응답 객체(``headers`` 속성이 없으면 ``None``).
        name: 헤더 이름.

    Returns:
        헤더 값 문자열(앞뒤 공백 제거) 또는 ``None``.
    """
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    value = None
    getter = getattr(headers, "get", None)
    if callable(getter):
        value = getter(name)
    if value is None:
        lowered = name.lower()
        items = getattr(headers, "items", None)
        if callable(items):
            for key, candidate in items():
                if str(key).lower() == lowered:
                    value = candidate
                    break
    if value is None:
        return None
    return str(value).strip()


def _header_int(response: Any, name: str) -> Optional[int]:
    """응답 헤더 하나를 정수로 읽는다 — 없거나 숫자가 아니면 ``None``.

    Args:
        response: 전송 계층 응답 객체.
        name: 헤더 이름.

    Returns:
        정수 값 또는 ``None``.
    """
    value = _header_text(response, name)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
