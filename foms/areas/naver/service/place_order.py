"""발주 확인을 보내고 실패 표시를 다룬다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import (
    broken_collection_guard,
    cancel_guard,
    claim_guard,
    mark_failures,
    split_result,
)
from foms.areas.naver.service.claim_state import is_partial_canceled
from foms.areas.naver.service.household import group_links, dispatch_call_order, is_place_pending
from foms.areas.naver.service.link_state import FulfillmentError, triage_of, write_link_state
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")

#: 어느 일에서 실패했는지 적히지 않은 기록을 읽는 이름. 실패 목록과 ``확인함`` 이 같은 값을 써야
#: 화면에 보이는 줄과 지워지는 줄이 같다.
_DEFAULT_FAILURE_ACTION = "confirm"

#: 승인이 끝나면 내릴 실패. 같은 일의 실패만 내린다. 반품 접수 실패는 환불되지 않았다는 유일한 기록이라
#: 다른 일 때문에 지워지면 안 된다. 반품을 거부해도 접수 실패는 그대로이므로 여기에 넣지 않는다.
CLAIM_SETTLED_CLEARS: dict[str, tuple[str, ...]] = {
    "cancel-approve": ("cancel", "cancel-approve"),
    "return-approve": ("return", "return-approve"),
}

#: 실패가 없을 때의 값.
_NO_FAILURE = {"last_error": "", "last_error_at": "", "last_error_action": ""}


def confirm_place_order(session: Session, client: Any, *, link_id: int,
                        actor_user_id: Optional[int] = None,
                        now: Optional[datetime] = None) -> dict[str, Any]:
    """한 집의 발주를 확인한다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        client: 커머스API 클라이언트.
        link_id: 그 집의 연결 줄 하나.
        actor_user_id: 누른 사람.
        now: 적을 시각. 없으면 지금이다.

    Returns:
        ``confirmed`` · ``skipped`` 는 상품주문번호 목록. 이미 확인한 것은 ``skipped`` 에 든다.

    Raises:
        FulfillmentError: 확인하면 안 되는 집이거나, 하나라도 확인하지 못했을 때.
    """
    stamp = now or now_utc_naive()
    links = group_links(session, link_id)
    excluded = _refuse_locked(session, links, stamp=stamp)
    # 판매자센터에서 이미 확인한 것도 뺀다. 다시 보내면 네이버가 실패로 답한다.
    todo = dispatch_call_order([row for row in links
                                if is_place_pending(row) and row not in excluded])
    settled = [row for row in links if row not in todo]
    done: list[str] = []
    if todo:
        response = _send(session, client, todo, settled, link_id=link_id, stamp=stamp)
        _clear_stale_failures(settled)
        done = _record(session, todo, response, link_id=link_id, stamp=stamp, actor_user_id=actor_user_id)
    else:
        _clear_stale_failures(settled)
        session.flush()
    return {"confirmed": done, "skipped": [row.external_id for row in settled]}


def _refuse_locked(session: Session, links: list[ExternalOrderLink], *,
                   stamp: datetime) -> list[ExternalOrderLink]:
    """클레임 · 취소 · 수집 문제로 확인하면 안 되는 집이면 막고, 아니면 뺄 줄을 준다.

    골라서 취소한 상품주문은 클레임을 볼 때 뺀다. 그 줄 때문에 남은 상품주문까지 막히면 안 된다.
    """
    claim_guard(session, links, action="confirm", stamp=stamp,
                 scope=[row for row in links if not is_partial_canceled(row)])
    excluded = cancel_guard(session, links, action="confirm", stamp=stamp)
    broken_collection_guard(session, links, action="confirm", stamp=stamp)
    return excluded


def _clear_stale_failures(rows: list[ExternalOrderLink]) -> None:
    """보낼 것이 없는 줄에 남은 실패를 지운다. 다시 보낼 일이 없어 여기서 지우지 않으면 계속 화면에 뜬다.

    먼저 지우면 네이버가 답하는 동안 이 집의 줄을 잡고 있게 되므로, 답을 받은 뒤에 부른다.
    """
    for row in rows:
        if str(triage_of(row).get("last_error") or "").strip():
            write_link_state(row, _NO_FAILURE)


def _send(session: Session, client: Any, todo: list[ExternalOrderLink],
          settled: list[ExternalOrderLink], *, link_id: int, stamp: datetime) -> Any:
    """발주 확인을 보내고 네이버의 답을 준다. 부르다가 실패하면 줄마다 까닭을 적고 오류를 낸다."""
    ids = [str(row.external_id) for row in todo]
    try:
        return client.confirm_place_orders(ids)
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 까닭을 남겨야 화면이 실패를 알린다
        _clear_stale_failures(settled)
        mark_failures({str(row.external_id): row for row in todo},
                       {pid: str(exc)[:500] for pid in ids}, action="confirm", stamp=stamp)
        session.flush()
        logger.warning("[NAVER] 발주확인 실패 link=%s: %s", link_id, exc)
        raise FulfillmentError(f"발주확인에 실패했습니다: {exc}") from exc


def _record(session: Session, todo: list[ExternalOrderLink], response: Any, *, link_id: int,
            stamp: datetime, actor_user_id: Optional[int]) -> list[str]:
    """확인된 줄과 실패한 줄에 결과를 적고 확인된 번호를 준다. 하나라도 실패했으면 적은 뒤에 오류를 낸다."""
    by_id = {str(row.external_id): row for row in todo}
    done, failures = split_result(response, list(by_id))
    mark_failures(by_id, failures, action="confirm", stamp=stamp)
    for pid in done:
        write_link_state(by_id[pid], {"place_confirmed_at": stamp.isoformat(),
                                  "place_confirmed_by": actor_user_id, **_NO_FAILURE})
        # 목록 필터가 보는 칸이다. 다음 수집을 기다리지 않고 바로 맞춘다.
        by_id[pid].place_order_status = "OK"
    session.flush()
    if failures:
        logger.warning("[NAVER] 발주확인 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail = "; ".join(f"{pid}: {reason}" for pid, reason in failures.items())
        raise FulfillmentError(f"발주확인 일부가 실패했습니다: {detail}")
    logger.info("[NAVER] 발주확인 완료 link=%s 건수=%d", link_id, len(done))
    return done


def failure_action(link: ExternalOrderLink) -> str:
    """이 상품주문이 어느 일에서 실패했는지 준다. 실패가 없으면 빈 글자다.

    Returns:
        ``confirm`` · ``dispatch`` · ``cancel`` · ``return`` 같은 소문자 이름.
        일 이름 없이 까닭만 적힌 기록은 :data:`_DEFAULT_FAILURE_ACTION` 으로 읽는다.
    """
    state = triage_of(link)
    if not str(state.get("last_error") or "").strip():
        return ""
    return str(state.get("last_error_action") or _DEFAULT_FAILURE_ACTION).strip().lower()


def _demote_failure(row: ExternalOrderLink, *, action: str, stamp: datetime,
                    reason: str, actor_user_id: Optional[int] = None) -> None:
    """실패를 화면에서 내리고, 무엇을 누가 왜 내렸는지 ``last_error_cleared`` 쪽 칸에 남긴다.

    Args:
        row: 연결 줄.
        action: 내리는 실패가 난 일.
        stamp: 적을 시각.
        reason: 사람이 닫았으면 ``human-ack``, 승인이 끝나 닫혔으면 ``cancel-approved`` / ``return-approved``.
        actor_user_id: 닫은 사람. 승인이 끝나 닫혔으면 ``None``.
    """
    text = str(triage_of(row).get("last_error") or "")
    write_link_state(row, {**_NO_FAILURE,
                       "last_error_cleared": text,
                       "last_error_cleared_action": action,
                       "failure_cleared_at": stamp.isoformat(),
                       "failure_cleared_reason": reason,
                       "failure_cleared_by": actor_user_id})


def clear_settled_failures(rows: list[ExternalOrderLink], *, approve_action: str,
                            stamp: datetime) -> list[int]:
    """승인이 끝난 상품주문에서 같은 일의 실패만 내린다. 다른 줄이나 다른 일의 실패는 그대로 둔다.

    Args:
        rows: 승인이 끝난 연결 줄.
        approve_action: ``cancel-approve`` / ``return-approve``. 그 밖의 값이면 아무것도 하지 않는다.
        stamp: 적을 시각.

    Returns:
        실패를 내린 연결 줄 id 목록.
    """
    actions = CLAIM_SETTLED_CLEARS.get(approve_action, ())
    cleared: list[int] = []
    for row in rows:
        action = failure_action(row)
        if action in actions:
            _demote_failure(row, action=action, stamp=stamp, reason=f"{approve_action}d")
            cleared.append(int(row.id))
    if cleared:
        logger.info("[NAVER] 클레임 확정으로 %s 축 실패 %d건을 내렸다 link_ids=%s",
                    approve_action, len(cleared), cleared)
    return cleared


def clear_failure(session: Session, *, link_id: int,
                  actor_user_id: Optional[int] = None,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """사람이 확인한 실패를 화면에서 내린다. 네이버는 부르지 않는다.

    화면은 한 집에 실패 한 가지만 보여 준다. 그래서 ``link_id`` 와 같은 일로 실패한 줄만 내리고, 사람이
    보지 못한 다른 일의 실패는 남긴다. 발주 확인 · 발송 기록은 건드리지 않는다. 지우면 네이버를 다시 부른다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        link_id: 사람이 확인한 연결 줄.
        actor_user_id: 확인한 사람.
        now: 적을 시각. 없으면 지금이다.

    Returns:
        ``cleared`` 내린 수, ``kept`` 남긴 수, ``action`` 내린 일, ``link_ids`` 내린 줄. 그 줄의 실패가
        이미 없으면 ``action`` 이 비고 아무것도 내리지 않는다.

    Raises:
        FulfillmentError: 연결 줄을 찾지 못했을 때.
    """
    stamp = now or now_utc_naive()
    links = group_links(session, link_id)
    target = next((failure_action(row) for row in links if int(row.id) == int(link_id)), "")
    failed = [row for row in links if failure_action(row)]
    seen = [row for row in failed if failure_action(row) == target]
    for row in seen:
        _demote_failure(row, action=target, stamp=stamp, reason="human-ack", actor_user_id=actor_user_id)
    session.flush()
    kept = len(failed) - len(seen)
    logger.info("[NAVER] 실패 기록 지움 link=%s 작업=%s 건수=%d 남김=%d",
                link_id, target or "-", len(seen), kept)
    return {"cleared": len(seen), "kept": kept, "action": target,
            "link_ids": [int(row.id) for row in seen]}
