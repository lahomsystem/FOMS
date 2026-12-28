"""생산 카드 작은 그림 만들기를 뒤에서 돌게 맡긴다."""

from __future__ import annotations

from foms.areas.files.service.enqueue_pause import EnqueuePause
from foms.areas.files.service.part_thumb import is_part_thumb_source, part_thumb_job_id
from foms.core.jobs import LIST_THUMB_ENQUEUE_QUEUED, LIST_THUMB_ENQUEUE_UNAVAILABLE, enqueue_part_thumb_generation
from foms.core.settings import env_text

#: 같은 key 예약을 한 번만 — 자물쇠 유효 시간(초). 워커가 건너뛴 key(상한 초과 · 깨진 그림)는 이 시간이 지나야 다시 시도한다.
PART_THUMB_ENQUEUE_LOCK_SECONDS = 6 * 3600

PAUSE = EnqueuePause()

#: web 스위치 환경변수 — 기본 꺼짐. 켜면 저장본이 없을 때 web 이 그림을 줄이지 않고 워커에 맡긴다.
PART_THUMB_WORKER_ENV = "FOMS_PART_THUMB_WORKER"
_TRUE_VALUES = ("1", "true", "yes", "on")


def part_thumb_worker_enabled() -> bool:
    """``FOMS_PART_THUMB_WORKER`` 가 켜져 있는지(기본 꺼짐)."""
    return env_text(PART_THUMB_WORKER_ENV).lower() in _TRUE_VALUES


def schedule_part_thumb(storage_key: str) -> bool:
    """720 작은 그림 만들기를 워커 큐에 한 번만 넣는다. 큐가 없거나 막히면 조용히 건너뛴다(False).

    web 안에서 대신 만들지 않는다 — 원본이 계속 나갈 뿐이다.

    Returns:
        이번 호출이 큐에 새로 넣었으면 True. 대상 아님 · 이미 넣음 · 큐 없음 · 실패면 False.
    """
    key = (storage_key or "").strip()
    if not is_part_thumb_source(key):
        return False
    if PAUSE.is_on():
        return False
    result = enqueue_part_thumb_generation(key, job_id=part_thumb_job_id(key),
                                           lock_seconds=PART_THUMB_ENQUEUE_LOCK_SECONDS)
    if result == LIST_THUMB_ENQUEUE_UNAVAILABLE:
        PAUSE.start()
    return result == LIST_THUMB_ENQUEUE_QUEUED


def schedule_part_thumbs(storage_keys) -> int:
    """여러 key 를 예약한다(대상 아닌 key 는 건너뜀). 새로 넣은 수를 돌려준다."""
    count = 0
    for key in storage_keys or ():
        if schedule_part_thumb(key):
            count += 1
    return count
