"""살아 있는 집을 모두 다시 읽는 일의 대상 · 걸리는 시간 · 진행."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from foms.areas.naver.queries.refresh_all import (
    last_request,
    order_statuses_in_snapshots,
    refresh_axes,
    refresh_stamps,
    user_name,
)
from foms.areas.naver.service.claim_notify import STATE_KEY
from foms.areas.naver.service.claim_phase import CLAIM_PHASES, CLAIM_PHASE_DONE
from foms.areas.naver.service.claim_refresh import _is_recent_refresh
from foms.areas.naver.service.constants import CHANNEL
from foms.services.datetime_kst import now_utc_naive, to_utc_naive

#: 한 번에 대기열에 넣을 가장 많은 집 수. 넘으면 최근 집부터 넣고, 잘랐다고 화면에 말한다.
REFRESH_ALL_LIMIT = 200

#: 다시 읽어도 바뀌지 않는 주문 상태(네이버 ``productOrderStatus``). 구매확정 뒤에는 클레임이 들어오지 않는다.
#: 오래됐다고 빼지는 않는다. 직접 배송하고 시공하느라 몇 달씩 '배송 중'인 집이 있어, 빼면 그 집의 취소를 놓친다.
TERMINAL_ORDER_STATUSES = frozenset({"CANCELED", "RETURNED", "PURCHASE_DECIDED"})

#: 같은 집을 이 시간(초) 안에 두 번 읽지 않는다. 연달아 눌러도 같은 조회를 되풀이하지 않게 한다.
REFRESH_ALL_COOLDOWN_SECONDS = 600

#: 보안 기록에서 모두 다시 읽기 요청을 찾는 이름. 기록하는 주소 함수도 이 값을 쓴다.
REFRESH_ALL_AUDIT_ACTION = "NAVER_INGEST_REFRESH_ALL_ENQUEUE"

#: 요청이 아직 돌고 있다고 볼 시간(초). 화면이 진행을 묻다가 그만두는 시간(``REFRESH_POLL_TIMEOUT_MS``)과 같아야 한다.
REFRESH_ALL_RUN_WINDOW_SECONDS = 300

#: 집 하나를 다시 읽는 데 걸리는 시간(초). 실제로 재 보니 1초에 조금 못 미치고, 집 수만큼 늘어난다.
REFRESH_ALL_SECONDS_PER_HOUSE = 1.0

#: 늦을 때 걸리는 시간(초). 워커가 하나라 앞에 다른 일이 있으면 그만큼 늦게 시작한다.
REFRESH_ALL_SECONDS_PER_HOUSE_SLOW = 2.0


def refresh_all_eta_text(count: int) -> str:
    """집 ``count`` 개를 다시 읽는 데 걸릴 시간을 화면에 보일 말로 만든다.

    앞선 일이 있으면 늦어지므로 한 값이 아니라 범위로 말한다.

    Returns:
        ``"약 1~2분"`` 같은 말. 읽을 집이 없으면 빈 글자.
    """
    if count <= 0:
        return ""
    low_seconds = count * REFRESH_ALL_SECONDS_PER_HOUSE
    high_seconds = count * REFRESH_ALL_SECONDS_PER_HOUSE_SLOW
    if high_seconds < 60:
        return "약 1분 안"
    # 올림한다. 말한 것보다 오래 걸리면 멈춘 줄 안다.
    low_minutes = max(1, int(-(-low_seconds // 60)))
    high_minutes = int(-(-high_seconds // 60))
    if high_minutes <= low_minutes:
        return f"약 {low_minutes}분"
    return f"약 {low_minutes}~{high_minutes}분"


def refreshed_household_counts(
    session: Session, since: datetime, *,
    order_nos: Optional[list[str]] = None,
) -> tuple[int, int]:
    """``since`` 뒤에 다시 읽힌 집을 센다. 집의 상품주문이 모두 다시 읽혀야 끝난 집이다.

    Args:
        session: DB 세션.
        since: 요청이 대기열에 들어간 시각(UTC, 시간대 없음).
        order_nos: 셀 집의 바깥 주문번호. ``None`` 이면 모아 둔 네이버 집을 모두 센다.

    Returns:
        ``(끝난 집, 센 집)``.
    """
    if order_nos is not None and not order_nos:
        return 0, 0
    done_by_house: dict[str, bool] = {}
    for order_no, stamp in refresh_stamps(session, channel=CHANNEL, state_key=STATE_KEY, order_nos=order_nos):
        key = str(order_no)
        done_by_house[key] = done_by_house.get(key, True) and _refreshed_since(stamp, since)
    return sum(1 for value in done_by_house.values() if value), len(done_by_house)


def _refreshed_since(stamp: Optional[str], since: datetime) -> bool:
    """이 상품주문이 ``since`` 뒤에 다시 읽혔는가.

    값이 없거나 깨졌으면 아직 안 읽은 것으로 본다. 진행이 실제보다 앞서 보이면 옛 화면을 최신으로 믿는다.

    Args:
        stamp: 다시 읽은 시각(ISO 글자).
        since: 요청이 대기열에 들어간 시각.
    """
    if not stamp:
        return False
    try:
        parsed = datetime.fromisoformat(str(stamp))
    except (TypeError, ValueError):
        return False
    parsed = to_utc_naive(parsed)
    return parsed >= since


def running_refresh_all(
    session: Session, *, now: Optional[datetime] = None,
) -> Optional[dict[str, Any]]:
    """지금 누가 모두 다시 읽기를 돌리고 있는지. 다른 관리자가 또 누르지 않게 누구의 화면에서나 보여 준다.

    누가 언제 몇 집을 눌렀는지는 보안 기록에서, 어디까지 읽었는지는 다시 읽은 시각에서 읽는다.
    요청에 어느 집이 들었는지는 기록에 없어 모든 집을 세고, 끝난 수는 요청한 수를 넘지 않게 자른다.

    Args:
        session: DB 세션.
        now: 지금 시각(UTC, 시간대 없음).

    Returns:
        ``{"actor", "started_at", "elapsed_seconds", "total", "done", "pending", "eta"}``.
        돌고 있는 것이 없으면 ``None``.
    """
    stamp = now or now_utc_naive()
    window_start = stamp - timedelta(seconds=REFRESH_ALL_RUN_WINDOW_SECONDS)
    row = last_request(session, REFRESH_ALL_AUDIT_ACTION, since=window_start, until=stamp)
    if row is None:
        return None
    started_at, user_id, detail = row
    total = _audit_queued_count(detail)
    if total <= 0:
        return None

    done = min(refreshed_household_counts(session, started_at)[0], total)
    if done >= total:
        return None
    return {"actor": _actor_name(session, user_id),
            "started_at": started_at.isoformat(),
            "elapsed_seconds": max(0, int((stamp - started_at).total_seconds())),
            "total": total, "done": done, "pending": total - done,
            "eta": refresh_all_eta_text(total)}


def _audit_queued_count(detail: Any) -> int:
    """보안 기록의 내용에서 대기열에 넣은 집 수를 꺼낸다.

    내용이 너무 길어 잘린 기록에는 이 수가 없다. 모르면 0 을 주어 돌고 있다고 말하지 않게 한다.
    """
    if not isinstance(detail, dict):
        return 0
    try:
        return max(0, int(detail.get("queued") or 0))
    except (TypeError, ValueError):
        return 0


def _actor_name(session: Session, user_id: Optional[int]) -> str:
    """요청을 누른 사람 이름. 모르면 빈 글자이고, 화면은 '다른 관리자'라고 말한다."""
    if not user_id:
        return ""
    return str(user_name(session, int(user_id)) or "")


def _is_terminal_link(claim_status: str, order_status: str) -> bool:
    """이 상품주문이 더 바뀌지 않는 상태인지. 클레임이 끝났거나 주문이 끝났으면 참이다.

    모르는 상태는 끝나지 않은 것으로 본다. 한 번 더 읽는 것은 괜찮지만 안 읽으면 취소를 놓친다.

    Args:
        claim_status: 마지막으로 읽은 클레임 상태.
        order_status: 네이버 주문 상태.
    """
    if CLAIM_PHASES.get((claim_status or "").strip().upper()) == CLAIM_PHASE_DONE:
        return True
    return (order_status or "").strip().upper() in TERMINAL_ORDER_STATUSES


def refreshable_household_link_ids(
    session: Session, *,
    limit: int = REFRESH_ALL_LIMIT,
    now: Optional[datetime] = None,
) -> tuple[list[int], int, dict[str, int]]:
    """다시 읽을 집마다 연결 줄 번호 하나를 최근 집부터 준다.

    번호 하나면 :func:`refresh_household` 가 그 집의 상품주문을 모두 읽는다. 집은 바깥 주문번호로 묶는다.
    상품주문이 모두 끝난 집과, 모두 :data:`REFRESH_ALL_COOLDOWN_SECONDS` 안에 읽은 집은 뺀다.

    Args:
        session: DB 세션.
        limit: 돌려줄 가장 많은 집 수.
        now: 지금 시각(UTC, 시간대 없음).

    Returns:
        ``(연결 줄 번호 목록, 읽을 집 수, 뺀 수)``. 읽을 집 수는 ``limit`` 으로 자르기 전의 수다.
        뺀 수는 ``{"done": 끝난 집, "recent": 조금 전에 읽은 집}``.
    """
    stamp = now or now_utc_naive()
    cutoff = stamp - timedelta(seconds=REFRESH_ALL_COOLDOWN_SECONDS)
    rows = refresh_axes(session, channel=CHANNEL, state_key=STATE_KEY)
    live, skipped = _sort_out(_households(rows, _missing_statuses(session, rows), cutoff))
    ordered = sorted(live, key=lambda h: (h["seen_at"] is not None, h["seen_at"]), reverse=True)
    return [int(h["link_id"]) for h in ordered[:limit]], len(live), skipped


def _missing_statuses(session: Session, rows: list[Row]) -> dict[int, str]:
    """주문 상태를 옮겨 적지 않은 줄만 원본에서 읽는다. 빈 글자는 상태가 없다고 적어 둔 것이라 다시 읽지 않는다."""
    link_ids = [int(link_id) for link_id, _no, _at, status, _claim, _seen in rows if status is None]
    return order_statuses_in_snapshots(session, link_ids) if link_ids else {}


def _households(rows: list[Row], missing: dict[int, str], cutoff: datetime) -> Iterable[dict[str, Any]]:
    """상품주문을 집으로 묶는다.

    Returns:
        집마다 가장 작은 연결 줄 번호(``link_id``) · 가장 늦은 수집 시각(``seen_at``) ·
        모두 끝났는지(``all_terminal``) · 모두 ``cutoff`` 뒤에 읽었는지(``all_recent``).
    """
    households: dict[str, dict[str, Any]] = {}
    for link_id, order_no, created_at, order_status, claim_status, refreshed_at in rows:
        if order_status is None:
            order_status = missing.get(int(link_id), "")
        house = households.setdefault(str(order_no), {
            "link_id": int(link_id), "seen_at": created_at,
            "all_terminal": True, "all_recent": True,
        })
        house["link_id"] = min(house["link_id"], int(link_id))
        if created_at is not None and (house["seen_at"] is None or created_at > house["seen_at"]):
            house["seen_at"] = created_at
        if not _is_terminal_link(claim_status, order_status):
            house["all_terminal"] = False
        if not _is_recent_refresh(refreshed_at, cutoff):
            house["all_recent"] = False
    return households.values()


def _sort_out(households: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """읽을 집만 남기고, 뺀 집은 까닭마다 센다."""
    skipped = {"done": 0, "recent": 0}
    live: list[dict[str, Any]] = []
    for house in households:
        if house["all_terminal"]:
            skipped["done"] += 1
        elif house["all_recent"]:
            skipped["recent"] += 1
        else:
            live.append(house)
    return live, skipped
