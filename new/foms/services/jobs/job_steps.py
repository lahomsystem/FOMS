"""대기열 작업의 속 걸음 — 넘어진 일 적기 · 세션 닫기 · 네이버 조작.

작업 함수(이름 · 매개변수 · 커밋 차례)는 :mod:`foms.services.jobs.tasks` 가 가진다.

여기서는 ``foms`` 를 하나도 불러오지 않는다. 필요한 모듈과 함수는 작업 함수가 받아 넘긴다 — 지연 import 가 일어나는
자리와 워커가 뜰 때 읽는 모듈을 그대로 두려고.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Optional

#: 작업 함수와 같은 로거 — 로그를 이 이름으로 거르는 자리가 그대로 찾는다.
logger = logging.getLogger("foms.services.jobs.tasks")


@contextmanager
def job_errors(head: str) -> Iterator[None]:
    """작업이 넘어지면 ``<head>: <예외>`` 를 남기고 그대로 다시 올린다(대기열이 실패로 적는다)."""
    try:
        yield
    except Exception as e:
        logger.error(f"{head}: {e}", exc_info=True)
        raise


@contextmanager
def job_session(sessions: Any, rollback: bool = False) -> Iterator[Any]:
    """작업이 소유하는 DB 세션 — 끝나면 어떻게 끝났든 ``close`` 다음 ``remove`` 한다.

    ``sessions`` 는 작업 함수가 그때 불러온 ``db.db_session`` 이다. ``rollback`` 을 켜면 예외로 끝날 때 먼저 되돌린다.
    """
    db = sessions()
    try:
        yield db
    except Exception:
        if rollback:
            db.rollback()
        raise
    finally:
        db.close()
        sessions.remove()


def naver_notification_baseline(db: Any) -> Optional[int]:
    """이번 작업이 **새로 만든** 알림만 가려낼 기준선(작업 전 최대 알림 id).

    커밋 뒤에 이 값보다 큰 id 만 push 대상으로 본다. 이미 있던 알림을 다시 큐에 넣지 않는 장치다.

    Args:
        db: 작업이 소유한 DB 세션.

    Returns:
        현재 최대 알림 id(행이 없으면 0). 조회가 실패하면 None — 그때는 push 를 건너뛴다(기준선 없이 훑으면 옛 알림까지
        다시 나간다).
    """
    try:
        from sqlalchemy import func  # noqa: PLC0415 — 실패를 여기서 삼키는 자리 안에 둔다

        from models import Notification  # noqa: PLC0415 — 위와 같다

        return int(db.query(func.max(Notification.id)).scalar() or 0)
    except Exception as exc:  # noqa: BLE001 — 부가 배달의 준비 실패가 본체를 죽이지 않게
        logger.error("[RQ] 네이버 push 기준선 조회 실패 — 이번 실행은 push 를 건너뛴다: %s",
                     exc, exc_info=True)
        return None


def enqueue_one_naver_push(enqueue: Any, db: Any, notification_id: int) -> str:
    """알림 1건에 push job 을 걸고 집계 칸 이름(``enqueued`` · ``skipped`` · ``failed``)을 돌려준다."""
    try:
        result = enqueue(notification_id, db=db) or {}
    except Exception as exc:  # noqa: BLE001 — 배달 실패가 본체를 죽이지 않게
        logger.error("[RQ] 네이버 알림 push enqueue 실패 id=%s(동기화는 유지): %s",
                     notification_id, exc, exc_info=True)
        return "failed"
    if result.get("enqueued"):
        return "enqueued"
    # 예외는 아니지만 push 는 안 나갔다 — 이유를 남겨야 "왜 안 왔지"를 셀 수 있다.
    logger.warning("[RQ] 네이버 알림 push 미발송 id=%s reason=%s",
                   notification_id, result.get("reason"))
    return "skipped"


def call_fulfillment_action(fulfillment: Any, db: Any, client: Any, action: str, *, link_id: Any, actor_user_id: Any,
                            reason: Any, detail: Any, approve: Any, product_order_ids: Any) -> Any:
    """``action`` 에 맞는 서비스(``fulfillment`` 모듈)를 부른다. 모르는 ``action`` 이면 ``ValueError``."""
    # 대상 목록은 **있을 때만** 넘긴다 — None(집 전체)이면 그 인자 없이 부른다. [] 와 목록의 뜻은 서비스가 가린다.
    extra = ({"product_order_ids": list(product_order_ids)}
             if product_order_ids is not None else {})
    if action == "confirm":
        return fulfillment.confirm_place_order(db, client, link_id=int(link_id), actor_user_id=actor_user_id)
    if action == "dispatch":
        return fulfillment.dispatch_order(db, client, link_id=int(link_id), actor_user_id=actor_user_id)
    if action == "cancel":
        return fulfillment.cancel_order(
            db, client, link_id=int(link_id), reason=str(reason or ""),
            detail=detail, actor_user_id=actor_user_id, **extra)
    if action == "return":
        return fulfillment.request_return(
            db, client, link_id=int(link_id), reason=str(reason or ""),
            detail=detail, actor_user_id=actor_user_id, approve=bool(approve), **extra)
    if action == "return-reject":
        return fulfillment.reject_return(
            db, client, link_id=int(link_id), reason=str(reason or ""), actor_user_id=actor_user_id)
    if action == "cancel-approve":
        # 환불이 확정되고 되돌리는 API 가 없다. 네이버 규격상 사유를 보내지 않는다.
        return fulfillment.approve_cancel(db, client, link_id=int(link_id), actor_user_id=actor_user_id)
    if action == "return-approve":
        # 접수 때의 ``approve=True`` 와 **일부러 갈라 둔다** — 감사 원장에서 두 갈래를 구분해 읽어야 한다.
        return fulfillment.approve_return(db, client, link_id=int(link_id), actor_user_id=actor_user_id)
    raise ValueError(f"알 수 없는 작업입니다: {action}")


def note_fulfillment_failure(fulfillment: Any, db: Any, link_id: Any, action: Any, exc: Exception) -> None:
    """서비스가 뜻하지 않은 예외(프로그래밍 · DB 오류)로 넘어졌을 때 — 되돌리고 **사유만** 따로 남긴다.

    web 은 이미 "요청했습니다"로 답했고 화면의 실패 띠가 유일한 통지 길이다. 기록 자체가 실패하면 원래 예외를 가리지
    않도록 로그만 남긴다. 원래 예외를 다시 올리는 것은 부른 쪽 몫이다.
    """
    db.rollback()
    try:
        fulfillment.record_task_failure(
            db, link_id=int(link_id), action=str(action), reason=f"작업이 실패했습니다: {exc}")
        db.commit()
    except Exception as record_exc:  # noqa: BLE001 — 통지 실패가 원인을 덮지 않게
        db.rollback()
        logger.warning("[RQ] 실패 사유 기록 실패 link=%s: %s", link_id, record_exc)
