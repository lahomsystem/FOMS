"""정산 자료를 한 쪽씩 받아 오면서 어디까지 했는지 적는다."""

from __future__ import annotations

import logging

import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.settle import link_ids_by_product_order, write_run_progress
from foms.areas.naver.schemas.settle_fields import (
    FINALIZED_AFTER_DAYS,
    MATCHABLE_PRODUCT_ORDER_TYPE,
    MAX_PAGES,
    SettleSyncQuotaAborted,
)
from foms.areas.naver.service.backfill import CALL_INTERVAL_SECONDS

logger = logging.getLogger("foms.services.integrations.naver_commerce.settle_sync")


@dataclass
class SyncContext:
    """한 번 도는 동안 들고 다니는 값(세션 · 클라이언트 · 집계)."""

    session: Session
    client: Any
    today: date
    channel: str
    trigger: str
    backfill: bool
    dry_run: bool
    sleep: Callable[[float], Any]
    now: datetime
    run_id: Optional[int] = None
    calls: int = 0
    #: 마지막으로 commit 했을 때의 ``retro_changes`` 길이. 날짜 구간마다 commit 하므로, 실패했을 때
    #: 되돌릴 수 있는 소급 변경은 이 길이 뒤에 쌓인 것뿐이다. 앞 구간의 것은 이미 DB 에 저장됐다.
    committed_retro: int = 0
    #: 진행률을 보일 때 쓴다. 이번에 훑을 전체 날짜 수와 지금까지 끝낸 날짜 수다.
    total_days: int = 0
    done_days: int = 0
    #: 지금 받고 있는 것(``settle`` 또는 ``vat``). 이 값에 따라 화면 글이 달라진다.
    phase: str = "settle"
    #: 지금 훑고 있는 날짜. 화면에 어디까지 왔는지 보여 줄 때 쓴다.
    current_day: Optional[date] = None
    #: 마지막으로 진행 상황을 DB 에 적은 시각(``time.monotonic``). 너무 자주 적지 않으려고 본다.
    progress_written_at: Optional[float] = None
    stats: dict[str, Any] = field(default_factory=lambda: {
        "calls": {}, "rows": {}, "retro_changes": [], "partitions": 0,
        "skipped_no_axis": 0, "last_dates": {},
    })

    def note_call(self, endpoint: str) -> None:
        """네이버를 한 번 부른 것을 센다."""
        self.calls += 1
        counters = self.stats["calls"]
        counters[endpoint] = int(counters.get(endpoint, 0)) + 1

    def note_coverage(self, endpoint: str, through: date) -> None:
        """API 주소마다 어느 날짜까지 받았는지 적는다. 이미 적은 날짜보다 앞으로 되돌리지 않는다."""
        covered = self.stats["last_dates"]
        current = str(covered.get(endpoint) or "")
        covered[endpoint] = max(current, through.isoformat())

    def note_progress(self, *, day: Optional[date] = None, phase: Optional[str] = None,
                      advance: bool = False) -> None:
        """진행 상황을 고치고 필요하면 DB 에 적는다. 적지 못해도 동기화는 계속한다."""
        if phase:
            self.phase = phase
        if day is not None:
            self.current_day = day
        if advance:
            self.done_days += 1
        _publish_progress(self)

    def progress_payload(self) -> dict[str, Any]:
        """화면에 그대로 보여 줄 진행 상황 dict."""
        total = max(0, int(self.total_days))
        done = min(max(0, int(self.done_days)), total) if total else 0
        return {
            "phase": self.phase,
            "done_days": done,
            "total_days": total,
            "percent": int(round(done * 100 / total)) if total else 0,
            "current_date": self.current_day.isoformat() if self.current_day else None,
            "calls": int(self.calls),
            "rows": dict(self.stats.get("rows") or {}),
        }

    def note_rows(self, table: str, count: int) -> None:
        """표마다 넣은 줄 수를 센다."""
        counters = self.stats["rows"]
        counters[table] = int(counters.get(table, 0)) + int(count)

    def note_retro(self, change: Optional[dict]) -> None:
        """소급 변경 하나를 적어 둔다. ``None`` 이면 아무것도 하지 않는다."""
        if change:
            self.stats["retro_changes"].append(change)
            logger.warning("[NAVER][정산] 소급 변경 감지 %s", change)

    def skip_day(self, day: date) -> bool:
        """정산 예정일이 30일 넘게 지나 더 바뀌지 않는 날이면 True. 지난 기간을 다시 받을 때는 건너뛰지 않는다."""
        return (not self.backfill) and is_finalized(day, self.today)

    def check_quota(self) -> None:
        """네이버가 호출 한도에 걸렸다는 헤더를 보냈으면 멈춘다.

        Raises:
            SettleSyncQuotaAborted: ``client.last_quota_limit_header`` 가 채워졌을 때.
        """
        header = getattr(self.client, "last_quota_limit_header", None)
        if header:
            raise SettleSyncQuotaAborted(f"네이버 호출 쿼터 제한(gncp-gw-quota-limit={header})")


#: 진행 상황을 DB 에 적는 최소 간격(초). 화면이 2초마다 새로 읽으므로 그보다 자주 적을 까닭이 없다.
#: 하루치를 받는 데 1~2초라 날마다 적으면 1분쯤 도는 동안 UPDATE 가 45번 나간다.
PROGRESS_MIN_INTERVAL_SECONDS = 2.0


def _publish_progress(ctx: SyncContext, *, force: bool = False) -> None:
    """진행 상황을 실행 기록 줄에 적는다. 끝나면 마지막 집계가 이 값을 덮는다.

    진행 표시 때문에 동기화가 멈추면 안 되므로 실패해도 경고 로그만 남긴다.
    """
    if ctx.dry_run or ctx.run_id is None:
        return
    now = time.monotonic()
    if (not force and ctx.progress_written_at is not None
            and (now - ctx.progress_written_at) < PROGRESS_MIN_INTERVAL_SECONDS):
        return
    try:
        write_run_progress(ctx.session, ctx.run_id, ctx.progress_payload())
        ctx.progress_written_at = now
    except Exception as exc:  # noqa: BLE001 — 진행 표시 실패가 동기화를 막지 않는다
        logger.warning("[NAVER][정산] 진행 상황 기록 실패(동기화는 계속): %s", exc)


def fetch_pages(ctx: SyncContext, endpoint: str,
                 call: Callable[[int], dict]) -> list[dict]:
    """마지막 쪽까지 받아 ``elements`` 를 모은다. 호출 간격을 지키고 호출 한도도 살핀다.

    Args:
        ctx: 이번 실행의 값.
        endpoint: 호출 수를 셀 때 쓰는 API 이름.
        call: 쪽 번호를 받아 응답 dict 를 주는 함수.

    Returns:
        모든 쪽의 항목 목록.

    Raises:
        SettleSyncQuotaAborted: 호출 한도에 걸렸을 때.
    """
    elements: list[dict] = []
    page = 1
    while True:
        if ctx.calls:
            # 우리 앱은 1초에 두 번까지만 부를 수 있고, 넘긴 호출은 실패한다.
            ctx.sleep(CALL_INTERVAL_SECONDS)
        payload = call(page) or {}
        ctx.note_call(endpoint)
        ctx.check_quota()
        elements.extend(list(payload.get("elements") or []))
        total_pages = int((payload.get("pagination") or {}).get("totalPages") or 0)
        if page >= total_pages or page >= MAX_PAGES:
            return elements
        page += 1


def apply_matching(session: Session, rows: list[dict], *, channel: str) -> None:
    """건별 정산 줄에 ``foms_order_id`` · ``link_id`` · ``match_status`` 를 채운다. 받은 목록을 바로 고친다.

    ``PROD_ORDER`` 가 아닌 줄(배송비 · 기타 비용 · 리뷰 적립 등)은 이을 주문이 애초에 없으므로 ``NA`` 로 둔다.
    잇지 못한 줄로 세면 연결된 비율이 100% 가 될 수 없다.

    Args:
        session: DB 세션.
        rows: :func:`build_row` 결과 목록. ``product_order_id`` 와 ``product_order_type`` 이 있어야 한다.
        channel: 채널 코드. 연결 줄도 같은 채널 것만 본다.
    """
    wanted = {
        str(row.get("product_order_id"))
        for row in rows
        if row.get("product_order_type") == MATCHABLE_PRODUCT_ORDER_TYPE
        and row.get("product_order_id")
    }
    links = link_ids_by_product_order(session, sorted(wanted), channel=channel)
    for row in rows:
        if row.get("product_order_type") != MATCHABLE_PRODUCT_ORDER_TYPE:
            row.update({"foms_order_id": None, "link_id": None, "match_status": "NA"})
            continue
        link_id, order_id = links.get(str(row.get("product_order_id") or ""), (None, None))
        row.update({
            "foms_order_id": order_id,
            "link_id": link_id,
            "match_status": "MATCHED" if order_id else "UNMATCHED",
        })


def is_finalized(day: date, today: date) -> bool:
    """정산 예정일이 오래 지나 이제 정산 값이 바뀌지 않는 날인지.

    Args:
        day: 판정할 날짜.
        today: 오늘.

    Returns:
        ``day + 30일 < today`` 면 True.
    """
    return day + timedelta(days=FINALIZED_AFTER_DAYS) < today
