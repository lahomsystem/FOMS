"""고객이 연 링크가 살아 있는지 가리고, 고객이 볼 계약서를 만든다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.share.queries.token import verify_token
from foms.areas.share.schemas.history import SOURCE_LIVE, SOURCE_STORED
from foms.areas.share.schemas.token import VERIFY_EXPIRED, VERIFY_NOT_FOUND, VERIFY_REVOKED, SnapshotTooLargeError
from foms.areas.share.service.history import record_snapshot_view
from foms.areas.share.service.snapshot import build_estimate_snapshot
from foms.core.clock import format_datetime_kst, get_today_kst
from foms.core.db import db_session
from models import Order, OrderShareToken

logger = logging.getLogger("foms.api.share")
MSG_NOT_FOUND = '링크를 찾을 수 없습니다. 담당자에게 새 링크를 요청해 주세요.'
MSG_GONE = '만료되었거나 회수된 링크입니다. 담당자에게 새 링크를 요청해 주세요.'
MSG_UNAVAILABLE = '일시적으로 열람할 수 없습니다. 잠시 후 다시 시도해 주세요.'


def resolve_share_target(
    token: str,
) -> tuple[Optional[OrderShareToken], Optional[Order], Optional[tuple[str, int]]]:
    """링크가 살아 있는지 정해진 차례(열쇠 → 회수 → 만료 → 주문)로 가린다.

    화면과 내려받기가 모두 이 함수를 쓴다. 확인이 두 벌이면 회수한 링크가 한쪽에서 계속 열린다.

    Args:
        token: 주소에 든 링크 열쇠.

    Returns:
        살아 있으면 ``(공유 줄, 주문, None)``, 아니면 ``(None, None, (고객 안내 글, 답 번호))``.
    """
    row, code = verify_token(db_session, token)
    if code == VERIFY_NOT_FOUND:
        return None, None, (MSG_NOT_FOUND, 404)
    if code in (VERIFY_REVOKED, VERIFY_EXPIRED):
        return None, None, (MSG_GONE, 410)

    order = (
        db_session.query(Order)
        .filter(Order.id == row.order_id, Order.active_filter())
        .one_or_none()
    )
    if order is None:
        return None, None, (MSG_NOT_FOUND, 404)
    return row, order, None


def release_db_before_storage(row: OrderShareToken, order: Order) -> tuple[int, int, Any]:
    """R2 를 부르기 전에 필요한 값을 꺼내고 트랜잭션을 끝내 DB 연결을 풀에 돌려준다.

    공유 내려받기는 R2 에서 원본을 수십 MB 씩 읽는다. 트랜잭션을 연 채 읽으면 그 몇 초~수십 초
    동안 web 의 DB 연결 하나가 놀면서 묶인다. 꺼낸 값은 평범한 값이라
    끝낸 뒤에 써도 DB 를 다시 부르지 않는다. 감사 기록은 ``record_file_access`` 가 따로 커밋한다.

    Args:
        row: 검증을 마친 공유 토큰 행.
        order: 그 주문.

    Returns:
        ``(공유 id, 주문 id, 고객 이름)``.
    """
    values = (row.id, order.id, order.customer_name)
    # 읽기만 했으니 commit 과 rollback 의 결과는 같다. 요청 앞단이 남긴 변경을 버리지 않도록 commit.
    db_session.commit()
    return values


def is_kakao_inapp(user_agent: Optional[str]) -> bool:
    """카카오톡 인앱 브라우저인지 — 저장 실패 시 "다른 브라우저" 안내를 켜는 기준.

    판정은 서버에서 한다(클라 분기는 스크립트가 죽으면 통째로 사라진다).

    Args:
        user_agent: 요청 User-Agent 원문(없을 수 있다).

    Returns:
        UA 에 ``KAKAOTALK`` 이 있으면 True.
    """
    return 'KAKAOTALK' in (user_agent or '').upper()


def live_estimate_snapshot(row: OrderShareToken, order: Order) -> tuple[Optional[dict], str]:
    """고객이 열 때마다 지금 주문으로 계약서를 다시 만든다.

    같은 링크가 늘 최신 금액을 보여준다. 고객에게 줄 칸만 고르는 :func:`build_estimate_snapshot` 을
    매번 다시 거치므로 다른 브랜드의 계좌 같은 값은 담기지 않는다. 다시 만들지 못하면 링크를 만들 때
    담아 둔 계약서를 준다.

    Args:
        row: 공유 줄.
        order: 살아 있는 것을 확인한 주문.

    Returns:
        ``(계약서, 어디서 온 것인지)``. 둘 다 없으면 계약서 자리가 ``None`` 이다.
    """
    stored = row.snapshot if isinstance(row.snapshot, dict) and row.snapshot else None
    try:
        live = build_estimate_snapshot(order)
    except SnapshotTooLargeError:
        logger.warning('공유 계약서 라이브 재구성 실패(항목 과다) — 발급본 사용: share_id=%s',
                       row.id)
        return stored, SOURCE_STORED
    if not isinstance(live, dict) or not live:
        return stored, SOURCE_STORED
    # 기준일은 주문이 마지막으로 바뀐 날이다. 오늘을 적으면 그대로인 계약서의 날짜가 날마다 바뀐다.
    # 계약번호에 쓰는 날짜는 링크를 만든 날로 굳혀, 고객이 가진 번호가 달라지지 않게 한다.
    changed = format_datetime_kst(getattr(order, 'structured_updated_at', None),
                                  '%Y-%m-%d')
    live['issued_date'] = changed or get_today_kst().strftime('%Y-%m-%d')
    live['contract_no_date'] = ((stored or {}).get('issued_date')
                                or live['issued_date'])
    return live, SOURCE_LIVE


def record_view_history(row: OrderShareToken, snapshot: dict, source: str) -> None:
    """고객이 지금 본 계약서를 남긴다. 내용이 바뀌었을 때만 새 줄이 생긴다.

    기록에 실패해도 고객 화면은 그대로 보여 준다. 실패하면 되돌리므로 연 횟수를 올리기 전에 부른다.

    Args:
        row: 공유 줄.
        snapshot: 화면에 그린 계약서.
        source: ``live`` 또는 ``stored``.
    """
    try:
        record_snapshot_view(db_session, row, snapshot, source=source)
    except Exception:
        db_session.rollback()
        logger.exception('공유 계약서 열람 이력 적재 실패: share_id=%s', row.id)
