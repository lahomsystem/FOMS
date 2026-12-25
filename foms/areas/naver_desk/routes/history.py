"""전체 내역 탭에 보일 값을 모은다."""

from __future__ import annotations

from typing import Any

from flask import g, request

from foms.areas.naver_desk.queries.counts import (
    _dispatch_pending_group_count,
    _place_pending_group_count,
    _relation_group_count,
    _status_group_counts,
)
from foms.areas.naver_desk.queries.history_scope import _history_find_term
from foms.areas.naver_desk.routes.viewer import _viewer_is_freelancer
from foms.areas.naver_desk.schemas.labels import (
    HISTORY_STATUS_CHIPS,
    PAGE_SIZE,
    VALID_STATUSES,
    _HISTORY_TEAM_CAPABLE_ROLES,
)
from foms.areas.naver_desk.service.link_rows import _link_rows
from foms.areas.naver_desk.service.rows import WORKBENCH_SORTS
from foms.services.orders.order_mutation_policy import normalize_team


def _history_mine_state() -> tuple[bool, bool, bool]:
    """'내 담당만' 칩을 보여 줄지 · 지금 켜졌는지 · 기본값 — ``(보임, 켜짐, 기본 켜짐)``.

    담당 주문이 있을 수 있는 사람(ADMIN · 영업팀)에게만 칩을 준다. 회계팀은 담당이 없어
    켜면 늘 빈 목록이라 안 보인다. 기본값: 영업팀(MANAGER/STAFF)은 **켜짐** — 이 탭을 여는
    이유가 자기 고객 결제 확인이다(2026-10-28 사용자 결정). ADMIN 은 꺼짐.
    ``?mine=1``·``?mine=0`` 이 기본값을 이긴다. 모르는 값은 기본값.

    Returns:
        ``(available, on, default_on)``. 화면은 켜짐이 기본값과 다를 때만 주소에
        ``mine`` 을 싣는다.
    """

    user = getattr(g, "current_user", None)
    if user is None:
        return (False, False, False)
    role = str(getattr(user, "role", "") or "").strip().upper()
    sales = (role in _HISTORY_TEAM_CAPABLE_ROLES
             and normalize_team(getattr(user, "team", None)) == "SALES")
    if role != "ADMIN" and not sales:
        return (False, False, False)
    raw = (request.args.get("mine") or "").strip()
    if raw in ("0", "1"):
        return (True, raw == "1", sales)
    return (True, sales, sales)


def _active_sort() -> str:
    """``?s=`` 를 읽어 유효한 정렬 이름으로 정규화한다.

    Returns:
        :data:`WORKBENCH_SORTS` 중 하나. 모르는 값은 조용히 ``new`` 로 떨어뜨린다
        (주소를 손으로 고쳐도 목록이 비지 않는다 — :func:`_active_filter` 와 같은 규칙).
    """
    raw = (request.args.get("s") or "").strip().lower()
    return raw if raw in WORKBENCH_SORTS else "new"


def _history_view(db) -> dict[str, Any]:
    """전체 이력 탭 데이터 (W4).

    이력 표 자체는 기존 관리 화면과 **같은 함수**(:func:`_link_rows`)를 쓴다 — 집 묶음·
    페이징·클레임 표식 규칙이 두 벌이 되면 두 화면의 숫자가 또 갈린다.

    취소·반품 행은 빼지 않는다(설계 결정 2). 빼면 "그 주문 어디 갔지" 가 되고,
    회색으로 남기면 같은 자리에서 사실을 확인할 수 있다.

    Args:
        db: 요청 스코프 DB 세션.

    칩은 8개다: 전체 · 상태 4종(:data:`HISTORY_STATUS_CHIPS`) · 발주확인 남음 ·
    **발송처리 남음** · **추가결제·재결제**. 새 칩 둘의 숫자도 다른 칩과 **같은 집 단위**다 —
    링크 행으로 세면 부분이 전체보다 커 보인다(2026-08-19 스테이징 실화면).

    ``네이버 기록 없음`` 은 칩으로 만들지 않는다: 판정이 ``raw_snapshot`` 파생값(mismatch)이라
    SQL 로 못 거르고, 쪽을 자른 뒤 파이썬으로 세면 ``total``·``pages`` 가 거짓말이 된다
    (캡 뒤 파이썬 분류 함정). **행 배지로만** 둔다.

    찾기(``q``)는 **서버가** 한다(2026-09-02). 화면 필터로 두면 칸이 닿는 데가 지금 쪽
    50집뿐이라, 16쪽짜리 이력에서 이름을 쳐도 "0주문"이 나온다 — 사용자가 이 결함을
    실화면으로 보고했다. 좁힌 뒤의 ``total``·``pages``·칩 옆 숫자가 전부 같은 술어에서
    나오도록 :func:`_link_rows` 안에서 건다.

    Returns:
        ``rows``·``total``·``page``·``page_size``·``status``·``find``·``place_pending``·
        ``dispatch_pending``·``relation_filter``·``mine_available``·``mine``·``mine_default``·``counts``·``status_chips`` 와
        칩 숫자 3종을 담은 dict.
    """
    status = (request.args.get("status") or "").strip().upper()
    status = status if status in VALID_STATUSES else ""
    place_pending = (request.args.get("place") or "").strip().upper() == "PENDING"
    # 읽기 규약은 기존과 같다 — 닫힌집합이고 모르는 값은 무시한다(필터가 조용히 안 걸린다).
    dispatch_pending = (request.args.get("dispatch") or "").strip().upper() == "PENDING"
    relation_filter = (request.args.get("rel") or "").strip().upper() == "ADDON_REPAY"
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1

    find = _history_find_term(request.args.get("q"))
    # '내 담당만'(2026-10-28) — 찾기와 같은 범위 술어라 목록·칩 숫자에 함께 건다.
    mine_available, mine, mine_default = _history_mine_state()
    user = getattr(g, "current_user", None)
    mine_user_id = int(user.id) if mine and user is not None else None
    mine_is_freelancer = mine_user_id is not None and _viewer_is_freelancer()

    rows, total = _link_rows(db, status=status or None, page=page,
                             place_pending=place_pending,
                             dispatch_pending=dispatch_pending,
                             relation_filter=relation_filter,
                             find=find, mine_user_id=mine_user_id,
                             mine_is_freelancer=mine_is_freelancer)
    return {
        "rows": rows,
        "total": total,
        "page": page,
        "page_size": PAGE_SIZE,
        "pages": ((total - 1) // PAGE_SIZE) + 1 if total else 1,
        "status": status,
        "find": find,
        "place_pending": place_pending,
        "dispatch_pending": dispatch_pending,
        "relation_filter": relation_filter,
        "mine_available": mine_available,
        "mine": mine,
        "mine_default": mine_default,
        # 칩 숫자도 **같은 낱말**로 좁힌다 — 목록만 좁히고 칩은 전체를 말하면
        # 한 화면이 두 모집단을 동시에 주장한다.
        "counts": _status_group_counts(db, find=find, mine_user_id=mine_user_id,
                                       mine_is_freelancer=mine_is_freelancer),
        # 칩 낱말의 **단일 출처**. 템플릿이 두 벌째 적으면 칩만 `받아옴 · 주문 전`,
        # 배지만 `받아옴` 으로 조용히 갈린다(상수 주석이 경고한 그 실패 모양).
        "status_chips": HISTORY_STATUS_CHIPS,
        "place_pending_count": _place_pending_group_count(
            db, find=find, mine_user_id=mine_user_id, mine_is_freelancer=mine_is_freelancer),
        "dispatch_pending_count": _dispatch_pending_group_count(
            db, find=find, mine_user_id=mine_user_id, mine_is_freelancer=mine_is_freelancer),
        "relation_count": _relation_group_count(db, find=find, mine_user_id=mine_user_id,
                                                mine_is_freelancer=mine_is_freelancer),
    }
