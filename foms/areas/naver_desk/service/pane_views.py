"""워크벤치 위쪽 띠와 옆 창에 보일 값을 만든다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.exc import SQLAlchemyError

from foms.areas.naver.service.dispatch_preview import build_preview
from foms.areas.naver.service.ghost_orders import find_ghost_orders, find_partial_claim_orders
from foms.areas.naver.service.order_discard import attach_repay_candidates, judge_order_discard
from foms.areas.naver.service.origin_facts import origin_facts, pending_origin_cleanup
from foms.areas.naver.service.refresh_all import (
    refresh_all_eta_text,
    refreshable_household_link_ids,
    running_refresh_all,
)
from foms.areas.naver.service.run_view import _dispatch_time_text
from foms.areas.naver.service.watermark import read_state
from foms.areas.naver_desk.queries.counts import _history_group_key
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.orders.soft_delete import read_order_trash
from models import ExternalOrderLink, Order

logger = logging.getLogger("foms.web.admin.naver_ingest")

#: 네이버 작업대 주소.
_WORKBENCH_URL = "/admin/naver-ingest/triage"


def _ghost_view(db) -> dict[str, Any]:
    """네이버 결제가 모두 취소됐는데 살아 있는 주문을 알리는 띠의 값.

    읽지 못하면 기록만 남기고 빈 값을 돌려준다. 띠 때문에 처리할 목록까지 멈추면 안 된다.

    Args:
        db: DB 세션.

    Returns:
        ``{"count", "rows"}``.
    """

    try:
        ghosts = find_ghost_orders(db)
        attach_repay_candidates(db, ghosts)
        return ghosts
    except SQLAlchemyError as exc:  # 띠가 없어도 일은 할 수 있어 기록만 남긴다
        logger.warning("[NAVER] 유령 주문 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"count": 0, "rows": []}


def _partial_claim_view(db) -> dict[str, Any]:
    """한 집은 통째로 취소 · 반품됐는데 다른 집이 살아 있는 주문을 알리는 띠의 값.

    :func:`find_ghost_orders` 는 이런 주문을 빼므로 따로 알린다. 읽지 못하면 기록만 남기고 빈 값을 돌려준다. 띠 때문에 처리할 목록까지 멈추면 안 된다.

    Args:
        db: DB 세션.

    Returns:
        ``{"count", "rows"}``.
    """

    try:
        return find_partial_claim_orders(db)
    except SQLAlchemyError as exc:  # 띠가 없어도 일은 할 수 있어 기록만 남긴다
        logger.warning("[NAVER] 부분 취소 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"count": 0, "rows": []}


def _origin_cleanup_view(db) -> dict[str, Any]:
    """다시 결제한 뒤 정리하지 않은 옛 네이버 주문을 알리는 띠의 값.

    옛 주문을 취소 · 반품하지 않으면 고객이 두 번 결제한 채로 남는다. 옆 창은 그 주문을 연 사람만 보므로 목록 화면에서도
    알린다. 읽지 못하면 기록만 남기고 빈 값을 돌려준다. 띠 때문에 처리할 목록까지 멈추면 안 된다.

    Args:
        db: DB 세션.

    Returns:
        ``{"count", "rows", "truncated"}``.
    """

    try:
        view = pending_origin_cleanup(db)
        for row in view.get("rows") or []:
            # ``read_at`` 은 시간대가 안 적힌 UTC 시각이라, 그대로 보여 주면 9시간 이르게 보인다.
            row["read_at_text"] = _dispatch_time_text(row.get("read_at"))
        return view
    except SQLAlchemyError as exc:  # 띠가 없어도 일은 할 수 있어 기록만 남긴다
        logger.warning("[NAVER] 옛 주문 정리 대기 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"count": 0, "rows": [], "truncated": False}


def _bulk_dispatch_view(db) -> dict[str, Any]:
    """오늘 실측한 네이버 주문 가운데 무엇을 보낼 수 있는지 미리 보여 주는 띠의 값.

    실측 대시보드의 같은 띠와 :func:`build_preview` 를 함께 써서 두 화면의 수가 늘 같다.

    Args:
        db: DB 세션.

    Returns:
        :func:`build_preview` 의 답에 ``is_today`` 를 더한 것.
    """

    # 작업대는 늘 오늘 것만 본다. ``is_today`` 가 참이어야 보내는 단추가 열린다.
    return {**build_preview(db, on_date=get_today_kst().strftime("%Y-%m-%d")),
            "is_today": True}


def _refresh_all_view(db) -> dict[str, Any]:
    """전체 다시 읽기 단추에 적을 집 수와 걸릴 시간.

    ``eta`` 는 여기서 한 번만 만든다. 단추와 도움말, 확인 창이 저마다 계산하면 서로 다른 시간을 말하게 된다.
    읽지 못하면 기록만 남기고 0 을 돌려준다. 그러면 단추만 보이지 않는다.

    Args:
        db: DB 세션.

    Returns:
        ``{"count", "skipped_done", "skipped_recent", "eta"}``. ``count`` 는 이미 끝난 집과 방금 읽은 집을 뺀 수다.
    """

    try:
        _link_ids, total, skipped = refreshable_household_link_ids(db)
        return {"count": int(total),
                "skipped_done": int(skipped.get("done", 0)),
                "skipped_recent": int(skipped.get("recent", 0)),
                "eta": refresh_all_eta_text(int(total))}
    except SQLAlchemyError as exc:  # 띠가 없어도 일은 할 수 있어 기록만 남긴다
        logger.warning("[NAVER] 전체 다시 읽기 대상 조회 실패(버튼 생략): %s", exc, exc_info=True)
        return {"count": 0, "skipped_done": 0, "skipped_recent": 0, "eta": ""}


def _refresh_running_view(db) -> dict[str, Any]:
    """지금 누가 전체 다시 읽기를 돌리고 있는지.

    진행 표시는 누른 사람의 브라우저에만 있다. 다른 관리자가 모르고 또 누르지 않게 서버에서도 알린다.
    읽지 못하면 기록만 남기고 돌고 있지 않은 것으로 본다.

    Args:
        db: DB 세션.

    Returns:
        돌고 있으면 ``running`` 이 참이고 :func:`running_refresh_all` 의 값이 함께 온다. 아니면 ``{"running": False}``.
    """

    try:
        running = running_refresh_all(db)
    except SQLAlchemyError as exc:  # 띠가 없어도 일은 할 수 있어 기록만 남긴다
        logger.warning("[NAVER] 전체 다시 읽기 진행 조회 실패(띠 생략): %s", exc, exc_info=True)
        return {"running": False}
    return {"running": True, **running} if running else {"running": False}


def _selected_offlist(link: Optional[ExternalOrderLink],
                      household: Optional[dict[str, Any]],
                      visible: Optional[list[dict[str, Any]]]) -> bool:
    """옆 창에 연 집이 왼쪽 목록에 없는 집인지.

    전체 내역에서 찾은 집은 목록에 없어도 주소로 열 수 있다. 화면이 그 사실을 알리지 않으면 되돌릴 수 없는 단추를
    다른 집에 누를 수 있다. 목록을 만드는 조건을 다시 따지지 않고 실제로 그린 목록에 있는지만 본다.

    Args:
        link: 옆 창에 연 연결 줄.
        household: 그 연결 줄이 속한 집.
        visible: 화면에 그린 집 목록. 옆 창만 다시 그릴 때는 ``None`` 이고, 목록에서 누른 집이므로 거짓이다.

    Returns:
        목록에 없는 집이면 True.
    """
    if link is None or visible is None or household is None:
        return False
    # 번호 하나가 아니라 집으로 견준다. 같은 집의 다른 상품주문을 열어도 그 집은 목록에 있다.
    house = set(household.get("link_ids") or [])
    return not any(house & set(group["link_ids"]) for group in visible)


def _origin_view(db, link: Optional[ExternalOrderLink],
                 household: Optional[dict[str, Any]]) -> dict[str, Any]:
    """다시 결제한 주문에 남아 있는 옛 네이버 주문의 사실. 담당자가 옛 주문을 취소 · 반품할 때 본다.

    옛 주문이 한 건도 없으면 마지막 수집 상태(``sweep``)를 함께 준다. 결제 완료인 주문만 수집하므로, 수집하기 전에
    처리가 끝난 주문은 있어도 보이지 않는다. 그래서 화면은 없다고 잘라 말하지 않고 안 보이는 까닭을 알린다.

    Args:
        db: DB 세션.
        link: 옆 창에 연 연결 줄.
        household: 그 연결 줄이 속한 집.

    Returns:
        :func:`origin_facts` 의 답에 ``sweep`` 과 ``claim_stamp`` 를 더한 것. 붙은 주문이 없으면 빈 값.
    """

    empty = {"link_count": 0, "claim_code": "", "claim_label": "",
             "alive_rows": [], "stale_any": False, "sweep": {},
             "claim_stamp": ""}
    if link is None or not link.order_id:
        return empty
    exclude = set(int(i) for i in ((household or {}).get("link_ids") or []))
    exclude.add(int(link.id))
    facts = origin_facts(db, link.order_id, exclude_link_ids=exclude,
                         since_at=link.created_at)
    for row in facts["alive_rows"]:
        row["read_at_text"] = _dispatch_time_text(row.get("read_at"))
        # 처리할 목록에서 빠진 집도 이 주소로 열린다. 옛 주문의 취소 · 반품은 그 집의 옆 창에서 한다.
        row["pane_url"] = f"{_WORKBENCH_URL}?link_id={row['link_id']}"
    facts["sweep"] = {} if facts["link_count"] else _last_sweep_view(db)
    facts["claim_stamp"] = _claim_stamp_text(facts)
    return facts


def _last_sweep_view(db) -> dict[str, Any]:
    """마지막 수집이 언제 돌았고 무슨 오류가 났는지. 읽지 못하면 기록만 남기고 빈 dict 를 돌려준다."""
    try:
        state = read_state(db) or {}
        return {"last_error": str(state.get("last_error") or "")[:200],
                "last_run_at": _dispatch_time_text(state.get("last_run_at"))}
    except (ValueError, TypeError, AttributeError) as exc:  # 곁들이는 값이라 기록만 남긴다
        logger.warning("[NAVER] 수집 상태 조회 실패: %s", exc)
        return {}


def _claim_stamp_text(facts: dict[str, Any]) -> str:
    """옛 주문의 취소 · 반품이 언제 끝났고 얼마를 돌려줬는지 한 줄로 적는다.

    모르는 값은 빼고 적는다. ``0원`` 으로 채우면 돌려준 돈이 없다는 말로 읽힌다.

    Args:
        facts: :func:`origin_facts` 의 답.

    Returns:
        ``MM-DD HH:MM · 환불 N원``. 아는 것이 없으면 빈 문자열.
    """
    parts: list[str] = []
    done_at = str(facts.get("claim_done_at") or "")
    if done_at:
        parts.append(format_datetime_kst(done_at, "%m-%d %H:%M") or done_at)
    if facts.get("refund_known"):
        parts.append(f"환불 {int(facts.get('refund_total') or 0):,}원")
    return " · ".join(parts)


def _ghost_discard_view(db, link: Optional[ExternalOrderLink], *, role: str) -> dict[str, Any]:
    """옆 창의 휴지통 칸에 보일 값.

    휴지통에 넣을 수 있는지는 :func:`judge_order_discard` 가 주문 전체를 보고 정한다. 여기서는 권한만 더 본다. 사유를 적어야
    하는 단계인데 관리자가 아니면 단추를 닫고 까닭을 적는다. 휴지통에 넣는 주소도 같은 조건으로 막는다.

    Args:
        db: DB 세션.
        link: 옆 창에 연 연결 줄. 없거나 주문이 안 붙었으면 칸을 그리지 않는다.
        role: 화면을 연 사람의 역할.

    Returns:
        :func:`judge_order_discard` 의 답에 권한을 반영한 것.
    """

    if link is None or not link.order_id:
        # 화면이 어느 칸을 읽어도 되도록 :func:`judge_order_discard` 의 빈 답과 칸을 맞춘다.
        return {"applicable": False, "can_discard": False,
                "discard_needs_reason": False, "discard_block": "",
                "repay_candidates": [], "repay_expected": None, "repay_settled": None,
                "trashed": False, "trashed_at_text": "", "trashed_note": ""}
    view = judge_order_discard(db, int(link.order_id),
                               group_key=_history_group_key(link))
    if (view["can_discard"] and view["discard_needs_reason"]
            and role != "ADMIN"):
        view["can_discard"] = False
        view["discard_block"] = (
            f"{view['status_label']} 단계라 실측·도면 이력이 붙어 있습니다 — "
            "관리자만 사유를 적고 접을 수 있습니다")
    return view


def _order_trash_view(db, link: Optional[ExternalOrderLink]) -> dict[str, Any]:
    """옆 창 머리줄에 보일, 붙은 주문이 휴지통에 있는지.

    휴지통 칸(:func:`_ghost_discard_view`)은 취소 · 반품이 있어야 그려진다. 취소 · 반품이 없는 집에서도 휴지통에 넣은 주문임을
    알 수 있게 따로 준다. 휴지통에 있는 주문에 묶인 집은 다른 주문에 다시 붙일 수 있어, 붙이기 칸도 ``order_trashed`` 를 본다.

    ``perf-ok``: :func:`_ghost_discard_view` 가 같은 세션에서 주문을 이미 읽었으면 DB 를 다시 읽지 않는다.

    Args:
        db: DB 세션.
        link: 옆 창에 연 연결 줄.

    Returns:
        ``order_trashed`` 와 ``order_trashed_at_text``(``MM-DD HH:MM``. 모르면 빈 문자열).
    """

    if link is None or not link.order_id:
        return {"order_trashed": False, "order_trashed_at_text": ""}
    trash = read_order_trash(db.get(Order, int(link.order_id)))
    return {"order_trashed": bool(trash["trashed"]),
            "order_trashed_at_text": trash["trashed_at_text"]}
