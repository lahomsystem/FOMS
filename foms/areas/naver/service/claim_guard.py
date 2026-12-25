"""보내기 전에 막아야 할 경우를 가리고 처리 상태를 연결 줄에 적는다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_phase import blocks_irreversible, extract_claim
from foms.areas.naver.service.claim_state import cancel_locks_household_state, is_partial_canceled
from foms.areas.naver.service.link_state import FulfillmentError, _state, _write_state
from models import ExternalOrderLink

logger = logging.getLogger(__name__)


def _claim_guard(session: Session, links: list[ExternalOrderLink], *,
                 action: str, stamp: datetime,
                 scope: Optional[list[ExternalOrderLink]] = None) -> None:
    """진행 중인 클레임이 걸린 상품주문에는 네이버를 부르지 않는다.

    화면은 클레임 집을 잠그지만(집 단위), 화면만 믿으면 링크 id 를 아는 요청이 그대로
    통과한다. 발송처리는 구매자에게 "배송 시작"으로 보이고 되돌릴 수 없다 — 마지막 문을
    서버가 닫는다. 판정 기준은 화면과 같은 :func:`mapping.extract_claim` 이다.

    판정은 :func:`mapping.blocks_irreversible` 이다. 예전에는 ``claim["blocking"]`` 을 봤는데
    그 집합에 ``EXCHANGE_*`` 가 없어서 **교환이 도는 집에 불가역 반품 접수가 그대로
    나갔다** — 바로 아래 :func:`request_return` 이 주석으로 막는다고 적어 둔 경우다
    (R-4, 2026-08-28). ``blocking`` 은 "주문을 만들면 안 되는가"라 축이 다르다.

    **거절 사유를 상태에 남긴다.** web 은 enqueue 만 하고 즉시 "요청했습니다"로 답하므로,
    워커가 조용히 거절하면 사람은 보냈다고 믿는다 — 실패 띠가 유일한 통로다.

    **스코프(2026-09-02, NVCLAIM-ORDER-01 T4).** 기본은 예전 그대로 **집 단위**다
    (``scope=None`` → ``links`` 전부를 보고 전부에 사유를 찍는다). ``scope`` 를 주면 그
    목록만 보고 그 목록에만 사유를 찍는다 — 반품 접수가 그렇게 쓴다. 축이 다르기 때문이다:
    발주확인·발송처리·취소는 집을 통째로 닫는 조작이라 형제 한 건의 클레임이 집 전체를 막는
    것이 맞지만, 반품 접수는 **행 단위로 보낼 것을 고르는** 조작이라(``is_return_pending``)
    이미 반품이 끝난 형제가 남은 본품을 영영 잠그면 안 된다(RC3, 황민철 집 사고).

    **덤으로 고쳐지는 것: 무고한 형제의 빨간 띠.** 예전에는 거절할 때 집 **전부**에
    ``_mark_failures`` 를 찍어, 아무 잘못 없는 형제까지 화면에서 빨갛게 떴다. 라인 스코프
    에서는 실제로 막힌 라인에만 찍힌다 — **되돌리지 말 것**(집 단위 호출은 지금도 예전
    동작 그대로다).

    Args:
        session: DB 세션.
        links: 한 집의 링크들(스코프를 안 주면 이 목록이 곧 판정 대상이다).
        action: ``confirm`` / ``dispatch`` / ``cancel`` / ``return``
            (화면 재시도가 이 값을 본다).
        stamp: 기록 시각.
        scope: 판정·기록 대상을 좁힐 목록(기본 None = 집 전체).

    Raises:
        FulfillmentError: 클레임이 걸린 상품주문이 대상 안에 있을 때.
    """

    targets = links if scope is None else scope
    for row in targets:
        claim = extract_claim(row.raw_snapshot or {})
        if not blocks_irreversible(claim):
            continue
        reason = (f"취소·반품·교환이 걸린 주문입니다({claim.get('label') or '클레임'}) — "
                  "판매자센터에서 처리하세요.")
        _mark_failures({str(r.external_id): r for r in targets},
                       {str(r.external_id): reason for r in targets},
                       action=action, stamp=stamp)
        session.flush()
        raise FulfillmentError(reason)


#: 수집이 성공한 상태. 이 밖의 링크는 원본이 불완전할 수 있어 네이버로 보내지 않는다.
HEALTHY_SYNC_STATUSES = ("COLLECTED", "LINKED")


def _broken_collection_guard(session: Session, links: list[ExternalOrderLink], *,
                             action: str, stamp: datetime) -> None:
    """수집이 실패·보류된 상품주문이 섞인 집은 네이버를 부르지 않는다.

    화면(:func:`foms.web.admin.naver_ingest._place_groups`)이 ``FAILED``·``PENDING_REVIEW``
    를 목록에서 빼지만 **그건 화면일 뿐**이다. ``_links_of_group`` 은 상태를 안 보고,
    이력 탭의 '워크벤치' 링크는 ``PENDING_REVIEW`` 링크를 그대로 열어 준다 —
    그 집에서 발주확인 버튼이 열린다(2026-08-23 리뷰 H-B). 마지막 문은 서버가 닫는다.

    발주확인은 되돌릴 수 없다. 원본이 깨진 건을 네이버에 확정으로 보내면, 잘못 매핑된
    주문이 그대로 확정된다.

    Args:
        session: DB 세션.
        links: 한 집의 링크들.
        action: 화면 재시도가 보는 값(``confirm``).
        stamp: 기록 시각.

    Raises:
        FulfillmentError: 수집이 성공하지 않은 상품주문이 하나라도 있을 때.
    """
    broken = [row for row in links
              if (row.sync_status or "") not in HEALTHY_SYNC_STATUSES]
    if not broken:
        return
    reason = ("수집이 완료되지 않은 상품주문이 있는 건입니다"
              f"({', '.join(sorted({str(r.sync_status) for r in broken}))}) — "
              "수집을 먼저 정상화하세요.")
    _mark_failures({str(r.external_id): r for r in links},
                   {str(r.external_id): reason for r in links},
                   action=action, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _cancel_guard(session: Session, links: list[ExternalOrderLink], *,
                  action: str, stamp: datetime) -> list[ExternalOrderLink]:
    """집 안에 **우리가 취소한** 상품주문이 있을 때 발주확인·발송처리를 어떻게 다룰지 정한다.

    :func:`_claim_guard` 로는 못 막는다 — 그건 ``raw_snapshot`` 의 네이버 클레임을 읽는데,
    우리가 방금 낸 취소는 **다음 수집 스윕 전까지 스냅샷에 없다**. 그 사이 발송처리를 누르면
    취소한 상품주문에 되돌릴 수 없는 호출이 나간다(2026-08-23 리뷰 [치명]).

    **집 전체를 막는 경우는 둘이다**(결정 5, 2026-09-11 — 예전 "한 건이라도 취소됐으면 집
    전체" 규칙을 표식 기반으로 완화했다):

    * 집 단위 취소 표식 — ``canceled_at`` 이 있고 ``cancel_scope`` 가 ``partial`` 이 아닌 행
      (키 없는 옛 표식 포함, :func:`cancel_locks_household_state`)이 하나라도 있다.
    * 취소가 **실패한 채 남은** 행(``last_error`` 가 있고 ``last_error_action == "cancel"``)이
      있다 — 남은 건을 발송할 상황이 아니라 취소를 다시 보낼 상황이다.

    그 밖이면 막지 않고 **일부 선택 취소**로 취소된 행(:func:`is_partial_canceled`)을 돌려준다.
    호출자는 그 행만 대상에서 뺀다 — 부분 취소 뒤 남은 상품주문은 발주확인·발송이 열린다.

    Args:
        session: DB 세션.
        links: 한 집의 링크들.
        action: ``confirm`` / ``dispatch`` (화면 재시도가 이 값을 본다).
        stamp: 기록 시각.

    Returns:
        발주확인·발송 대상에서 **빼야 할** 부분 취소 행 목록(집이 잠기지 않았을 때).

    Raises:
        FulfillmentError: 집 단위 취소 표식 또는 취소 실패 잔존이 있을 때.
    """
    locked = [row for row in links if cancel_locks_household_state(_state(row))]
    failed = [row for row in links
              if str(_state(row).get("last_error") or "").strip()
              and _state(row).get("last_error_action") == "cancel"]
    if not locked and not failed:
        return [row for row in links if is_partial_canceled(row)]
    if locked:
        canceled = [row for row in links if _state(row).get("canceled_at")]
        reason = ("취소한 주문입니다 — 발주확인·발송처리를 보내지 않습니다"
                  f"(취소된 상품주문 {len(canceled)}건).")
    else:
        reason = (f"취소가 실패한 상품주문이 있습니다({len(failed)}건) — 발주확인·발송처리를 "
                  "보내지 않습니다. 취소를 먼저 끝내세요.")
    # 취소 실패 기록(`last_error_action == "cancel"`)은 **덮지 않는다** — 덮으면 다음 클릭에서
    # 이 가드의 근거가 사라져, 취소하려던 행에 발송이 그대로 나간다(불가역).
    targets = [row for row in links if row not in failed]
    _mark_failures({str(row.external_id): row for row in targets},
                   {str(row.external_id): reason for row in targets},
                   action=action, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _split_result(payload: Any, ids: list[str]) -> tuple[list[str], dict[str, str]]:
    """네이버 200 응답을 **건별 성공/실패**로 가른다.

    커머스API 는 HTTP 200 을 주면서 body 안에 건별 실패를 담는다
    (``failProductOrderInfos``). 그걸 안 보면 실패한 상품주문에도 성공 도장이 찍히고,
    멱등 규칙 때문에 **다시는 보내지지 않는다** — 조용한 미발송이 된다.

    모르는 모양의 응답(성공 목록 키도 실패 목록 키도 없는 body)은 예전처럼 전부 성공으로
    본다. 판단 근거가 없는데 실패로 몰면 이미 나간 호출을 사람이 다시 보내게 된다.

    Args:
        payload: 클라이언트가 돌려준 응답 payload.
        ids: 이번 호출로 보낸 상품주문번호 목록.

    Returns:
        ``(성공한 id 목록, {실패한 id: 사유})``.
    """
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        data = payload if isinstance(payload, dict) else {}

    failures: dict[str, str] = {}
    #: 상품주문번호가 없어 어느 건인지 모르는 실패 항목의 사유. 버리면 "실패 목록이 없다"가
    #: 되어 전부 성공 도장이 찍히고, 멱등 규칙 때문에 영영 재발송되지 않는다.
    unattributed: list[str] = []
    for row in (data.get("failProductOrderInfos") or []):
        if not isinstance(row, dict):
            continue
        reason = str(row.get("message") or row.get("failMessage")
                     or row.get("reason") or "네이버가 실패로 처리했습니다.")[:500]
        pid = str(row.get("productOrderId") or "").strip()
        if not pid:
            unattributed.append(reason)
            continue
        failures[pid] = reason

    raw_success = data.get("successProductOrderIds")
    if raw_success is None:
        infos = data.get("successProductOrderInfos")
        if isinstance(infos, list):
            raw_success = [row.get("productOrderId") for row in infos if isinstance(row, dict)]
    if isinstance(raw_success, list):
        reported_ok = {str(x) for x in raw_success if x}
        for pid in ids:
            # 성공 목록에도 실패 목록에도 없는 건 = 네이버가 처리했다고 말하지 않은 건.
            if pid not in reported_ok and pid not in failures:
                # 무기명 실패 사유가 함께 왔으면 그걸 붙인다 — 네이버가 준 진단을 버리면
                # 사람이 무엇을 고쳐야 하는지 알 수 없다.
                extra = ("; ".join(unattributed))[:400]
                failures[pid] = ("네이버가 성공 목록에 넣지 않았습니다."
                                 + (f" 사유: {extra}" if extra else ""))
    elif unattributed:
        # 실패는 왔는데 어느 건인지 모르고 성공 목록도 없다 — 누가 됐는지 알 수 없으므로
        # 아무에게도 성공 도장을 찍지 않는다(사람이 사유를 보고 다시 보낸다).
        # 무엇이 처리됐는지 알 수 없다. 성공 도장을 찍으면 진짜 안 나간 건이 영영 묻히고,
        # 안 찍으면 재시도가 이미 나간 건을 다시 부를 수 있다. 되돌릴 수 없는 쪽(미발송)을
        # 피하는 대신, 재시도 전에 판매자센터를 확인하라고 사유에 적는다.
        detail = "; ".join(unattributed)[:400]
        for pid in ids:
            if pid not in failures:
                failures[pid] = (f"네이버가 실패를 알렸으나 상품주문번호가 없습니다: {detail} "
                                 "— 다시 보내기 전에 판매자센터에서 처리 상태를 확인하세요.")
    elif not failures:
        # **모양 미상**(성공 목록 키도 실패 목록 키도 없는 body). 단건 API 는 200 이 곧
        # 성공이라 이 경로가 정상 동작이지만, 배치 API 의 응답 스키마가 바뀌면 같은
        # 경로로 **조용한 미처리**가 된다 — 전건 성공 도장이 찍히고 멱등 규칙 때문에
        # 다시는 안 나간다. 판정은 바꾸지 않고(근거 없이 실패로 몰면 이미 나간 호출을
        # 사람이 다시 보낸다) **관측만 남긴다**: 여러 건을 한 번에 보낸 호출이 모양 미상
        # 응답을 받으면 그건 스키마가 바뀌었다는 신호다(감사 F13).
        if len(ids) > 1:
            logger.warning("[NAVER] 응답 모양 미상 — 성공/실패 목록이 없어 %d건을 전건 "
                           "성공으로 처리했다. 응답 키: %s", len(ids),
                           sorted(data.keys())[:20])
        return list(ids), {}

    return [pid for pid in ids if pid not in failures], failures


def _mark_failures(rows: dict[str, ExternalOrderLink], failures: dict[str, str],
                   *, action: str, stamp: datetime) -> None:
    """실패한 상품주문에 사유를 남긴다 — **어느 작업**이 실패했는지 함께.

    화면의 '실패한 집만 다시 시도' 가 이 값을 보고 같은 작업으로 재시도한다. 없으면
    발송처리 실패를 발주확인으로 재시도하게 되고, 그건 멱등 규칙에 걸려 조용히 넘어간 뒤
    실패 띠만 영원히 남는다.
    """
    for pid, reason in failures.items():
        row = rows.get(pid)
        if row is None:
            continue
        _write_state(row, {"last_error": reason, "last_error_at": stamp.isoformat(),
                           "last_error_action": action})
