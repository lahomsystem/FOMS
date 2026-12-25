"""전체 내역 탭의 거르기 단추에 적을 이름과 집 수를 모은다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver_desk.queries.counts import (
    _dispatch_pending_group_count,
    _place_pending_group_count,
    _relation_group_count,
    _status_group_counts,
)
from foms.areas.naver_desk.schemas.labels import HISTORY_STATUS_CHIPS


def history_chip_counts(db: Any, *, find: str, mine_user_id: Optional[int],
                        mine_is_freelancer: bool) -> dict[str, Any]:
    """거르기 단추에 적을 값. 목록과 같은 찾는 말 · 같은 담당으로 좁혀 세야 둘의 숫자가 맞는다.

    Args:
        db: 요청 하나 동안 쓰는 DB 세션.
        find: 찾는 말.
        mine_user_id: '내 담당만'을 켠 사람. 꺼져 있으면 ``None``.
        mine_is_freelancer: 그 사람이 프리랜서인지.
    """
    scope = {"find": find, "mine_user_id": mine_user_id, "mine_is_freelancer": mine_is_freelancer}
    return {
        "counts": _status_group_counts(db, **scope),
        "status_chips": HISTORY_STATUS_CHIPS,
        "place_pending_count": _place_pending_group_count(db, **scope),
        "dispatch_pending_count": _dispatch_pending_group_count(db, **scope),
        "relation_count": _relation_group_count(db, **scope),
    }
