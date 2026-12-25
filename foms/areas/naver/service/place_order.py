"""발주 확인을 보내고 실패 표시를 다룬다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import (
    _broken_collection_guard,
    _cancel_guard,
    _claim_guard,
    _mark_failures,
    _split_result,
)
from foms.areas.naver.service.claim_state import is_partial_canceled
from foms.areas.naver.service.household import _links_of_group, dispatch_call_order, is_place_pending
from foms.areas.naver.service.link_state import FulfillmentError, _state, _write_state
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger(__name__)


def confirm_place_order(session: Session, client: Any, *, link_id: int,
                        actor_user_id: Optional[int] = None,
                        now: Optional[datetime] = None) -> dict[str, Any]:
    """한 집을 발주확인 처리한다 (WORKER 실행).

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: :class:`~...client.NaverCommerceClient`.
        link_id: 기준 링크 id.
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"confirmed": [...], "skipped": [...]}`` — 이미 처리된 건은 skipped.

    Raises:
        FulfillmentError: 링크가 없거나 네이버 호출이 실패했을 때.
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    # 일부 선택 취소로 취소된 행은 대상이 아니다(결정 5) — 클레임 가드도 남은 행만 본다.
    # 재수집 뒤 그 행의 스냅샷에는 CANCEL_DONE 이 실리는데, 그것이 형제를 잠그면 안 된다.
    partial = [row for row in links if is_partial_canceled(row)]
    _claim_guard(session, links, action="confirm", stamp=stamp,
                 scope=[row for row in links if row not in partial])
    excluded = _cancel_guard(session, links, action="confirm", stamp=stamp)
    _broken_collection_guard(session, links, action="confirm", stamp=stamp)
    # 컬럼(place_order_status)도 함께 본다 — 판매자센터에서 손으로 발주확인한 형제를
    # 다시 보내면 네이버가 그 건을 실패로 돌려주고, 정상인데 빨간 띠가 남는다.
    # (발송처리 쪽 not_confirmed 판정은 이미 둘을 함께 본다.)
    #
    # 순서는 **본품 먼저**다(:func:`dispatch_call_order`, #1321). 아래 ``ids`` 가 이 목록
    # 순서 그대로 나가므로 호출 순서가 결정되는 자리는 여기다.
    todo = dispatch_call_order([row for row in links
                                if is_place_pending(row) and row not in excluded])
    # 이미 발주확인이 끝난 건에 낡은 실패 사유가 남아 있으면 지운다. 판매자센터에서 손으로
    # 처리한 집은 우리 재전송이 성공할 일이 없어, 안 지우면 빨간 띠가 영구히 남는다
    # (예전에는 재전송 성공이 지워 주던 자가치유 경로다).
    healed = False
    for row in links:
        if row in todo:
            continue
        if str(_state(row).get("last_error") or "").strip():
            _write_state(row, {"last_error": "", "last_error_at": "", "last_error_action": ""})
            healed = True
    if healed:
        session.flush()
    if not todo:
        return {"confirmed": [], "skipped": [row.external_id for row in links]}

    ids = [str(row.external_id) for row in todo]
    by_id = {str(row.external_id): row for row in todo}
    try:
        response = client.confirm_place_orders(ids)
    except Exception as exc:  # noqa: BLE001 - 사유를 상태에 남기고 그대로 올린다
        _mark_failures(by_id, {pid: str(exc)[:500] for pid in ids},
                       action="confirm", stamp=stamp)
        session.flush()
        logger.warning("[NAVER] 발주확인 실패 link=%s: %s", link_id, exc)
        raise FulfillmentError(f"발주확인에 실패했습니다: {exc}") from exc

    ok_ids, failures = _split_result(response, ids)
    _mark_failures(by_id, failures, action="confirm", stamp=stamp)
    for pid in ok_ids:
        row = by_id[pid]
        _write_state(row, {"place_confirmed_at": stamp.isoformat(),
                           "place_confirmed_by": actor_user_id,
                           "last_error": "", "last_error_at": "", "last_error_action": ""})
        # 화면 필터가 보는 사본도 같이 올린다(다음 스윕을 기다리지 않게).
        row.place_order_status = "OK"
    session.flush()
    if failures:
        # 성공분은 위에서 확정했다 — 워커가 이 예외에서 commit 하므로 그 표식은 남고,
        # 재시도는 실패한 상품주문만 다시 보낸다.
        logger.warning("[NAVER] 발주확인 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail = "; ".join(f"{pid}: {reason}" for pid, reason in failures.items())
        raise FulfillmentError(f"발주확인 일부가 실패했습니다: {detail}")
    logger.info("[NAVER] 발주확인 완료 link=%s 건수=%d", link_id, len(ok_ids))
    return {"confirmed": ok_ids, "skipped": [row.external_id for row in links if row not in todo]}


#: ``last_error_action`` 이 없는 옛 실패 기록이 읽히는 이름. 화면
#: (:func:`naver_ingest._failure_rows`)이 쓰는 기본값과 **글자 그대로 같아야 한다** —
#: 두 곳이 갈리면 띠에 보이는 줄과 `확인함` 이 지우는 줄이 어긋난다.
_DEFAULT_FAILURE_ACTION = "confirm"


def failure_action(link: ExternalOrderLink) -> str:
    """이 상품주문이 **어느 작업**에서 실패했나 (실패 기록이 없으면 빈 문자열).

    실패는 작업별로 뜻이 다르다 — 발주확인 실패와 반품 접수 실패는 대응도, 다음에
    눌러야 할 버튼도 다르다. 실패 띠가 집당 한 줄이면서 그 한 줄이 **작업 하나**를
    말하는 이유이고(:func:`naver_ingest._failure_rows`), `확인함` 의 범위를 정하는
    축도 이것이다(NVCLAIM-ORDER-01 RC5 2차).

    Args:
        link: 판정할 링크(상품주문 1건).

    Returns:
        소문자 작업 이름(``confirm``·``dispatch``·``cancel``·``return`` …).
        실패 사유가 비어 있으면 빈 문자열. 사유는 있는데 작업 이름이 없는 옛 기록은
        :data:`_DEFAULT_FAILURE_ACTION` 으로 읽는다(화면과 같은 규칙).
    """
    state = _state(link)
    if not str(state.get("last_error") or "").strip():
        return ""
    return str(state.get("last_error_action") or _DEFAULT_FAILURE_ACTION).strip().lower()


#: 클레임이 확정되면 **같은 축의** 실패만 내린다 (2026-09-04). 축을 넘어 지우면
#: 발주확인·반품 실패가 조용히 사라진다 — 반품 축 ``last_error`` 는 "이 본품은 환불되지
#: 않았다"는 유일한 DB 흔적이다(황민철 집 ERP 5026). 반품 **거부**는 넣지 않는다:
#: 거부는 클레임을 끝내지만 우리 접수 실패를 무효로 만들지 않는다.
CLAIM_SETTLED_CLEARS: dict[str, tuple[str, ...]] = {
    "cancel-approve": ("cancel", "cancel-approve"),
    "return-approve": ("return", "return-approve"),
}


def _demote_failure(row: ExternalOrderLink, *, action: str, stamp: datetime,
                    reason: str, actor_user_id: Optional[int] = None) -> None:
    """실패 사유를 지우지 않고 **내린다** — 규칙 한 벌 (RC5 · 2026-09-04 공유화).

    사람이 ``확인함`` 으로 닫는 자리와, 클레임 확정이 같은 축을 닫는 자리가 **같은 모양**을
    써야 나중에 "무엇을 무엇이 닫았나"를 DB 하나로 답할 수 있다.

    Args:
        row: 대상 링크.
        action: 내리는 실패의 작업 축(``cancel``·``confirm`` …).
        stamp: 시각.
        reason: 누가 닫았나 — ``human-ack``(사람) · ``cancel-approved``/``return-approved``
            (클레임 확정이 닫음).
        actor_user_id: 사람이 닫았으면 그 사람, 시스템이면 None.
    """
    text = str(_state(row).get("last_error") or "")
    _write_state(row, {"last_error": "", "last_error_at": "", "last_error_action": "",
                       # 증거는 지우는 게 아니라 내린다(RC5).
                       "last_error_cleared": text,
                       "last_error_cleared_action": action,
                       "failure_cleared_at": stamp.isoformat(),
                       "failure_cleared_reason": reason,
                       "failure_cleared_by": actor_user_id})


def _clear_settled_failures(rows: list[ExternalOrderLink], *, approve_action: str,
                            stamp: datetime) -> list[int]:
    """클레임 승인이 성공한 상품주문의 **같은 축** 실패를 내린다 (2026-09-04).

    성공이 실패를 안 지워서, 취소 승인으로 환불까지 끝난 집에 "취소 실패" 빨간 띠가 그대로
    남았다(운영 실측 2026-09-04 10:05 실패 → 10:12 승인 성공, 띠는 그대로). 범위는 **성공한
    상품주문 그 자체 · 축 2개**로 최소한이다 — 집 전체·전 축을 지우던 옛 동작이 RC5 에서
    되돌려진 그 경로다.

    Args:
        rows: 승인이 성공한 링크들.
        approve_action: ``cancel-approve`` 또는 ``return-approve``.
        stamp: 시각.

    Returns:
        실제로 내린 링크 id 목록.
    """
    axes = CLAIM_SETTLED_CLEARS.get(approve_action, ())
    if not axes:
        return []
    cleared: list[int] = []
    for row in rows:
        action = failure_action(row)
        if not action or action not in axes:
            continue
        _demote_failure(row, action=action, stamp=stamp,
                        reason=f"{approve_action}d" if approve_action.endswith("e")
                        else approve_action)
        cleared.append(int(row.id))
    if cleared:
        logger.info("[NAVER] 클레임 확정으로 %s 축 실패 %d건을 내렸다 link_ids=%s",
                    approve_action, len(cleared), cleared)
    return cleared


def clear_failure(session: Session, *, link_id: int,
                  actor_user_id: Optional[int] = None,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """사람이 **확인한 그 실패만** 지운다 (네이버를 부르지 않는다 — web 에서 돌아도 된다).

    실패 사유는 성공한 재시도가 지운다. 그런데 사람이 판매자센터에서 손으로 해결하거나
    네이버가 "이미 처리됨"으로 답하면 우리 쪽 기록은 영원히 남아, 화면 위 빨간 띠가
    모든 탭·모든 사용자에게 고정된다. 그 띠를 사람이 닫는 자리가 여기다.

    **범위는 집 전체가 아니라 ``link_id`` 와 같은 작업으로 실패한 형제들이다**
    (NVCLAIM-ORDER-01 RC5 2차). 예전에는 집 전체 ``last_error`` 를 지웠다 — 실패 띠는
    집당 한 줄이고 그 줄은 **작업 하나**만 말하므로(취소·반품 실패는 다른 실패를 가리고
    맨 위로 온다), 사람은 발주확인 실패 한 줄을 확인하면서 **본 적도 없는 반품 실패**를
    함께 지우고 있었다. 반품 접수에 실패한 라인에는 ``return`` 축 기록이 아예 없어서
    (기록은 성공분만 받는다) 그 ``last_error`` 가 "이 본품은 환불되지 않았다"는 유일한
    DB 흔적이다 — 황민철 집(ERP 5026)이 그 모양이었다.

    지운 사유는 버리지 않고 ``last_error_cleared`` 로 **강등해서** 남긴다. 띠는 닫히되
    나중에 "무엇을 확인하고 닫았나"를 DB 가 답할 수 있어야 한다.

    **성공 표식(``place_confirmed_at``·``dispatched_at``)은 건드리지 않는다** — 지우면
    멱등이 깨져 네이버를 두 번 부르게 된다. 누가 언제 닫았는지는 상태에 남긴다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        link_id: 사람이 띠에서 확인한 그 줄의 링크 id(범위의 기준점).
        actor_user_id: 닫은 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"cleared": 지운 수, "kept": 남긴 다른 작업의 실패 수, "action": 지운 작업,
        "link_ids": 실제로 지운 링크 id}``. 기준 링크의 실패가 이미 다른 탭에서 지워졌으면
        ``action`` 이 빈 문자열이고 아무것도 지우지 않는다 — 안 본 실패를 대신 지우느니
        띠를 한 번 더 띄운다.

    Raises:
        FulfillmentError: 링크를 찾을 수 없을 때.
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    anchor = next((row for row in links if int(row.id) == int(link_id)), None)
    target = failure_action(anchor) if anchor is not None else ""
    cleared: list[int] = []
    kept = 0
    for row in links:
        action = failure_action(row)
        if not action:
            continue
        if not target or action != target:
            kept += 1
            continue
        # 사유 원문을 **쓰기 전에** 집어 둔다 — 아래 patch 안에서 다시 읽으면 읽는 순서에
        # 기대는 코드가 된다.
        _demote_failure(row, action=action, stamp=stamp, reason="human-ack",
                        actor_user_id=actor_user_id)
        cleared.append(int(row.id))
    session.flush()
    logger.info("[NAVER] 실패 기록 지움 link=%s 작업=%s 건수=%d 남김=%d",
                link_id, target or "-", len(cleared), kept)
    return {"cleared": len(cleared), "kept": kept, "action": target, "link_ids": cleared}
