"""고객이 연 링크가 살아 있는지 가리고, 안 되면 안내 화면을 준다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import render_template

from foms.core.clock import format_datetime_kst, get_today_kst
from foms.core.db import db_session
from foms.services import order_share as share_service, order_share_history as share_history
from models import Order, OrderShareToken

logger = logging.getLogger("foms.api.share")
_MSG_NOT_FOUND = '링크를 찾을 수 없습니다. 담당자에게 새 링크를 요청해 주세요.'
_MSG_GONE = '만료되었거나 회수된 링크입니다. 담당자에게 새 링크를 요청해 주세요.'
_MSG_UNAVAILABLE = '일시적으로 열람할 수 없습니다. 잠시 후 다시 시도해 주세요.'


def _error_page(message: str, status: int) -> tuple[str, int]:
    """고객용 오류 페이지(wam_error 재사용) 렌더.

    Args:
        message: 고객에게 보여줄 안내 문구(내부 사유 노출 금지).
        status: HTTP 상태코드(404/410/503).

    Returns:
        (렌더된 본문, 상태코드) 튜플.
    """
    return render_template('channel/wam_error.html', message=message), status


def _resolve_share_target(
    token: str,
) -> tuple[Optional[OrderShareToken], Optional[Order], Optional[tuple[str, int]]]:
    """공유 토큰 검증 체인 **단일 정본** — 해시 → 회수 → 만료 → 주문 활성.

    열람 페이지(:func:`view_shared_order`)와 ZIP 일괄 저장
    (:func:`download_shared_drawings_zip`)이 같은 체인을 쓰게 하려고 뽑아냈다.
    체인이 두 벌이면 한쪽만 고쳐 회수된 링크가 파일을 계속 내주는 구멍이 난다.

    Args:
        token: URL 경로의 토큰 원문.

    Returns:
        성공이면 ``(row, order, None)``. 실패면 ``(None, None, (본문, 상태코드))`` —
        호출자는 그 튜플을 그대로 반환하면 된다(404 없음/410 회수·만료).
    """
    row, code = share_service.verify_token(db_session, token)
    if code == share_service.VERIFY_NOT_FOUND:
        return None, None, _error_page(_MSG_NOT_FOUND, 404)
    if code in (share_service.VERIFY_REVOKED, share_service.VERIFY_EXPIRED):
        return None, None, _error_page(_MSG_GONE, 410)

    order = (
        db_session.query(Order)
        .filter(Order.id == row.order_id, Order.active_filter())
        .one_or_none()
    )
    if order is None:
        return None, None, _error_page(_MSG_NOT_FOUND, 404)
    return row, order, None


def _release_db_before_storage(row: OrderShareToken, order: Order) -> tuple[int, int, Any]:
    """R2 를 부르기 전에 필요한 값을 꺼내고 트랜잭션을 끝내 DB 연결을 풀에 돌려준다.

    공유 내려받기는 R2 에서 원본을 수십 MB 씩 읽는다. 트랜잭션을 연 채 읽으면 그 몇 초~수십 초
    동안 web 의 DB 연결 하나가 놀면서 묶인다(설계서 2026-12-21 3.1). 꺼낸 값은 평범한 값이라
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


def _is_kakao_inapp(user_agent: Optional[str]) -> bool:
    """카카오톡 인앱 브라우저인지 — 저장 실패 시 "다른 브라우저" 안내를 켜는 기준.

    판정은 서버에서 한다(클라 분기는 스크립트가 죽으면 통째로 사라진다).

    Args:
        user_agent: 요청 User-Agent 원문(없을 수 있다).

    Returns:
        UA 에 ``KAKAOTALK`` 이 있으면 True.
    """
    return 'KAKAOTALK' in (user_agent or '').upper()


def _live_estimate_snapshot(row, order) -> tuple[Optional[dict], str]:
    """계약서 렌더 데이터를 **열람 시점에 다시 만든다**(라이브 반영).

    발급 시점 동결(D6)에서 바뀐 지점이다. 금액·품목을 고친 뒤 새 링크를 다시 보내야
    했던 것이 사용자 결정으로 뒤집혔다 — 같은 링크가 늘 최신 계약 내용을 보여준다.

    **유출 차단은 그대로다.** 라이브 값을 직접 템플릿에 넘기지 않고
    :func:`order_share.build_estimate_snapshot` 화이트리스트를 매번 다시 태운다 —
    타 브랜드 계좌·내부 플래그는 여전히 키 자체가 만들어지지 않는다.

    재구성이 실패하면(항목 과다 등) 발급 시점 스냅샷으로 내려간다. 고객에게 빈 화면을
    주는 것보다 조금 낡은 계약서가 낫다.

    Args:
        row: 공유 토큰 행(발급 시점 스냅샷 보유).
        order: 대상 주문(활성 검증 완료).

    Returns:
        ``(렌더용 dict, 출처)`` 튜플. 출처는 ``live``/``stored`` — 열람 이력 원장
        (SHARE-HIST-00)이 "왜 옛 금액이 떴나"를 답하려면 이 구별이 필요하다.
        라이브 재구성도 저장본도 없으면 dict 자리가 ``None``(호출자가 503).
    """
    stored = row.snapshot if isinstance(row.snapshot, dict) and row.snapshot else None
    try:
        live = share_service.build_estimate_snapshot(order)
    except share_service.SnapshotTooLargeError:
        logger.warning('공유 계약서 라이브 재구성 실패(항목 과다) — 발급본 사용: share_id=%s',
                       row.id)
        return stored, share_history.SOURCE_STORED
    if not isinstance(live, dict) or not live:
        return stored, share_history.SOURCE_STORED
    # 날짜 두 개를 가른다.
    #  * issued_date — 이 내용이 **언제 기준인지**. 주문이 마지막으로 바뀐 날을 쓴다.
    #    오늘 날짜를 박으면 아무것도 안 바뀐 계약서의 날짜가 매일 굴러간다.
    #  * contract_no_date — **계약번호**의 재료. 발급 시점에 고정한다. 여기까지 라이브로
    #    두면 고객이 들고 있는 계약번호가 날마다 달라진다.
    changed = format_datetime_kst(getattr(order, 'structured_updated_at', None),
                                  '%Y-%m-%d')
    live['issued_date'] = changed or get_today_kst().strftime('%Y-%m-%d')
    live['contract_no_date'] = ((stored or {}).get('issued_date')
                                or live['issued_date'])
    return live, share_history.SOURCE_LIVE


def _record_view_history(row, snapshot: dict, source: str) -> None:
    """고객이 지금 본 계약서를 열람 원장에 남긴다 (SHARE-HIST-00).

    라이브 반영으로 바뀐 뒤 "고객이 어제 본 금액"이 어디에도 없다는 공백을 메운다.
    내용이 바뀐 순간에만 새 행이 쌓인다(같은 내용 재열람은 횟수만 증가).

    **적재 실패가 고객 화면을 죽이면 안 된다** — 계약서를 못 보는 것이 이력이 한 건
    비는 것보다 나쁘다. 다만 조용히 넘기지 않고 ``logger.error`` 로 남긴다. 호출 순서도
    중요하다: 이 함수가 먼저 실행돼야 실패 시 rollback 이 ``record_view`` 증가분까지
    되돌리지 않는다(호출자가 이 뒤에 ``record_view`` → ``commit`` 한다).

    Args:
        row: 공유 토큰 행.
        snapshot: 화면에 렌더된 계약서 dict.
        source: ``live`` 또는 ``stored``.
    """
    try:
        share_history.record_snapshot_view(db_session, row, snapshot, source=source)
    except Exception:  # noqa: BLE001 - 증거 적재 실패로 고객 열람을 막지 않는다
        db_session.rollback()
        logger.error('공유 계약서 열람 이력 적재 실패: share_id=%s', row.id, exc_info=True)
