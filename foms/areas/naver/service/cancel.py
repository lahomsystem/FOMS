"""취소 요청을 보낸다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, NoReturn, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import _claim_guard, _mark_failures, _split_result
from foms.areas.naver.service.claim_plan import _normalize_product_order_ids, plan_claim_scope
from foms.areas.naver.service.claim_reasons import CANCEL_REASONS, CANCEL_SCOPE_HOUSEHOLD, CANCEL_SCOPE_PARTIAL
from foms.areas.naver.service.claim_state import _mark_return_failures, addon_return_gap, cancel_sendable
from foms.areas.naver.service.household import _links_of_group, household_exchange_in_flight
from foms.areas.naver.service.link_state import (
    FulfillmentError,
    _naver_dispatched_at,
    _state,
    _write_cancel_axis_state,
    _write_state,
)
from foms.areas.naver.service.return_reject import _buyer_claim_superseded
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger(__name__)

#: 취소 축에서 클레임이 걸린 상품주문을 뺄 때 남기는 사유(키 부재 경로).
CANCEL_BLOCKED_TEXT = ("이미 취소·반품·교환이 걸린 상품주문입니다 — 취소를 보내지 않았습니다. "
                       "판매자센터에서 상태를 확인하세요.")

#: 교환이 도는 집에 클레임 요청을 보내지 않을 때의 사유(축별).
_EXCHANGE_REFUSAL_TEXT = {
    "cancel": ("같은 주문에 진행 중인 교환이 있습니다 — 취소를 보내지 않았습니다. "
               "판매자센터에서 처리하세요."),
    "return": ("같은 주문에 진행 중인 교환이 있습니다 — 반품 접수를 보내지 "
               "않았습니다. 판매자센터에서 처리하세요."),
}


def _plan_rows(links: list[ExternalOrderLink], ids: list[str]) -> list[ExternalOrderLink]:
    """plan 의 id 목록을 링크 행으로 되돌린다(**id 목록 순서** 그대로 — 호출 순서다).

    Args:
        links: 집 전체 링크.
        ids: :func:`plan_claim_scope` 가 준 ``productOrderId`` 목록.

    Returns:
        해당 행 목록. 집에 없는 id 는 건너뛴다(unknown 은 그 전에 거절된다).
    """
    by_id = {str(row.external_id): row for row in links}
    return [by_id[pid] for pid in ids if pid in by_id]


def _refuse_rows(session: Session, rows: list[ExternalOrderLink], reason: str, *,
                 action: str, stamp: datetime, return_axis: bool = False) -> NoReturn:
    """``rows`` 에 사유를 찍고 flush 한 뒤 :class:`FulfillmentError` 를 올린다.

    **0건 전송 규율**(계약 C3)의 공통 출구다 — web 은 이미 "요청했습니다"로 답했으므로
    거절도 실패 띠로 화면에 닿아야 한다.

    Args:
        session: DB 세션.
        rows: 사유를 남길 행.
        reason: 사람이 읽는 사유(예외 문장과 같다).
        action: ``cancel`` / ``return`` (화면 재시도가 본다).
        stamp: 기록 시각.
        return_axis: 반품 축 기록(:func:`_mark_return_failures`)도 남길지.

    Raises:
        FulfillmentError: 항상.
    """
    by_id = {str(row.external_id): row for row in rows}
    failures = {pid: reason for pid in by_id}
    _mark_failures(by_id, failures, action=action, stamp=stamp)
    if return_axis:
        _mark_return_failures(by_id, failures, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _claim_plan_or_refuse(links: list[ExternalOrderLink], *, action: str,
                          product_order_ids: Optional[list[str]]) -> dict[str, Any]:
    """대상 범위 계획을 세우고 **표식 없이** 거절할 것(빈 목록·집 밖 id)을 먼저 거절한다.

    Args:
        links: 집 전체 링크.
        action: ``cancel`` / ``return``.
        product_order_ids: 세 의미(None = 집 전체 / [] = 거절 / 목록 = 그 행만).

    Returns:
        :func:`plan_claim_scope` 결과.

    Raises:
        FulfillmentError: 정규화 뒤 빈 목록이거나 이 집에 없는 id 가 섞였을 때(네이버 0회).
    """
    if product_order_ids is not None and not _normalize_product_order_ids(product_order_ids):
        raise FulfillmentError("대상 상품주문을 고르세요.")
    plan = plan_claim_scope(links, action=action, product_order_ids=product_order_ids)
    if plan["unknown"]:
        raise FulfillmentError(plan["message"])
    return plan


def _refuse_dispatched_for_cancel(session: Session, links: list[ExternalOrderLink], *,
                                  stamp: datetime) -> None:
    """발송처리가 나간 집(키 부재 경로)은 취소가 아니라 반품 흐름이다 — 거절한다.

    **신호를 둘 본다.** 우리 표식(``dispatched_at``)만 보면 **판매자센터에서 사람이 직접
    발송한 집**을 놓친다 — 우리 쪽에 흔적이 없어서다. 그 집에 취소를 보내면 되돌릴 수 없는
    경로에서 400 을 받아 보며 배우는 꼴이 되고, 화면은 이미 다른 자리(정리 띠·관계 블록)에서
    같은 집을 "반품 건"이라고 부르고 있었다(:func:`_naver_dispatched_at` 사용처와 같은 규율).

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        stamp: 기록 시각.

    Raises:
        FulfillmentError: 발송된 상품주문이 하나라도 있을 때(그 행에만 사유를 찍는다).
    """
    dispatched = [row for row in links
                  if _state(row).get("dispatched_at") or _naver_dispatched_at(row)]
    if dispatched:
        _refuse_rows(session, dispatched,
                     "이미 발송처리한 주문입니다 — 취소가 아니라 반품으로 처리해야 합니다"
                     "(판매자센터).", action="cancel", stamp=stamp)


def _cancel_scope(session: Session, links: list[ExternalOrderLink], *, plan: dict[str, Any],
                  partial: bool, stamp: datetime) -> tuple[list[ExternalOrderLink], dict[str, str]]:
    """취소를 **실제로 보낼 행**을 확정한다 — 집 단위 가드·교환·클레임 라인·범위 규격(FAQ 3880).

    두 경로의 차이는 **막힌 라인을 어떻게 다루는가**뿐이다: 목록 경로(``partial``)는 사용자가
    고른 것 중 하나라도 보낼 수 없으면 **0건 전송**으로 거절하고(C4 조용한 축소 금지), 키 부재
    경로는 오늘 반품과 같이 막힌 라인을 빼고 사유를 남겨 **실패로 세며** 나머지를 보낸다.

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        plan: :func:`plan_claim_scope` 결과(``action="cancel"``).
        partial: ``product_order_ids`` 가 주어졌는가.
        stamp: 기록 시각.

    Returns:
        ``(보낼 행 — claim_call_order 순, 미리 실패로 센 라인 {id: 사유})``.

    Raises:
        FulfillmentError: 발송된 집(키 부재)·교환 중·막힌 라인(목록 경로 또는 보낼 것이 없을 때)·
            추가구성상품 범위 미충족·클레임 가드.
    """
    todo = _plan_rows(links, plan["todo"])
    if partial:
        blocked = _plan_rows(links, [row["external_id"] for row in plan["blocked"]])
    else:
        _refuse_dispatched_for_cancel(session, links, stamp=stamp)
        blocked = [row for row in links
                   if not _state(row).get("canceled_at") and not cancel_sendable(row)]
    # 집 단위로 남기는 유일한 축: 진행 중인 교환(반품 :func:`request_return` 의 거울).
    if household_exchange_in_flight(links):
        _refuse_rows(session, todo + blocked, _EXCHANGE_REFUSAL_TEXT["cancel"],
                     action="cancel", stamp=stamp)
    blocked_failures: dict[str, str] = {}
    if blocked:
        text = plan["message"] if partial else CANCEL_BLOCKED_TEXT
        blocked_failures = {str(row.external_id): text for row in blocked}
        _mark_failures({str(row.external_id): row for row in blocked}, blocked_failures,
                       action="cancel", stamp=stamp)
        session.flush()
        if partial or not todo:
            raise FulfillmentError(text)
    if not todo:
        return [], {}
    # **범위 규격**을 취소 축에도 건다(결정 4, 2026-09-11). 걸리면 한 건도 안 보낸다 — 대상에 든
    # 추가구성상품은 취소에 성공한 뒤 본품만 거절당하고, 그 취소는 되돌릴 수 없다.
    gap = addon_return_gap(links, todo)
    if gap:
        gap_ids = ", ".join(str(row.external_id) for row in gap)
        _refuse_rows(session, todo,
                     f"함께 취소해야 하는 추가구성상품 {len(gap)}건이 대상에서 빠졌습니다({gap_ids}) "
                     "— 네이버는 본상품보다 그 추가구성상품을 먼저 처리하라고 요구합니다. "
                     "취소를 보내지 않았습니다. 판매자센터에서 처리하세요.",
                     action="cancel", stamp=stamp)
    # 마지막 문(방어 깊이) — 라인 스코프다. 집 단위로 부르면 형제의 CANCEL_DONE 이 남은
    # 상품주문의 취소까지 막는다(운영 #2354 가 그 모양이었다).
    _claim_guard(session, links, action="cancel", stamp=stamp, scope=todo)
    return todo, blocked_failures


def cancel_order(session: Session, client: Any, *, link_id: int, reason: str,
                 detail: Optional[str] = None, actor_user_id: Optional[int] = None,
                 now: Optional[datetime] = None,
                 product_order_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """한 집(또는 고른 상품주문만)을 **판매자 직접취소** 한다 (WORKER 실행, 스펙 §3.4 ·
    NVCLAIM-PARTIAL-01).

    네이버 취소는 상품주문 1건씩이라(배치 없음) 대상을 돌며 부른다. 한 건이 실패해도 나머지는
    계속 부른다 — 반쪽만 취소된 채 사람이 사유를 못 보는 상태가 제일 나쁘다.

    **대상 범위의 세 의미**(``product_order_ids``, 계약 §0 — 어디에도 "빈 선택 = 전체" 는 없다):

    * ``None`` (키 부재) — 집 전체. 옛 화면과 같은 동작. 성공 표식 ``cancel_scope="household"``.
    * ``[]`` — 거절(:class:`FulfillmentError`, 네이버 0회, 표식 없음).
    * ``[id…]`` — 그 상품주문만. 본품을 골랐으면 남은 추가구성상품을 서버가 **자동 동반**한다
      (FAQ 3880, :func:`plan_claim_scope`). 성공 표식 ``cancel_scope="partial"`` — 그 행만
      발주확인·발송 대상에서 빠지고 집은 잠기지 않는다(결정 5).

    ``quantity``(``cancelQuantity``)는 **넘기지 않는다**(결정 7) — 상품주문 단위 전체 수량이다.

    **FOMS 주문은 건드리지 않는다.** 네이버 쪽만 취소한다. 주문 취소는 주문 화면의 일이고,
    두 곳에서 상태를 쓰면 SSOT 가 갈린다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(집 판정의 기준).
        reason: 취소 사유 코드(:data:`CANCEL_REASONS` 안의 값).
        detail: 취소 상세 사유(선택, 500자).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).
        product_order_ids: 취소할 상품주문 id 목록(위 세 의미).

    Returns:
        ``{"canceled": [...], "skipped": [...], "scope": "partial"|"household",
        "auto_added": [...]}``.

    Raises:
        FulfillmentError: 링크가 없거나, 사유 코드가 목록 밖이거나, 빈 목록·집 밖 id 이거나,
            이미 발송처리한 집(키 부재)이거나, 교환이 도는 집이거나, 클레임이 걸린 상품주문을
            골랐거나, 함께 취소해야 하는 추가구성상품이 빠졌거나(결정 4), 네이버 호출이
            실패했을 때.
    """
    stamp = now or now_utc_naive()
    code = str(reason or "").strip().upper()
    if code not in CANCEL_REASONS:
        # 네이버가 모르는 코드는 400 으로 돌아온다. 되돌릴 수 없는 경로라 호출 전에 막는다.
        raise FulfillmentError(f"취소 사유 코드가 올바르지 않습니다 ({reason}).")

    links = _links_of_group(session, link_id)
    partial = product_order_ids is not None
    scope_name = CANCEL_SCOPE_PARTIAL if partial else CANCEL_SCOPE_HOUSEHOLD
    plan = _claim_plan_or_refuse(links, action="cancel", product_order_ids=product_order_ids)
    # 클레임 **요청**이라 순서는 추가구성상품 먼저다(:func:`claim_call_order`, #1321) —
    # ``plan["todo"]`` 가 그 순서고, 아래 ``by_id`` 의 삽입 순서가 곧 호출 순서다.
    todo, blocked_failures = _cancel_scope(session, links, plan=plan, partial=partial,
                                           stamp=stamp)
    if not todo:
        return {"canceled": [], "skipped": [row.external_id for row in links],
                "scope": scope_name, "auto_added": plan["auto_added"]}

    ok_ids: list[str] = []
    failures: dict[str, str] = {}
    by_id = {str(row.external_id): row for row in todo}
    for pid, row in by_id.items():
        try:
            response = client.request_cancel_product_order(pid, reason=code, detail=detail)
        except Exception as exc:  # noqa: BLE001 - 사유 문장을 그대로 사람에게 보여준다
            logger.warning("[NAVER] 취소 실패 link=%s po=%s: %s", link_id, pid, exc)
            failures[pid] = str(exc)[:500]
            continue
        # 커머스API 는 HTTP 200 안에 건별 실패를 담는다 — 발주확인·발송처리와 같은 파서를 쓴다.
        succeeded, failed = _split_result(response, [pid])
        failures.update(failed)
        ok_ids.extend(succeeded)

    for pid in ok_ids:
        _write_state(by_id[pid], {"canceled_at": stamp.isoformat(),
                                  "canceled_by": actor_user_id,
                                  "cancel_reason": code,
                                  "cancel_detail": (detail or "")[:500],
                                  "cancel_scope": scope_name,
                                  "last_error": "", "last_error_at": "",
                                  "last_error_action": ""})
    # 실패로 적기 **전에** 한 번 확인한다(2026-09-04). 고객이 우리보다 먼저 취소를 요청하면
    # 네이버는 판매자 취소를 "취소 불가능 주문상태"로 거절하는데, 그건 우리가 원한 방향으로
    # 이미 가 있다는 뜻이지 사람이 판매자센터로 달려갈 일이 아니다(운영 실측 2026-09-04:
    # 고객 요청이 우리 클릭보다 32.6초 빨랐다). 읽기 1회를 **실패가 있을 때만** 더 쓴다.
    # 미리 뺀 라인(``blocked_failures``)은 여기 넣지 않는다 — 호출이 안 나간 건이라 재분류
    # 대상이 아니고, ``by_id`` 에도 없다.
    superseded_notes = dict(failures)
    superseded = _buyer_claim_superseded(client, failures) if failures else {}
    for pid, status in superseded.items():
        failures.pop(pid, None)
        # 취소 축에만 적는다 — `last_error` 에 적으면 빨간 실패 띠가 뜬다. 성공 도장
        # (`canceled_at`)도 찍지 않는다: 우리가 취소한 게 아니다(승인이 남아 있다).
        _write_cancel_axis_state(by_id[pid], {
            "superseded_at": stamp.isoformat(),
            "superseded_status": status,
            "superseded_note": str(superseded_notes.get(pid, ""))[:500],
            "superseded_our_reason": code,
        })
    _mark_failures(by_id, failures, action="cancel", stamp=stamp)
    session.flush()
    # 미리 뺀 라인도 **실패로 센다**(C4) — 사유는 이미 찍혔고, 예외 문장에만 합친다.
    failures.update(blocked_failures)
    if superseded:
        logger.info("[NAVER] 취소 호출이 고객 클레임에 밀렸다 link=%s 건수=%d (승인이 남았다)",
                    link_id, len(superseded))
    if failures:
        logger.warning("[NAVER] 취소 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail_text = "; ".join(f"{pid}: {why}" for pid, why in failures.items())
        raise FulfillmentError(f"취소 일부가 실패했습니다: {detail_text}")
    logger.info("[NAVER] 취소 완료 link=%s 건수=%d scope=%s", link_id, len(ok_ids), scope_name)
    return {"canceled": ok_ids,
            "skipped": [row.external_id for row in links if row not in todo],
            "scope": scope_name, "auto_added": plan["auto_added"]}
