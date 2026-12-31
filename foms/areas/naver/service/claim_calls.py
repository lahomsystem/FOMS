"""클레임을 상품주문마다 하나씩 네이버에 보내고 답을 모은다. 반품 접수 · 반품 거부 · 취소 승인이 함께 쓴다."""

from __future__ import annotations

import logging
from collections.abc import Callable, Container, Iterable
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import mark_failures, split_result
from foms.areas.naver.service.link_state import FulfillmentError
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")


def send_each(pids: Iterable[str], send: Callable[[str], Any], *, what: str, link_id: int,
              known: Optional[Container[str]] = None) -> tuple[list[str], dict[str, str]]:
    """상품주문마다 ``send`` 를 부른다. 한 건이 실패해도 나머지를 계속 보낸다.

    Args:
        pids: 보낼 상품주문번호. 이 차례대로 부른다.
        send: 번호 하나를 네이버에 보내고 답을 주는 함수.
        what: 로그에 적을 일 이름.
        link_id: 로그에 적을 연결 줄.
        known: 우리가 아는 상품주문번호. 뜻은 :func:`split_result` 와 같다.

    Returns:
        ``(받아 준 번호, {받지 않은 번호: 까닭})``.
    """
    ok_ids: list[str] = []
    failures: dict[str, str] = {}
    for pid in pids:
        try:
            response = send(pid)
        except Exception as exc:  # noqa: BLE001 — 까닭을 사람에게 그대로 보여 주고 다음 건을 보낸다
            failures[pid] = str(exc)[:500]
            logger.error("[NAVER] %s 실패 link=%s pid=%s: %s", what, link_id, pid, exc, exc_info=True)
            continue
        ok, refused = split_result(response, [pid], known=known)
        ok_ids.extend(ok)
        failures.update(refused)
    return ok_ids, failures


def said(failures: dict[str, str]) -> str:
    """실패한 상품주문과 까닭을 오류 글에 넣을 한 줄로 잇는다."""
    return "; ".join(f"{pid}: {why}" for pid, why in failures.items())


def drop_stale(session: Session, by_id: dict[str, ExternalOrderLink], stale: dict[str, str], *,
               action: str, stamp: datetime) -> dict[str, ExternalOrderLink]:
    """그사이 상태가 바뀐 줄에 까닭을 적고, 그 줄을 뺀 나머지를 준다. 남는 줄이 없으면 오류를 낸다."""
    if not stale:
        return by_id
    mark_failures(by_id, stale, action=action, stamp=stamp)
    session.flush()
    rest = {pid: row for pid, row in by_id.items() if pid not in stale}
    if not rest:
        raise FulfillmentError("; ".join(sorted(set(stale.values()))))
    return rest
