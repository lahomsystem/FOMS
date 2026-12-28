"""웹이 뒤로 미룬 일을 대기열(Redis · RQ)에 넣는다. 일은 워커가 꺼내서 한다.

``REDIS_URL`` 이 없으면 대기열을 쓰지 않는다. Redis 가 끊겨도 부른 쪽으로 예외를 올리지 않고, 로그를 남긴 뒤 못 넣었다고 답한다.

네이버에 보내는 일은 모두 여기로 넣는다. 네이버에는 워커의 주소만 등록돼 있어, 웹에서 바로 부르면 막힌다.
그래서 못 넣었을 때 웹이 대신 하지 않는다. 부른 쪽은 지금은 할 수 없다고 화면에 그대로 알려야 한다.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from functools import partial
from typing import Any

logger = logging.getLogger("foms.services.jobs.queue")

#: 한 번 붙은 대기열. 시험과 견주기 도구가 이 이름에 가짜를 끼운다.
_rq_queue: Any = None

#: 워커가 이 길로 함수를 찾는다. 바꾸면 이미 들어 있는 일을 워커가 찾지 못한다.
_TASK_PATH_PREFIX = "foms.services.jobs.tasks"

__all__ = [
    "get_rq_queue",
    "get_rq_worker_count",
    "get_rq_runtime_status",
    "enqueue_thumbnail_generation",
    "enqueue_heic_conversion",
    "enqueue_list_thumb_generation",
    "enqueue_geocode_order_address",
    "enqueue_channeltalk_inbound",
    "enqueue_naver_order_sync",
    "enqueue_naver_backfill",
    "enqueue_naver_settle_sync",
]


def get_rq_queue() -> Any:
    """대기열을 돌려준다. ``REDIS_URL`` 이 없거나 준비하지 못하면 None 이다."""
    global _rq_queue  # noqa: PLW0603 — 연결을 한 번만 만들어 함께 쓰고, 시험과 견주기 도구가 이 이름에 가짜를 끼운다
    if _rq_queue is not None:
        return _rq_queue
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        return None
    try:
        from redis import Redis  # noqa: PLC0415 — 꾸러미를 못 불러와도 앱은 떠야 하고, 대기열을 쓸 때만 있으면 된다
        from rq import Queue  # noqa: PLC0415 — 위와 같다

        # 시간을 정하지 않으면 Redis 가 답이 없을 때 웹이 2분 넘게 멈춘다.
        conn = Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)
        _rq_queue = Queue("default", connection=conn)
        return _rq_queue
    except Exception as e:  # noqa: BLE001 — 대기열이 없어도 화면은 떠야 한다
        logger.warning(f"[RQ] get_queue failed: {e}", exc_info=True)
        return None


def _probe_rq_workers(q: Any = None) -> tuple[int, bool]:
    """워커가 몇 대인지 센다. 두 번째 값은 제대로 셌는지다.

    Redis 가 답하지 않아 못 센 것과 정말 0대인 것을 가른다. 못 셌으면 ``(0, False)`` 다.
    """
    q = q or get_rq_queue()
    if not q:
        return 0, True  # 대기열을 쓰지 않으면 워커도 없다

    try:
        from rq import Worker  # noqa: PLC0415 — 대기열을 쓰는 서버에서만 있으면 된다

        return int(Worker.count(connection=q.connection, queue=q)), True
    except Exception as e:  # noqa: BLE001 — 아래에서 다른 길로 한 번 더 센다
        logger.warning(f"[RQ] Worker.count failed: {e}", exc_info=True)

    try:
        from rq import Worker  # noqa: PLC0415 — 위에서 못 불러왔으면 그 까닭이 여기 로그에도 남는다

        return len(Worker.all(connection=q.connection, queue=q)), True
    except Exception as e:  # noqa: BLE001 — 못 셌다고 답하면 된다
        logger.warning(f"[RQ] Worker.all fallback failed: {e}", exc_info=True)
        return 0, False


def get_rq_worker_count(q: Any = None) -> int:
    """워커가 몇 대인지 돌려준다. 못 셌을 때도 0 이라, 그 둘을 갈라야 하면 `get_rq_runtime_status` 를 본다."""
    count, _known = _probe_rq_workers(q)
    return count


def get_rq_runtime_status() -> dict[str, Any]:
    """대기열이 살아 있는지 본다.

    Returns:
        ``state`` 는 ``disabled``(쓰지 않음) · ``unreachable``(끊김) · ``reachable``(살아 있음) 가운데 하나다.
        ``worker_count_known`` 이 False 면 ``worker_count`` 의 0 은 0대가 아니라 못 셌다는 뜻이다.
    """
    if not os.environ.get("REDIS_URL"):
        return _runtime_status("disabled")
    q = get_rq_queue()
    if not q:
        return _runtime_status("unreachable")
    try:
        q.connection.ping()
    except Exception as e:  # noqa: BLE001 — 끊겼다고 답하면 된다
        logger.warning(f"[RQ] ping failed: {e}", exc_info=True)
        return _runtime_status("unreachable")
    return _runtime_status("reachable", *_probe_rq_workers(q))


def _runtime_status(state: str, worker_count: int = 0, known: bool = True) -> dict[str, Any]:
    return {"state": state, "worker_count": worker_count, "worker_count_known": known}


def _put(name: str, task: str, fill: Callable[[Callable[..., Any]], Any]) -> bool:
    """대기열이 있으면 일 하나를 넣는다. 넣었으면 True 다."""
    q = get_rq_queue()
    return _put_in(q, name, task, fill) if q else False


def _put_in(q: Any, name: str, task: str, fill: Callable[[Callable[..., Any]], Any]) -> bool:
    """이 대기열에 일 하나를 넣는다.

    Args:
        q: 대기열.
        name: 실패했을 때 로그에 적을 이름.
        task: 워커가 부를 함수의 온 이름. 부르는 자리마다 통째로 적는다. 함수 이름만 넘겨 여기서 붙이면, 없는 함수를 찾아내는
            검사(`tools/qa/broken_refs.py`)가 보지 못한다.
        fill: 넣는 함수를 받아 넘길 값을 채운다. 값을 숫자로 바꾸다 난 오류도 여기서 로그로 남기려고 함수로 받는다.
    """
    try:
        fill(partial(q.enqueue, task))
        return True
    except Exception as e:  # noqa: BLE001 — 못 넣었다고 답하면 부른 쪽이 다음 일을 정한다
        logger.error(f"[RQ] {name} error: {e}", exc_info=True)
        return False


def enqueue_thumbnail_generation(attachment_id: int, storage_key: str) -> bool:
    """첨부 사진의 작은 그림을 만들게 한다. 못 넣었으면 부른 쪽이 직접 만든다."""
    return _put("enqueue_thumbnail", f"{_TASK_PATH_PREFIX}.create_thumbnail_for_attachment",
                lambda add: add(int(attachment_id), storage_key, job_timeout="5m"))


def enqueue_heic_conversion(attachment_id: int, storage_key: str) -> bool:
    """아이폰 사진(HEIC)을 JPEG 로 바꾸게 한다. 못 넣었으면 부른 쪽이 직접 바꾼다."""
    return _put("enqueue_heic_conversion", f"{_TASK_PATH_PREFIX}.convert_heic_attachment",
                lambda add: add(int(attachment_id), storage_key, job_timeout="5m"))


#: 작은 그림을 맡긴 결과. 이미 맡긴 것과 못 넣은 것을 가른다.
LIST_THUMB_ENQUEUE_QUEUED = "queued"
LIST_THUMB_ENQUEUE_DUPLICATE = "duplicate"
LIST_THUMB_ENQUEUE_UNAVAILABLE = "unavailable"


def enqueue_list_thumb_generation(storage_key: str, *, job_id: str, lock_seconds: int, size: int = 320) -> str:
    """목록에 쓸 작은 그림을 만들게 한다. 같은 그림은 ``lock_seconds`` 초 동안 한 번만 넣는다.

    못 넣어도 웹이 대신 줄이지 않는다. 그동안 화면에는 원본이 나간다.

    Args:
        storage_key: 원본 파일의 자리.
        job_id: 그림마다 정해 둔 일 번호.
        lock_seconds: 같은 그림을 다시 넣지 않을 시간(초).
        size: 긴 변의 길이(px). 320 이면 워커에 넘기지 않는다.

    Returns:
        ``LIST_THUMB_ENQUEUE_*`` 가운데 하나.
    """
    def fill(add: Callable[..., Any]) -> None:
        sized = () if int(size) == 320 else (int(size),)
        add(str(storage_key), *sized)

    return _put_thumb_once("list", f"{_TASK_PATH_PREFIX}.create_list_thumb_for_key", job_id, lock_seconds, fill)


def enqueue_part_thumb_generation(storage_key: str, *, job_id: str, lock_seconds: int) -> str:
    """생산 카드에 쓸 작은 그림을 만들게 한다. 규칙과 답은 `enqueue_list_thumb_generation` 과 같다."""
    return _put_thumb_once("part", f"{_TASK_PATH_PREFIX}.create_part_thumb_for_key", job_id, lock_seconds, lambda add: add(str(storage_key)))


def _put_thumb_once(kind: str, task: str, job_id: str, lock_seconds: int,
                    fill: Callable[[Callable[..., Any]], Any]) -> str:
    """Redis 자물쇠를 먼저 잡은 쪽만 그림 일을 넣는다. 웹 서버 여럿이 한꺼번에 불러도 한 번만 들어간다."""
    q = get_rq_queue()
    if not q:
        return LIST_THUMB_ENQUEUE_UNAVAILABLE
    lock_key = _thumb_lock_key(job_id)
    try:
        if not q.connection.set(lock_key, "1", nx=True, ex=int(lock_seconds)):
            return LIST_THUMB_ENQUEUE_DUPLICATE
    except Exception as e:  # noqa: BLE001 — 그림을 못 맡겨도 화면은 떠야 한다
        logger.warning(f"[RQ] {kind} thumb lock failed: {e}")
        return LIST_THUMB_ENQUEUE_UNAVAILABLE
    if _put_in(q, f"enqueue_{kind}_thumb_generation", task, lambda add: fill(
            partial(add, job_id=job_id, job_timeout="2m", result_ttl=600, failure_ttl=86400))):
        return LIST_THUMB_ENQUEUE_QUEUED
    try:
        q.connection.delete(lock_key)  # 다음에 볼 때 다시 넣을 수 있게 푼다
    except Exception as e:  # noqa: BLE001 — 못 풀어도 시간이 지나면 풀린다
        logger.warning(f"[RQ] {kind} thumb lock release failed: {e}")
    return LIST_THUMB_ENQUEUE_UNAVAILABLE


def _thumb_lock_key(job_id: str) -> str:
    return f"foms:{job_id}:lock"


def release_part_thumb_lock(job_id: str) -> bool:
    """생산 카드 그림을 못 만들었을 때, 다음에 볼 때 다시 맡길 수 있게 자물쇠를 푼다. 풀었으면 True 다."""
    try:
        q = get_rq_queue()
        if not q:
            return False
        q.connection.delete(_thumb_lock_key(job_id))
        return True
    except Exception as e:  # noqa: BLE001 — 못 풀어도 시간이 지나면 풀린다
        logger.warning(f"[RQ] part thumb lock release failed: {e}")
        return False


def enqueue_geocode_order_address(order_id: int) -> bool:
    """주문 주소의 좌표를 찾게 한다."""
    return _put("enqueue_geocode_order_address", f"{_TASK_PATH_PREFIX}.geocode_order_address",
                lambda add: add(int(order_id), job_timeout="2m"))


def enqueue_channeltalk_inbound(event_log_id: int) -> bool:
    """채널톡에서 들어온 소식을 처리하게 한다."""
    return _put("enqueue_channeltalk_inbound", f"{_TASK_PATH_PREFIX}.process_channeltalk_inbound",
                lambda add: add(event_log_id, job_timeout="5m"))


def enqueue_naver_fulfillment(link_id: int, action: str, actor_user_id: int | None = None) -> bool:
    """네이버에 발주 확인이나 발송 처리를 보내게 한다."""
    return _put("enqueue_naver_fulfillment", f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
                lambda add: add(int(link_id), str(action), actor_user_id, job_timeout="5m"))


def enqueue_naver_refresh(link_id: int, actor_user_id: int | None = None) -> bool:
    """이 네이버 주문이 속한 집의 주문을 모두 네이버에서 다시 읽게 한다."""
    return _put("enqueue_naver_refresh", f"{_TASK_PATH_PREFIX}.run_naver_refresh_task",
                lambda add: add(int(link_id), actor_user_id, job_timeout="5m"))


def enqueue_naver_cancel(link_id: int, reason: str, detail: str | None = None, actor_user_id: int | None = None,
                         product_order_ids: list[str] | None = None) -> bool:
    """네이버 주문을 우리가 취소하게 한다.

    Args:
        link_id: 네이버 주문 줄. 이 줄이 속한 집을 처리한다.
        reason: 네이버가 정한 취소 사유 코드.
        detail: 자세한 사유.
        actor_user_id: 누른 사람.
        product_order_ids: 취소할 상품 주문. None 이면 집 전체이고, 빈 목록이면 워커가 거절한다.
    """
    q = get_rq_queue()
    if not q:
        return False
    chosen = _chosen_only(product_order_ids)
    return _put_in(q, "enqueue_naver_cancel", f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
                   lambda add: add(int(link_id), "cancel", actor_user_id, reason=str(reason), detail=detail,
                                   **chosen, job_timeout="5m"))


def enqueue_naver_return(link_id: int, reason: str, detail: str | None = None, actor_user_id: int | None = None,
                         approve: bool = False, product_order_ids: list[str] | None = None) -> bool:
    """네이버에 반품을 접수하게 한다. ``approve`` 면 접수한 것을 이어서 승인한다. 나머지는 `enqueue_naver_cancel` 과 같다."""
    q = get_rq_queue()
    if not q:
        return False
    chosen = _chosen_only(product_order_ids)
    return _put_in(q, "enqueue_naver_return", f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
                   lambda add: add(int(link_id), "return", actor_user_id, reason=str(reason), detail=detail,
                                   approve=bool(approve), **chosen, job_timeout="5m"))


def _chosen_only(product_order_ids: list[str] | None) -> dict[str, list[str]]:
    """고른 상품 주문만 처리하라는 값. 고르지 않았으면 아예 넘기지 않아야 워커가 집 전체를 처리한다."""
    return {} if product_order_ids is None else {"product_order_ids": list(product_order_ids)}


def enqueue_naver_return_reject(link_id: int, reason: str, actor_user_id: int | None = None) -> bool:
    """네이버 반품을 거부하게 한다. ``reason`` 은 코드가 아니라 구매자에게 그대로 보이는 문장이다."""
    return _put("enqueue_naver_return_reject", f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
                lambda add: add(int(link_id), "return-reject", actor_user_id, reason=str(reason), job_timeout="5m"))


def enqueue_naver_cancel_approve(link_id: int, actor_user_id: int | None = None) -> bool:
    """구매자가 낸 네이버 취소 요청을 승인하게 한다."""
    return _put("enqueue_naver_cancel_approve", f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
                lambda add: add(int(link_id), "cancel-approve", actor_user_id, job_timeout="5m"))


def enqueue_naver_return_approve(link_id: int, actor_user_id: int | None = None) -> bool:
    """이미 접수된 네이버 반품을 승인하게 한다. 접수하면서 승인한 것과 기록에서 갈리도록 따로 둔다."""
    return _put("enqueue_naver_return_approve", f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
                lambda add: add(int(link_id), "return-approve", actor_user_id, job_timeout="5m"))


def enqueue_naver_backfill(start_iso: str, end_iso: str, dry_run: bool = False) -> bool:
    """지난 네이버 주문을 이 구간(한국 시각)만큼 다시 모으게 한다. ``dry_run`` 이면 조회만 한다."""
    return _put("enqueue_naver_backfill", f"{_TASK_PATH_PREFIX}.run_naver_backfill_task",
                lambda add: add(str(start_iso), str(end_iso), bool(dry_run), job_timeout="2h"))


def enqueue_naver_order_sync(dry_run: bool = False) -> bool:
    """새 네이버 주문을 지금 모으게 한다. ``dry_run`` 이면 조회만 한다."""
    return _put("enqueue_naver_order_sync", f"{_TASK_PATH_PREFIX}.run_naver_order_sync_task",
                lambda add: add(bool(dry_run), job_timeout="10m"))


#: 정산 동기화의 일 번호. 하나로 정해 두고, 여러 번 눌러도 끝나기 전에는 다시 넣지 않는다.
_SETTLE_SYNC_JOB_ID = "naver_settle_sync"

#: 아직 끝나지 않은 상태. 끝난 일도 한동안 Redis 에 남아 있어, 있는지만 보면 끝난 뒤에도 다시 못 넣는다.
_SETTLE_SYNC_ACTIVE_STATUSES = frozenset({"queued", "started", "deferred", "scheduled"})

#: 정산 동기화를 맡긴 결과. 화면의 답과 감사 기록에 이 글자가 그대로 남는다.
SETTLE_ENQUEUE_QUEUED = "queued"
SETTLE_ENQUEUE_DUPLICATE = "duplicate"
SETTLE_ENQUEUE_UNAVAILABLE = "unavailable"
SETTLE_ENQUEUE_STATES: tuple[str, ...] = (SETTLE_ENQUEUE_QUEUED, SETTLE_ENQUEUE_DUPLICATE,
                                          SETTLE_ENQUEUE_UNAVAILABLE)


def _settle_sync_in_flight(q: Any) -> bool:
    """정산 동기화가 아직 대기열에 있거나 도는 중인지 본다.

    알 수 없으면 False 다. 두 번 돌아도 같은 결과로 덮어쓰지만, 안 넣으면 사람이 누른 동기화가 말없이 사라진다.
    """
    try:
        from rq.exceptions import NoSuchJobError  # noqa: PLC0415 — 대기열을 쓰는 서버에서만 있으면 된다
        from rq.job import Job  # noqa: PLC0415 — 위와 같다

        job = Job.fetch(_SETTLE_SYNC_JOB_ID, connection=q.connection)
        return str(job.get_status(refresh=True) or "") in _SETTLE_SYNC_ACTIVE_STATUSES
    except NoSuchJobError:
        return False
    except Exception as e:  # noqa: BLE001 — 알 수 없으면 넣는 쪽이 낫다
        logger.warning(f"[RQ] settle sync dedupe check failed: {e}", exc_info=True)
        return False


def enqueue_naver_settle_sync(actor_user_id: int | None = None, *, backfill_from: str | None = None,
                              dry_run: bool = False) -> str:
    """네이버 정산을 맞추게 한다. 앞서 넣은 것이 끝나지 않았으면 다시 넣지 않는다.

    Args:
        actor_user_id: 누른 사람.
        backfill_from: 이날(``YYYY-MM-DD``)부터 다시 받는다. 없으면 늘 받는 구간이다.
        dry_run: True 면 조회만 하고 저장하지 않는다.

    Returns:
        ``SETTLE_ENQUEUE_STATES`` 가운데 하나.
    """
    q = get_rq_queue()
    if not q:
        return SETTLE_ENQUEUE_UNAVAILABLE
    try:
        if _settle_sync_in_flight(q):
            logger.info("[RQ] 정산 동기화가 이미 큐에 있다 — 중복 enqueue 하지 않는다")
            return SETTLE_ENQUEUE_DUPLICATE
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_settle_sync_task",
            actor_user_id,
            str(backfill_from) if backfill_from else None,
            bool(dry_run),
            job_id=_SETTLE_SYNC_JOB_ID,
            job_timeout="2h",
        )
        return SETTLE_ENQUEUE_QUEUED
    except Exception as e:  # noqa: BLE001 — 화면이 지금은 할 수 없다고 알린다
        logger.error(f"[RQ] enqueue_naver_settle_sync error: {e}", exc_info=True)
        return SETTLE_ENQUEUE_UNAVAILABLE
