"""발송 처리를 보낸다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import _cancel_guard, _claim_guard, _mark_failures, _split_result
from foms.areas.naver.service.claim_reasons import CLOSE_NOW_RELATIONS, DIRECT_DELIVERY
from foms.areas.naver.service.claim_state import claim_blocked_rows, is_partial_canceled
from foms.areas.naver.service.household import _links_of_group, dispatch_call_order, is_dispatch_pending
from foms.areas.naver.service.link_state import (
    FulfillmentError,
    _dispatch_timestamp,
    _naver_dispatched_at,
    _naver_dispatched_text,
    _state,
    _write_state,
)
from foms.services.datetime_kst import now_utc_naive

logger = logging.getLogger(__name__)


def dispatch_order(session: Session, client: Any, *, link_id: int,
                   delivery_method: str = DIRECT_DELIVERY,
                   actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """한 집을 발송처리한다 (WORKER 실행).

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id.
        delivery_method: 배송방법 코드(기본 자사 직접 전달).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"dispatched": [...], "skipped": [...], "claim_skipped": [...]}``.
        ``skipped`` 에는 우리 표식으로 이미 나간 건과 **네이버 원본이 이미 발송을 말하는
        건**(:func:`_naver_dispatched_at`)이 함께 들어간다 — 둘 다 네이버로 호출이 나가지
        않은 건이다. **모양은 종전 그대로 ``list[str]`` 이다**(이 모듈의 다른 함수·워커·
        기존 테스트가 그 모양을 읽는다). ``claim_skipped`` 는 2026-09-14 에 더한 키로,
        그중 **구매자 클레임 때문에** 뺀 상품주문 id 만 따로 담는다 — 화면이 "몇 건을 빼고
        보냈나"를 말하는 근거다.
        지금은 **테스트 전용 관측 키**다 — ``foms/`` 안에 읽는 곳이 아직 없다(화면은
        벌크 띠의 ``claim_excluded`` 로 같은 사실을 읽는다). 값의 뜻이 계약이므로
        소비처가 없다고 지우지 않는다.

    Raises:
        FulfillmentError: 링크가 없거나 (:data:`CLOSE_NOW_RELATIONS` 밖의 집인데 —
            신규·재결제) 발주확인 전이거나 네이버 호출이 실패했을 때. **보낼 것이
            네이버 기록 때문에 하나도 남지 않은 집**도 여기로 온다(아래 참조).
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    # 일부 선택 취소로 취소된 행은 대상이 아니다(결정 5) — 클레임 가드도 남은 행만 본다.
    partial = [row for row in links if is_partial_canceled(row)]
    # 구매자가 네이버에서 직접 낸 클레임이 걸린 행도 대상이 아니다(2026-09-14).
    # 2026-09-11 은 **우리가 취소한 행**에만 라인 스코프를 열어 뒀다 — 그 비대칭을 없앤다.
    # 판매자센터는 남은 상품주문 발송을 허용하는데 우리 화면에서만 집이 통째로 잠겼다(#5245).
    claimed = claim_blocked_rows(links)
    rest = [row for row in links if row not in partial and row not in claimed]
    # **보낼 수 있는 행이 하나도 없으면 클레임 행을 그대로 가드에 넘긴다.** 집 전부가
    # 클레임이면 오늘과 **같은 문구·같은 실패 표식**으로 거절된다(음성 대조군 불변).
    # 둘 다 비면(집 전부가 우리 부분 취소) 가드가 아무 일도 하지 않는다 — 옛 조용한
    # skip 을 유지한다. 집 전부를 넘기면 다음 수집이 그 행에 CANCEL_DONE 을 채우는 순간
    # 전 행에 실패 표식이 찍혀 워크벤치에 거짓 빨간 띠가 뜬다.
    _claim_guard(session, links, action="dispatch", stamp=stamp,
                 scope=rest or claimed)
    excluded = _cancel_guard(session, links, action="dispatch", stamp=stamp)
    # 관계 판정은 **집 단위**다(화면 배지와 같은 규칙). 붙이기가 집 전체를 함께 붙이지만
    # 백필 전 데이터는 형제 일부만 값이 있어, 한 건만 보면 화면과 서버가 갈린다.
    # **all** 이다: attach 이후 수집된 형제는 server_default 'NEW' 로 들어와 관계가 섞인다.
    # any 로 두면 그 NEW 형제까지 발주확인 없이 발송된다(2026-08-23 리뷰 F7).
    close_now = bool(links) and all(
        (row.relation or "").upper() in CLOSE_NOW_RELATIONS for row in links)
    # 신규·재결제 집은 발주확인이 먼저다 — 실제 출고 전 발송처리는 구매자에게 "배송 시작"
    # 으로 보이고 구매확정·정산 시계를 먼저 돌린다. 재결제는 원 주문의 물건이 **나중에 한 번
    # 나가므로** 여기 해당한다(D1 개정 2026-08-24). 추가결제만 물건이 따로 나가지 않아
    # 확인 뒤 바로 닫는다 — 네이버도 발송처리에서 발주확인을 함께 처리한다.
    # 부분 취소된 행은 발주확인이 영영 안 되므로 여기서도 뺀다 — 안 빼면 그 집은 발송을
    # 영원히 못 연다(결정 5).
    not_confirmed = [] if close_now else [
        row for row in links
        if row not in excluded
        and row not in claimed          # 클레임 행은 발주확인이 영영 안 된다(부분 취소 행과 같은 이유)
        and not (_state(row).get("place_confirmed_at")
                 or (row.place_order_status or "").upper() == "OK")]
    if not_confirmed:
        # 거절도 화면에 닿아야 한다 — web 은 enqueue 만 하고 이미 "요청했습니다"로 답했다.
        # 사유는 **막힌 건에만** 찍는다. 집 전체에 찍으면 이미 발주확인이 끝난 형제까지
        # 실패 목록에 집혀(_failure_rows) 멀쩡한 건이 빨갛게 뜬다.
        reason = "발주확인이 먼저입니다(발주확인 전 상품주문이 있습니다)."
        _mark_failures({str(row.external_id): row for row in not_confirmed},
                       {str(row.external_id): reason for row in not_confirmed},
                       action="dispatch", stamp=stamp)
        session.flush()
        raise FulfillmentError(reason)

    # 멱등 신호 두 벌(2026-08-26 T5). ①은 우리가 눌러서 나간 발송, ②는 판매자센터에서
    # 사람이 직접 보낸 발송이다. ②는 우리 쪽에 흔적이 없어 지금까지 그대로 두 번째 호출이
    # 나갔다 — 구매자에게 '배송 시작'이 다시 뜨고 되돌릴 수 없다.
    ours_done = [row for row in links if _state(row).get("dispatched_at")]
    naver_done = [row for row in links
                  if row not in ours_done and _naver_dispatched_at(row)]
    # 보낼 대상은 **술어 한 벌**로 고른다(:func:`is_dispatch_pending`) — 화면 모달이
    # 재진술하는 건수가 같은 함수에서 나온다. 위 두 목록은 사유 문장을 만들기 위해
    # (우리 표식 / 네이버 기록) 갈라 둔 것이고, 대상 선별은 여기 한 줄이 전부다.
    #
    # 그 목록을 **본품 먼저**로 세운다(:func:`dispatch_call_order`, #1321) — 아래
    # ``payload`` 가 이 순서 그대로 나간다. 대상을 고르는 축(술어)과 보내는 순서 축은
    # 서로 독립이라, 두 수정이 같은 줄에서 만나도 합쳐지는 것이 정상이다.
    todo = dispatch_call_order([row for row in links
                               if is_dispatch_pending(row)
                               and row not in excluded
                               and row not in claimed])
    if not todo:
        if naver_done:
            # **조용히 성공으로 돌려주지 않는다.** web 은 enqueue 만 하고 이미
            # "요청했습니다"로 답했다 — 아무 표식도 안 바뀌면 화면은 그대로고, 사람에게는
            # "눌렀는데 아무 일도 안 났다"로 보여 한 번 더 누른다(불가역 경로에서 재클릭은
            # 그 자체가 사고 경로다). 우리 표식으로 끝난 집은 화면이 이미 '발송처리 완료'
            # 라고 말하므로 조용해도 되지만, 이 집은 화면에 아무 말이 없다.
            # 사유는 **막힌 건에만** 찍는다(위 not_confirmed 와 같은 규율) — 집 전체에
            # 찍으면 우리가 정상 발송한 형제까지 실패 목록에서 빨갛게 뜬다.
            # 시각은 **그 상품주문 것**을 적는다. 대표 하나의 시각을 형제에게 돌려 쓰면
            # 화면이 그 건에 대해 없는 사실을 말하게 된다(발송은 건별로 찍힌다).
            reasons = {
                str(row.external_id):
                    ("네이버에 이미 발송 기록이 있습니다"
                     f"({_naver_dispatched_text(_naver_dispatched_at(row))}) — "
                     "발송처리를 보내지 않았습니다. 판매자센터에서 확인하세요.")
                for row in naver_done
            }
            reason = reasons[str(naver_done[0].external_id)]
            _mark_failures({str(row.external_id): row for row in naver_done},
                           reasons, action="dispatch", stamp=stamp)
            session.flush()
            logger.warning("[NAVER] 발송처리 생략 link=%s 네이버 기록=%d건",
                           link_id, len(naver_done))
            raise FulfillmentError(reason)
        return {"dispatched": [], "skipped": [row.external_id for row in links],
                "claim_skipped": [str(row.external_id) for row in claimed]}
    if naver_done:
        # 일부만 걸린 집은 남은 건을 그대로 보낸다 — 실패가 아니라 **뺀 것**이다.
        # 여기서 실패 사유를 찍으면 정상 처리된 집에 빨간 띠가 남는다.
        logger.info("[NAVER] 발송처리에서 네이버 기록분 제외 link=%s 제외=%d건 발송=%d건",
                    link_id, len(naver_done), len(todo))

    ids = [str(row.external_id) for row in todo]
    # 마지막 문(2026-09-14). 발송처리는 불가역이다 — 구매자에게 '배송 시작'으로 보이고
    # 정산 시계를 돌린다. `todo` 계산이 나중에 바뀌어도 클레임 행 id 가 네이버 payload 에
    # 실리지 않도록, 호출 **바로 앞**에서 한 겹 더 센다. 이 줄이 이 작업의 안전 전부다.
    claimed_ids = {str(row.external_id) for row in claimed}
    leaked = [pid for pid in ids if pid in claimed_ids]
    if leaked:
        raise FulfillmentError(
            f"클레임이 걸린 상품주문이 발송 대상에 섞였습니다({', '.join(leaked)}) — "
            "보내지 않았습니다.")
    by_id = {str(row.external_id): row for row in todo}
    payload = [{"productOrderId": pid,
                "deliveryMethod": delivery_method,
                "dispatchDate": _dispatch_timestamp(stamp)}
               for pid in ids]
    try:
        response = client.dispatch_product_orders(payload)
    except Exception as exc:  # noqa: BLE001
        _mark_failures(by_id, {pid: str(exc)[:500] for pid in ids},
                       action="dispatch", stamp=stamp)
        session.flush()
        logger.warning("[NAVER] 발송처리 실패 link=%s: %s", link_id, exc)
        raise FulfillmentError(f"발송처리에 실패했습니다: {exc}") from exc

    ok_ids, failures = _split_result(response, ids)
    _mark_failures(by_id, failures, action="dispatch", stamp=stamp)
    for pid in ok_ids:
        _write_state(by_id[pid], {"dispatched_at": stamp.isoformat(),
                                  "dispatched_by": actor_user_id,
                                  "delivery_method": delivery_method,
                                  "last_error": "", "last_error_at": "",
                                  "last_error_action": ""})
    session.flush()
    if failures:
        logger.warning("[NAVER] 발송처리 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail = "; ".join(f"{pid}: {reason}" for pid, reason in failures.items())
        raise FulfillmentError(f"발송처리 일부가 실패했습니다: {detail}")
    logger.info("[NAVER] 발송처리 완료 link=%s 건수=%d", link_id, len(ok_ids))
    return {"dispatched": ok_ids,
            "skipped": [row.external_id for row in links if row not in todo],
            # 화면이 "몇 건을 빼고 보냈나"를 말할 수 있게 클레임 제외분을 따로 싣는다.
            "claim_skipped": [str(row.external_id) for row in claimed]}


def record_task_failure(session: Session, *, link_id: int, action: str, reason: str,
                        now: Optional[datetime] = None) -> None:
    """워커가 서비스 **바깥에서** 죽었을 때 사유를 남긴다(클라이언트 생성 실패·인증 만료 등).

    web 은 enqueue 뒤 즉시 "요청했습니다"로 답한다. 서비스가 남기는 실패 사유가 유일한
    통지 경로인데, `FulfillmentError` 가 아닌 예외는 워커가 rollback 해서 아무 흔적이
    없었다 — 특히 취소는 재시도 버튼도 없다(2026-08-23 리뷰). 실패해도 조용하지 않게 한다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        link_id: 기준 링크 id.
        action: ``confirm`` / ``dispatch`` / ``cancel``.
        reason: 사람에게 그대로 보여줄 사유 문장.
        now: 시각 주입(테스트).
    """
    stamp = now or now_utc_naive()
    try:
        links = _links_of_group(session, link_id)
    except FulfillmentError:
        # 이 함수 자체가 **마지막 통지 경로**다. 여기서 조용히 돌아서면 워커가 죽은
        # 사실이 어디에도 안 남는다 — 화면은 "요청했습니다"로 멈춰 있고, 취소는
        # 재시도 버튼도 없다. 사유를 못 남기더라도 **못 남겼다는 것은 남긴다**.
        logger.warning("[NAVER] 실패 사유 기록 실패(집을 못 찾음) link=%s action=%s 사유=%s",
                       link_id, action, str(reason)[:200], exc_info=True)
        return
    _mark_failures({str(row.external_id): row for row in links},
                   {str(row.external_id): str(reason)[:500] for row in links},
                   action=action, stamp=stamp)
