"""한꺼번에 발송하기 전에 보여 줄 목록을 만든다."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from foms.areas.naver.service.auto_dispatch_state import is_enabled
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.dispatch_day import build_day_summary, select_targets
from foms.areas.naver.service.dispatch_targets import BULK_DISPATCH_LIMIT, BulkDispatchTarget, _measurement_order_ids
from foms.areas.naver.service.unlinked_matches import find_unlinked_matches
from foms.areas.naver.queries.dispatch_candidates import linked_order_ids, order_origins
from foms.areas.naver.service import backfill
from foms.core.company import current_company
from foms.core.settings import env_text

logger = logging.getLogger("foms.services.integrations.naver_commerce.bulk_dispatch")

#: 수집 커버리지 시작에 두는 안전 여유(일). ERP 접수일은 네이버 주문일보다 **뒤**일 수
#: 있어(며칠 뒤 입력), 접수일이 커버리지 안이어도 원본은 커버리지 밖일 수 있다. 경계
#: 근처는 "네이버 주문이 아니다"로 단정하지 않고 모른다고 말한다.
COVERAGE_MARGIN_DAYS = 14


def coverage_start(session: Session) -> Optional[str]:
    """수집이 실제로 훑은 구간의 시작(``YYYY-MM-DD``) — 모르면 None.

    소급 수집(백필)을 돌렸으면 그 요청 시작이 커버리지 시작이다. 안 돌렸으면 워터마크
    이후만 있으므로 **모른다**고 답한다 — 모름을 아는 척하면 화면이 "네이버 주문이 아니다"를
    틀리게 단정하고, 진짜 네이버 건을 판매자센터로 떠넘기게 된다.

    Args:
        session: DB 세션.

    Returns:
        ``YYYY-MM-DD`` 또는 None.
    """

    raw = backfill.read_window_start(session)
    return raw[:10] or None


def _is_lahom_orderer(sd: Any) -> bool:
    """발주사가 우리 브랜드인가 — ``parties.orderer.name`` 에 회사 표의 ``brand_keyword`` 가 들어 있는지.

    판정 규칙은 브랜드 판정(:func:`foms.services.kakao_alimtalk.resolve_brand`)·도면 로고
    (``drawing_wizard_defaults._resolve_logo``)와 같다. 발주사가 비어 있으면 우리 브랜드가 아니다 —
    네이버 수집분은 발주사를 항상 채워서 만든다(:func:`~foms.areas.naver.service.constants.default_orderer_name`).

    Args:
        sd: 주문 ``structured_data``.

    Returns:
        우리 브랜드면 True.
    """
    if not isinstance(sd, dict):
        return False
    parties = sd.get("parties")
    if not isinstance(parties, dict):
        return False
    orderer = parties.get("orderer")
    if not isinstance(orderer, dict):
        return False
    return current_company().brand_keyword in str(orderer.get("name") or "")


def _certain_from(start: Optional[str]) -> str:
    """접수일이 이 날짜부터면 네이버 원본이 있어야 한다. 수집 시작을 모르면 빈 글자.

    저장된 값이 날짜가 아니면 짐작하지 않고 모른다고 답한다.
    """
    if not start:
        return ""
    try:
        return (date.fromisoformat(start) + timedelta(days=COVERAGE_MARGIN_DAYS)).isoformat()
    except ValueError:
        logger.warning("[NAVER] 커버리지 시작 파싱 실패(무시): %r", start)
        return ""


def _split_by_origin(orders: list[Any], *, closed: set[int],
                     certain_from: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """연결 줄이 없는 주문을 네이버 주문이 아닌 것과 모르는 것으로 나눈다.

    발주사가 우리 브랜드가 아닌 주문은 이 스토어 주문일 수 없어 어디에도 넣지 않고 수만 센다.
    ``closed`` 에 든 주문은 원본이 있으므로 접수일이 언제든 모르는 쪽이다.

    Returns:
        ``(네이버 주문이 아닌 것, 모르는 것, 넣지 않은 수)``.
    """
    foreign: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []
    skipped = 0
    for oid, name, received, sd in orders:
        if not _is_lahom_orderer(sd):
            skipped += 1
            continue
        row = {"order_id": int(oid), "customer": str(name or ""),
               "received_date": str(received or "")}
        if int(oid) in closed:
            unknown.append(row)
        elif certain_from and row["received_date"] and row["received_date"] >= certain_from:
            foreign.append(row)
        else:
            unknown.append(row)
    return foreign, unknown, skipped


def classify_unsendable(session: Session, *, on_date: str,
                        matched_order_ids: Optional[set[int]] = None,
                        closed_order_ids: Optional[set[int]] = None) -> dict[str, Any]:
    """그날 실측인데 **여기서는 보낼 수 없는** 주문을 갈래로 나눈다 — 읽기 전용.

    링크가 없다는 것만으로는 원본이 없는 건과 네이버 주문이 아닌 건을 가를 수 없다. 접수일이
    수집이 훑은 구간 안인데 원본이 없으면 네이버 주문이 아니고, 구간 밖이면 **모른다**.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.
        matched_order_ids: :func:`find_unlinked_matches` 가 이미 짚은 주문 id. 두 줄이 같은
            집을 두고 다른 말을 하지 않게 뺀다.
        closed_order_ids: 이미 끝난 집이라 후보에서 **뺀** 집이 짚던 주문 id. 원본이 있으니
            네이버 주문이 아니라고 하지 않고 모르는 쪽에 넣는다.

    Returns:
        ``{"foreign": [...], "unknown": [...], "coverage_from": "YYYY-MM-DD"|""}``.
        각 행은 ``{"order_id", "customer", "received_date"}``.
    """
    start = coverage_start(session)
    blank: dict[str, Any] = {"foreign": [], "unknown": [], "coverage_from": start or ""}
    matched = set(matched_order_ids or set())
    closed = {int(oid) for oid in (closed_order_ids or set())}
    order_ids = [oid for oid in _measurement_order_ids(session, on_date=on_date)
                 if oid not in matched]
    if not order_ids:
        return blank
    linked = linked_order_ids(session, order_ids, channel=CHANNEL)
    waiting = [oid for oid in order_ids if oid not in linked]
    if not waiting:
        return blank

    certain_from = _certain_from(start)
    foreign, unknown, skipped = _split_by_origin(
        order_origins(session, waiting), closed=closed, certain_from=certain_from)
    logger.info("[NAVER] %s 실측분 중 여기서 못 보내는 건 — 네이버 아님 %d · 모름 %d "
                "(발주사 %s 아님 %d집 제외)",
                on_date, len(foreign), len(unknown), current_company().brand_keyword, skipped)
    return {**blank, "foreign": foreign, "unknown": unknown}


def _row_of(target: BulkDispatchTarget) -> dict[str, Any]:
    """집 1개를 템플릿이 읽는 평평한 dict 로 편다.

    Args:
        target: 집 1개.

    Returns:
        렌더 값 dict.
    """
    return {
        "link_id": target.link_id,
        "order_no": target.external_order_no,
        "order_ids": target.order_ids,
        "customer": " · ".join(target.customer_names) or "(주문 미생성)",
        "product_orders": len(target.pending_link_ids),      # 그대로 — superseded 줄이 이 값을 쓴다
        "sendable_orders": len(target.sendable_link_ids),    # 새 키: 실제로 나갈 건수
        "claim_excluded": len(target.claim_excluded_link_ids),
        "sent_orders": len(target.sent_link_ids),
        "measurement_done": target.measurement_done,
        "eligible": target.eligible,
        "reason": target.reason,
        "state": target.state,
        "sent_at": target.sent_at,
        "sent_by_naver": target.sent_by_naver,
        "failure_reason": target.failure_reason,
        "superseded_by": target.superseded_by,
        "superseded_at": target.superseded_at,
    }


def auto_dispatch_notice() -> dict[str, Any]:
    """자동 발송이 켜져 있는지와 도는 시각. 화면 한 줄에 쓴다.

    화면마다 환경 값을 따로 읽으면 서로 다른 시각을 말할 수 있어 미리 보기에 함께 싣는다.

    Returns:
        ``{"enabled": bool, "at": "HH:MM"}``. 꺼져 있으면 화면은 아무 말도 하지 않는다.
    """
    return {"enabled": bool(is_enabled()),
            "at": env_text("FOMS_NAVER_AUTO_DISPATCH_AT", "16:50")}


def _empty_preview(on_date: str) -> dict[str, Any]:
    """그날 대상이 하나도 없을 때의 미리 보기. 띠를 띄우지 않는다."""
    return {"date": on_date, "count": 0, "eligible": 0, "blocked": 0,
            "rows": [], "day_total": 0, "sent": 0, "failed": 0,
            "last_sent_at": "", "last_sent_time": "", "state": "none",
            "superseded": 0,
            "day_rows": [], "show": False, "unlinked": 0,
            "unlinked_rows": [], "unlinked_excluded": 0,
            "unlinked_excluded_closed": 0,
            "foreign": [], "unknown": [],
            "coverage_from": "", "auto": auto_dispatch_notice()}


def _read_day(session: Session, on_date: str,
              ) -> tuple[list[BulkDispatchTarget], list[dict[str, Any]], dict[str, Any]]:
    """그날의 집, 붙이면 대상이 될 집, 그 밖에 화면이 말할 값을 읽는다.

    붙이면 대상이 될 집과 보낼 수 없는 주문은 대상이 없는 날에도 찾는다. 오늘 네이버 집이
    하나도 안 잡히는 까닭이 거기 있을 수 있다. 뺀 집 수는 0 이어도 싣는다. 그래야 화면이
    찾은 것이 없는 날과 빼서 없는 날을 갈라 말한다.
    """
    targets = build_day_summary(session, on_date=on_date)
    unlinked = find_unlinked_matches(session, on_date=on_date)
    unsendable = classify_unsendable(
        session, on_date=on_date,
        matched_order_ids={int(row["order_id"]) for row in unlinked},
        closed_order_ids=set(getattr(unlinked, "closed_order_ids", frozenset())),
    )
    return targets, unlinked, {
        "foreign": unsendable["foreign"], "unknown": unsendable["unknown"],
        "coverage_from": unsendable["coverage_from"],
        "unlinked_excluded": int(getattr(unlinked, "excluded_claims", 0)),
        "unlinked_excluded_closed": int(getattr(unlinked, "excluded_closed", 0))}


def _day_state(*, left: int, gone: int) -> str:
    """그날 전체의 상태. 남은 집이 없으면 ``done``, 나간 집도 있으면 ``partial``, 없으면 ``pending``."""
    if not left:
        return "done"
    return "partial" if gone else "pending"


def _day_counts(on_date: str, targets: list[BulkDispatchTarget]) -> dict[str, Any]:
    """그날의 집을 줄로 펴고 센다.

    재결제 집으로 이미 나간 집(``superseded``)은 오늘 보낼 대상이 아니므로 ``rows`` 와
    ``count`` 에서 뺀다.
    """
    day_rows = [_row_of(target) for target in targets]
    rows = [row for row in day_rows if row["state"] not in ("sent", "superseded")]
    eligible = sum(1 for row in rows if row["eligible"])
    sent_times = sorted(row["sent_at"] for row in day_rows if row["sent_at"])
    sent = sum(1 for row in day_rows if row["state"] == "sent")
    superseded = sum(1 for row in day_rows if row["state"] == "superseded")
    last_sent_at = sent_times[-1] if sent_times else ""
    return {"date": on_date, "count": len(rows), "eligible": eligible,
            "blocked": len(rows) - eligible, "rows": rows,
            "day_total": len(day_rows), "sent": sent, "superseded": superseded,
            "failed": sum(1 for row in day_rows if row["state"] == "failed"),
            "last_sent_at": last_sent_at,
            # 화면 머리말이 "오늘"을 말하므로 시:분만 쓴다.
            "last_sent_time": last_sent_at[11:] if len(last_sent_at) >= 16 else "",
            "state": _day_state(left=len(rows), gone=sent + superseded),
            "day_rows": day_rows, "show": True}


def build_preview(session: Session, *, on_date: str) -> dict[str, Any]:
    """발송 띠가 그대로 그릴 값. 작업대와 실측 대시보드가 함께 써서 두 화면의 수가 같다.

    조회에 실패하면 기록을 남기고 빈 값을 준다. 띠는 보조 정보라 화면 전체를 막지 않는다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.

    Returns:
        :func:`_empty_preview` 와 같은 칸을 가진 dict.

        * ``count``/``rows``: **보낼 게 남은** 집(막힌 집 포함).
        * ``superseded``: 취소 확정 뒤 재결제 집으로 나간 집 수.
        * ``day_total``/``day_rows``: 오늘 네이버 집 **전체**(이미 나간 집 포함).
        * ``state``: ``"none"``(대상이 없음) · :func:`_day_state` 의 답.
        * ``unlinked_excluded``: 취소·반품 확정이라 "붙이면 대상" 후보에서 뺀 집 수.
        * ``unlinked_excluded_closed``: 구매확정으로 이미 끝나 뺀 집 수. 까닭이 달라 합치지 않는다.
        * ``show``: 띠를 띄울지. 대상이 없어도 붙일 집이나 뺀 집이 있으면 띄운다. 여기서 못
          보내는 주문(``foreign`` · ``unknown``)만 있으면 값은 싣되 띄우지 않는다.
    """
    empty = _empty_preview(on_date)
    try:
        targets, unlinked, extra = _read_day(session, on_date)
    except SQLAlchemyError as exc:  # 보조 정보라 화면을 막지 않는다
        logger.warning("[NAVER] 발송 대상 미리보기 조회 실패(띠 생략): %s", exc, exc_info=True)
        return empty
    if not targets:
        if unlinked or extra["unlinked_excluded"] or extra["unlinked_excluded_closed"]:
            return {**empty, **extra, "show": True, "unlinked": len(unlinked),
                    "unlinked_rows": list(unlinked)}
        return {**empty, **extra}
    return {**_day_counts(on_date, targets),
            "unlinked": len(unlinked), "unlinked_rows": list(unlinked),
            "auto": auto_dispatch_notice(), **extra}


def select_sendable(session: Session, *, on_date: str,
                    limit: Optional[int] = None) -> tuple[list[BulkDispatchTarget], int]:
    """지금 **보낼 수 있는** 집만 상한까지 골라 준다 — 실행 경로 전용.

    화면이 보낸 목록을 믿지 않고 서버가 **다시 계산**한다. 되돌릴 수 없는 조작의 대상을
    화면이 정하게 두면, 화면이 낡았거나 조작됐을 때 그대로 네이버로 나간다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.
        limit: 상한. ``None`` 이면 :data:`BULK_DISPATCH_LIMIT` 를 **호출 시점에** 읽는다
            (기본 인자로 묶으면 def 시점에 값이 굳어 상한을 바꿔도 안 먹는다).

    Returns:
        ``(보낼 집 목록, 상한 전 전체 수)``. 두 번째 값이 목록보다 크면 잘린 것이다 —
        부르는 쪽이 그 사실을 사람에게 **반드시** 말해야 한다.
    """
    limit = BULK_DISPATCH_LIMIT if limit is None else limit
    sendable = [target for target in select_targets(session, on_date=on_date)
                if target.eligible]
    total = len(sendable)
    if total > limit:
        logger.warning("[NAVER] 일괄 발송처리 대상 %d집이 상한 %d집을 넘어 잘렸다 (%s)",
                       total, limit, on_date)
    return sendable[:limit], total
