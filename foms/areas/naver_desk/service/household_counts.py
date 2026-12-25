"""한 집에 딸린 상품주문 수와 클레임을 묶음에 붙인다."""

from __future__ import annotations

import logging

from typing import Any, Optional

from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.claim_state import cancel_locks_household_state, is_partial_canceled
from foms.areas.naver.service.household import is_place_pending
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver_desk.queries.links import _fetch_links
from foms.areas.naver_desk.service.siblings import _SiblingIndex, _claim_blocked_group_keys
from models import ExternalOrderLink

logger = logging.getLogger("foms.web.admin.naver_ingest")


def _mark_sibling_claims(db, queue_links: list[Any],
                         groups: list[dict[str, Any]], *, display: bool = True,
                         sibling: Optional["_SiblingIndex"] = None) -> None:
    """이미 발주확인이 끝난 **형제**의 취소·반품을 집 전체에 반영한다.

    ``_place_groups`` 는 원천 2 안에서 이 검사를 하지만, 원천 1(확인 큐)은 안 한다.
    v2 에서는 체크박스가 원천 2 목록 루프 안에만 있어 구조적으로 문제가 없었는데,
    v3 가 두 목록을 합치면서 **원천 1 출신 집이 검사 없이 목록에 올라** 체크박스가
    열리고 잠금 표시도 안 됐다(2026-08-23 리뷰 H1). 그러면 목록은 "보내도 된다"고 하고
    상세는 "취소·반품이라 닫혀 있다"고 하는, 한 화면 안의 모순이 된다.

    Args:
        db: 요청 스코프 DB 세션.
        queue_links: 확인 큐 링크(형제 조회의 기준).
        groups: 병합된 집 목록. **제자리에서** ``claim_blocking`` 을 올린다.
        display: 표시용 스냅샷까지 싣는가(:func:`_fetch_links`).
        sibling: 미리 만든 :class:`_SiblingIndex` (없으면 형제를 여기서 다시 읽는다).
            색인은 두 원천의 주문번호 **합집합**으로 만들어져 옛 경로보다 넓어 보이지만,
            판정은 집키로 하고 집키가 목록에 있으려면 그 주문번호가 이미 기준 집합에
            들어 있다 — 결과는 같다(동치 회귀 테스트가 못박는다).
    """
    if not groups:
        return
    blocked = (sibling.confirmed_claim_blocked if sibling is not None
               else _claim_blocked_group_keys(db, queue_links, display=display))
    if not blocked:
        return
    for group in groups:
        if group["key"] in blocked:
            group["claim_blocking"] = True


def _attach_household_counts(db, groups: list[dict[str, Any]], *,
                             display: bool = True,
                             sibling: Optional["_SiblingIndex"] = None) -> None:
    """각 집에 **워커가 실제로 처리할 상품주문 수**(``household_count``)를 붙인다.

    ``count`` 는 화면 목록 모집단(확인 대기로 좁혀진 큐) 안의 수라, 확인이 끝난 형제가
    있으면 워커가 처리할 수보다 작다. 벌크 모달이 그 값을 재진술하면 "1건 보냅니다"라고
    읽고 3건이 나간다 — pane 은 ``_group_of_link`` 로 이미 고쳤는데 벌크만 남아 있었다
    (2026-08-23 리뷰 H2). 집 판정은 워커와 같은 :func:`fulfillment.household_key` 를 쓴다.

    조회는 주문번호 묶음 **한 번**이다(집마다 세면 N+1).

    Args:
        db: 요청 스코프 DB 세션.
        groups: 병합된 집 목록. 제자리에서 ``household_count`` 를 채운다.
        display: 표시용 스냅샷까지 싣는가(:func:`_fetch_links`).
        sibling: 미리 만든 :class:`_SiblingIndex`. 주면 대표 링크 조회·형제 조회를
            **둘 다 건너뛴다** — 같은 행을 세 벌로 읽던 자리다.
    """

    if sibling is not None:
        _apply_household_counts(groups, sibling)
        return
    # 집 dict 에는 주문번호가 없다(대표 link id 만 있다) — 대표 링크에서 뽑는다.
    lead_ids = [int(g["id"]) for g in groups if g.get("id")]
    counts: dict[Any, int] = {}
    # 벌크 모달이 재진술할 건수 — 서버 confirm_place_order 는 이미 확인된 형제를 뺀다.
    # 집 전체 수로 말하면 "119건 보냅니다" 인데 그보다 적게 나간다(계약 §0-2, CEO 검수 보통).
    pending_counts: dict[Any, int] = {}
    blocking: set = set()
    canceled: set = set()
    order_nos = set()
    if lead_ids:
        # 대표 링크에서 필요한 것은 **주문번호 하나**다 — 스냅샷은 여기서 안 쓴다.
        leads = (
            db.query(ExternalOrderLink.external_order_no)
            .filter(ExternalOrderLink.id.in_(lead_ids))  # perf-ok: 페이지 대표 링크 batch
            .all()
        )
        order_nos = {(row[0] or "").strip() for row in leads if (row[0] or "").strip()}
    if order_nos:
        rows = _fetch_links(
            db,
            ExternalOrderLink.channel == "NAVER",
            ExternalOrderLink.external_order_no.in_(sorted(order_nos)),
            display=display,
        )

        for row in rows:
            hkey = household_key(row)
            counts[hkey] = counts.get(hkey, 0) + 1
            if is_place_pending(row):
                pending_counts[hkey] = pending_counts.get(hkey, 0) + 1
            # 형제 전부를 이 한 번의 조회에서 판정한다. `_claim_blocked_group_keys` 는
            # `place_order_status='OK'` 형제의 **클레임만** 읽어서, ① 발주확인 전 형제의
            # 클레임 ② 우리가 낸 취소(`canceled_at`)를 놓쳤다 — 그 집은 행이 안 잠기고
            # 체크박스가 열려 벌크 발주확인 대상이 됐다(2026-08-23 리뷰 H-A).
            # 목록이 "보내도 된다"고 하는데 상세는 "닫혀 있다"고 하면 그건 화면의 거짓말이다.
            # 결정 5 — 우리가 일부 취소한 행의 CANCEL_DONE 은 집을 잠그지 않는다(`_group_queue`·`_household_has_claim` 와 같은 규칙).
            try:
                if (not is_partial_canceled(row)
                        and (extract_claim(row.raw_snapshot or {}) or {}).get("blocking")):
                    blocking.add(hkey)
            except (ValueError, TypeError, AttributeError, KeyError) as exc:
                logger.warning("[NAVER] 형제 클레임 판정 실패(link %s): %s", row.id, exc)
            state = (row.triage_state or {}).get("fulfillment") or {}
            # 집 잠금은 **집 전체 취소**(옛 표식·household)만이다 — 일부 취소 행은 남은
            # 라인의 발주확인·발송을 막지 않는다(NVCLAIM-PARTIAL-01 결정 5).
            if cancel_locks_household_state(state):
                canceled.add(hkey)
    index = _SiblingIndex()
    index.counts, index.pending_counts = counts, pending_counts
    index.blocking, index.canceled = blocking, canceled
    _apply_household_counts(groups, index)


def _apply_household_counts(groups: list[dict[str, Any]], sibling: "_SiblingIndex") -> None:
    """형제 색인을 집 목록에 **제자리로** 얹는다 — 두 경로가 쓰는 한 벌의 규칙.

    Args:
        groups: 병합된 집 목록.
        sibling: :class:`_SiblingIndex`.
    """
    for group in groups:
        # 못 세면 화면이 아는 수로 떨어진다(작게 말하는 쪽이 크게 말하는 쪽보다 안전하지
        # 않다 — 그래서 이 값이 실패하면 모달이 집계를 숨기도록 템플릿이 판단한다).
        group["household_count"] = sibling.counts.get(group["key"], group["count"])
        # 못 세면 화면이 아는 수(집 안 발주확인 전 건수)로 떨어진다.
        group["household_place_pending"] = sibling.pending_counts.get(
            group["key"], group.get("place_pending_count") or group["count"])
        # 형제까지 본 잠금 판정. 같은 쿼리 결과를 재사용하므로 조회는 늘지 않는다.
        if group["key"] in sibling.blocking:
            group["claim_blocking"] = True
        if group["key"] in sibling.canceled:
            group["canceled"] = True
        # 줄 표시 갈래(:func:`_row_view`)가 읽는 **집 전체 값 축**. 원래 값
        # (``dispatched``·``order_id``·``spec_filled``)은 건드리지 않는다 — 그 값들은
        # 불가역 모달의 건수 재진술이 쓰는 화면 모집단 기준이고, 여기서 덮으면
        # "3건 보냅니다" 가 다시 거짓이 된다(리뷰 H2 와 같은 부류). 새 키로 얹고
        # 표시 판정만 그것을 먼저 본다.
        if sibling.axes_ready and group["key"] in sibling.counts:
            group["household_dispatched"] = group["key"] in sibling.dispatched_all
            household_order_id = sibling.order_id_by_key.get(group["key"])
            if household_order_id:
                group["household_order_id"] = household_order_id
            if sibling.orders_loaded:
                group["household_spec_filled"] = group["key"] in sibling.spec_filled


def _household_has_claim(db, link: Optional[ExternalOrderLink]) -> bool:
    """선택한 집(형제 전부)에 취소·반품이 걸려 있는가.

    큐 묶음(:func:`_group_queue`)의 ``claim_blocking`` 은 **확인 대기 링크만** 보므로,
    확인 완료돼 큐에서 빠진 형제의 취소를 못 본다. 발송처리는 되돌릴 수 없어 그 구멍이
    그대로 사고가 된다 — 선택된 집 하나만 형제 전부를 읽어 판정한다(조회 1회).

    Args:
        db: 요청 스코프 DB 세션.
        link: 선택된 링크(없으면 False).

    Returns:
        형제 중 하나라도 취소·반품이면 True. **우리가 일부 취소한 행**
        (:func:`fulfillment.is_partial_canceled`)은 건너뛴다 — 그 행의 클레임은 우리가
        낸 것이고 남은 라인의 발주확인·발송을 막지 않는다(결정 5, 2026-09-11).
    """

    if link is None:
        return False
    order_no = (link.external_order_no or "").strip()
    if not order_no:
        return (bool(summarize_snapshot(link.raw_snapshot)["claim_blocking"])
                and not is_partial_canceled(link))

    base_key = household_key(link)
    rows = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                ExternalOrderLink.external_order_no == order_no)
        .all()
    )
    return any(summarize_snapshot(row.raw_snapshot)["claim_blocking"]
               for row in rows
               if household_key(row) == base_key and not is_partial_canceled(row))
