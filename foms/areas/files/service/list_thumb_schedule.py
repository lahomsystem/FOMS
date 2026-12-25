"""목록 작은 그림 만들기를 뒤에서 돌게 맡긴다."""

from __future__ import annotations

import time

from foms.core.files import LIST_THUMB_LONG_EDGE, LIST_THUMB_SIZES, is_list_thumb_source
from foms.core.jobs import LIST_THUMB_ENQUEUE_QUEUED, LIST_THUMB_ENQUEUE_UNAVAILABLE, enqueue_list_thumb_generation
from foms.services.files.list_thumb import list_thumb_job_id

#: 같은 key 예약을 한 번만 — Redis ``SET NX`` 자물쇠의 유효 시간(초). 그 안에 다시 와도 넣지 않는다.
#: 워커가 건너뛴 key(16MP 초과 · 깨진 그림)는 이 시간이 지나야 다시 시도한다.
LIST_THUMB_ENQUEUE_LOCK_SECONDS = 6 * 3600

#: 예약 실패(큐 없음 · Redis 장애) 뒤 이 프로세스가 다시 시도하지 않는 시간(초) — 목록 한 화면이 그림 수백 장을
#: 부르므로, 막힌 Redis 에 장마다 2초씩 기다리지 않게 한다.
_ENQUEUE_BACKOFF_SECONDS = 60.0
_enqueue_backoff_until = 0.0


def schedule_list_thumb(storage_key: str, size: int = LIST_THUMB_LONG_EDGE) -> bool:
    """작은 그림 만들기를 워커 큐에 한 번만 넣는다. 큐가 없거나 막히면 조용히 건너뛴다(False).

    web 안에서 대신 만들지 않는다(ThreadPool 폴백 없음) — 원본이 계속 나갈 뿐이다.
    크기마다 job id · 자물쇠가 따로다(같은 key 의 320 · 640 이 서로 막지 않는다 — SPEC 2026-11-20-mid-size-image).

    Args:
        storage_key: 원본 key.
        size: 긴 변(px) — 320(기본) · 640.

    Returns:
        이번 호출이 큐에 새로 넣었으면 True. 그림 아님 · 이미 넣음 · 큐 없음 · 실패면 False.
    """
    global _enqueue_backoff_until
    key = (storage_key or "").strip()
    if not is_list_thumb_source(key) or size not in LIST_THUMB_SIZES:
        return False
    if time.monotonic() < _enqueue_backoff_until:
        return False
    # 큐 함수는 예외를 올리지 않는다(로그 후 unavailable) — 예약 실패가 그림 응답 · 도면 전달을 깨지 않는다.
    result = enqueue_list_thumb_generation(key, job_id=list_thumb_job_id(key, size),
                                           lock_seconds=LIST_THUMB_ENQUEUE_LOCK_SECONDS, size=size)
    if result == LIST_THUMB_ENQUEUE_UNAVAILABLE:
        _enqueue_backoff_until = time.monotonic() + _ENQUEUE_BACKOFF_SECONDS
    return result == LIST_THUMB_ENQUEUE_QUEUED


def schedule_list_thumbs(storage_keys) -> int:
    """여러 key 를 예약한다(그림 아닌 key 는 건너뜀). 새로 넣은 수를 돌려준다."""
    count = 0
    for key in storage_keys or ():
        if schedule_list_thumb(key):
            count += 1
    return count
