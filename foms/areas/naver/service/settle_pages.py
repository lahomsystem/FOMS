"""정산 동기화 한 번의 진행을 들고 다니며 쪽마다 받아 온다."""

from __future__ import annotations

import logging

import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.settle import _fetch_links
from foms.areas.naver.schemas.settle_fields import (
    FINALIZED_AFTER_DAYS,
    MATCHABLE_PRODUCT_ORDER_TYPE,
    MAX_PAGES,
    SettleSyncQuotaAborted,
)
from foms.areas.naver.service.backfill import CALL_INTERVAL_SECONDS
from models import NaverSettleSyncRun

logger = logging.getLogger(__name__)


@dataclass
class _SyncContext:
    """한 번의 실행이 들고 다니는 것들(세션·클라이언트·집계)."""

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
    #: 마지막 창 커밋 시점의 ``retro_changes`` 길이. 창마다 커밋되므로 실패 때 되돌릴 수 있는
    #: 소급 변경은 이 표식 뒤의 꼬리만이다(앞 창의 것은 DB 에 이미 새 값).
    committed_retro: int = 0
    #: 진행 표시용 — 이번 실행이 훑을 전체 날짜 수와 지금까지 끝낸 수.
    total_days: int = 0
    done_days: int = 0
    #: 지금 무엇을 하는 중인가(``settle``/``vat``). 화면 문구가 이 값으로 갈린다.
    phase: str = "settle"
    #: 지금 훑고 있는 날짜(화면이 "언제까지 왔는지" 를 말한다).
    current_day: Optional[date] = None
    #: 마지막으로 진행 상황을 DB 에 새긴 시각(``time.monotonic``). 조이는 데 쓴다.
    progress_written_at: Optional[float] = None
    stats: dict[str, Any] = field(default_factory=lambda: {
        "calls": {}, "rows": {}, "retro_changes": [], "partitions": 0,
        "skipped_no_axis": 0, "last_dates": {},
    })

    def note_call(self, endpoint: str) -> None:
        """호출 1회를 집계한다."""
        self.calls += 1
        counters = self.stats["calls"]
        counters[endpoint] = int(counters.get(endpoint, 0)) + 1

    def note_coverage(self, endpoint: str, through: date) -> None:
        """엔드포인트가 어느 날짜까지 성공적으로 훑었는지 기록한다(뒤로 가지 않는다)."""
        covered = self.stats["last_dates"]
        current = str(covered.get(endpoint) or "")
        covered[endpoint] = max(current, through.isoformat())

    def note_progress(self, *, day: Optional[date] = None, phase: Optional[str] = None,
                      advance: bool = False) -> None:
        """진행 상황을 갱신하고 필요하면 DB 에 새긴다(실패해도 본 작업을 안 막는다)."""
        if phase:
            self.phase = phase
        if day is not None:
            self.current_day = day
        if advance:
            self.done_days += 1
        _publish_progress(self)

    def progress_payload(self) -> dict[str, Any]:
        """화면이 그대로 그리는 진행 dict."""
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
        """적재 행수를 집계한다."""
        counters = self.stats["rows"]
        counters[table] = int(counters.get(table, 0)) + int(count)

    def note_retro(self, change: Optional[dict]) -> None:
        """소급 변경 1건을 남긴다(None 이면 아무 일도 없다)."""
        if change:
            self.stats["retro_changes"].append(change)
            logger.warning("[NAVER][정산] 소급 변경 감지 %s", change)

    def skip_day(self, day: date) -> bool:
        """확정 구간(예정일+30일 경과)이면 건너뛴다 — 백필은 건너뛰지 않는다."""
        return (not self.backfill) and is_finalized(day, self.today)

    def check_quota(self) -> None:
        """쿼터 헤더가 왔으면 순회를 중단시킨다.

        Raises:
            SettleSyncQuotaAborted: ``client.last_quota_limit_header`` 가 채워졌을 때.
        """
        header = getattr(self.client, "last_quota_limit_header", None)
        if header:
            raise SettleSyncQuotaAborted(f"네이버 호출 쿼터 제한(gncp-gw-quota-limit={header})")


#: 진행 상황을 DB 에 새기는 최소 간격(초). 하루치가 1~2초라 매 하루 쓰면 60초 실행에
#: UPDATE 가 45번 난다 — 화면 갱신 주기(2초)보다 촘촘할 이유가 없다.
PROGRESS_MIN_INTERVAL_SECONDS = 2.0


def _publish_progress(ctx: _SyncContext, *, force: bool = False) -> None:
    """진행 상황을 실행 행에 새긴다 — **본 세션이 아닌 별도 연결로**.

    왜 별도 연결인가: :func:`_sync_window` 는 창 하나를 다 받은 뒤에야 커밋하고,
    창 도중 실패하면 :func:`_discard_failed_window` 가 그 창의 부분 교체를 통째로 버린다.
    진행 표시를 ``ctx.session`` 으로 쓰면 그 커밋이 **반쯤 교체된 파티션까지 같이 커밋**해
    창 원자성(CFO 감사 F-04)이 깨진다. 그래서 짧은 트랜잭션 하나를 따로 열어 실행 행의
    ``stats`` 만 갱신한다. 이 값은 :func:`_close_run` 이 끝에 최종 stats 로 덮는다.

    관측 배선이 본 작업을 막으면 안 되므로 어떤 실패도 경고 로그로만 남긴다.
    """
    if ctx.dry_run or ctx.run_id is None:
        return
    now = time.monotonic()
    if (not force and ctx.progress_written_at is not None
            and (now - ctx.progress_written_at) < PROGRESS_MIN_INTERVAL_SECONDS):
        return
    try:
        from sqlalchemy import update as _update

        from db import engine as _engine

        table = NaverSettleSyncRun.__table__
        with _engine.begin() as conn:
            conn.execute(_update(table)
                         .where(table.c.id == ctx.run_id)
                         .values(stats={"progress": ctx.progress_payload()}))
        ctx.progress_written_at = now
    except Exception as exc:  # noqa: BLE001 - 진행 표시 실패가 동기화를 막지 않는다
        logger.warning("[NAVER][정산] 진행 상황 기록 실패(동기화는 계속): %s", exc)


def _fetch_pages(ctx: _SyncContext, endpoint: str,
                 call: Callable[[int], dict]) -> list[dict]:
    """페이지를 끝까지 훑어 ``elements`` 를 모은다(호출 간격 준수 + 쿼터 감시).

    Args:
        ctx: 실행 컨텍스트.
        endpoint: 집계용 엔드포인트 이름.
        call: 페이지 번호를 받아 응답 dict 을 주는 호출.

    Returns:
        모든 페이지의 element 목록.

    Raises:
        SettleSyncQuotaAborted: 쿼터 헤더를 만났을 때.
    """
    elements: list[dict] = []
    page = 1
    while True:
        if ctx.calls:
            # 자사 스토어 앱은 2 RPS 고정이고 초과분은 처리되지 않고 실패한다.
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
    """건별 정산 행에 ``foms_order_id``·``link_id``·``match_status`` 를 채운다(제자리 수정).

    ``PROD_ORDER`` 가 아닌 행(배송비·기타비용·리뷰 적립 등)은 붙을 주문이 애초에 없으므로
    ``NA`` 다 — 미매칭으로 세면 매칭률이 영원히 100% 에 못 닿는다.

    Args:
        session: DB 세션.
        rows: :func:`build_row` 결과 목록(``product_order_id``·``product_order_type`` 보유).
        channel: 채널 코드(링크도 같은 채널만 본다).
    """
    wanted = {
        str(row.get("product_order_id"))
        for row in rows
        if row.get("product_order_type") == MATCHABLE_PRODUCT_ORDER_TYPE
        and row.get("product_order_id")
    }
    links = _fetch_links(session, sorted(wanted), channel=channel)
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
    """정산 예정일이 확정 구간(더 이상 안 바뀜)에 들어갔는지.

    Args:
        day: 판정할 날짜.
        today: 오늘.

    Returns:
        ``day + 30일 < today`` 면 True.
    """
    return day + timedelta(days=FINALIZED_AFTER_DAYS) < today
