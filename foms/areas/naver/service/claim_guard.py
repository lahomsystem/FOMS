"""보내기 전에 막아야 할 경우를 가리고 처리 상태를 연결 줄에 적는다."""

from __future__ import annotations

import logging
from collections.abc import Container
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_phase import blocks_irreversible, extract_claim
from foms.areas.naver.service.claim_state import cancel_locks_household_state, is_partial_canceled
from foms.areas.naver.service.link_state import FulfillmentError, triage_of, write_link_state
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")


def claim_guard(session: Session, links: list[ExternalOrderLink], *,
                 action: str, stamp: datetime,
                 scope: Optional[list[ExternalOrderLink]] = None) -> None:
    """취소 · 반품 · 교환이 걸린 상품주문이 있으면 네이버를 부르지 않고 막는다.

    발송처리는 구매자에게 "배송 시작"으로 보이고 되돌릴 수 없다. 화면이 잠겨 있어도 요청은 따로 올 수 있어
    서버가 마지막으로 막는다. 누른 사람은 이미 "요청했습니다"를 보았으므로 막은 까닭을 연결 줄에 남긴다.

    Args:
        session: DB 세션.
        links: 한 집의 연결 줄.
        action: ``confirm`` · ``dispatch`` · ``cancel`` · ``return``. 화면의 다시 시도가 이 값을 읽는다.
        stamp: 적을 시각.
        scope: 이 줄들만 보고 이 줄들에만 까닭을 적는다. ``None`` 이면 집 전체다.
            줄을 골라 보내는 일은 이미 끝난 형제 때문에 남은 줄이 막히지 않게 이것을 넘긴다.

    Raises:
        FulfillmentError: 보는 줄 가운데 막아야 할 클레임이 있을 때.
    """
    targets = links if scope is None else scope
    for row in targets:
        claim = extract_claim(row.raw_snapshot or {})
        if not blocks_irreversible(claim):
            continue
        reason = (f"취소·반품·교환이 걸린 주문입니다({claim.get('label') or '클레임'}) — "
                  "판매자센터에서 처리하세요.")
        mark_failures({str(r.external_id): r for r in targets},
                       {str(r.external_id): reason for r in targets},
                       action=action, stamp=stamp)
        session.flush()
        raise FulfillmentError(reason)


#: 수집이 끝난 상태. 이 밖의 줄은 원본이 덜 왔을 수 있어 네이버로 보내지 않는다.
HEALTHY_SYNC_STATUSES = ("COLLECTED", "LINKED")


def broken_collection_guard(session: Session, links: list[ExternalOrderLink], *,
                             action: str, stamp: datetime) -> None:
    """수집이 실패했거나 보류된 상품주문이 섞인 집은 네이버를 부르지 않고 막는다.

    발주확인은 되돌릴 수 없다. 원본이 덜 온 주문을 보내면 잘못 읽은 주문이 그대로 확정된다.
    화면 목록에는 이런 줄이 없지만 이력에서 바로 열 수 있어 서버가 막는다.

    Args:
        session: DB 세션.
        links: 한 집의 연결 줄.
        action: 화면의 다시 시도가 읽는 값(``confirm``).
        stamp: 적을 시각.

    Raises:
        FulfillmentError: 수집이 끝나지 않은 상품주문이 하나라도 있을 때.
    """
    broken = [row for row in links
              if (row.sync_status or "") not in HEALTHY_SYNC_STATUSES]
    if not broken:
        return
    reason = ("수집이 완료되지 않은 상품주문이 있는 건입니다"
              f"({', '.join(sorted({str(r.sync_status) for r in broken}))}) — "
              "수집을 먼저 정상화하세요.")
    mark_failures({str(r.external_id): r for r in links},
                   {str(r.external_id): reason for r in links},
                   action=action, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def cancel_guard(session: Session, links: list[ExternalOrderLink], *,
                  action: str, stamp: datetime) -> list[ExternalOrderLink]:
    """우리가 취소한 상품주문이 있는 집에 발주확인 · 발송처리를 보내도 되는지 가린다.

    우리가 방금 낸 취소는 다음 수집 때까지 네이버 원본에 없어 :func:`claim_guard` 로는 막지 못한다.
    집을 통째로 취소했거나 취소가 실패한 채 남아 있으면 집 전체를 막는다.

    Args:
        session: DB 세션.
        links: 한 집의 연결 줄.
        action: ``confirm`` · ``dispatch``. 화면의 다시 시도가 이 값을 읽는다.
        stamp: 적을 시각.

    Returns:
        막지 않을 때, 일부만 골라 취소해서 보낼 대상에서 빼야 할 줄.

    Raises:
        FulfillmentError: 집 전체를 막아야 할 때.
    """
    locked = [row for row in links if cancel_locks_household_state(triage_of(row))]
    failed = [row for row in links
              if str(triage_of(row).get("last_error") or "").strip()
              and triage_of(row).get("last_error_action") == "cancel"]
    if not locked and not failed:
        return [row for row in links if is_partial_canceled(row)]
    if locked:
        canceled = [row for row in links if triage_of(row).get("canceled_at")]
        reason = ("취소한 주문입니다 — 발주확인·발송처리를 보내지 않습니다"
                  f"(취소된 상품주문 {len(canceled)}건).")
    else:
        reason = (f"취소가 실패한 상품주문이 있습니다({len(failed)}건) — 발주확인·발송처리를 "
                  "보내지 않습니다. 취소를 먼저 끝내세요.")
    # 취소가 실패했다는 기록은 덮지 않는다. 덮으면 다음에 누를 때 막을 근거가 없어져 발송이 나간다.
    targets = [row for row in links if row not in failed]
    mark_failures({str(row.external_id): row for row in targets},
                   {str(row.external_id): reason for row in targets},
                   action=action, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _refusals(data: dict[str, Any], known: Optional[Container[str]]) -> tuple[dict[str, str], list[str], bool]:
    """답에 든 거절을 ``({상품주문번호: 까닭}, [누구 것인지 모르는 까닭], 우리 주문에 없는 번호가 왔는지)`` 로 읽는다."""
    failures: dict[str, str] = {}
    nameless: list[str] = []
    strange = False
    for row in (data.get("failProductOrderInfos") or []):
        if not isinstance(row, dict):
            continue
        reason = str(row.get("message") or row.get("failMessage")
                     or row.get("reason") or "네이버가 실패로 처리했습니다.")[:500]
        pid = str(row.get("productOrderId") or "").strip()
        if pid and (known is None or pid in known):
            failures[pid] = reason
            continue
        nameless.append(reason)
        if pid:
            strange = True
            logger.warning("[NAVER] 우리 주문에 없는 번호를 거절했다는 답이 옴 pid=%s: %s", pid, reason)
    return failures, nameless, strange


def _accepted(data: dict[str, Any]) -> Optional[set[str]]:
    """네이버가 받았다고 한 상품주문번호. 답에 성공 목록이 없으면 ``None``."""
    accepted = data.get("successProductOrderIds")
    if accepted is None:
        infos = data.get("successProductOrderInfos")
        if isinstance(infos, list):
            accepted = [row.get("productOrderId") for row in infos if isinstance(row, dict)]
    return {str(pid) for pid in accepted if pid} if isinstance(accepted, list) else None


def _unconfirmed_reason(accepted: Optional[set[str]], nameless: list[str], strange: bool) -> str:
    """받았다는 말도 거절했다는 말도 없는 상품주문에 적을 까닭."""
    said = "; ".join(nameless)[:400]
    if accepted is not None:
        return "네이버가 성공 목록에 넣지 않았습니다." + (f" 사유: {said}" if said else "")
    whose = "우리 주문에 없는 번호입니다" if strange else "상품주문번호가 없습니다"
    return (f"네이버가 실패를 알렸으나 {whose}: {said} "
            "— 다시 보내기 전에 판매자센터에서 처리 상태를 확인하세요.")


def split_result(payload: Any, ids: list[str], *,
                 known: Optional[Container[str]] = None) -> tuple[list[str], dict[str, str]]:
    """네이버의 답을 상품주문마다 성공과 실패로 가른다.

    네이버는 상태 코드 200 을 주면서 몸에 거절을 담기도 한다. 이를 놓치면 나가지 않은 주문에 보냈다는
    기록이 남아 다시는 보내지 않는다. 성공 목록도 거절도 없는 답은 모두 성공으로 본다. 근거 없이 실패로
    적으면 이미 나간 것을 사람이 다시 보낸다.

    Args:
        payload: 클라이언트가 돌려준 답.
        ids: 이번에 보낸 상품주문번호.
        known: 우리가 아는 상품주문번호. 주면 그 밖의 번호로 온 거절은 번호 없이 온 거절처럼 센다.
            누구의 거절인지 알 수 없어, 성공이라고 적혀 오지 않은 건은 성공으로 치지 않는다.

    Returns:
        ``(성공한 번호, {실패한 번호: 까닭})``.
    """
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        data = payload if isinstance(payload, dict) else {}

    failures, nameless, strange = _refusals(data, known)
    accepted = _accepted(data)
    if accepted is not None or nameless:
        reason = _unconfirmed_reason(accepted, nameless, strange)
        for pid in ids:
            if pid not in (accepted or ()) and pid not in failures:
                failures[pid] = reason
    elif not failures and len(ids) > 1:
        # 여러 건을 보냈는데 목록이 없으면 네이버가 답의 모양을 바꿨다는 신호다.
        logger.warning("[NAVER] 응답 모양 미상 — 성공/실패 목록이 없어 %d건을 전건 "
                       "성공으로 처리했다. 응답 키: %s", len(ids),
                       sorted(data.keys())[:20])
    return [pid for pid in ids if pid not in failures], failures


def mark_failures(rows: dict[str, ExternalOrderLink], failures: dict[str, str],
                   *, action: str, stamp: datetime) -> None:
    """실패한 상품주문에 까닭과, 어느 일이 실패했는지를 적는다.

    화면의 다시 시도가 ``last_error_action`` 을 읽고 같은 일을 다시 보낸다.
    """
    for pid, reason in failures.items():
        row = rows.get(pid)
        if row is None:
            continue
        write_link_state(row, {"last_error": reason, "last_error_at": stamp.isoformat(),
                           "last_error_action": action})
