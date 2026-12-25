"""뒤에서 할 일을 대기열에 넣거나, 무거운 계산을 다른 스레드에 맡기는 문."""

from __future__ import annotations

import logging
from typing import Any

from foms.services.files.cpu_offload import run_cpu, run_cpu_dedicated
from foms.services.jobs.queue import (
    _SETTLE_SYNC_JOB_ID as NAVER_SETTLE_JOB_ID,
    LIST_THUMB_ENQUEUE_DUPLICATE,
    LIST_THUMB_ENQUEUE_QUEUED,
    LIST_THUMB_ENQUEUE_UNAVAILABLE,
    SETTLE_ENQUEUE_DUPLICATE,
    SETTLE_ENQUEUE_QUEUED,
    SETTLE_ENQUEUE_STATES,
    SETTLE_ENQUEUE_UNAVAILABLE,
    enqueue_channeltalk_inbound,
    enqueue_geocode_order_address,
    enqueue_heic_conversion,
    enqueue_list_thumb_generation,
    enqueue_naver_backfill,
    enqueue_naver_cancel,
    enqueue_naver_cancel_approve,
    enqueue_naver_fulfillment,
    enqueue_naver_order_sync,
    enqueue_naver_refresh,
    enqueue_naver_return,
    enqueue_naver_return_approve,
    enqueue_naver_return_reject,
    enqueue_naver_settle_sync,
    enqueue_part_thumb_generation,
    enqueue_thumbnail_generation,
    get_rq_queue,
    get_rq_runtime_status,
    release_part_thumb_lock,
)
from foms.services.sidefx_outbox import enqueue_side_effect

__all__ = [
    "LIST_THUMB_ENQUEUE_DUPLICATE",
    "LIST_THUMB_ENQUEUE_QUEUED",
    "LIST_THUMB_ENQUEUE_UNAVAILABLE",
    "NAVER_SETTLE_JOB_ID",
    "SETTLE_ENQUEUE_DUPLICATE",
    "SETTLE_ENQUEUE_QUEUED",
    "SETTLE_ENQUEUE_STATES",
    "SETTLE_ENQUEUE_UNAVAILABLE",
    "enqueue_channeltalk_inbound",
    "enqueue_geocode_order_address",
    "enqueue_heic_conversion",
    "enqueue_list_thumb_generation",
    "enqueue_named",
    "enqueue_naver_backfill",
    "enqueue_naver_cancel",
    "enqueue_naver_cancel_approve",
    "enqueue_naver_fulfillment",
    "enqueue_naver_order_sync",
    "enqueue_naver_refresh",
    "enqueue_naver_return",
    "enqueue_naver_return_approve",
    "enqueue_naver_return_reject",
    "enqueue_naver_settle_sync",
    "enqueue_part_thumb_generation",
    "enqueue_side_effect",
    "enqueue_thumbnail_generation",
    "get_rq_queue",
    "get_rq_runtime_status",
    "release_part_thumb_lock",
    "run_cpu",
    "run_cpu_dedicated",
]

logger = logging.getLogger(__name__)


def enqueue_named(job_path: str, *args: Any, job_id: str | None = None, **kwargs: Any) -> bool:
    """이름(``모듈.함수``)으로 적은 일을 대기열에 넣는다.

    배포하는 동안 옛 워커가 꺼내 갈 수도 있으니 ``job_path`` 는 이미 돌고 있는 이름 그대로 쓴다.
    ``job_timeout`` 같은 나머지 값은 RQ 에 그대로 넘긴다.

    Returns:
        넣었으면 참. 대기열이 없거나 넣지 못했으면 거짓이고, 그 자리에서 대신 돌리지는 않는다.
    """
    queue = get_rq_queue()
    if queue is None:
        return False
    try:
        queue.enqueue(job_path, *args, job_id=job_id, **kwargs)
    except Exception as exc:  # noqa: BLE001 — 대기열이 어떻게 고장 나도 직원이 누른 저장은 끝나야 한다
        # 오류 글에는 넘긴 값이 섞일 수 있어 종류만 남긴다.
        logger.error("대기열에 넣지 못함 job=%s err=%s", job_path, type(exc).__name__)
        return False
    return True
