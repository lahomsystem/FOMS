"""네이버 커머스 API 를 부를 때 쓰는 값 · 오류 · 토큰 보관 · 서명."""

from __future__ import annotations

import base64
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterator, Optional, Protocol

import bcrypt

from foms.core.cache import get_dashboard_redis
from foms.core.threads import Lock

logger = logging.getLogger("foms.services.integrations.naver_commerce.client")


BASE_URL = "https://api.commerce.naver.com/external"
KST = timezone(timedelta(hours=9))

#: 바뀐 주문을 한 번에 물을 수 있는 가장 긴 구간. API 한도는 24시간이지만, 끝에 딱 걸려 400 이
#: 나지 않도록 1분 여유를 둔다.
MAX_WINDOW = timedelta(hours=23, minutes=59)

#: 상세를 한 번에 몇 건씩 읽을지. 네이버 문서의 상한은 300 이지만, 시간 초과가 덜 나도록 적게 잡는다.
DETAIL_BATCH_SIZE = 100

#: 바뀐 주문을 한 번에 받는 건수. 기본값도 상한도 300 이고, 더 크게 보내도 300건만 준다.
#: 기본값이 바뀌어도 쪽 넘김 계산이 흔들리지 않게 늘 적어 보낸다.
LAST_CHANGED_LIMIT = 300

#: 한 구간에서 ``more`` 를 따라 이어받는 최대 쪽수. 300 * 50 = 15,000건이라 하루치로 넉넉하다.
#: 네이버가 같은 ``more`` 를 계속 돌려줘도 끝없이 돌지 않도록 상한을 둔다.
LAST_CHANGED_MAX_PAGES = 50

#: 토큰이 끝나기 몇 초 전에 새로 받을지. 쓰는 도중에 끝나 401 을 맞지 않게 미리 받는다.
TOKEN_REFRESH_MARGIN_SECONDS = 300

#: 다시 보내 볼 HTTP 상태. 429 는 호출 한도를 넘은 것이고, 5xx 는 네이버 서버의 일시 오류다.
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

#: 호출 한도를 알려 주는 응답 헤더. 네이버가 응답마다 실어 준다. 한도는 앱마다 · API 마다
#: 초당 호출 수로 정해지고, 자사 스토어 앱은 모든 API 가 초당 2회다. 넘은 호출은 429 로 거절된다.
#: 일괄 발송처리처럼 연달아 부를 때 한도에 얼마나 가까웠는지 나중에 알 길이 이 헤더뿐이라 로그로 남긴다.
RATE_LIMIT_REPLENISH_HEADER = "GNCP-GW-RateLimit-Replenish-Rate"
RATE_LIMIT_REMAINING_HEADER = "GNCP-GW-RateLimit-Remaining"
RATE_LIMIT_BURST_HEADER = "GNCP-GW-RateLimit-Burst-Capacity"

#: 남은 호출이 이 값 이하로 떨어지면 경고로 올린다(0 = 다음 호출이 429).
RATE_LIMIT_WARN_REMAINING = 1

#: 시간당 호출 할당 응답 헤더. 자사 스토어 앱에는 보통 할당이 없지만, 토큰 발급 규격을 어기면
#: 벌칙으로 제한이 걸리면서 이 헤더와 429 ``GW.QUOTA_LIMIT`` 가 함께 온다
#: (네이버 공개 토론 #3709 · #3751). 정산처럼 오래 이어 부르는 일은 이 헤더가 보이면 바로 멈춘다.
#: 계속 부르면 다음 차례까지 통째로 막힌다.
QUOTA_LIMIT_HEADER = "gncp-gw-quota-limit"

#: 정산 조회에서 한 쪽에 담는 최대 건수. 정산 API 다섯 가지의 문서가 모두 1000 이하로 정했다.
SETTLE_MAX_PAGE_SIZE = 1000

#: 건별 정산과 수수료 상세를 조회할 때 쓰는 날짜 기준. 따로 정하지 않으면 정산 예정일이다.
DEFAULT_SETTLE_PERIOD_TYPE = "SETTLE_CASEBYCASE_SETTLE_SCHEDULE_DATE"
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_RETRIES = 3

#: 다시 보내기 전에 쉬는 기본 시간(초). n번째에는 이 값 * 2**(n-1) 만큼 쉬되 상한을 넘지 않는다.
BACKOFF_BASE_SECONDS = 1.0
BACKOFF_CAP_SECONDS = 30.0

#: 네이버가 정한 초당 호출 한도. 자사 스토어 앱은 모든 API 가 초당 2회다
#: (위 ``RATE_LIMIT_*`` 헤더 설명 참고).
RATE_LIMIT_RPS = 2.0

#: 되돌릴 수 없는 클레임 호출이 429 를 받았을 때, 한 번 더 보내기 전에 쉬는 시간(초).
#: 한도를 초 단위로 세므로(:data:`RATE_LIMIT_RPS`) 1초만 비우면 된다. 더 길게 쉬면 버튼을 누른
#: 담당자가 그만큼 더 기다린다.
RATE_LIMIT_RETRY_DELAY_SECONDS = 1.0

#: 취소 · 반품 호출 다섯 가지가 미리 지키는 초당 호출 수. 한 집의 상품주문 여러 건을 연달아
#: 처리하면 한도를 넘겨 429 를 맞으므로, 그 전에 간격을 벌려 둔다. 네이버 한도와 같은 값이다.
CLAIM_CALLS_PER_SECOND = RATE_LIMIT_RPS


class CallSpacer:
    """한 프로세스 안에서 호출 간격을 벌린다. 부르는 쪽마다 보낼 차례를 정해 준다.

    초당 ``calls_per_second`` 회를 넘지 않도록 호출 사이를 ``1 / calls_per_second`` 초 벌린다.
    네이버는 잠깐 몰리는 호출을 조금 봐주지만, 얼마나 봐줄지에 기대지 않고 늘 고르게 벌린다.

    여러 스레드나 greenlet 이 함께 써도 된다. 잠금 안에서는 시각만 계산하고, 쉬는 일은
    :meth:`reserve` 가 돌려준 초만큼 부르는 쪽이 잠금 밖에서 한다. 그래서 기다리는 동안 다른
    호출을 막지 않고, 동시에 들어온 호출은 서로 다른 차례를 받는다.

    rq 는 작업마다 프로세스를 새로 띄우므로, 한 작업(집 하나의 클레임 처리) 안에서 이어지는
    호출만 조절한다. 다른 프로세스와 겹쳐 429 를 받으면 :class:`NaverCommerceClient` 가 쉬었다가
    한 번 다시 보낸다.
    """

    def __init__(self, calls_per_second: float, *,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """조절기를 만든다.

        Args:
            calls_per_second: 초당 최대 호출 수(0보다 커야 한다).
            clock: 거꾸로 가지 않는 시계. 테스트는 가짜 시계를 넣는다.

        Raises:
            ValueError: ``calls_per_second`` 가 0 이하일 때.
        """
        rate = float(calls_per_second)
        if rate <= 0:
            raise ValueError(f"초당 호출 수는 0보다 커야 합니다(받은 값: {calls_per_second!r}).")
        self.interval = 1.0 / rate
        self._clock = clock
        self._lock = Lock()
        self._next_at: Optional[float] = None

    def reserve(self) -> float:
        """다음 차례를 받고, 그때까지 기다릴 초를 돌려준다.

        Returns:
            기다릴 초. 바로 보내도 되면 0. 부르는 쪽이 그만큼 쉰 뒤 요청을 보낸다.
        """
        with self._lock:
            now = self._clock()
            slot = now if self._next_at is None or self._next_at <= now else self._next_at
            self._next_at = slot + self.interval
        return max(0.0, slot - now)


#: 클레임 호출이 함께 쓰는 조절기. 클라이언트를 여러 번 새로 만들어도 같은 프로세스 안에서는
#: 이 하나를 나눠 쓴다.
CLAIM_CALL_SPACER = CallSpacer(CLAIM_CALLS_PER_SECOND)


#: 네이버에서 처리되었는지 모를 때 덧붙이는 말. 읽어 오기만 하는 일에는 확인할 것이 없어 ``stopped_because`` 가 바꿔 적는다.
CHECK_FIRST = "네이버에서 상태를 확인한 뒤 다시 해 주세요."


class NaverCommerceError(Exception):
    """네이버 커머스 API 오류의 바탕. 아래 오류가 모두 이것을 물려받는다."""


class NaverCommerceConfigError(NaverCommerceError):
    """인증 값이 없거나 형식이 틀렸다. 설정 문제라 다시 해도 소용없다."""


class NaverCommerceAuthError(NaverCommerceError):
    """토큰을 받지 못했거나, 새로 받은 뒤에도 401 이 온다."""


class NaverCommerceHTTPError(NaverCommerceError):
    """다시 보내도 안 되거나, 다시 보낼 수 없는 HTTP 오류."""

    def __init__(self, status: int, body: str, *, url: str = "") -> None:
        super().__init__(f"HTTP {status} {url}: {body[:300]}")
        self.status = status
        self.body = body
        self.url = url


class TokenCache(Protocol):
    """토큰 보관소가 갖춰야 할 함수. Redis 와 메모리 보관소가 모두 이 모양을 따른다."""

    def get(self, key: str) -> Optional[str]:
        ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        ...


class MemoryTokenCache:
    """토큰을 프로세스 메모리에 둔다. Redis 를 쓸 수 없을 때 대신 쓴다.

    서버마다 토큰을 따로 받게 되지만 여러 번 받아도 문제가 없다. Redis 가 고장 났다고 주문 수집이
    모두 멈추는 것보다 낫다.
    """

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float]] = {}

    def get(self, key: str) -> Optional[str]:
        """아직 쓸 수 있는 값만 돌려준다. 시간이 지난 값은 바로 버린다."""
        hit = self._store.get(key)
        if not hit:
            return None
        value, expires_at = hit
        if expires_at <= time.time():
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """``ttl_seconds`` 초 동안만 쓸 수 있게 저장한다."""
        self._store[key] = (value, time.time() + max(1, ttl_seconds))


class RedisTokenCache:
    """토큰을 Redis 에 두어 여러 서버가 나눠 쓴다.

    Redis 가 고장 나도 주문 수집은 멈추면 안 되므로, 오류가 나면 저장된 토큰이 없는 것으로 본다.
    """

    def __init__(self, client: Any) -> None:
        self._client = client

    def get(self, key: str) -> Optional[str]:
        """저장된 토큰을 읽는다. Redis 오류가 나면 없는 것으로 본다."""
        try:
            raw = self._client.get(key)
        except Exception as exc:  # noqa: BLE001 — Redis 가 고장 나도 주문은 계속 받는다
            logger.warning("[NAVER] token cache get 실패(메모리 폴백): %s", exc)
            return None
        if raw is None:
            return None
        return raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """토큰을 저장한다. Redis 오류는 넘긴다. 다음 호출이 새로 받으면 된다."""
        try:
            self._client.setex(key, max(1, ttl_seconds), value)
        except Exception as exc:  # noqa: BLE001 — 저장하지 못하면 다음 호출이 새로 받는다
            logger.warning("[NAVER] token cache set 실패(무시): %s", exc)


def default_token_cache() -> TokenCache:
    """바탕의 Redis 연결이 있으면 거기에, 없거나 연결하지 못하면 메모리에 토큰을 둔다."""
    client = get_dashboard_redis()
    return MemoryTokenCache() if client is None else RedisTokenCache(client)


def build_signature(client_id: str, client_secret: str, timestamp_ms: int) -> str:
    """커머스 API 전자서명을 만든다.

    흔한 HMAC 서명과 달리 ``client_secret`` 을 bcrypt salt 로 쓴다. PowerShell 에서 큰따옴표로
    감싸면 ``$2a`` 가 변수로 바뀌어 시크릿이 깨지므로, salt 형식이 아니면 여기서 바로 오류를 낸다.

    Args:
        client_id: 커머스API센터에서 받은 애플리케이션 ID.
        client_secret: 애플리케이션 시크릿. bcrypt salt 라 ``$2`` 로 시작한다.
        timestamp_ms: 서명 시각(epoch 밀리초). 토큰 요청의 ``timestamp`` 와 같아야 한다.

    Returns:
        base64 로 바꾼 서명 문자열.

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
    """``[start, end]`` 를 API 가 받는 길이로 잘라 앞에서부터 차례로 내놓는다.

    수집이 오래 멈췄다가 다시 돌면 읽을 구간이 24시간을 넘는데, 한 번에 조회하면 400 이 난다.
    마지막 조각의 끝은 언제나 ``end`` 다.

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


def format_ts(value: datetime) -> str:
    """API 가 받는 시각 문자열로 만든다. 밀리초와 시간대가 붙은 ISO-8601 이다."""
    aware = value if value.tzinfo else value.replace(tzinfo=KST)
    return aware.astimezone(KST).isoformat(timespec="milliseconds")


def header_text(response: Any, name: str) -> Optional[str]:
    """응답 헤더 하나를 문자열로 읽는다. 없으면 ``None``.

    ``requests`` 의 헤더는 대소문자를 가리지 않지만, 테스트가 넘기는 응답은 보통 그냥 dict 다.
    대소문자만 달라도 값을 놓치므로 여기서도 가리지 않고 찾는다.

    Args:
        response: 받은 응답. ``headers`` 가 없으면 ``None`` 을 준다.
        name: 헤더 이름.

    Returns:
        앞뒤 공백을 뗀 헤더 값 또는 ``None``.
    """
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    getter = getattr(headers, "get", None)
    value = getter(name) if callable(getter) else None
    if value is None:
        value = _header_in_any_case(headers, name)
    return None if value is None else str(value).strip()


def _header_in_any_case(headers: Any, name: str) -> Any:
    """대소문자를 가리지 않고 처음 맞는 헤더 값을 준다. 없거나 훑을 수 없으면 ``None``."""
    items = getattr(headers, "items", None)
    if not callable(items):
        return None
    lowered = name.lower()
    return next((value for key, value in items() if str(key).lower() == lowered), None)


def header_int(response: Any, name: str) -> Optional[int]:
    """응답 헤더 하나를 정수로 읽는다. 없거나 숫자가 아니면 ``None``.

    Args:
        response: 받은 응답.
        name: 헤더 이름.

    Returns:
        정수 값 또는 ``None``.
    """
    value = header_text(response, name)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
