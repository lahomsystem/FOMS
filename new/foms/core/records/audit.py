"""기록에 남길 내용을 다듬어 적는다."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import OrderedDict
from typing import Any, Mapping

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from foms.services.datetime_kst import now_utc_naive
from foms.services.db_url_resolver import postgres_dbapi_connect, postgresql_connect_kwargs_from_url, sqlalchemy_url
from models import AccessLog, SecurityLog

logger = logging.getLogger("foms.services.audit_writer")

# 감사 기록만 쓰는 DB 연결의 크기. 요청이 쓰는 연결과 나눠 갖지 않는다.
_AUDIT_POOL_SIZE = 2
_AUDIT_MAX_OVERFLOW = 0
# 기록 때문에 요청이 느려지면 안 되므로, 이 초 안에 연결을 얻지 못하면 적지 않고 지나간다.
_AUDIT_POOL_TIMEOUT = 0.5
_AUDIT_POOL_RECYCLE = 1800

# 권한 거부가 되풀이되면 이 초 동안은 한 줄만 남긴다. 기억하는 가짓수에도 끝을 둔다.
DEDUPE_WINDOW_SECONDS = 60.0
DEDUPE_CACHE_LIMIT = 2048

# 같은 사람이 같은 파일을 다시 여는 일은 흔해서 더 오래 묶는다. 내려받기는 한 번 한 번이 뜻 있는 일이라 묶지 않는다.
ACCESS_VIEW_DEDUPE_WINDOW_SECONDS = 600.0

# 목록을 그릴 때 저절로 열리는 작은 그림은 본 것으로 적지 않는다. 내려받기는 모두 적는다.
ACCESS_VIEW_SKIP_BASENAME_PREFIXES = ("thumb_",)
ACCESS_ACTION_FILE_VIEW = "FILE_VIEW"

# access_logs 한 줄에 담는 덧붙임의 가장 긴 글자 수.
ACCESS_ADDITIONAL_DATA_LIMIT = 2000

# security_logs 한 줄에 담는 덧붙임의 가장 긴 글자 수. 넘으면 넘었다는 표시와 길이만 남긴다.
SECURITY_DETAIL_LIMIT = 4000


def _monotonic() -> float:
    """되풀이를 셀 때 보는 시계. 시험이 바꿔 끼운다."""
    return time.monotonic()


def _build_audit_engine() -> Engine:
    """감사 기록만 쓰는 DB 연결을 새로 만든다.

    SQLite 는 연결이 다르면 메모리 속 DB 도 달라지므로 앱의 연결을 그대로 쓴다.
    """
    from db import DB_URL, engine as main_engine  # noqa: PLC0415 — 돌고 있을 때 바꾼 값을 따라가야 해서 부를 때마다 읽는다

    url = str(DB_URL)
    if "sqlite" in url:
        return main_engine

    kwargs = {
        "pool_pre_ping": True,
        "echo": False,
        "pool_size": _AUDIT_POOL_SIZE,
        "max_overflow": _AUDIT_MAX_OVERFLOW,
        "pool_timeout": _AUDIT_POOL_TIMEOUT,
        "pool_recycle": _AUDIT_POOL_RECYCLE,
    }
    if url.startswith("postgresql"):
        connect_kw = postgresql_connect_kwargs_from_url(url)

        def _creator():
            return postgres_dbapi_connect(connect_kw)

        return create_engine(sqlalchemy_url("postgresql://"), creator=_creator, **kwargs)
    return create_engine(sqlalchemy_url(url), **kwargs)


class _AuditConnection:
    """감사 기록만 쓰는 DB 연결을 하나만 만들어 든다."""

    def __init__(self) -> None:
        self._engine: Engine | None = None
        self._lock = threading.Lock()

    def get(self) -> Engine:
        """들고 있는 연결을 돌려준다. 처음 부를 때 한 번만 만든다."""
        if self._engine is not None:
            return self._engine
        with self._lock:
            if self._engine is None:
                self._engine = _build_audit_engine()
        return self._engine

    def reset(self) -> None:
        """들고 있던 연결을 버린다. 앱이 쓰는 연결이면 닫지 않는다."""
        with self._lock:
            engine, self._engine = self._engine, None
        if engine is not None:
            from db import engine as main_engine  # noqa: PLC0415 — 돌고 있을 때 바꾼 값을 따라가야 해서 부를 때마다 읽는다

            if engine is not main_engine:
                engine.dispose()


_connection = _AuditConnection()
get_audit_engine = _connection.get
reset_audit_engine = _connection.reset


def normalize_security_detail(
    payload: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """``security_logs.detail`` 에 넣어도 저장이 실패하지 않는 값으로 다듬는다.

    날짜처럼 JSON 이 모르는 값은 글로 바꾸고, 너무 길거나 끝내 바꿀 수 없으면 그렇다는 표시만 남긴다.
    덧붙임 하나 때문에 하던 일이 죽으면 안 된다.
    """
    if not payload:
        return None
    limit = max(int(SECURITY_DETAIL_LIMIT), 1)
    try:
        encoded = json.dumps(dict(payload), ensure_ascii=False, default=str)
        if len(encoded) > limit:
            return {"truncated": True, "size": len(encoded)}
        return json.loads(encoded)
    except (TypeError, ValueError):
        logger.warning(
            "[AuditWriter] security_logs detail 직렬화 실패 — detail 을 표식으로 대체.",
            exc_info=True,
        )
        return {"unserializable": True}


def write_security_log_detached(
    message: str,
    user_id: int | None = None,
    *,
    action: str | None = None,
    target_type: str | None = None,
    target_id: int | None = None,
    detail: Mapping[str, Any] | None = None,
) -> bool:
    """``security_logs`` 한 줄을 요청과 따로 바로 저장하고, 저장했으면 참을 돌려준다.

    요청이 되돌려져도 남아야 하는 기록에 쓴다. ``detail`` 에 비밀번호나 고객 정보를 그대로 넣지 않는다.
    """

    try:
        engine = get_audit_engine()
        stmt = SecurityLog.__table__.insert().values(
            user_id=user_id,
            message=message,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=normalize_security_detail(detail),
            timestamp=now_utc_naive(),
        )
        with engine.begin() as conn:
            conn.execute(stmt)
    except SQLAlchemyError:
        logger.warning(
            "[AuditWriter] security_logs 독립 기록 실패 — 요청은 계속 진행(fail-open).",
            exc_info=True,
        )
        return False
    return True


class _Repeats:
    """같은 사람이 같은 곳에서 되풀이한 일을 세어, 정한 시간 안에는 한 줄만 적게 한다.

    프로세스마다 따로 세므로, 서버가 여러 프로세스로 돌면 같은 일이 많게는 그 수만큼 적힌다.
    """

    def __init__(self) -> None:
        # (누가, 무엇을, 어떤 일) → [처음 적은 때, 그 뒤로 안 적은 횟수]. 방금 쓴 것이 맨 뒤에 온다.
        self._seen: OrderedDict[tuple[str, str, str], list[float]] = OrderedDict()
        self._lock = threading.Lock()

    def decide(self, key: tuple[str, str, str], window_seconds: float | None = None) -> tuple[bool, int]:
        """이번 일을 적을지와, 그동안 안 적고 넘긴 횟수를 돌려준다.

        정한 시간 안의 되풀이는 횟수만 세고, 시간이 지난 뒤 처음 온 일이 그 횟수를 함께 적는다.
        """
        window = float(DEDUPE_WINDOW_SECONDS if window_seconds is None else window_seconds)
        now = _monotonic()
        with self._lock:
            entry = self._seen.get(key)
            if entry is not None and (now - entry[0]) < window:
                entry[1] += 1
                self._seen.move_to_end(key)
                return False, 0
            suppressed = int(entry[1]) if entry is not None else 0
            self._seen[key] = [now, 0]
            self._seen.move_to_end(key)
            self._trim()
        return True, suppressed

    def clear(self) -> None:
        """센 것을 모두 잊는다."""
        with self._lock:
            self._seen.clear()

    def size(self) -> int:
        """기억하고 있는 가짓수."""
        with self._lock:
            return len(self._seen)

    def _trim(self) -> None:
        """기억이 가득 차면 가장 오래 안 쓴 것부터 지운다. 잠금을 쥐고 부른다."""
        limit = max(int(DEDUPE_CACHE_LIMIT), 1)
        while len(self._seen) > limit:
            self._seen.popitem(last=False)


_dedupe_cache = _Repeats()
reset_dedupe_cache = _dedupe_cache.clear
dedupe_cache_size = _dedupe_cache.size


def record_access_denied(
    message: str,
    *,
    user_id: int | None = None,
    ip: str | None = None,
    endpoint: str | None = None,
    action: str = "",
    structured_action: str | None = None,
    detail: Mapping[str, Any] | None = None,
) -> bool:
    """권한이 없어 막은 일을 남긴다. 같은 사람(로그인 전이면 같은 IP)이 같은 곳에서 거듭 막히면 묶어서 센다.

    ``action`` 은 되풀이를 가르는 이름이고, 기록의 action 칸에 들어가는 것은 ``structured_action`` 이다.
    """
    subject = str(user_id) if user_id is not None else (ip or "-")
    should_write, suppressed = _dedupe_cache.decide((subject, endpoint or "-", action))
    if not should_write:
        return False
    text = f"{message} (억제 {suppressed}회)" if suppressed else message
    payload = dict(detail) if detail else {}
    if suppressed:
        payload["suppressed"] = suppressed
    return write_security_log_detached(
        text,
        user_id=user_id,
        action=structured_action,
        detail=payload or None,
    )


def _encode_additional_data(payload: Mapping[str, Any] | None) -> str | None:
    """덧붙임을 ``access_logs.additional_data`` 에 넣을 JSON 글로 바꾼다.

    너무 길면 다 만든 글이 아니라 값을 줄인다. 만든 글의 뒤를 자르면 JSON 이 깨져 다시 읽을 수 없다.
    """
    if not payload:
        return None
    limit = max(int(ACCESS_ADDITIONAL_DATA_LIMIT), 1)
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    if len(encoded) <= limit:
        return encoded

    head = max(limit // 8, 32)
    trimmed: dict[str, Any] = {
        key: (value[:head] if isinstance(value, str) else value)
        for key, value in payload.items()
    }
    trimmed["truncated"] = True
    encoded = json.dumps(trimmed, ensure_ascii=False, sort_keys=True, default=str)
    return encoded if len(encoded) <= limit else json.dumps({"truncated": True})


def _access_detail_from_encoded(encoded: str | None) -> dict[str, Any] | None:
    """``additional_data`` 에 넣은 글을 되읽어 ``detail`` 에 넣을 값을 만든다.

    줄이고 바꾼 뒤의 글을 읽어야 두 칸이 똑같다.
    """
    if not encoded:
        return None
    try:
        parsed = json.loads(encoded)
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def write_access_log_detached(
    action: str,
    *,
    user_id: int | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    additional_data: Mapping[str, Any] | None = None,
) -> bool:
    """``access_logs`` 한 줄을 요청과 따로 바로 저장하고, 저장했으면 참을 돌려준다.

    파일을 여는 요청은 저장을 확정하지 않으므로 따로 저장해야 남는다. 덧붙임은 글(``additional_data``)과
    찾기 쉬운 꼴(``detail``) 두 칸에 함께 넣는다. 고객 정보는 넣지 않는다.
    """

    try:
        engine = get_audit_engine()
        encoded = _encode_additional_data(additional_data)
        stmt = AccessLog.__table__.insert().values(
            user_id=user_id,
            action=action,
            ip_address=ip,
            user_agent=user_agent,
            additional_data=encoded,
            detail=_access_detail_from_encoded(encoded),
            timestamp=now_utc_naive(),
        )
        with engine.begin() as conn:
            conn.execute(stmt)
    except SQLAlchemyError:
        logger.warning(
            "[AuditWriter] access_logs 독립 기록 실패 — 요청은 계속 진행(fail-open).",
            exc_info=True,
        )
        return False
    return True


def _is_view_skipped_key(action: str, storage_key: str) -> bool:
    """본 것으로 적지 않을 작은 그림인가. 폴더 이름까지 보면 원본을 본 기록이 빠지므로 파일 이름만 본다."""
    if action != ACCESS_ACTION_FILE_VIEW:
        return False
    basename = storage_key.rsplit("/", 1)[-1]
    return basename.startswith(ACCESS_VIEW_SKIP_BASENAME_PREFIXES)


def _file_access_payload(storage_key: str, order_id: Any, suppressed: int) -> dict[str, Any]:
    """파일 접근 기록에 담을 덧붙임. DB 가 주문 번호를 정수로 바꿔 찾으므로 정수가 아니면 저장이 통째로 실패한다."""
    payload: dict[str, Any] = {"storage_key": storage_key}
    if isinstance(order_id, int) and not isinstance(order_id, bool):
        payload["order_id"] = order_id
    elif order_id is not None:
        logger.warning(
            "[AuditWriter] order_id 가 정수가 아니라 감사 payload 에서 제외했다: %r", order_id)
    if suppressed:
        payload["suppressed"] = suppressed
    return payload


def record_file_access(
    action: str,
    *,
    storage_key: str,
    user_id: int | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    order_id: int | None = None,
    dedupe_window_seconds: float | None = None,
) -> bool:
    """파일을 보거나 내려받은 일을 남기고, 이번에 한 줄을 남겼으면 참을 돌려준다.

    ``dedupe_window_seconds`` 를 주면 그 시간 안에 같은 사람이 같은 파일을 다시 연 것은 묶어서 센다.
    """
    if _is_view_skipped_key(action, storage_key):
        return False

    suppressed = 0
    if dedupe_window_seconds is not None:
        subject = str(user_id) if user_id is not None else (ip or "-")
        should_write, suppressed = _dedupe_cache.decide(
            (subject, storage_key, action), dedupe_window_seconds
        )
        if not should_write:
            return False

    return write_access_log_detached(
        action,
        user_id=user_id,
        ip=ip,
        user_agent=user_agent,
        additional_data=_file_access_payload(storage_key, order_id, suppressed),
    )
