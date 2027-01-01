"""720 작은 그림(생산 카드) 만들기 예약 — web 길 · 도면 전달이 부른다(설계서 2026-12-19-image-work-off-web §8).

:mod:`foms.services.files.part_thumb` 와 나눈 까닭은 :mod:`foms.services.files.list_thumb_schedule` 와 같다
(큐 모듈을 열면 ``foms.services.jobs`` 가 tasks 를 다시 열어 순환이 된다).
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable

from foms.services.files.part_thumb import is_part_thumb_source, part_thumb_job_id
from foms.services.files.part_view import part_view_job_id
from foms.services.jobs.queue import (
    LIST_THUMB_ENQUEUE_QUEUED,
    LIST_THUMB_ENQUEUE_UNAVAILABLE,
    enqueue_part_thumb_generation,
)

#: 같은 key 예약을 한 번만 — 자물쇠 유효 시간(초). 워커가 건너뛴 key(상한 초과 · 깨진 그림)는 이 시간이 지나야 다시 시도한다.
PART_THUMB_ENQUEUE_LOCK_SECONDS = 6 * 3600
#: 예약 실패(큐 없음 · Redis 장애) 뒤 이 프로세스가 다시 시도하지 않는 시간(초).
_ENQUEUE_BACKOFF_SECONDS = 60.0
_enqueue_backoff_until = 0.0
#: 크게 보기 그림을 만드는 워커 작업 이름(``foms.services.jobs.tasks``).
PART_VIEW_TASK = "create_part_view_for_key"
#: web 스위치 환경변수 — 기본 꺼짐. 켜면 저장본이 없을 때 web 이 그림을 줄이지 않고 워커에 맡긴다.
PART_THUMB_WORKER_ENV = "FOMS_PART_THUMB_WORKER"
_TRUE_VALUES = ("1", "true", "yes", "on")


def part_thumb_worker_enabled() -> bool:
    """``FOMS_PART_THUMB_WORKER`` 가 켜져 있는지(기본 꺼짐)."""
    return (os.getenv(PART_THUMB_WORKER_ENV) or "").strip().lower() in _TRUE_VALUES


def schedule_part_thumb(storage_key: str) -> bool:
    """720 작은 그림 만들기를 워커 큐에 한 번만 넣는다. 큐가 없거나 막히면 조용히 건너뛴다(False).

    web 안에서 대신 만들지 않는다 — 원본이 계속 나갈 뿐이다.

    Returns:
        이번 호출이 큐에 새로 넣었으면 True. 대상 아님 · 이미 넣음 · 큐 없음 · 실패면 False.
    """
    return _schedule(storage_key, part_thumb_job_id)


def schedule_part_view(storage_key: str) -> bool:
    """크게 보기 그림(긴 변 1,920px) 만들기를 워커 큐에 한 번만 넣는다. 규칙은 :func:`schedule_part_thumb` 와 같다."""
    return _schedule(storage_key, part_view_job_id, task=PART_VIEW_TASK)


def _schedule(storage_key: str, job_id: Callable[[str], str], **task: str) -> bool:
    """예약 한 번(720 · 1,920 공통). 큐가 막혔으면 잠시 쉰다."""
    global _enqueue_backoff_until
    key = (storage_key or "").strip()
    if not is_part_thumb_source(key):
        return False
    if time.monotonic() < _enqueue_backoff_until:
        return False
    result = enqueue_part_thumb_generation(key, job_id=job_id(key),
                                           lock_seconds=PART_THUMB_ENQUEUE_LOCK_SECONDS, **task)
    if result == LIST_THUMB_ENQUEUE_UNAVAILABLE:
        _enqueue_backoff_until = time.monotonic() + _ENQUEUE_BACKOFF_SECONDS
    return result == LIST_THUMB_ENQUEUE_QUEUED


def schedule_part_thumbs(storage_keys) -> int:
    """새 확정 도면 여러 장의 720 · 1,920 그림을 예약한다(대상 아닌 key 는 건너뜀).

    Returns:
        720 작은 그림을 새로 넣은 장 수.
    """
    keys = list(storage_keys or ())
    count = sum(1 for key in keys if schedule_part_thumb(key))
    for key in keys:
        schedule_part_view(key)
    return count
