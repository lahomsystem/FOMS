"""시공 화면의 숫자 — 위쪽 숫자판과 주문마다의 첨부 수. 둘 다 캐시에 잠깐 담아 둔다."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy.orm import Query

from foms.areas.construction_home.queries.orders import apply_construction_list_scope_filter, fetch_construction_attachment_counts
from foms.areas.construction_home.schemas.page import PageAsk
from foms.areas.construction_home.service.rows import compute_construction_summary_blob
from foms.core.cache import (
    KEY_VERSION,
    TTL_ATTACHMENT_COUNT_MAP,
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.ept_b7_profile import phase


def _summary_fingerprint(ask: PageAsk, split_ids: Sequence[int]) -> dict[str, Any]:
    """숫자판 값을 바꾸는 것만 모은다.

    모두의 숫자는 누가 열어도 같으므로 사람을 넣지 않는다. 넣으면 같은 숫자를 사람 수만큼 다시 센다.
    """
    found: dict[str, Any] = {
        "v": KEY_VERSION,
        "scope": "construction_stage",
        "mine": bool(ask.mine_only),
        "partner_org": ask.partner_org,
    }
    if ask.mine_only:
        found["uid"] = ask.user.id if ask.user else None
        found["role"] = getattr(ask.user, "role", None) if ask.user else None
        # 프리랜서는 '내 것'을 고르는 길이 다르다. 프리랜서로 바꾸기 전에 담아 둔 숫자를 쓰지 않게 가른다.
        if is_list_freelancer(ask.user):
            found["freelancer"] = True
    if split_ids:
        found["split"] = sorted(split_ids)
    return found


def read_summary(query: Query, ask: PageAsk, split_ids: Sequence[int]) -> dict[str, Any]:
    """단계마다의 집 수와 위쪽 숫자. 아래 목록과 같은 범위에서 센다."""
    key = build_dashboard_cache_key("construction", "summary_counts", _summary_fingerprint(ask, split_ids))
    scoped = apply_construction_list_scope_filter(query, "", split_ids)
    extra = (split_ids,) if split_ids else ()
    with phase("summary_slice"):
        return get_or_compute_dashboard_slice(
            key,
            TTL_SUMMARY_COUNTS,
            lambda: compute_construction_summary_blob(scoped, *extra),
            page="construction",
            slice_name="summary_counts",
        )


def read_attachment_counts(db: Any, orders: Sequence[Any]) -> dict[int, int]:
    """주문 번호 → 첨부 수. 주문 묶음이 같으면 누가 어느 화면에서 열어도 같은 칸을 쓴다."""
    key = build_dashboard_cache_key("construction", "attachment_counts", {"v": KEY_VERSION, "ids": sorted(o.id for o in orders)})
    with phase("attachment_slice"):
        found = get_or_compute_dashboard_slice(
            key,
            TTL_ATTACHMENT_COUNT_MAP,
            # 캐시는 글자 열쇠만 담는다.
            lambda: {str(k): int(v) for k, v in fetch_construction_attachment_counts(db, orders).items()},
            page="construction",
            slice_name="attachment_counts",
        )
    return {int(k): int(v) for k, v in (found or {}).items()}


def count_shown_rows(rows: Iterable[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """찾은 집만 보일 때 그 줄들로 단계마다의 수를 센다."""
    stats = {stage: {"count": 0, "overdue": 0, "imminent": 0} for stage in ("시공대기", "시공중", "시공완료")}
    for row in rows:
        cell = stats.get(row.get("stage"))
        if cell is None:
            continue
        cell["count"] += 1
        if (row.get("alerts") or {}).get("construction_d3"):
            cell["imminent"] += 1
    return stats
