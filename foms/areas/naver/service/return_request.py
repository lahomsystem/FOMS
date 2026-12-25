"""반품 요청을 보낸다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.cancel import _EXCHANGE_REFUSAL_TEXT, _claim_plan_or_refuse, _plan_rows, _refuse_rows
from foms.areas.naver.service.claim_guard import _claim_guard, _mark_failures, _split_result
from foms.areas.naver.service.claim_phase import extract_claim, extract_claim_holdback
from foms.areas.naver.service.claim_reasons import (
    CANCEL_SCOPE_HOUSEHOLD,
    CANCEL_SCOPE_PARTIAL,
    RETURN_COLLECT_METHOD,
    RETURN_REASONS,
)
from foms.areas.naver.service.claim_state import (
    PURCHASE_DECIDED_BLOCK_TEXT,
    _mark_return_failures,
    _return_state,
    _write_return_state,
    addon_return_gap,
    is_purchase_decided,
    is_return_pending,
    return_sendable,
)
from foms.areas.naver.service.detail import extract_external_id
from foms.areas.naver.service.household import _links_of_group, claim_call_order, household_exchange_in_flight
from foms.areas.naver.service.link_state import FulfillmentError, _naver_dispatched_at, _state
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")

#: 반품 **승인**을 걸 수 있는 클레임 상태. 이 밖이면 부르지 않는다.
#:
#: 접수 직후에는 네이버 쪽 상태가 아직 안 넘어와 있을 수 있다. 그때 승인을 부르면
#: 400 이 나는데, 불가역 경로에서 400 을 받아 보고 배우지 않는다 — 상태를 먼저 읽고 건다.
#: 수거중·수거완료가 함께 있는 이유: 실물이 없는 우리 반품은 접수 직후 네이버가
#: `collectCompletedDate` 를 `returnCompletedDate` 와 같은 시각으로 찍고 지나간다
#: (운영 25건 전수 관측). 그 순간을 통과하는 건을 상태만 보고 막으면 안 된다.
#: 그중 **문서가 규정한** 상태. 반품 승인 endpoint 와 상태 흐름도가 승인 출발점으로
#: 적는 값이다(거부 축 :data:`RETURN_REJECTABLE_STATUSES` 와 같은 출처).
RETURN_APPROVABLE_STATUSES_DOCUMENTED = ("RETURN_REQUEST", "RETURN_REQUESTED")

#: 그중 **관측으로만** 근거가 있는 상태(감사 F8). 실물이 없는 우리 반품은 접수 직후
#: 네이버가 ``collectCompletedDate`` 를 ``returnCompletedDate`` 와 같은 시각으로 찍고
#: 지나가서(운영 25건 전수 관측) 이 두 상태를 통과하는 건이 실재한다. **문서에는 없다.**
#:
#: 두 축을 가른 이유는 F6(취소 사유 게이트)에서 산 것과 같다: 관측값과 규정값을 한
#: 상수에 섞으면 **어느 값이 왜 거기 있는지**가 사라지고, 다음 사람이 관측값을 규정처럼
#: 넓힌다. 여는 쪽 확장이라 위험 방향이 나쁘다. 지금은 **좁히지 않는다** — 좁히면 그
#: 순간을 지나는 실사용 건의 승인이 막힌다. 대신 관측 축으로 승인할 때마다 로그를 남겨
#: 실측을 쌓는다(:func:`_approve_returns`).
RETURN_APPROVABLE_STATUSES_OBSERVED = ("COLLECTING", "COLLECT_DONE")

RETURN_APPROVABLE_STATUSES = (RETURN_APPROVABLE_STATUSES_DOCUMENTED
                              + RETURN_APPROVABLE_STATUSES_OBSERVED)


def _approve_returns(client: Any, by_id: dict[str, ExternalOrderLink],
                     pids: list[str], *, stamp: datetime,
                     actor_user_id: Optional[int], link_id: int) -> list[str]:
    """접수 성공분을 **승인**한다 — 환불 확정 (T8-S2).

    건마다 **상세를 다시 읽고** 두 가지를 본 뒤에만 부른다:

    * **보류(`holdbackStatus`)가 걸려 있으면 승인하지 않는다.** 네이버는 보류가 걸린 건의
      승인을 막고, 우리는 **보류를 풀지 않는다** — 반품안심케어 건은 보류해제 자체가
      금지이고(공식), 해제가 반품비를 0원으로 초기화하는 갈래도 있다. 사람이
      판매자센터에서 판단할 일이다. (운영 25건 전수에 보류는 0건이고 사용자도 "한 번도
      걸린 적 없다"고 했다 — 그래서 **주 경로가 아니라 가드**다.)
    * 클레임 상태가 :data:`RETURN_APPROVABLE_STATUSES` 안이어야 한다.

    **여기서 기다리지 않는다.** 상태가 아직 안 넘어왔으면 그대로 두고 사유를 남긴다.
    sleep 루프를 돌면 워커를 점유하고, 실패를 "성공한 것처럼" 늦춘다. 접수는 이미 됐으니
    사람이 나중에 승인만 다시 누르면 된다 — 화면이 `승인 남음` 과 사유를 말한다.

    Args:
        client: 네이버 클라이언트.
        by_id: ``productOrderId`` → 링크 행.
        pids: 접수에 성공한 상품주문번호 목록.
        stamp: 이번 작업 시각.
        actor_user_id: 누른 사람.
        link_id: 기준 링크 id(로그용).

    Returns:
        승인에 성공한 ``productOrderId`` 목록.
    """

    try:
        details = client.get_product_orders(pids)
    except Exception as exc:  # noqa: BLE001 - 못 읽으면 승인하지 않는다(사유는 남긴다)
        logger.error("[NAVER] 승인 전 재조회 실패 link=%s: %s", link_id, exc, exc_info=True)
        for pid in pids:
            _write_return_state(by_id[pid],
                                {"approve_skipped_reason": f"상태를 다시 읽지 못했습니다: {exc}"[:500]})
        return []

    by_pid = {extract_external_id(d): d for d in (details or []) if isinstance(d, dict)}
    approved: list[str] = []
    # 승인도 **클레임 승인**이라 추가구성상품 먼저다(:func:`claim_call_order`, #1321).
    # 정렬을 이 함수 **안**에서 하는 이유: 부르는 곳이 둘이라(``request_return(approve=True)``
    # 와 :func:`approve_return`) 한 자리에서 못 박아야 둘 다 고쳐진다. 안정정렬이라 이미
    # 정렬된 목록을 다시 정렬해도 결과가 같다(멱등).
    pids = [str(row.external_id) for row in claim_call_order([by_id[pid] for pid in pids])]
    for pid in pids:
        row = by_id[pid]
        detail = by_pid.get(pid)
        if detail is None:
            _write_return_state(row, {"approve_skipped_reason": "승인 전 상태를 읽지 못했습니다."})
            continue
        holdback = extract_claim_holdback(detail)
        if holdback.get("holdback_status"):
            _write_return_state(row, {
                "approve_skipped_reason": (
                    f"네이버가 보류를 걸어 둔 건입니다({holdback['holdback_status']}) — "
                    "판매자센터에서 처리하세요. 보류 해제는 FOMS 가 하지 않습니다."),
                "holdback_status": holdback["holdback_status"],
                "holdback_block": holdback.get("holdback_block"),
            })
            logger.warning("[NAVER] 보류 걸린 건이라 승인 안 함 link=%s pid=%s status=%s",
                           link_id, pid, holdback["holdback_status"])
            continue
        status = str(extract_claim(detail).get("status") or "")
        if status not in RETURN_APPROVABLE_STATUSES:
            _write_return_state(row, {
                "approve_skipped_reason": (
                    f"승인할 수 있는 상태가 아닙니다(지금 {status or '알 수 없음'}) — "
                    "잠시 뒤 다시 승인하세요."),
            })
            continue
        if status in RETURN_APPROVABLE_STATUSES_OBSERVED:
            # 문서가 규정하지 않은 상태에서 부르고 있다(감사 F8). 막지 않는다 — 막으면
            # 접수 직후 수거완료로 지나가는 실사용 건이 승인되지 않는다. 대신 **실측을
            # 쌓는다**: 이 로그가 쌓이면 다음 사람이 문서 없이도 근거를 갖는다.
            logger.info("[NAVER] 관측 근거 상태에서 반품 승인 link=%s pid=%s status=%s",
                        link_id, pid, status)
        try:
            response = client.approve_return_product_order(pid)
        except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
            _write_return_state(row, {"approve_skipped_reason": f"승인 실패: {exc}"[:500]})
            logger.error("[NAVER] 반품 승인 실패 link=%s pid=%s: %s", link_id, pid, exc,
                         exc_info=True)
            continue
        ok, fails = _split_result(response, [pid])
        if ok:
            _write_return_state(row, {"approved_at": stamp.isoformat(),
                                      "approved_by": actor_user_id,
                                      "approve_skipped_reason": ""})
            approved.extend(ok)
        for failed_pid, why in fails.items():
            _write_return_state(by_id[failed_pid],
                                {"approve_skipped_reason": f"승인 실패: {why}"[:500]})
    return approved


def _return_household_scope(session: Session, links: list[ExternalOrderLink], *,
                            stamp: datetime
                            ) -> tuple[list[ExternalOrderLink], dict[str, str]]:
    """반품 접수의 **키 부재 경로**(집 전체) 대상 확정 — 2026-09-11 이전 코드를 그대로 옮겼다.

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        stamp: 기록 시각.

    Returns:
        ``(보낼 행 — claim_call_order 순, 미리 실패로 센 라인 {id: 사유})``. 보낼 것이 없으면
        ``([], {})``.

    Raises:
        FulfillmentError: 교환이 도는 집이거나, 막힌 라인만 남았을 때.
    """
    # 멱등 + **행 단위** 발송 판정 (2026-08-27 CEO). 위 가드는 "집에 발송분이 하나라도
    # 있는가"만 본다 — 분할발송이라 집 안에서 나간 것과 안 나간 것이 섞이는데, 거기서
    # 집 단위로만 통과시키면 **안 나간 상품주문에도 반품 요청이 나간다**(불가역).
    # 그래서 실제로 보낼 목록은 **그 행이 나갔는지**로 다시 거른다 —
    # 술어는 :func:`is_return_pending` 한 벌이고 화면도 같은 것을 센다.
    #
    # 멱등은 우리 표식으로만 판정한다 — 네이버 `requestChannel` 은 API 접수분과
    # 판매자센터 수동분을 갈라 주지 않는다(문서가 보증하지 않는 값에 불가역 경로를 걸지 않는다).
    #
    # 순서는 **추가구성상품 먼저**다(:func:`claim_call_order`, #1321). 아래 ``by_id`` 의
    # 삽입 순서가 곧 호출 순서라, 정렬은 ``by_id`` 를 만들기 **전에** 해야 한다.
    todo = claim_call_order([row for row in links if is_return_pending(row)])
    if not todo:
        return [], {}

    # 집 단위로 **남겨 두는** 유일한 축: 진행 중인 교환. 교환은 본품·추가구성상품이 한
    # 덩어리로 재배송되는 흐름이라, 형제 한 건이 교환 중이면 이 집에 반품을 거는 것 자체가
    # 어긋난다(R-4, 2026-08-28 의 약속을 라인 스코프로 좁히면서도 지키는 자리).
    if household_exchange_in_flight(links):
        _refuse_rows(session, todo, _EXCHANGE_REFUSAL_TEXT["return"], action="return",
                     stamp=stamp)

    # 이미 클레임이 걸린 **그 라인**은 대상에서 뺀다 — 집 전체가 아니라 라인 단위다.
    # 반품이 끝난 형제가 남은 본품을 영영 잠그던 자리가 RC3 인데, 그 잠금을 한 단계
    # 아래에서 되살리지 않으려면 여기서도 라인으로 갈라야 한다: 형제 한 건에 고객
    # 클레임이 걸렸다는 이유로 **멀쩡한 라인까지 못 보내면** 담당자는 같은 막다른 길에
    # 다시 선다(화면은 :func:`return_sendable` 로 버튼을 열어 두므로 모순까지 난다).
    #
    # **조용히 빼는 것이 아니다.** 뺀 라인마다 사유를 남기고, 아래 ``if failures:`` 가
    # 그것까지 세어 예외를 올린다 — 실패 띠가 어느 상품주문이 왜 빠졌는지 말한다.
    # 조용한 축소는 빈 ``todo`` 를 ``{"returned": []}`` 성공으로 만들고, 그것이 이번
    # 사고의 결함 그 자체다.
    blocked = [row for row in todo if not return_sendable(row)]
    blocked_failures: dict[str, str] = {}
    if blocked:
        todo = [row for row in todo if return_sendable(row)]
        blocked_reason = ("이미 취소·반품·교환이 걸린 상품주문입니다 — 반품 접수를 보내지 "
                          "않았습니다. 판매자센터에서 상태를 확인하세요.")
        blocked_failures = {str(row.external_id): blocked_reason for row in blocked}
        _mark_failures({str(row.external_id): row for row in blocked}, blocked_failures,
                       action="return", stamp=stamp)
        _mark_return_failures({str(row.external_id): row for row in blocked},
                              blocked_failures, stamp=stamp)
        session.flush()
        if not todo:
            raise FulfillmentError(blocked_reason)
    return todo, blocked_failures


def _return_scope(session: Session, links: list[ExternalOrderLink], *, plan: dict[str, Any],
                  stamp: datetime) -> list[ExternalOrderLink]:
    """반품 접수의 **목록 경로**(사용자가 고른 상품주문만) 대상 확정 — NVCLAIM-PARTIAL-01.

    고른 것 중 보낼 수 없는 라인이 하나라도 있으면 **0건 전송**으로 거절한다(C4 조용한 축소
    금지) — 키 부재 경로처럼 빼고 나머지를 보내지 않는다. 사용자가 그 라인을 직접 골랐기
    때문이다(화면은 :func:`return_sendable` 거짓인 행을 체크 못 하게 그리므로 우회 요청이다).

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        plan: :func:`plan_claim_scope` 결과(``action="return"``).
        stamp: 기록 시각.

    Returns:
        보낼 행(claim_call_order 순). 비어 있을 수 있다(고른 것이 전부 이미 접수됨 = 멱등).

    Raises:
        FulfillmentError: 교환이 도는 집이거나 막힌 라인이 선택됐을 때.
    """
    todo = _plan_rows(links, plan["todo"])
    blocked = _plan_rows(links, [row["external_id"] for row in plan["blocked"]])
    if household_exchange_in_flight(links):
        _refuse_rows(session, todo + blocked, _EXCHANGE_REFUSAL_TEXT["return"],
                     action="return", stamp=stamp, return_axis=True)
    if blocked:
        _refuse_rows(session, blocked, plan["message"], action="return", stamp=stamp,
                     return_axis=True)
    return todo


def request_return(session: Session, client: Any, *, link_id: int, reason: str,
                   detail: Optional[str] = None, actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None,
                   approve: bool = False,
                   product_order_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """한 집(또는 고른 상품주문만)의 **반품을 판매자가 접수**한다 (WORKER 실행, T8-S1).
    ``approve=True`` 면 접수 성공분을 **이어서 승인**한다 (T8-S2).

    **대상 범위의 세 의미**(``product_order_ids``, NVCLAIM-PARTIAL-01 계약 §0): ``None`` (키
    부재) = 집 전체(오늘 동작) / ``[]`` = 거절(네이버 0회) / ``[id…]`` = 그 행만 + 본품을 골랐으면
    남은 추가구성상품 자동 동반(:func:`plan_claim_scope`). 목록 경로에서 고른 것 중 보낼 수 없는
    라인이 있으면 **0건 전송**으로 거절한다(C4). ``quantity`` 는 넘기지 않는다(결정 7).

    취소와 같은 모양이다 — 네이버 반품 접수는 상품주문 1건씩이라 집을 돌며 부르고,
    한 건이 실패해도 나머지는 계속 부른다. 반쪽만 접수된 채 사람이 사유를 못 보는
    상태가 제일 나쁘다.

    **되돌릴 수 없다.** 접수하면 구매자에게 반품 진행이 보이고, 커머스API 로는 수거
    정보를 다시 바꿀 수 없다. ``approve=True`` 면 **환불까지 확정된다** — 그쪽은 되돌리는
    엔드포인트조차 없다.

    승인을 여기 붙인 이유(2026-08-31): 접수만 하고 승인은 판매자센터로 가야 하면 사람이
    두 군데를 왕복한다. 운영 실측이 그걸 보여줬다 — 접수 기능 실호출 **0회**인데 같은
    기간 사람은 판매자센터에서 **9건을 접수+승인 한 번에** 처리했다(22~60초).

    **FOMS 주문은 건드리지 않는다.** 네이버 쪽만 접수한다 — 취소와 같은 규율이다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(같은 집 전체가 함께 처리된다).
        reason: 반품 사유 코드(:data:`RETURN_REASONS` 안의 값).
        detail: 반품 상세 사유(선택, 500자).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).
        approve: 접수 성공분을 이어서 승인할지.
        product_order_ids: 반품 접수할 상품주문 id 목록(위 세 의미).

    Returns:
        ``{"returned": [...], "approved": [...], "skipped": [...], "scope": "partial"|"household",
        "auto_added": [...]}``.

    Raises:
        FulfillmentError: 링크가 없거나, 사유 코드가 목록 밖이거나, 빈 목록·집 밖 id 이거나,
            **아직 발송처리가 안 된 집**이거나, 클레임이 이미 도는 집이거나, **함께 반품해야 하는
            추가구성상품이 대상에서 빠졌거나**(:func:`addon_return_gap`), 네이버 호출이
            실패했을 때.
    """
    stamp = now or now_utc_naive()
    code = str(reason or "").strip().upper()
    if code not in RETURN_REASONS:
        # 목록 밖 코드는 400 이다. 불가역 경로라 호출 전에 막는다(취소와 같은 규율).
        raise FulfillmentError(f"반품 사유 코드가 올바르지 않습니다 ({reason}).")

    links = _links_of_group(session, link_id)
    partial = product_order_ids is not None
    scope_name = CANCEL_SCOPE_PARTIAL if partial else CANCEL_SCOPE_HOUSEHOLD
    plan = _claim_plan_or_refuse(links, action="return", product_order_ids=product_order_ids)
    # **클레임 가드는 아래 ``todo`` 를 고른 뒤에 부른다**(2026-09-02, NVCLAIM-ORDER-01 T4).
    # 라인 스코프로 좁히려면 대상이 먼저 정해져 있어야 해서다. 그 대가로 **사용자가 처음
    # 보는 에러가 바뀐다** — 바로 아래 "발송 전이면 취소다" 가드가 먼저 걸린다. 그게 더
    # 정확하다: 발송조차 안 된 집은 클레임 유무와 무관하게 반품 대상이 아니다.

    # **발송 전이면 반품이 아니라 취소다** — `cancel_order` 의 거울상 가드.
    # 안 나간 물건을 반품으로 접수하면 구매자에게 없는 배송이 되돌아오는 것으로 보인다.
    dispatched = [row for row in links
                  if _state(row).get("dispatched_at") or _naver_dispatched_at(row)]
    if not dispatched:
        reason_text = ("아직 발송처리가 안 된 주문입니다 — 반품이 아니라 "
                       "취소로 처리해야 합니다.")
        _mark_failures({str(row.external_id): row for row in links},
                       {str(row.external_id): reason_text for row in links},
                       action="return", stamp=stamp)
        session.flush()
        raise FulfillmentError(reason_text)

    # **구매확정 뒤에는 반품 API 가 없다** — 위 발송 가드의 짝이다. 보낼 수 있는 행이
    # 하나도 없고 막은 이유가 구매확정이면, 조용히 빈 결과를 돌려주지 않고 사람 말로
    # 거절한다. 조용히 끝내면 화면은 "요청했습니다"로 답하고 아무 일도 일어나지 않는다.
    if not any(is_return_pending(row) for row in links) and any(
            is_purchase_decided(row) for row in links):
        decided = [row for row in links if is_purchase_decided(row)]
        _mark_failures({str(row.external_id): row for row in decided},
                       {str(row.external_id): PURCHASE_DECIDED_BLOCK_TEXT
                        for row in decided},
                       action="return", stamp=stamp)
        session.flush()
        raise FulfillmentError(PURCHASE_DECIDED_BLOCK_TEXT)

    # 대상 확정은 경로별 헬퍼가 한다 — 키 부재는 오늘 코드 그대로(:func:`_return_household_scope`),
    # 목록은 plan 의 todo(:func:`_return_scope`). 둘 다 순서는 **추가구성상품 먼저**다
    # (:func:`claim_call_order`, #1321) — 아래 ``by_id`` 의 삽입 순서가 곧 호출 순서다.
    blocked_failures: dict[str, str] = {}
    if partial:
        todo = _return_scope(session, links, plan=plan, stamp=stamp)
    else:
        todo, blocked_failures = _return_household_scope(session, links, stamp=stamp)
    if not todo:
        return {"returned": [], "skipped": [row.external_id for row in links],
                "scope": scope_name, "auto_added": plan["auto_added"]}

    # **범위 규격**(판매자센터 FAQ 3880, 감사 F2): 본품을 반품하려면 그 집의 추가구성
    # 상품이 전부 처리돼 있어야 한다. 순서 규격(#1321)과 다른 축이고, 순서를 지켜도
    # 범위가 빠지면 사고가 그대로 재현된다 — 대상에 든 추가상품은 **접수에 성공한 뒤**
    # 본품만 거절당하기 때문이다(불가역). 그래서 걸리면 한 건도 안 보낸다.
    gap = addon_return_gap(links, todo)
    if gap:
        gap_ids = ", ".join(str(row.external_id) for row in gap)
        reason_text = ("함께 반품해야 하는 추가구성상품 "
                       f"{len(gap)}건이 대상에서 빠졌습니다({gap_ids}) — 네이버는 본상품보다 "
                       "그 추가구성상품을 먼저 처리하라고 요구합니다. 반품 접수를 보내지 "
                       "않았습니다. 판매자센터에서 처리하세요.")
        _mark_failures({str(row.external_id): row for row in todo},
                       {str(row.external_id): reason_text for row in todo},
                       action="return", stamp=stamp)
        _mark_return_failures({str(row.external_id): row for row in todo},
                              {str(row.external_id): reason_text for row in todo},
                              stamp=stamp)
        session.flush()
        raise FulfillmentError(reason_text)

    # 마지막 문은 그대로 둔다(방어 깊이). 위에서 이미 걸러 통과가 정상이지만, 판정이
    # 한 벌이라 갈릴 일이 없고 비용도 없다.
    _claim_guard(session, links, action="return", stamp=stamp, scope=todo)

    ok_ids: list[str] = []
    # 승인 실패는 접수 실패와 **다른 축**이다 — 그 라인은 접수가 됐으므로 반품 축의
    # `failed_at` 을 찍으면 안 되고(다시 보낼 대상이 아니다), 사람에게 할 말도 다르다.
    approve_failures: dict[str, str] = {}
    # 위에서 대상에서 뺀 라인도 **실패로 센다** — 아래 ``if failures:`` 가 그것까지 보고
    # 예외를 올려야 담당자가 "그 상품주문은 왜 안 나갔나"를 실패 띠에서 읽는다.
    failures: dict[str, str] = dict(blocked_failures)
    by_id = {str(row.external_id): row for row in todo}
    for pid, row in by_id.items():
        try:
            response = client.request_return_product_order(
                pid, reason=code, collect_method=RETURN_COLLECT_METHOD, detail=detail)
        except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
            failures[pid] = str(exc)[:500]
            logger.error("[NAVER] 반품 접수 실패 link=%s pid=%s: %s", link_id, pid, exc,
                         exc_info=True)
            continue
        ok, fails = _split_result(response, [pid])
        ok_ids.extend(ok)
        failures.update(fails)

    for pid in ok_ids:
        _write_return_state(by_id[pid], {
            "requested_at": stamp.isoformat(),
            "requested_by": actor_user_id,
            "reason": code,
            "collect_method": RETURN_COLLECT_METHOD,
            # 성공하면 옛 실패 기록을 지운다 — 남겨 두면 접수된 건이 화면에서 영원히
            # "접수 실패"로 읽힌다.
            "failed_at": "", "failed_reason": "",
        })
    _mark_return_failures(by_id, failures, stamp=stamp)
    if failures:
        _mark_failures(by_id, failures, action="return", stamp=stamp)
    session.flush()

    approved: list[str] = []
    if approve and ok_ids:
        # **접수에 성공한 건만** 승인한다. 실패한 건은 네이버에 반품 요청 자체가 없다.
        approved = _approve_returns(client, by_id, ok_ids, stamp=stamp,
                                    actor_user_id=actor_user_id, link_id=link_id)
        # **승인 0건도 실패다**(2026-09-02). 여기가 "부분 실패는 실패다" 를 못 지킨
        # 다섯 번째 자리였다 — 접수가 전건 성공하고 승인이 하나도 안 나가도 성공으로
        # 끝났다. 같은 일을 하는 독립 경로 :func:`approve_return` 은 이미 예외를 올린다
        # (``if skipped:``). 두 경로의 완료 판정이 갈리면 감사 원장이 거짓말을 한다.
        #
        # 화면이 `승인 남음` 으로 말해 주긴 하지만, 담당자가 받는 **즉시 응답은 성공**이고
        # 실패 띠는 안 켜진다 — 환불이 안 나간 채 잊히는 자리가 정확히 거기다.
        missing = [pid for pid in ok_ids if pid not in set(approved)]
        if missing:
            approve_failures = {
                pid: str(_return_state(by_id[pid]).get("approve_skipped_reason")
                         or "승인되지 않았습니다.")[:500]
                for pid in missing
            }
            _mark_failures(by_id, approve_failures, action="return-approve", stamp=stamp)
        session.flush()

    # **부분 실패는 실패다**(2026-09-02, NVCLAIM-ORDER-01 T3). 예전에는 성공이 한 건이라도
    # 있으면 조용히 성공으로 끝내서, 황민철 집의 본품 1건 실패가 화면 어디에도 안 떴다.
    # 올려도 안전하다: :func:`foms.services.jobs.tasks` 의 ``except FulfillmentError`` 는
    # rollback 이 아니라 **commit 한 뒤 re-raise** 하므로 성공분 표식과 실패 사유가 둘 다
    # 남고, :mod:`foms.services.jobs.queue` 에는 ``Retry``/``retry=`` 가 하나도 없어
    # 불가역 호출이 자동으로 다시 나가지 않는다.
    if failures or approve_failures:
        # 접수 실패와 승인 실패는 **다음에 할 일이 다르다** — 접수는 다시 보내야 하고,
        # 승인은 상태가 넘어오길 기다렸다 승인만 다시 누른다. 한 문장에 뭉뚱그리면
        # 담당자가 이미 접수된 건을 또 보낸다.
        parts: list[str] = []
        if failures:
            parts.append("접수 실패 — " + "; ".join(
                f"{pid}: {why}" for pid, why in failures.items()))
        if approve_failures:
            parts.append("승인 안 됨 — " + "; ".join(
                f"{pid}: {why}" for pid, why in approve_failures.items()))
        raise FulfillmentError("반품 처리가 완료되지 않았습니다. " + " / ".join(parts))
    logger.info("[NAVER] 반품 접수 link=%s 성공=%d 실패=%d 승인=%d", link_id, len(ok_ids),
                len(failures), len(approved))
    return {"returned": ok_ids, "approved": approved,
            "skipped": [pid for pid in failures],
            "scope": scope_name, "auto_added": plan["auto_added"]}
