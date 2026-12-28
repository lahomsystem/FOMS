"""출고 대시보드 AS 추천 넣기 · 취소 · 연결 해제의 '한 벌' 묶음(적용 + 감사 로그 + 커밋 + 캐시 무효화).

:mod:`foms.services.shipment.as_recommendation` 의 오케스트레이터(apply/cancel/detach)를 불러 쓰고,
감사 로그(SecurityLog)를 더해 커밋한 뒤 출고 · 주문 목록 캐시를 비운다. 출고 대시보드 [넣기] · [취소]와
AS 탭 [매칭] · [연결 해제]가 같이 쓴다. 실패하면 롤백하고 예외를 그대로 올린다 — HTTP 변환은 호출자 몫이다.
"""
from __future__ import annotations

import datetime
import importlib
import logging
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from foms.services import shipment_as_recommendation_cache as _asrec
from foms.services.common import dashboard_cache as _dc
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_log import append_system_log
from foms.services.orders.as_schedule_link import SOURCE_SHIPMENT, clear_link, read_link
from foms.services.shipment.as_recommendation import (
    ASRecommendationError,
    _lock_pair,
    _read_snapshots,
    _safe_int,
    _write_ship_recommendations,
    apply_as_recommendation,
    cancel_as_recommendation,
)
from models import Order, SecurityLog

logger = logging.getLogger(__name__)


def detach_as_recommendation(
    session: Session, *, shipment_order_id: int, as_order_id: int, actor_user_id: int,
    now: Optional[datetime.datetime] = None, system_log_text: Optional[str] = None,
) -> Dict[str, Any]:
    """추천 연결만 끊는다 — 출고 snapshot 과 AS 기준 일정 링크를 지우고 **방문일 · 담당은 그대로** 둔다.

    :func:`cancel_as_recommendation` 이 수동 변경 때문에 409 를 낼 때, AS 탭 [연결 해제]가 방문일을
    건드리지 않고 연결만 풀기 위해 쓴다(snapshot 이 남아 출고 화면에 '연결됨' 으로 보이는 것을 막는다).
    링크는 이 출고건이 만든 것일 때만 지운다(다른 기준에 손으로 재매칭한 링크는 보존).
    """
    now = now or now_utc_naive()
    ship, as_order = _lock_pair(session, shipment_order_id, as_order_id)
    as_link = read_link(as_order.structured_data or {})
    owns_link = (
        as_link is not None and _safe_int(as_link.get("ref_order_id")) == ship.id
        and as_link.get("source") == SOURCE_SHIPMENT
    )

    def _detach_as_mutator(sd: dict) -> None:
        if owns_link:
            clear_link(sd)
        if system_log_text:
            append_system_log(sd, text=system_log_text)

    _write_ship_recommendations(
        session, ship.id, as_order.id, None, actor_user_id=actor_user_id,
        event_type="AS_RECOMMENDATION_DETACHED",
        payload={
            "domain": "SHIPMENT_DOMAIN", "action": "AS_RECOMMENDATION_DETACHED",
            "shipment_order_id": ship.id, "as_order_id": as_order.id,
            "change_method": "API", "source_screen": "as_dashboard_schedule_link",
        },
        now=now, as_sd_mutator=_detach_as_mutator,
    )
    return {"as_order_id": as_order.id, "shipment_version": ship.mutation_version,
            "as_version": as_order.mutation_version, "change_set": None, "change_count": 0}


def detach_as_recommendation_and_commit(
    session: Session, *, shipment_order_id: int, as_order_id: int, actor_user_id: int,
    audit_label: str = "AS 탭 기준 일정 연결만 해제", cache_reason: str = "api_as_schedule_link",
    **kwargs: Any,
) -> Dict[str, Any]:
    """:func:`detach_as_recommendation` + 감사 로그 + 커밋 + 캐시 무효화 한 벌."""
    try:
        result = detach_as_recommendation(
            session, shipment_order_id=shipment_order_id, as_order_id=as_order_id,
            actor_user_id=actor_user_id, **kwargs,
        )
        _commit_with_audit(
            session, result, actor_user_id=actor_user_id,
            message=f"{audit_label}: 출고 #{shipment_order_id} → AS #{as_order_id}",
            shipment_order_id=shipment_order_id, as_order_id=as_order_id,
        )
    except Exception:
        session.rollback()
        raise
    _invalidate_after_commit(cache_reason)
    return result


def has_as_recommendation_snapshot(ship: Order, as_order_id: int) -> bool:
    """출고 Order 에 이 AS 건의 추천 snapshot 이 남아 있는가(넣기로 만든 연결인지 판별)."""
    return any(int(r.get("as_order_id") or 0) == int(as_order_id) for r in _read_snapshots(ship))


def _invalidate_after_commit(reason: str) -> None:
    """커밋 뒤 출고·주문 목록 캐시와 AS 추천 캐시를 비운다(best-effort, 실패해도 응답은 성공).

    AS 추천 적용/취소는 출고 줄의 AS 소속과 방문일을 바꾸고 workflow.stage 는 바꾸지 않는다 →
    출고 대시보드(추천 행)와 주문 목록만 무효화한다. 모듈 속성으로 불러 시험이 바꿔치기할 수 있다.
    """
    try:
        _dc.invalidate_dashboard_families(_dc.DASHBOARD_FAMILY_SHIPMENT, _dc.DASHBOARD_FAMILY_ORDERS)
    except Exception:  # noqa: BLE001 - 캐시 실패가 이미 커밋된 쓰기를 실패로 만들면 안 된다
        logger.warning("[AS-REC] dashboard slice cache invalidate failed", exc_info=True)
    try:
        _asrec.invalidate_shipment_as_recommendation_cache(reason=reason)
    except Exception:  # noqa: BLE001
        logger.warning("[AS-REC] shipment recommendation cache invalidate failed", exc_info=True)


def _commit_with_audit(
    session: Session, result: Dict[str, Any], *, actor_user_id: int, message: str,
    shipment_order_id: int, as_order_id: int,
) -> None:
    """감사 로그(SecurityLog)를 더하고 커밋한다. ``result`` 에서 change_set·change_count 를 뺀다.

    D35-b: 감사 헤더 ``detail['change_set']`` 이 AS 주문 변경 원장 행과 잇는 열쇠다 — 행이 0이어도
    열쇠는 늘 넣는다. 커밋이 실패하면 롤백하고 예외를 그대로 올린다.
    """
    change_set = result.pop("change_set", None)
    change_count = result.pop("change_count", 0)
    session.add(SecurityLog(
        user_id=actor_user_id, message=message,
        detail={
            "change_set": change_set, "change_count": change_count,
            "shipment_order_id": shipment_order_id, "as_order_id": as_order_id,
        },
    ))
    session.commit()


def apply_as_recommendation_and_commit(
    session: Session, *, shipment_order_id: int, as_order_id: int, actor_user_id: int,
    audit_label: str = "출고 대시보드 AS 추천 적용", cache_reason: str = "shipment_as_recommendations_apply",
    **kwargs: Any,
) -> Dict[str, Any]:
    """출고 [넣기]와 AS 탭 [매칭]이 **같이 부르는** 넣기 한 벌(적용 + 감사 로그 + 커밋 + 캐시 무효화).

    :func:`apply_as_recommendation` 의 인자(``cycle_id``·``force``·``system_log_text`` 등)를 그대로
    받는다. 실패하면 롤백하고 예외(:class:`ASRecommendationError`·``ASCycleError`` 등)를 올린다 —
    HTTP 변환은 호출자 몫이다.
    """
    try:
        result = apply_as_recommendation(
            session, shipment_order_id=shipment_order_id, as_order_id=as_order_id,
            actor_user_id=actor_user_id, **kwargs,
        )
        _commit_with_audit(
            session, result, actor_user_id=actor_user_id,
            message=(f"{audit_label}: 출고 #{shipment_order_id} → "
                     f"AS #{as_order_id} ({result['applied_date']})"),
            shipment_order_id=shipment_order_id, as_order_id=as_order_id,
        )
    except Exception:
        session.rollback()
        raise
    _invalidate_after_commit(cache_reason)
    _notify_as_installers(session, as_order_id, result, actor_user_id)
    return result


#: 배정 알림 모듈 — 이름으로 늦게 불러 층 의존 래칫(함수 안 ``import`` 문)에 걸리지 않게 한다.
_NOTICES_MODULE = "foms.services.notifications.installer_notices"


def _notify_as_installers(session: Session, as_order_id: int, result: Dict[str, Any], actor_user_id: int) -> None:
    """AS 추천 [넣기] · AS 탭 [매칭]으로 AS 에 새로 들어간 기사님에게 배정 푸시(설계서 2026-12-17 §2). 실패는 로그만."""
    try:
        notices = importlib.import_module(_NOTICES_MODULE)
        as_order = session.get(Order, as_order_id)
        names = notices.added_names(result.get("previous_names") or [], result.get("assigned_names") or [])
        if as_order is not None and names:
            notices.notify_installer_assigned(session, as_order, names, actor_user_id=actor_user_id)
    except Exception:
        logger.exception("[AS_REC] installer assign notice failed as=%s", as_order_id)


def cancel_as_recommendation_and_commit(
    session: Session, *, shipment_order_id: int, as_order_id: int, actor_user_id: int,
    audit_label: str = "출고 대시보드 AS 추천 취소", cache_reason: str = "shipment_as_recommendations_cancel",
    **kwargs: Any,
) -> Dict[str, Any]:
    """출고 [취소]와 AS 탭 [매칭됨 → 해제]가 같이 부르는 취소 한 벌(복원 + 감사 로그 + 커밋 + 캐시)."""
    try:
        result = cancel_as_recommendation(
            session, shipment_order_id=shipment_order_id, as_order_id=as_order_id,
            actor_user_id=actor_user_id, **kwargs,
        )
        _commit_with_audit(
            session, result, actor_user_id=actor_user_id,
            message=f"{audit_label}: 출고 #{shipment_order_id} → AS #{as_order_id}",
            shipment_order_id=shipment_order_id, as_order_id=as_order_id,
        )
    except Exception:
        session.rollback()
        raise
    _invalidate_after_commit(cache_reason)
    return result


#: 취소가 이 사유로 거절되면 방문일 · 담당은 두고 연결만 푼다(AS 탭 [연결 해제]와 출고 [×]가 같은 글을 쓴다).
LINK_ONLY_GUIDE_MESSAGES: Dict[str, str] = {
    "MANUAL_VISIT_CHANGE": "방문일을 직접 바꾸셨기 때문에 방문일과 담당은 그대로 두고 연결만 풀었습니다.",
    "MANUAL_CREW_CHANGE": "담당 시공자를 직접 바꾸셨기 때문에 방문일과 담당은 그대로 두고 연결만 풀었습니다.",
    "AS_COMPLETED": "완료된 AS 라 방문일과 담당은 그대로 두고 연결만 풀었습니다.",
    "NO_AS_CYCLE": "접수된 AS 가 없어 방문일과 담당은 그대로 두고 연결만 풀었습니다.",
    "AS_CYCLE_MISMATCH": "현재 AS 회차와 맞지 않아 방문일과 담당은 그대로 두고 연결만 풀었습니다.",
}


def cancel_or_detach_as_recommendation_and_commit(
    session: Session, *, shipment_order_id: int, as_order_id: int, actor_user_id: int,
    detach_system_log_text: Optional[str] = None, **cancel_kwargs: Any,
) -> Dict[str, Any]:
    """취소를 먼저 시도하고, 수동 변경 · 완료 등으로 거절되면 연결 · 출고 기록만 풀고 물러난다.

    출고 [×]와 AS 탭 [연결 해제]가 같이 부른다. 복원에 성공하면 ``restored=True``, 연결만 풀었으면
    ``restored=False`` 와 한글 안내 ``message`` 를 돌려준다. 그 밖의 거절(예: 추천 정보 불일치)은
    :class:`ASRecommendationError` 를 그대로 올린다. 실패하면 롤백한다.

    Args:
        session: DB 세션.
        shipment_order_id: 기준 출고 주문 id.
        as_order_id: AS 주문 id.
        actor_user_id: 실행한 사용자 id.
        detach_system_log_text: 연결만 풀 때 AS 타임라인에 남길 글.
        **cancel_kwargs: :func:`cancel_as_recommendation_and_commit` 에 그대로 넘길 인자.

    Returns:
        취소 결과 dict + ``restored``(bool) (+ 연결만 풀었으면 ``message``).
    """
    try:
        result = cancel_as_recommendation_and_commit(
            session, shipment_order_id=shipment_order_id, as_order_id=as_order_id,
            actor_user_id=actor_user_id, **cancel_kwargs,
        )
    except ASRecommendationError as err:
        guide = LINK_ONLY_GUIDE_MESSAGES.get(err.error_code)
        if guide is None:
            raise
        result = detach_as_recommendation_and_commit(
            session, shipment_order_id=shipment_order_id, as_order_id=as_order_id,
            actor_user_id=actor_user_id, system_log_text=detach_system_log_text,
        )
        result["restored"] = False
        result["message"] = guide
        return result
    result["restored"] = True
    return result


__all__ = [
    "LINK_ONLY_GUIDE_MESSAGES", "cancel_or_detach_as_recommendation_and_commit",
    "apply_as_recommendation_and_commit", "cancel_as_recommendation_and_commit",
    "detach_as_recommendation", "detach_as_recommendation_and_commit",
    "has_as_recommendation_snapshot",
]
