"""한꺼번에 발송하기 전에 보여 줄 목록을 만든다."""

from __future__ import annotations

import logging

import os
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from foms.areas.naver.service.auto_dispatch_state import is_enabled
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.dispatch_day import build_day_summary, select_targets
from foms.areas.naver.service.dispatch_targets import BULK_DISPATCH_LIMIT, BulkDispatchTarget, _measurement_order_ids
from foms.areas.naver.service.unlinked_matches import find_unlinked_matches
from foms.areas.naver.service import backfill
from foms.core.company import current_company
from models import ExternalOrderLink, Order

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
    (``drawing_wizard_defaults._resolve_logo``)와 같다. 발주사가 비어 있으면 라홈이 아니다 —
    네이버 수집분은 발주사를 항상 채워서 만든다(:func:`~foms.areas.naver.service.constants.default_orderer_name`).

    Args:
        sd: 주문 ``structured_data``.

    Returns:
        라홈이면 True.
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


def classify_unsendable(session: Session, *, on_date: str,
                        matched_order_ids: Optional[set[int]] = None,
                        closed_order_ids: Optional[set[int]] = None) -> dict[str, Any]:
    """그날 실측인데 **여기서는 보낼 수 없는** 주문을 갈래로 나눈다 — 읽기 전용.

    화면은 "네이버 원본이 없는 건"과 "네이버 주문이 아닌 건"을 구별하지 못했다 — 둘 다
    링크가 없을 뿐이다. ``structured_data['source']`` 는 오염분이 있어 축이 못 된다.

    소급 수집을 돌린 뒤에는 **가를 수 있다**: 접수일이 수집이 훑은 구간 안인데 두 축
    (전화·수령인명) 모두 원본에 없으면 이 스토어 네이버 주문이 아니다(운영 실측
    2026-09-01: 오늘 실측 13건 중 링크 없는 11건이 정확히 그랬다 — 이름·전화 모두 0행).
    구간 밖이면 여전히 **모른다**.

    **발주사가 라홈이 아닌 주문은 두 갈래 어디에도 넣지 않는다** — 네이버 스마트스토어가
    라홈 스토어라 이 스토어 주문이 될 수 없다. 여기서 보낼 이유가 없는 건을 세우면 매일
    뜨는 목록이 길어지고, 길어진 목록은 읽히지 않는다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.
        matched_order_ids: :func:`find_unlinked_matches` 가 이미 짚은 주문 id(제외한다 —
            두 줄이 같은 집을 두고 다른 말을 하면 사람이 어느 쪽을 믿을지 모른다).
        closed_order_ids: 종결이라 후보에서 **뺀** 집이 짚던 주문 id. 이 주문들은 커버리지
            안이어도 ``foreign`` 으로 부르지 않는다 — 두 축 중 하나가 실제로 맞았고 원본도
            있으니, "네이버 주문이 아닙니다"는 거짓이다. **모른다** 쪽으로 보낸다.

    Returns:
        ``{"foreign": [...], "unknown": [...], "coverage_from": "YYYY-MM-DD"|""}``.
        각 행은 ``{"order_id", "customer", "received_date"}``.
    """

    start = coverage_start(session)
    blank = {"foreign": [], "unknown": [], "coverage_from": start or ""}
    matched = set(matched_order_ids or set())
    closed = {int(oid) for oid in (closed_order_ids or set())}
    order_ids = [oid for oid in _measurement_order_ids(session, on_date=on_date)
                 if oid not in matched]
    if not order_ids:
        return blank
    linked = {
        row[0] for row in session.query(ExternalOrderLink.order_id)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.order_id.in_(order_ids))  # perf-ok: 당일 실측분 batch
        .all() if row[0]
    }
    waiting = [oid for oid in order_ids if oid not in linked]
    if not waiting:
        return blank

    boundary = ""
    if start:
        try:
            boundary = (date.fromisoformat(start)
                        + timedelta(days=COVERAGE_MARGIN_DAYS)).isoformat()
        except ValueError:  # 저장된 값이 깨졌으면 모른다고 답한다(추측 금지)
            logger.warning("[NAVER] 커버리지 시작 파싱 실패(무시): %r", start)
            boundary = ""

    rows = (
        session.query(Order.id, Order.customer_name, Order.received_date,
                      Order.structured_data)
        .filter(Order.id.in_(waiting))  # perf-ok: 당일 실측분 batch
        .all()
    )
    foreign: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []
    skipped = 0
    for oid, name, received, sd in rows:
        # 발주사가 라홈이 아니면 애초에 이 스토어 주문일 수 없다 — 네이버 스마트스토어가
        # 라홈 스토어라 수집분 발주사는 항상 라홈이다(:func:`~foms.areas.naver.service.constants.default_orderer_name`).
        # 하우드 등 다른 발주사 건까지 "못 보내는 건"에 세우면, 여기서 보낼 이유가 없는
        # 주문을 매일 읽히는 목록에 올려 진짜 확인할 건을 묻어 버린다.
        if not _is_lahom_orderer(sd):
            skipped += 1
            continue
        row = {"order_id": int(oid), "customer": str(name or ""),
               "received_date": str(received or "")}
        # 종결이라 뺀 집이 짚던 주문은 원본이 **있다**(축이 맞았다). 커버리지 안이어도
        # "네이버 주문이 아닙니다"라고 부르면 화면이 없는 사실을 말한다.
        if int(oid) in closed:
            unknown.append(row)
            continue
        # 접수일이 커버리지(+여유) 안이면 원본이 있어야 한다 — 없으니 네이버 건이 아니다.
        if boundary and row["received_date"] and row["received_date"] >= boundary:
            foreign.append(row)
        else:
            unknown.append(row)
    logger.info("[NAVER] %s 실측분 중 여기서 못 보내는 건 — 네이버 아님 %d · 모름 %d "
                "(발주사 라홈 아님 %d집 제외)",
                on_date, len(foreign), len(unknown), skipped)
    return {"foreign": foreign, "unknown": unknown, "coverage_from": start or ""}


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
    """자동 발송이 켜져 있나 · 몇 시에 도나 — 화면 한 줄용 (NAVER-AUTODISPATCH-01).

    두 띠가 **같은 값**을 읽게 하려고 미리보기에 실어 보낸다. 화면마다 env 를 따로 읽으면
    한쪽만 고쳐지는 날 두 화면이 다른 시각을 말한다.

    Returns:
        ``{"enabled": bool, "at": "HH:MM"}``. 꺼져 있으면 화면은 아무 말도 하지 않는다.
    """

    return {"enabled": bool(is_enabled()),
            "at": str(os.environ.get("FOMS_NAVER_AUTO_DISPATCH_AT") or "16:50")}


def build_preview(session: Session, *, on_date: str) -> dict[str, Any]:
    """띠가 그대로 렌더할 값 — **화면 두 곳이 이 함수 하나를 쓴다**.

    워크벤치와 실측 대시보드가 각자 조립하면 두 화면이 다른 수를 말한다. 네이버 집 수가
    45집 vs 43집으로 갈렸던 것이 정확히 그 결함이었다.

    **기존 키 넷(``count``·``eligible``·``blocked``·``rows``)의 뜻은 바뀌지 않는다** —
    지금도 앞으로도 "지금 보낼 대상"이다. 결과 표시는 새 키로만 온다. 뜻을 조용히 바꾸면
    이 값을 읽는 두 화면이 각각 다르게 틀린다.

    조회 실패는 여기서 삼키고 빈 값을 준다(**failopen — 로그로 남긴다**). 이 띠는 보조
    정보라 화면 전체를 죽일 이유가 없다. 반대로 대상을 **줄여서** 보여주는 일은 없다 —
    실패하면 0집이 되고 띠 자체가 안 뜬다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.

    Returns:
        ``{"date", "count", "eligible", "blocked", "rows", "day_total", "sent",
        "failed", "last_sent_at", "state", "day_rows", "show", "unlinked_excluded"}``.

        * ``count``/``rows``: **보낼 게 남은** 집(막힌 집 포함 · 재결제 집으로 이미
          나간 집은 제외).
        * ``superseded``: 취소 확정 뒤 재결제 집으로 나간 집 수.
        * ``day_total``/``day_rows``: 오늘 네이버 집 **전체**(이미 나간 집 포함).
        * ``state``: ``"none"``(오늘 대상 자체가 없음 — 띠를 띄우지 않는다) ·
          ``"done"``(전부 나감) · ``"partial"``(일부 나감) · ``"pending"``(아직 안 나감).
        * ``unlinked_excluded``: 취소·반품 확정이라 "붙이면 대상" 후보에서 뺀 집 수.
        * ``unlinked_excluded_closed``: 네이버에서 이미 끝난(구매확정) 집이라 뺀 집 수.
          위 값과 **합치지 않는다** — 합치면 화면이 거짓 라벨을 말한다(2026-09-04).
          **0집이어도 실린다** — 화면이 "짚을 게 없다"와 "빼서 없다"를 갈라 말해야 한다.
        * ``show``: 띠를 띄울지. **"다 나갔다"와 "대상이 없었다"를 가르는 값이다.**
          뺀 집만 있는 날에도 띄운다 — 뺐다는 사실을 말할 자리가 이 띠뿐이다.
    """
    empty: dict[str, Any] = {"date": on_date, "count": 0, "eligible": 0, "blocked": 0,
                             "rows": [], "day_total": 0, "sent": 0, "failed": 0,
                             "last_sent_at": "", "last_sent_time": "", "state": "none",
                             "superseded": 0,
                             "day_rows": [], "show": False, "unlinked": 0,
                             "unlinked_rows": [], "unlinked_excluded": 0,
                             "unlinked_excluded_closed": 0,
                             "foreign": [], "unknown": [],
                             "coverage_from": "", "auto": auto_dispatch_notice()}
    try:
        targets = build_day_summary(session, on_date=on_date)
        # 안 붙은 수집분은 **대상이 0인 날에도** 말해야 한다 — 오늘 네이버 집이 하나도
        # 안 잡히는 이유가 바로 그것일 수 있다(2026-09-01 천화진 건이 그랬다).
        unlinked = find_unlinked_matches(session, on_date=on_date)
        # 붙일 짝조차 없는 건은 **왜 없는지**를 말해야 한다. 침묵하면 사람은 빠진 줄도
        # 모르고, "붙이면 된다"로 오해하면 없는 수집분을 찾아 헤맨다.
        unsendable = classify_unsendable(
            session, on_date=on_date,
            matched_order_ids={int(row["order_id"]) for row in unlinked},
            closed_order_ids=set(getattr(unlinked, "closed_order_ids", frozenset())),
        )
    except SQLAlchemyError as exc:  # 보조 정보라 화면을 막지 않는다(failopen — 로그로 남긴다)
        logger.warning("[NAVER] 발송 대상 미리보기 조회 실패(띠 생략): %s", exc, exc_info=True)
        return empty
    # 뺀 집 수는 **줄이 0집이어도** 실어 보낸다 — 화면이 "짚을 게 없다"와 "취소 확정이라
    # 뺐다"를 구분해 말할 수 있어야 한다.
    excluded = int(getattr(unlinked, "excluded_claims", 0))
    excluded_closed = int(getattr(unlinked, "excluded_closed", 0))
    extra = {"foreign": unsendable["foreign"], "unknown": unsendable["unknown"],
             "coverage_from": unsendable["coverage_from"],
             "unlinked_excluded": excluded,
             "unlinked_excluded_closed": excluded_closed}
    # 띄우는 조건은 **종전 그대로**다(대상이 있거나, 붙일 짝이 있을 때). "못 보내는 건"은
    # 곁들이는 정보라, 그것만으로 띠를 띄우면 네이버와 무관한 날에도 화면이 떠든다 —
    # 매일 뜨는 안내는 읽히지 않고, 읽히지 않는 안내는 없는 것과 같다.
    if not targets:
        if unlinked or excluded or excluded_closed:
            return {**empty, **extra, "show": True, "unlinked": len(unlinked),
                    "unlinked_rows": list(unlinked)}
        # 값은 싣되 띄우지 않는다 — 값이 비면 읽는 쪽이 "센 적 없다"와 "0건"을 못 가른다.
        return {**empty, **extra}

    day_rows = [_row_of(target) for target in targets]
    # `superseded` 도 뺀다 — 재결제 집으로 이미 나간 집이라 오늘 보낼 대상이 아니다.
    # 여기 남기면 "보낼 대상 N집"이 매일 그 집을 세고, 띠 상태가 영영 `partial` 이다.
    rows = [row for row in day_rows if row["state"] not in ("sent", "superseded")]
    eligible = sum(1 for row in rows if row["eligible"])
    sent_times = sorted(row["sent_at"] for row in day_rows if row["sent_at"])
    sent = sum(1 for row in day_rows if row["state"] == "sent")
    superseded = sum(1 for row in day_rows if row["state"] == "superseded")
    if not rows:
        state = "done"
    elif sent or superseded:
        state = "partial"
    else:
        state = "pending"
    last_sent_at = sent_times[-1] if sent_times else ""
    return {"date": on_date, "count": len(rows), "eligible": eligible,
            "blocked": len(rows) - eligible, "rows": rows,
            "day_total": len(day_rows), "sent": sent, "superseded": superseded,
            "failed": sum(1 for row in day_rows if row["state"] == "failed"),
            "last_sent_at": last_sent_at,
            # 머리말은 "오늘"을 말하고 있으니 시:분만 쓴다. 날짜를 붙여 자르는 일을
            # 템플릿에 시키면 두 화면이 각자 자르다 한쪽이 어긋난다.
            "last_sent_time": last_sent_at[11:] if len(last_sent_at) >= 16 else "",
            "state": state, "day_rows": day_rows, "show": True,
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
