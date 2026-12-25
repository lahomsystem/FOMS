"""처리할 묶음을 모은다."""

from __future__ import annotations

import logging

from typing import Any, Optional

from sqlalchemy import or_

from foms.areas.naver_desk.queries.counts import _place_pending_clause
from foms.areas.naver_desk.queries.links import _fetch_links
from foms.areas.naver_desk.schemas.labels import CONFIRMED_PLACE_VALUES, QUEUE_LINK_FETCH_LIMIT, WORK_GROUP_LIMIT
from foms.areas.naver_desk.service.group_queue import _group_queue
from foms.areas.naver_desk.service.household_counts import _attach_household_counts, _mark_sibling_claims
from foms.areas.naver_desk.service.rows import _attach_row_flags, _attach_row_view, _sort_groups
from foms.areas.naver_desk.service.siblings import (
    _SiblingIndex,
    _attach_household_orders,
    _build_sibling_index,
    _claim_blocked_group_keys,
    _source_order_nos,
)
from foms.services.common.ept_b7_profile import phase
from models import ExternalOrderLink, Order

logger = logging.getLogger("foms.web.admin.naver_ingest")


def _place_groups(db, *, display: bool = True, links: Optional[list[Any]] = None,
                  truncated: Optional[bool] = None,
                  sibling: Optional["_SiblingIndex"] = None,
                  orders: Optional[dict] = None
                  ) -> tuple[list[dict[str, Any]], bool]:
    """'발주확인 전' 탭의 집 목록 (W2).

    모집단은 필터 버튼 숫자(:func:`_place_pending_group_count`)와 **같은 술어**여야 한다 —
    "21집" 이라고 써 놓고 목록이 19줄이면 사람이 나머지를 찾아 헤맨다.

    취소·반품 집은 뺀다. 발주확인 대상이 아니고, 목록에 두면 잘못 눌린다.

    Args:
        db: 요청 스코프 DB 세션.
        display: 표시용 스냅샷까지 싣는가(:func:`_fetch_links`).
        links: 호출자가 **이미 읽어 둔** 발주확인 전 링크(없으면 여기서 읽는다).
            :func:`_work_groups` 는 확인 큐와 이 목록을 한 번에 읽어 파이썬에서 가른다 —
            술어는 같고 조회만 한 벌이다.
        truncated: 그 목록이 조회 상한에 걸렸는지(``links`` 를 줬을 때만 쓴다).
        sibling: 미리 만든 :class:`_SiblingIndex` (없으면 형제를 여기서 다시 읽는다).
        orders: 호출자가 **이미 읽어 둔** ``{order_id: Order}`` (없으면 여기서 읽는다).
            :func:`_work_groups` 는 주문 표를 한 번만 읽어 세 자리가 나눠 쓴다.

    Returns:
        ``(묶음 목록, 잘렸는지)``. 조용히 자르면 사람이 나머지를 찾아 헤맨다 —
        잘렸으면 화면이 그렇게 말한다.
    """
    prefetched = links is not None
    links = links if prefetched else _fetch_links(
        db,
        ExternalOrderLink.channel == "NAVER",
        # 수집이 성공한 건만 본다. v2 에서는 이 목록이 '발주확인 전' **탭 전용**이라
        # FAILED·PENDING_REVIEW 가 섞여도 뱃지·처리 큐에는 안 들어갔다. v3 가 이
        # 결과를 처리 목록·nav 뱃지와 합치면서, **수집이 깨진 링크가 "처리할 집"으로
        # 세어지고 벌크 발주확인 후보로 체크박스까지 열렸다**(2026-08-23 발견).
        # 발주확인은 네이버로 나가는 불가역 호출이다 — 원본이 불완전한 건을 그 대상에
        # 올리지 않는다. 보류·실패는 이력 탭과 실패 띠가 받는다.
        ExternalOrderLink.sync_status.in_(("COLLECTED", "LINKED")),
        _place_pending_clause(),
        display=display,
        order_by=(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc()),
        limit=QUEUE_LINK_FETCH_LIMIT,
    )
    hit_cap = bool(truncated) if prefetched else len(links) == QUEUE_LINK_FETCH_LIMIT
    if not links:
        return [], False
    # 주문은 표시(고객명·다음 할 일)에만 쓴다 — 얇은 경로는 조회 자체를 내지 않는다.
    if orders is None:
        order_ids = ([int(row.order_id) for row in links if row.order_id]
                     if display else [])
        orders = {}
        if order_ids:
            orders = {o.id: o
                      for o in db.query(Order).filter(Order.id.in_(order_ids)).all()}
    # 상한은 **클레임을 걸러낸 뒤에** 건다. 앞에서 자르면 빠질 집이 상한을 먹어
    # "잘렸다"를 숨긴다(60집 중 5집이 취소면 46집만 보이고 경고가 안 뜬다).
    groups = _group_queue(links, orders, truncated=hit_cap,
                          limit=QUEUE_LINK_FETCH_LIMIT, orders_loaded=display)
    # 우리가 취소한 집은 목록에서 뺀다. 컬럼(place_order_status)만 보는 SQL 술어로는 못 거른다
    # — 취소 표식은 triage_state(JSONB) 이고 hot path 에서 JSONB 를 스캔하지 않는다.
    # 탭 배지는 이 목록의 길이를 쓰므로 여기서 빼면 배지와 목록이 함께 줄어든다.
    groups = [group for group in groups if not group["canceled"]]
    # 클레임 판정은 **형제까지** 봐야 한다. 모집단을 '발주확인 전' 링크로 먼저 좁혔으므로,
    # 이미 발주확인이 끝난 형제가 취소돼도 이 목록 안에서는 안 보인다 — 그 집에 발주확인을
    # 보내면 네이버가 거절해 집 전체가 실패한다.
    blocked = (sibling.confirmed_claim_blocked if sibling is not None
               else _claim_blocked_group_keys(db, links, display=display))
    visible = [group for group in groups
               if not group["claim_blocking"] and group["key"] not in blocked]
    return visible[:WORK_GROUP_LIMIT], bool(len(visible) > WORK_GROUP_LIMIT or hit_cap)


def _row_place_pending(row: Any) -> bool:
    """:func:`_place_pending_clause` 의 **파이썬 쌍둥이** — 같은 컬럼, 같은 갈래.

    한 번 읽은 행을 두 모집단으로 가를 때 쓴다. SQL 술어와 갈리면 '발주확인 전' 칩
    숫자가 목록과 어긋나므로, 판정은 여기 한 줄과 :func:`_place_pending_clause` 한
    줄뿐이고 둘의 동치는 회귀 테스트가 못박는다.

    Args:
        row: 링크 행(ORM 또는 :class:`_ThinLink`).

    Returns:
        발주확인이 아직인 링크인가.
    """
    status = row.place_order_status
    return status is None or status not in CONFIRMED_PLACE_VALUES


def _work_source_links(db, *, display: bool) -> tuple[list[Any], bool]:
    """처리 탭의 두 원천을 **조회 한 번**으로 읽는다.

    원천 1(확인 큐 — ``reviewed_at`` NULL)과 원천 2('발주확인 전')는 같은 채널·같은
    ``sync_status`` 를 보고 크게 겹치는데 따로 읽고 있었다 — 2026-08-24 스테이징 구간
    실측에서 뱃지 콜드의 **36%**(34.5ms + 21.5ms)가 이 두 벌이었다. 술어를 OR 로 합쳐
    한 번 읽고 파이썬에서 가른다. 두 갈래의 술어는 그대로다.

    상한은 **합집합 하나**에 건다. 닿으면 두 원천 모두 불완전할 수 있으므로 잘림 표식을
    양쪽에 똑같이 준다 — 조용히 자르지 않는다(캡 발동은 :func:`_work_groups` 가 고지).

    Args:
        db: 요청 스코프 DB 세션.
        display: 표시용 스냅샷까지 싣는가(:func:`_fetch_links`).

    Returns:
        ``(합집합 링크(최신순), 조회 상한에 걸렸는지)``.
    """

    rows = _fetch_links(
        db,
        ExternalOrderLink.channel == "NAVER",
        # 수집이 성공한 건만 본다(두 원천 공통) — 보류·실패는 이력 탭과 실패 띠가 받는다.
        ExternalOrderLink.sync_status.in_(("COLLECTED", "LINKED")),
        or_(ExternalOrderLink.reviewed_at.is_(None), _place_pending_clause()),
        display=display,
        order_by=(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc()),
        limit=QUEUE_LINK_FETCH_LIMIT,
    )
    return rows, len(rows) == QUEUE_LINK_FETCH_LIMIT


def _work_groups(db, *, display: bool = True,
                 sort: str = "new") -> tuple[list[dict[str, Any]], bool]:
    """처리 탭 목록 = 확인 큐 ∪ 발주확인 전 집 (집 단위 병합).

    두 목록을 따로 두면 같은 집이 화면마다 다른 숫자로 세어지고, 사람은 한 집을 끝내려고
    탭을 오간다. 하나로 합치고 갈래는 필터 칩(:func:`_group_matches_filter`)이 맡는다.

    원천 1 = 확인 큐(``COLLECTED|LINKED`` + ``reviewed_at`` NULL),
    원천 2 = :func:`_place_groups` (확인은 끝나 큐에서 빠졌지만 아직 발주확인 전인 집).
    같은 집이 양쪽에 있으면 **큐 쪽 dict 를 채택**하고 ``place_pending`` 만 합친다.

    ``request``·``session`` 을 읽지 않는다 — nav 뱃지가 모든 페이지 렌더에서 이 정의를
    그대로 쓴다(뱃지 67 · 탭 45 로 어긋나던 자리).

    ``display=False`` 는 **모집단을 바꾸지 않는다.** 술어·병합·캡 코드가 그대로고,
    ``raw_snapshot`` 자리에 판정 경로만 담은 축소 문서가 들어갈 뿐이다
    (:func:`_snapshot_projection`). 그래서 집 키 목록·필터 숫자·``truncated`` 가
    두 모드에서 **같아야 한다** — 계약 §2.4(뱃지 == 탭 숫자 == 칩 '전체')의 증명이 그것이고,
    회귀 테스트가 두 모드를 직접 비교해 못박는다. 달라지는 것은 표시 전용 필드
    (제품명·고객명·금액·다음 할 일 등)뿐이다.

    Args:
        db: 요청 스코프 DB 세션.
        display: 표시용 스냅샷·주문까지 싣는가. nav 뱃지(:func:`triage_count.
            _workbench_group_count`)는 세기만 하므로 False 로 부른다.
        sort: 목록 정렬(:data:`WORKBENCH_SORTS`). **모집단을 바꾸지 않는다** — 캡보다
            먼저 돌므로 캡이 자를 집만 달라진다.

    Returns:
        ``(집 목록, 조회 상한에 걸렸는지)``. 순서는 큐(수집 최신순) → 큐 밖 발주확인 전 집.
    """
    with phase("wg_fetch"):
        source, truncated = _work_source_links(db, display=display)
    # 술어는 SQL 과 같은 갈래를 파이썬에서 그대로 쓴다(`_row_place_pending`).
    pending = [row for row in source if row.reviewed_at is None]
    place_links = [row for row in source if _row_place_pending(row)]
    # 형제 판정은 여기서 **한 벌만** 만든다 — 아래 세 곳이 같은 색인을 나눠 쓴다.
    # 원천 행은 방금 읽었으므로 넘겨서 재사용한다 — 원천 밖 형제만 새로 읽는다(`_sibling_rows`).
    order_nos = _source_order_nos(source)
    with phase("wg_sibling"):
        sibling = _build_sibling_index(db, order_nos, display=display, loaded=source)
    # 주문 표는 **한 번만** 읽는다 — 확인 큐·발주확인 전 목록·집 전체 규격이 나눠 쓴다.
    with phase("wg_orders"):
        orders = _attach_household_orders(db, sibling, source, display=display)
    # **캡 하나를 더 넘겨 받아** 잘렸는지 스스로 안다. `_group_queue` 는 상한까지만 돌려주는데
    # 그 사실을 아무도 안 봐서, 집이 50을 넘으면 화면이 조용히 51번째부터 버렸다 —
    # 링크 250 상한(`truncated`)에 걸릴 때만 안내 띠가 떴다. 캡으로 자른 뒤 아무 말도 안 하면
    # 사람은 나머지를 찾아 헤맨다(2026-08-14 대시보드 캡 결함과 같은 부류, CEO 검수 보통).
    # 캡은 여기서 걸지 않는다 — 병합이 끝난 뒤 한 곳에서 건다(아래). 원천마다 자르면
    # 큐가 잘려 띠가 켜지는데 화면 줄수는 캡보다 커지는, 서로 어긋난 상태가 된다.
    with phase("wg_group_queue"):
        queue = _group_queue(pending, orders, truncated=truncated,
                             limit=WORK_GROUP_LIMIT + 1, orders_loaded=display)
    place_groups, place_truncated = _place_groups(
        db, display=display, links=place_links, truncated=truncated, sibling=sibling,
        orders=orders)

    merged: dict[Any, dict[str, Any]] = {}
    order_of_key: list[Any] = []
    for group in queue:
        merged[group["key"]] = dict(group, in_queue=True)
        order_of_key.append(group["key"])
    for group in place_groups:
        seen = merged.get(group["key"])
        if seen is not None:
            # 큐 dict 가 이긴다. 다만 '발주확인 전'은 원천 2 가 더 넓게 본다(큐 모집단은
            # 확인 대기로 좁혀져 있다) — 그 축만 합쳐야 칩 숫자가 목록과 맞는다.
            seen["place_pending"] = bool(seen["place_pending"] or group["place_pending"])
            continue
        merged[group["key"]] = dict(group, in_queue=False)
        order_of_key.append(group["key"])
    groups = [merged[key] for key in order_of_key]
    with phase("wg_sibling_claims"):
        _mark_sibling_claims(db, pending, groups, display=display, sibling=sibling)
    with phase("wg_household"):
        _attach_household_counts(db, groups, display=display, sibling=sibling)
    # 잠금·선택 판정은 위 두 단계가 끝난 **뒤에** 한 번만 한다(형제 클레임이 반영된 값으로).
    with phase("wg_row_flags"):
        _attach_row_flags(groups)
    # 표시 갈래·라벨도 같은 자리에서. 형제 클레임(`_mark_sibling_claims`)이 반영된
    # 뒤여야 잠긴 집을 안 잠긴 것으로 읽지 않는다.
    with phase("wg_row_view"):
        _attach_row_view(groups)
    # 정렬은 **캡보다 먼저** 한다. 뒤에 하면 캡이 자를 집을 정렬이 못 고른다 — 발송기한이
    # 임박한 집은 정의상 오래 전에 수집된 집이라 접수순 목록의 아래쪽에 있고, 캡이 먼저
    # 자르면 그 집이 화면 밖으로 밀린 뒤에야 정렬이 돈다.
    with phase("wg_sort"):
        _sort_groups(groups, sort)
    # 캡 한 곳 — 병합 결과에만 건다. 닿으면 **로그를 남기고** 화면에도 말한다(조용히 자르면
    # 사람이 나머지를 찾아 헤맨다 — 2026-08-14 대시보드 캡 결함과 같은 부류).
    capped = len(groups) > WORK_GROUP_LIMIT
    if capped:
        logger.warning("[NAVER] 처리 목록 캡 발동: %s집 중 %s집만 보여준다",
                       len(groups), WORK_GROUP_LIMIT)
        groups = groups[:WORK_GROUP_LIMIT]
    return groups, bool(truncated or place_truncated or capped)
