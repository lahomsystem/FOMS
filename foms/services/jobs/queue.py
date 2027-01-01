"""
Redis Queue (RQ) 연결 및 enqueue 헬퍼.
REDIS_URL 있으면 enqueue 가능. (USE_RQ_WORKER는 start.sh 전용, enqueue와 분리)
"""

from __future__ import annotations

import logging
from typing import Optional
import os

logger = logging.getLogger(__name__)

_rq_queue = None

# NOTE:
# Enqueued RQ job function paths use this canonical prefix (strict track WR-J1).
# Root ``services/jobs/tasks.py`` remains a thin re-export of
# ``foms.services.jobs.tasks`` so workers resolving *legacy* payload strings that
# still reference ``services.jobs.tasks.*`` import the same callables during drain.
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


def get_rq_queue():
    """RQ default 큐 반환. REDIS_URL 있으면 enqueue 가능 (FOMS 웹)."""
    global _rq_queue
    if _rq_queue is not None:
        return _rq_queue
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        return None
    try:
        from redis import Redis
        from rq import Queue

        # socket_*timeout: Redis 가 blackhole 상태(하드웨어 장애 등)면 from_url 기본값
        # (None = OS TCP 타임아웃, 수십~130초)로는 enqueue 가 웹 워커를 통째로 붙잡는다.
        # 2026-07-21 Redis 장애 때 rate_limit / dashboard_cache 에만 상한을 넣고 이
        # 경로는 빠졌다. 초과 시 예외 → 아래 호출부의 기존 fail-open(False 반환 +
        # 동기 fallback)이 흡수한다.
        conn = Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)
        _rq_queue = Queue("default", connection=conn)
        return _rq_queue
    except Exception as e:
        logger.warning(f"[RQ] get_queue failed: {e}", exc_info=True)
        return None


def _probe_rq_workers(q=None) -> tuple[int, bool]:
    """워커 수를 재고, **잰 것인지 못 잰 것인지**까지 함께 돌려준다.

    ``get_rq_worker_count`` 는 실패했을 때도 0 을 준다. 그러면 "워커가 정말 0대"와
    "Redis 가 일시적으로 대답을 못 해 셀 수 없었다"가 같은 값이 되어, 호출부가 멀쩡한
    시스템을 두고 "워커가 한 대도 없습니다. WORKER 서비스를 확인하세요"라고 말한다
    (2026-08-26 CEO 지적). 판정이 필요한 호출부는 이 함수를 쓴다.

    Args:
        q: RQ 큐. 없으면 기본 큐를 잡는다.

    Returns:
        ``(worker_count, known)``. ``known`` 이 False 면 ``worker_count`` 는 **모른다는
        뜻의 0** 이지 "0대"가 아니다.
    """
    q = q or get_rq_queue()
    if not q:
        # 큐 자체가 없으면 워커도 없다 — 이건 못 잰 것이 아니라 확실히 아는 사실이다.
        return 0, True

    try:
        from rq import Worker

        return int(Worker.count(connection=q.connection, queue=q)), True
    except Exception as e:
        logger.warning(f"[RQ] Worker.count failed: {e}", exc_info=True)

    try:
        from rq import Worker

        workers = Worker.all(connection=q.connection, queue=q)
        return len(workers), True
    except Exception as e:
        logger.warning(f"[RQ] Worker.all fallback failed: {e}", exc_info=True)
        return 0, False


def get_rq_worker_count(q=None):
    """Return the live worker count for the default queue.

    세지 못한 경우에도 0 을 준다 — "0대"와 "못 셌다"를 갈라야 하는 호출부는
    :func:`_probe_rq_workers` 또는 :func:`get_rq_runtime_status` 의
    ``worker_count_known`` 을 본다.
    """
    count, _known = _probe_rq_workers(q)
    return count


def get_rq_runtime_status():
    """Inspect Redis reachability and live worker count for readiness checks.

    ``worker_count_known`` 이 False 면 ``worker_count`` 의 0 은 **"모른다"**는 뜻이다.
    ping 은 통했는데 그 직후 ``Worker.count`` 가 실패하는 짧은 창이 실제로 있고, 그때
    0 을 "워커 0대"로 읽으면 화면이 멀쩡한 WORKER 서비스를 의심하라고 말한다.
    """
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        return {
            "state": "disabled",
            "worker_count": 0,
            "worker_count_known": True,
        }

    q = get_rq_queue()
    if not q:
        return {
            "state": "unreachable",
            "worker_count": 0,
            "worker_count_known": True,
        }

    try:
        q.connection.ping()
    except Exception as e:
        logger.warning(f"[RQ] ping failed: {e}", exc_info=True)
        return {
            "state": "unreachable",
            "worker_count": 0,
            "worker_count_known": True,
        }

    worker_count, known = _probe_rq_workers(q)
    return {
        "state": "reachable",
        "worker_count": worker_count,
        "worker_count_known": known,
    }


def enqueue_thumbnail_generation(attachment_id, storage_key):
    """
    썸네일 생성 job enqueue.
    RQ 활성화 시 큐에 넣고, 아니면 None 반환 (호출측에서 ThreadPool fallback).
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.create_thumbnail_for_attachment",
            int(attachment_id),
            storage_key,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_thumbnail error: {e}", exc_info=True)
        return False


def enqueue_heic_conversion(attachment_id, storage_key):
    """주문 첨부 HEIC → JPEG 변환 job enqueue(SPEC 2026-11-04-heic-to-jpeg).

    RQ 활성화 시 큐에 넣고 True, 아니면 False(호출측이 ThreadPool 로 돌린다).
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.convert_heic_attachment",
            int(attachment_id),
            storage_key,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_heic_conversion error: {e}", exc_info=True)
        return False


#: ``enqueue_list_thumb_generation`` 의 3상태(정산 동기화와 같은 모양 — 큐 부재와 중복을 같은 값으로 접지 않는다).
LIST_THUMB_ENQUEUE_QUEUED = "queued"
LIST_THUMB_ENQUEUE_DUPLICATE = "duplicate"
LIST_THUMB_ENQUEUE_UNAVAILABLE = "unavailable"


def enqueue_list_thumb_generation(storage_key: str, *, job_id: str, lock_seconds: int, size: int = 320) -> str:
    """목록 작은 그림(320px) 만들기 job enqueue — 같은 key 는 한 번만(SPEC 2026-11-19-list-drawing-small-image).

    중복 방지는 Redis ``SET NX`` 자물쇠(``lock_seconds`` 동안)로 원자적으로 한다 — 목록 한 화면이 같은
    그림 길을 여러 번 불러도, 두 web 프로세스가 동시에 불러도 큐에는 한 번만 들어간다. job id 도 key
    해시로 고정해(``job_id``) 큐에서 어느 key 인지 알아볼 수 있게 한다.

    **동기 폴백은 없다** — web 이 그림을 줄이지 않는다(gevent 프로세스가 멈춘다). 큐가 없으면 원본이 계속 나간다.

    Args:
        storage_key: 원본 key.
        job_id: 고정 job id(:func:`foms.services.files.list_thumb.list_thumb_job_id`).
        lock_seconds: 같은 key 를 다시 넣지 않는 시간(초).
        size: 긴 변(px). 320 은 작업 인자를 예전처럼 key 하나만 넣는다 — 배포 순간 아직 옛 코드인 워커도
            받을 수 있게(SPEC 2026-11-20-mid-size-image). 640 은 ``(key, 640)``.

    Returns:
        ``"queued"`` 새로 넣음 / ``"duplicate"`` 자물쇠가 살아 있어 안 넣음 /
        ``"unavailable"`` 큐 없음 · Redis 장애 · enqueue 실패.
    """
    q = get_rq_queue()
    if not q:
        return LIST_THUMB_ENQUEUE_UNAVAILABLE
    lock_key = f"foms:{job_id}:lock"
    try:
        if not q.connection.set(lock_key, "1", nx=True, ex=int(lock_seconds)):
            return LIST_THUMB_ENQUEUE_DUPLICATE
    except Exception as e:
        logger.warning(f"[RQ] list thumb lock failed: {e}")
        return LIST_THUMB_ENQUEUE_UNAVAILABLE
    try:
        args = (str(storage_key),) if int(size) == 320 else (str(storage_key), int(size))
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.create_list_thumb_for_key",
            *args,
            job_id=job_id,
            job_timeout="2m",
            result_ttl=600,
            failure_ttl=86400,
        )
        return LIST_THUMB_ENQUEUE_QUEUED
    except Exception as e:
        logger.error(f"[RQ] enqueue_list_thumb_generation error: {e}", exc_info=True)
        try:
            q.connection.delete(lock_key)  # 못 넣었으면 다음 방문이 다시 넣게 자물쇠를 푼다
        except Exception as cleanup_error:
            logger.warning(f"[RQ] list thumb lock release failed: {cleanup_error}")
        return LIST_THUMB_ENQUEUE_UNAVAILABLE


def enqueue_part_thumb_generation(storage_key: str, *, job_id: str, lock_seconds: int,
                                  task: str = "create_part_thumb_for_key") -> str:
    """생산 카드 720 작은 그림 만들기 job enqueue — 같은 key 는 한 번만(설계서 2026-12-19-image-work-off-web §8).

    규칙은 :func:`enqueue_list_thumb_generation` 과 같다(Redis ``SET NX`` 자물쇠 · 고정 job id · 재시도 없음 ·
    동기 폴백 없음 · 예외를 올리지 않음). 작업은 ``task(storage_key)`` — 기본은 720 작은 그림, 크게 보기 그림은
    ``create_part_view_for_key``(이름을 나눠 배포 순간의 옛 워커도 720 작업은 그대로 받는다).

    Returns:
        ``"queued"`` / ``"duplicate"`` / ``"unavailable"`` (``LIST_THUMB_ENQUEUE_*`` 값).
    """
    q = get_rq_queue()
    if not q:
        return LIST_THUMB_ENQUEUE_UNAVAILABLE
    lock_key = f"foms:{job_id}:lock"
    try:
        if not q.connection.set(lock_key, "1", nx=True, ex=int(lock_seconds)):
            return LIST_THUMB_ENQUEUE_DUPLICATE
    except Exception as e:
        logger.warning(f"[RQ] part thumb lock failed: {e}")
        return LIST_THUMB_ENQUEUE_UNAVAILABLE
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.{task}",
            str(storage_key),
            job_id=job_id,
            job_timeout="2m",
            result_ttl=600,
            failure_ttl=86400,
        )
        return LIST_THUMB_ENQUEUE_QUEUED
    except Exception as e:
        logger.error(f"[RQ] enqueue_part_thumb_generation error: {e}", exc_info=True)
        try:
            q.connection.delete(lock_key)  # 못 넣었으면 다음 방문이 다시 넣게 자물쇠를 푼다
        except Exception as cleanup_error:
            logger.warning(f"[RQ] part thumb lock release failed: {cleanup_error}")
        return LIST_THUMB_ENQUEUE_UNAVAILABLE


def release_part_thumb_lock(job_id: str) -> bool:
    """생산 카드 720 작은 그림 예약 자물쇠를 푼다 — 일이 일시적 까닭으로 끝나 다음 방문이 다시 예약하게 할 때.

    Redis 를 못 쓰거나 풀기가 실패해도 예외를 올리지 않는다(경고 로그만).

    Returns:
        자물쇠를 풀었으면 True, 큐를 못 쓰거나 실패했으면 False.
    """
    try:
        q = get_rq_queue()
        if not q:
            return False
        q.connection.delete(f"foms:{job_id}:lock")
        return True
    except Exception as e:
        logger.warning(f"[RQ] part thumb lock release failed: {e}")
        return False


def enqueue_geocode_order_address(order_id):
    """
    주문 주소 지오코딩 job enqueue (Phase C).
    RQ 활성화 시 큐에 넣고, 아니면 False 반환.
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.geocode_order_address",
            int(order_id),
            job_timeout="2m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_geocode_order_address error: {e}", exc_info=True)
        return False


def enqueue_channeltalk_inbound(event_log_id: int):
    """
    채널톡 인바운드 웹훅 파싱 및 처리 job enqueue (CT-E-05).
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.process_channeltalk_inbound",
            event_log_id,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_channeltalk_inbound error: {e}", exc_info=True)
        return False


def enqueue_naver_fulfillment(link_id: int, action: str, actor_user_id=None):
    """발주확인·발송처리 job enqueue (NAVER-INGEST-02 T16-G).

    web 은 네이버를 직접 부르지 않는다(호출 IP 계약). 큐가 없으면 False 를 돌려주고
    화면이 "지금은 처리할 수 없다"를 그대로 보여준다 — 조용히 성공한 척하지 않는다.
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
            int(link_id), str(action), actor_user_id,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_fulfillment error: {e}", exc_info=True)
        return False


def enqueue_naver_refresh(link_id: int, actor_user_id: Optional[int] = None) -> bool:
    """집 1건 **다시 읽기** job enqueue (T4).

    읽기 전용이지만 큐를 거치는 이유는 같다 — 커머스API 에 등록된 호출 IP 가 WORKER
    것뿐이라 web 에서 상세 조회를 내면 차단된다. 되돌릴 수 없는 호출은 **하나도 없다**.

    Args:
        link_id: 기준 수집 링크 id(그 링크가 속한 집 전체를 다시 읽는다).
        actor_user_id: 화면에서 누른 사람(기록용).

    Returns:
        큐에 넣었으면 True. 큐가 없거나 실패하면 False — 화면이 "지금은 다시 읽을 수
        없다"를 그대로 보여준다(조용히 성공한 척하지 않는다).
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_refresh_task",
            int(link_id), actor_user_id,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_refresh error: {e}", exc_info=True)
        return False


def enqueue_naver_cancel(link_id: int, reason: str, detail: Optional[str] = None,
                         actor_user_id: Optional[int] = None,
                         product_order_ids: Optional[list[str]] = None) -> bool:
    """판매자 직접취소 job enqueue (스펙 §3.4 · NVCLAIM-PARTIAL-01).

    발주확인·발송처리와 같은 출구(WORKER)를 쓴다 — 커머스API 호출 IP 가 WORKER 것뿐이다.
    큐가 없으면 False 를 돌려주고 화면이 "판매자센터에서 처리하세요"를 그대로 보여준다.

    Args:
        link_id: 기준 수집 링크 id(집 판정의 기준).
        reason: 취소 사유 코드(라우트가 검사했고 서비스가 호출 직전에 다시 본다).
        detail: 취소 상세 사유(선택).
        actor_user_id: 화면에서 누른 사람(기록용).
        product_order_ids: 세 의미 — ``None`` = 키 부재 = 집 전체(job kwargs 도 오늘과 같다) /
            ``[]`` = 서비스가 거절(라우트는 400 으로 먼저 막는다) / ``[id…]`` = 그 상품주문만.
            **None 이 아닐 때만** job kwargs 에 실린다.

    Returns:
        큐에 넣었으면 True.
    """
    q = get_rq_queue()
    if not q:
        return False
    extra = ({"product_order_ids": list(product_order_ids)}
             if product_order_ids is not None else {})
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
            int(link_id), "cancel", actor_user_id,
            reason=str(reason), detail=detail, **extra,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_cancel error: {e}", exc_info=True)
        return False



def enqueue_naver_return(link_id: int, reason: str, detail: Optional[str] = None,
                         actor_user_id: Optional[int] = None,
                         approve: bool = False,
                         product_order_ids: Optional[list[str]] = None) -> bool:
    """판매자 반품 접수 job enqueue (T8-S1). ``approve`` 면 승인까지 (T8-S2).

    취소와 **같은 출구**(WORKER)를 쓴다 — 커머스API 에 등록된 호출 IP 가 WORKER 것뿐이다.
    같은 태스크(``run_naver_fulfillment_task``)에 ``action="return"`` 으로 태운다:
    실패 사유를 DB 에 남기고 커밋하는 규율이 그 자리에 이미 있고, 갈래를 새로 파면
    그 규율이 두 벌이 된다(한쪽만 고쳐지는 자리가 된다).

    큐가 없으면 False 를 돌려주고 화면이 "지금은 접수할 수 없다"를 그대로 보여준다 —
    **불가역 경로라 조용히 성공한 척하는 것이 제일 나쁘다**.

    Args:
        link_id: 기준 수집 링크 id(그 링크가 속한 집 전체가 함께 처리된다).
        reason: 반품 사유 코드(``fulfillment.RETURN_REASONS`` 안의 값 — 라우트가 이미 검사했고
            서비스가 호출 직전에 한 번 더 본다).
        detail: 반품 상세 사유(선택, 500자).
        actor_user_id: 화면에서 누른 사람(기록용).
        approve: 접수 성공분을 이어서 승인할지.
        product_order_ids: 세 의미(NVCLAIM-PARTIAL-01) — ``None`` = 키 부재 = 집 전체(job kwargs
            도 오늘과 같다) / ``[]`` = 서비스가 거절(라우트는 400 으로 먼저 막는다) /
            ``[id…]`` = 그 상품주문만. **None 이 아닐 때만** job kwargs 에 실린다.

    Returns:
        큐에 넣었으면 True.
    """
    q = get_rq_queue()
    if not q:
        return False
    extra = ({"product_order_ids": list(product_order_ids)}
             if product_order_ids is not None else {})
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
            int(link_id), "return", actor_user_id,
            reason=str(reason), detail=detail, approve=bool(approve), **extra,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_return error: {e}", exc_info=True)
        return False

def enqueue_naver_return_reject(link_id: int, reason: str,
                                actor_user_id: Optional[int] = None) -> bool:
    """판매자 반품 **거부** job enqueue (T8-S3).

    접수·승인과 **같은 출구**(WORKER)·같은 태스크(``run_naver_fulfillment_task``,
    ``action="return-reject"``)를 쓴다 — 실패 사유를 DB 에 남기고 커밋하는 규율이 그 자리에
    이미 있고, 갈래를 새로 파면 그 규율이 두 벌이 된다.

    ``reason`` 은 사유 **코드가 아니라 문장**이다. 구매자에게 그대로 전달되므로 화이트리스트로
    거를 수 없다 — 대신 라우트가 빈 문장을 막고 서비스가 호출 직전에 한 번 더 본다.

    큐가 없으면 False 를 돌려주고 화면이 "지금은 거부할 수 없다"를 그대로 보여준다 —
    **불가역 경로라 조용히 성공한 척하는 것이 제일 나쁘다**.

    Args:
        link_id: 기준 수집 링크 id(그 링크가 속한 집 전체가 함께 처리된다).
        reason: 거부 사유 문장.
        actor_user_id: 화면에서 누른 사람(기록용).

    Returns:
        큐에 넣었으면 True.
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
            int(link_id), "return-reject", actor_user_id,
            reason=str(reason),
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_return_reject error: {e}", exc_info=True)
        return False


def enqueue_naver_cancel_approve(link_id: int,
                                 actor_user_id: Optional[int] = None) -> bool:
    """구매자 취소요청 **승인** job enqueue (T9-G1).

    접수·승인·거부와 **같은 출구**(WORKER)·같은 태스크(``run_naver_fulfillment_task``,
    ``action="cancel-approve"``)를 쓴다 — 실패 사유를 DB 에 남기고 커밋하는 규율이 그 자리에
    이미 있고, 갈래를 새로 파면 그 규율이 두 벌이 된다.

    **사유가 없다.** 네이버 취소 승인은 path 파라미터만 받는다(공식 문서 2026-09-01).
    보낼 것이 없으니 화이트리스트로 거를 것도 없다 — 대신 서비스가 호출 직전에 클레임
    상태와 보류값을 한 번 더 본다.

    큐가 없으면 False 를 돌려주고 화면이 "지금은 승인할 수 없다"를 그대로 보여준다 —
    **불가역 경로라 조용히 성공한 척하는 것이 제일 나쁘다**.

    Args:
        link_id: 기준 수집 링크 id(그 링크가 속한 집 전체가 함께 처리된다).
        actor_user_id: 화면에서 누른 사람(기록용).

    Returns:
        큐에 넣었으면 True.
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
            int(link_id), "cancel-approve", actor_user_id,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_cancel_approve error: {e}", exc_info=True)
        return False


def enqueue_naver_return_approve(link_id: int,
                                 actor_user_id: Optional[int] = None) -> bool:
    """반품 **승인** job enqueue — 접수와 분리된 독립 경로 (T9-G2).

    접수 경로(:func:`enqueue_naver_return` 의 ``approve=True``)와 **다른 action** 을 쓴다.
    같은 action 으로 묶으면 감사 원장에서 "접수하면서 승인한 것"과 "이미 있던 반품을
    승인한 것"이 안 갈린다 — 환불을 누가 냈는지 읽으려는 목적이 무너진다.

    Args:
        link_id: 기준 수집 링크 id(그 링크가 속한 집 전체가 함께 처리된다).
        actor_user_id: 화면에서 누른 사람(기록용).

    Returns:
        큐에 넣었으면 True.
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_fulfillment_task",
            int(link_id), "return-approve", actor_user_id,
            job_timeout="5m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_return_approve error: {e}", exc_info=True)
        return False


def enqueue_naver_backfill(start_iso: str, end_iso: str, dry_run: bool = False):
    """네이버 과거 주문 소급 수집(백필) job enqueue (NAVER-INGEST-BACKFILL).

    "지금 수집" 과 같은 이유로 web 은 **enqueue 만** 한다 — 네이버 HTTP 는 등록된 IP 가
    WORKER 것뿐이다. 백필은 창 수만큼 호출이 이어지므로 job timeout 을 넉넉히 잡는다
    (90일 = 창 90개 + 창마다 0.5초 간격 + 상세 조회).

    Args:
        start_iso: 구간 시작(ISO-8601, KST).
        end_iso: 구간 끝(ISO-8601, KST).
        dry_run: True 면 조회까지만.

    Returns:
        enqueue 성공 여부.
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_backfill_task",
            str(start_iso), str(end_iso), bool(dry_run),
            job_timeout="2h",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_backfill error: {e}", exc_info=True)
        return False


def enqueue_naver_order_sync(dry_run: bool = False):
    """네이버 주문 수집 job enqueue (NAVER-INGEST-01 "지금 수집").

    web 은 **enqueue 만** 한다. 실제 네이버 HTTP 는 WORKER 가 낸다 — 커머스API센터에
    등록된 호출 IP 가 WORKER 것뿐이라 web 에서 직접 부르면 차단된다. 취향이 아니라 제약이다.
    """
    q = get_rq_queue()
    if not q:
        return False
    try:
        q.enqueue(
            f"{_TASK_PATH_PREFIX}.run_naver_order_sync_task",
            bool(dry_run),
            job_timeout="10m",
        )
        return True
    except Exception as e:
        logger.error(f"[RQ] enqueue_naver_order_sync error: {e}", exc_info=True)
        return False


#: 정산 동기화 job 의 고정 id. 같은 id 가 큐에 살아 있으면 새로 넣지 않는다 —
#: 화면의 "지금 동기화" 를 연타해도 워커(동시성 1)가 같은 구간을 여러 번 훑지 않게 한다.
_SETTLE_SYNC_JOB_ID = "naver_settle_sync"

#: 아직 끝나지 않은 것으로 보는 job 상태. 끝난 job 의 해시는 result_ttl 동안 남으므로
#: "존재하는가" 로 판정하면 성공 직후 몇 분간 다시 못 돌린다.
_SETTLE_SYNC_ACTIVE_STATUSES = frozenset({"queued", "started", "deferred", "scheduled"})

#: ``enqueue_naver_settle_sync`` 의 3상태(CFO 감사 F-02). 다른 ``enqueue_*`` 는 그대로 bool 이다.
#: 큐 부재·enqueue 실패·중복을 같은 False 로 접으면 화면이 Redis 장애를 "이미 대기 중"으로
#: 말하고 감사 행도 그렇게 남아, 장애 뒤 무슨 일이 있었는지 복원할 수 없다.
#: API·JSON·감사 detail 에 문자열 그대로 실리므로 Enum 이 아니라 리터럴 상수다.
SETTLE_ENQUEUE_QUEUED = "queued"            # 큐에 새로 들어갔다
SETTLE_ENQUEUE_DUPLICATE = "duplicate"      # 같은 job(_SETTLE_SYNC_JOB_ID)이 큐에 살아 있다
SETTLE_ENQUEUE_UNAVAILABLE = "unavailable"  # 큐가 없다·Redis 장애·enqueue 예외 — 화면은 "지금은 동기화할 수 없습니다"
SETTLE_ENQUEUE_STATES: tuple[str, ...] = (SETTLE_ENQUEUE_QUEUED, SETTLE_ENQUEUE_DUPLICATE,
                                          SETTLE_ENQUEUE_UNAVAILABLE)


def _settle_sync_in_flight(q) -> bool:
    """정산 동기화 job 이 이미 큐에 살아 있는지.

    판정하지 못하면 **False**(넣는다)로 기울인다 — 중복 실행은 파티션 통째 교체라
    멱등이지만, 안 넣는 쪽으로 기울면 사람이 누른 동기화가 조용히 사라진다.

    Args:
        q: RQ 큐.

    Returns:
        아직 실행 중이거나 대기 중이면 True.
    """
    try:
        from rq.exceptions import NoSuchJobError
        from rq.job import Job

        job = Job.fetch(_SETTLE_SYNC_JOB_ID, connection=q.connection)
        return str(job.get_status(refresh=True) or "") in _SETTLE_SYNC_ACTIVE_STATUSES
    except NoSuchJobError:
        return False
    except Exception as e:
        logger.warning(f"[RQ] settle sync dedupe check failed: {e}", exc_info=True)
        return False


def enqueue_naver_settle_sync(actor_user_id: Optional[int] = None, *,
                              backfill_from: Optional[str] = None,
                              dry_run: bool = False) -> str:
    """네이버 정산 동기화 job enqueue (SETTLE-CHANNEL-01 §4) — 결과를 **3상태**로 말한다.

    "지금 수집" 과 같은 이유로 web 은 **enqueue 만** 한다 — 커머스API 에 등록된 호출 IP 가
    WORKER 것뿐이다. **동기 폴백은 없다**: 여기서 직접 부르면 차단된 IP 로 나가 조용히
    실패한다. 큐가 없으면 ``unavailable`` 을 돌려주고 화면이 "지금은 동기화할 수 없습니다"를
    그대로 말한다(CFO 감사 F-02 — 큐 부재와 중복을 같은 값으로 접으면 장애가 "이미 대기 중"
    으로 보인다). 다른 ``enqueue_*`` 는 그대로 bool 이다.

    백필(90일)은 창을 순차로 돌아 호출이 수백 회가 되므로 timeout 을 넉넉히 잡는다.

    Args:
        actor_user_id: 화면에서 누른 사람(기록용).
        backfill_from: 소급 적재 시작일(``YYYY-MM-DD``). 없으면 기본 구간.
        dry_run: True 면 조회까지만 하고 아무것도 쓰지 않는다.

    Returns:
        :data:`SETTLE_ENQUEUE_STATES` 중 하나 —
        ``"queued"`` 큐에 넣었다 /
        ``"duplicate"`` 같은 job 이 살아 있어 넣지 않았다 /
        ``"unavailable"`` 큐 부재·Redis 장애·enqueue 실패 — 화면은 '지금은 동기화할 수 없습니다'.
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
    except Exception as e:
        # 무로그 삼킴 금지 — 실패는 ERROR 로 남기고 화면에는 "지금은 할 수 없다"로 간다.
        logger.error(f"[RQ] enqueue_naver_settle_sync error: {e}", exc_info=True)
        return SETTLE_ENQUEUE_UNAVAILABLE
