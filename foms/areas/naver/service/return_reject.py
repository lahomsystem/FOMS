"""반품 거부를 보낸다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import _mark_failures, _split_result
from foms.areas.naver.service.claim_phase import extract_claim, extract_claim_holdback
from foms.areas.naver.service.claim_state import _return_state, _write_return_state
from foms.areas.naver.service.detail import extract_external_id
from foms.areas.naver.service.household import _links_of_group, dispatch_call_order
from foms.areas.naver.service.link_state import FulfillmentError
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")

#: 우리 취소 호출을 **밀어낸** 고객 클레임 상태 (2026-09-04). 취소 축만 본다 —
#: 반품·교환까지 넣으면 "취소가 안 됐는데 됐다고 읽는" 다른 결함이 된다.
BUYER_CLAIM_SUPERSEDES: tuple[str, ...] = ("CANCEL_REQUEST", "CANCEL_REQUESTED",
                                           "CANCELING", "CANCEL_DONE")


def _buyer_claim_superseded(client: Any, failures: dict[str, str]) -> dict[str, str]:
    """실패한 상품주문 중 **고객 취소 클레임이 이미 열려 있어** 밀린 건을 가려낸다.

    네이버는 이미 취소 요청이 걸린 상품주문에 판매자 취소를 부르면 "주문상태 확인
    필요(취소 불가능 주문상태)"로 거절한다. 그 문장을 빨간 실패로 옮기면 화면이 거짓을
    말한다 — 주문은 우리가 원한 방향(취소)으로 가 있고, 남은 일은 **승인 한 번**이며 그
    버튼은 같은 화면에 이미 열려 있다.

    **모르면 실패로 남긴다.** 재조회가 실패하면 빈 dict 를 돌려준다 — 모르는 상태에서
    실패 통지를 지우면 사람이 해야 할 일이 조용히 사라진다
    (:func:`fresh_claim_statuses` 가 정한 규율과 같은 방향).

    Args:
        client: 커머스API 클라이언트.
        failures: ``{productOrderId: 네이버가 준 사유}``.

    Returns:
        ``{productOrderId: 지금 클레임 상태}`` — 밀린 건만. 없으면 빈 dict.
    """
    if not failures:
        return {}
    fresh, err = fresh_claim_statuses(client, sorted(failures))
    if err:
        logger.warning("[NAVER] 취소 실패 재분류용 재조회 실패(전건 실패로 남긴다): %s", err)
        return {}
    return {pid: fresh[pid] for pid in failures
            if fresh.get(pid) in BUYER_CLAIM_SUPERSEDES}


def fresh_claim_statuses(client: Any, pids: list[str]) -> tuple[dict[str, str], str]:
    """네이버에 **지금 상태**를 다시 묻는다 — 불가역 호출 직전의 마지막 확인 (감사 F10).

    ``link.raw_snapshot`` 은 **수집 시점**의 사실이다. 화면 술어
    (:func:`is_cancel_approvable`·:func:`is_return_rejectable`)가 그 값으로 버튼을 여는 것은
    옳지만, **되돌릴 수 없는 호출**까지 그 값으로 결정하면 그사이 구매자가 철회했거나
    네이버가 상태를 넘긴 건에 환불 확정·거부 문장이 나간다. 반품 승인
    (:func:`_approve_returns`)은 처음부터 재조회를 했는데 취소 승인·반품 거부는 안 했다 —
    같은 불가역 등급인데 규율이 갈려 있던 자리다.

    **못 읽으면 부르지 않는다.** 모르는 상태에서 되돌릴 수 없는 호출을 여는 것이 이 감사
    항목의 핵심이라, 조회 실패는 "그대로 진행"이 아니라 사유가 있는 중단이다.

    Args:
        client: 커머스API 클라이언트.
        pids: 확인할 ``productOrderId`` 목록.

    Returns:
        ``({pid: 지금 claimStatus}, 실패 사유)``. 성공하면 사유가 빈 문자열이고, 조회에
        실패하면 dict 가 비고 사유가 채워진다. 응답에 없는 pid 는 dict 에 없다 —
        호출자가 "모르는 건"으로 다뤄야 한다(빈 문자열로 채워 넣지 않는다).
    """

    if not pids:
        return {}, ""
    try:
        details = client.get_product_orders(pids)
    except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
        logger.error("[NAVER] 불가역 호출 전 재조회 실패 pids=%s: %s", pids, exc,
                     exc_info=True)
        return {}, f"네이버에서 지금 상태를 읽지 못했습니다: {exc}"[:500]

    out: dict[str, str] = {}
    for detail in (details or []):
        if not isinstance(detail, dict):
            continue
        pid = str(extract_external_id(detail) or "")
        if not pid:
            continue
        out[pid] = str(extract_claim(detail).get("status") or "").upper()
    return out, ""


def _stale_scope_guard(client: Any, by_id: dict[str, ExternalOrderLink],
                       allowed: tuple[str, ...], *, what: str) -> dict[str, str]:
    """재조회한 상태로 대상을 다시 거른다 — 통과 못 한 건의 사유를 준다 (감사 F10).

    **조용히 빼지 않는다.** 호출자는 여기서 받은 사유를 실패로 세어 예외를 올린다 —
    빈 대상을 성공으로 돌려주는 것이 NVCLAIM-ORDER-01 사고의 결함 그 자체였다.

    Args:
        client: 커머스API 클라이언트.
        by_id: ``productOrderId`` → 링크(호출자가 고른 대상 전부).
        allowed: 지금 상태가 이 안에 있어야 부른다.
        what: 사람에게 보여줄 작업 이름("취소 승인" 등).

    Returns:
        ``{pid: 사유}`` — 대상에서 빼야 하는 건만. 전부 통과하면 빈 dict.
        조회 자체가 실패하면 **전건**에 같은 사유가 담긴다(모르면 안 부른다).
    """
    fresh, error = fresh_claim_statuses(client, list(by_id))
    if error:
        return {pid: f"{what} 호출을 보내지 않았습니다 — {error}" for pid in by_id}
    blocked: dict[str, str] = {}
    for pid in by_id:
        status = fresh.get(pid)
        if status is None:
            blocked[pid] = (f"{what} 호출을 보내지 않았습니다 — 네이버 응답에 이 "
                            "상품주문이 없습니다. 판매자센터에서 상태를 확인하세요.")
            continue
        if status not in allowed:
            blocked[pid] = (f"{what} 호출을 보낼 수 있는 상태가 아닙니다(지금 "
                            f"{status or '알 수 없음'}) — 수집 이후 상태가 바뀌었습니다.")
    return blocked


#: 반품 **거부**를 걸 수 있는 클레임 상태 (T8-S3).
#:
#: **문서가 정한 값이다**(커머스API 공개 문서 2026-09-01 원문): 거부 endpoint 는
#: "반품요청·수거중 상태를 반품철회로 전이"시킨다. 상태 흐름도의 R-2(거부) 분기도
#: 1단계 ``RETURN_REQUEST`` 또는 ``COLLECTING`` 에서만 갈라진다. ``RETURN_REQUESTED``
#: 는 읽기 쪽 별칭이다(:data:`mapping.CLAIM_STATUS_LABELS` 에 이미 있다).
#:
#: 승인(:data:`RETURN_APPROVABLE_STATUSES`)보다 여전히 **좁다** — ``COLLECT_DONE``
#: (수거 완료)은 넣지 않는다. 문서 서술이 거부 용례로 "회수된 상품에 문제"를 들긴 하지만
#: **상태 전이를 규정한 문장과 흐름도는 둘 다 수거완료를 거부 출발점으로 적지 않는다.**
#: 불가역 경로에서는 서술이 아니라 규정 문장을 따른다 — 400 을 받아 보며 배우지 않는다.
RETURN_REJECTABLE_STATUSES = ("RETURN_REQUEST", "RETURN_REQUESTED", "COLLECTING")

#: 거부 사유 문장 상한. **여전히 네이버 제한이 아니라 우리 상한이다.**
#: 2026-09-01 공개 문서 원문에도 ``rejectReturnReason`` 의 길이 제한이 **없다**
#: (타입 string·필수만 적혀 있다). 상한이 문서에 없는 것이 확인된 것이라, 취소·반품
#: 상세사유와 같은 500 자를 보수적으로 유지한다.
RETURN_REJECT_REASON_MAX = 500

#: 자주 쓰는 거부 문장 — **채워 넣기만 한다**(사용자 결정 2026-08-31: 문안은 자유 입력).
#:
#: 강제하지 않는 이유: 담당자가 자유 입력을 골랐다. 그래도 매번 처음부터 쓰게 두면 오타와
#: 감정 섞인 문장이 그대로 구매자에게 간다 — 되돌릴 수 없다. 그래서 버튼을 누르면 입력칸에
#: 들어가고 **그 자리에서 고칠 수 있게** 한다.
#:
#: 상황 5종은 사용자가 지목한 실제 업무다(제작 착수·시공 완료·사용 파손·기간 경과·실측 후).
#: **문장 자체는 초안이다** — 주문제작품 청약철회 제한은 조건이 걸리는 영역이라
#: 운영에 켜기 전에 사용자가 확정한다(설계서 §7 Q1).
RETURN_REJECT_FILLS = (
    {"label": "제작 착수",
     "text": "주문하신 상품은 고객님 치수에 맞춰 이미 제작에 들어가 재판매가 불가능하여 "
             "반품이 어렵습니다."},
    {"label": "시공 완료",
     "text": "시공이 완료된 건으로 원상 복구가 불가능하여 반품이 어렵습니다."},
    {"label": "사용·파손",
     "text": "제품에 사용·파손 흔적이 확인되어 반품 조건에 해당하지 않습니다."},
    {"label": "기간 경과",
     "text": "반품 가능 기간이 지나 단순 변심에 의한 반품이 어렵습니다."},
    {"label": "실측 후",
     "text": "실측 방문이 완료된 건으로 방문 비용이 발생하여 단순 변심에 의한 반품이 "
             "어렵습니다."},
)


def is_return_rejectable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **반품 거부를 보낼 것인가** — 화면과 서버의 공통 술어 (T8-S3).

    :func:`reject_return` 이 실제로 보낼 대상을 고르는 조건 그대로다. 한 벌만 두는 이유는
    :func:`is_return_pending` 과 같다 — 화면이 집 전체 수로 재진술하면 "3건 거부합니다"로
    읽히는데 서버는 요청이 걸린 1건만 보낸다. **불가역 경로에서 그 과대 진술이 곧 사고다.**

    조건 셋:

    1. 클레임 상태가 :data:`RETURN_REJECTABLE_STATUSES` 안이다(반품 **요청**·**수거중**).
    2. **보류가 걸려 있지 않다.** 걸렸으면 우리가 풀지 않는다 — 안심케어 건은 보류해제
       자체가 금지다(승인과 같은 규율).
    3. 아직 우리가 **승인·거부하지 않았다.** 멱등은 우리 표식으로만 판정한다 —
       네이버 ``requestChannel`` 은 API 분과 판매자센터 수동분을 갈라 주지 않는다.

    Args:
        link: 수집 링크.

    Returns:
        거부를 보낼 건이면 True.
    """

    snapshot = link.raw_snapshot or {}
    status = str(extract_claim(snapshot).get("status") or "")
    if status not in RETURN_REJECTABLE_STATUSES:
        return False
    if extract_claim_holdback(snapshot).get("holdback_status"):
        return False
    state = _return_state(link)
    return not (state.get("rejected_at") or state.get("approved_at"))


def reject_return(session: Session, client: Any, *, link_id: int, reason: str,
                  actor_user_id: Optional[int] = None,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """고객이 낸 반품 요청을 **거부**한다 (WORKER 실행, T8-S3).

    접수·승인과 같은 모양이다 — 상품주문 1건씩이라 집을 돌며 부르고, 한 건이 실패해도
    나머지는 계속 부른다. 반쪽만 처리된 채 사람이 사유를 못 보는 상태가 제일 나쁘다.

    **되돌릴 수 없다.** 거부하면 구매자에게 거부 사실과 **이 문장이 그대로** 간다.
    그래서 문장은 상태와 감사 로그 양쪽에 원문으로 남긴다 — 분쟁이 나면 무엇을 보냈는가가
    유일한 방어선이다.

    **FOMS 주문은 건드리지 않는다**(접수·취소와 같은 규율). 주문 이력에 표식을 남기는 것은
    라우트의 일이다 — 여기서 하면 워커 실패 때 이력만 남는다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(같은 집 전체가 함께 처리된다).
        reason: 구매자에게 그대로 전달되는 거부 사유 문장.
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"rejected": [...], "skipped": [...]}``.

    Raises:
        FulfillmentError: 사유 문장이 비었거나, 거부할 건이 하나도 없거나,
            네이버 호출이 전부 실패했을 때.
    """
    stamp = now or now_utc_naive()
    text = str(reason or "").strip()
    if not text:
        # 빈 문장으로 불가역 API 를 때리지 않는다(사유 코드 화이트리스트와 같은 자리).
        raise FulfillmentError("거부 사유 문장을 입력하세요 — 구매자에게 그대로 전달됩니다.")
    text = text[:RETURN_REJECT_REASON_MAX]

    links = _links_of_group(session, link_id)
    if not links:
        raise FulfillmentError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")

    # 술어는 화면과 **한 벌**이다. 여기서 다시 구현하면 재진술 건수와 처리 건수가 갈린다.
    #
    # 순서는 **본품 먼저**다(:func:`dispatch_call_order`). 반품 거부의 호출 순서는
    # **문서에 없다**(NOT IN DOCS — #1321 은 취소 요청·취소 승인·반품 요청·반품 승인·
    # 교환 재배송만 적고 거부·보류는 목록에 없다, 2026-09-02 원문 재확인). 그래서 판정을
    # 바꾸지 않고 **지금 동작을 명시**한다: 거부는 클레임을 되돌리는 방향이라 취소 철회
    # (발송처리)와 대칭으로 보는 것이 지금 코드의 추정이고, 그 순서는 지금까지
    # ``_links_of_group`` 의 ``id.asc()`` 가 **우연히** 맞춰 주고 있었다. 우연은 계약이
    # 아니다 — 변경 피드 재수집으로 추가상품이 더 낮은 id 를 받으면 조용히 뒤집히고,
    # 거부는 되돌릴 수 없다(구매자에게 거부 문장이 그대로 간다). 발송처리에서 이미 한 번
    # 잡은 잠재 결함과 같은 모양이라 같은 방식으로 못 박는다(감사 F7).
    todo = dispatch_call_order([row for row in links if is_return_rejectable(row)])
    if not todo:
        raise FulfillmentError(
            "거부할 반품 요청이 없습니다 — 이미 처리됐거나, 네이버가 보류를 걸어 둔 "
            "건입니다(보류는 판매자센터에서 처리하세요).")

    by_id = {str(row.external_id): row for row in todo}
    # **낡은 스냅샷으로 불가역 호출을 결정하지 않는다**(감사 F10). 화면 술어는 수집 시점
    # 값으로 버튼을 열지만, 거부 문장은 구매자에게 그대로 가고 되돌릴 수 없다 — 그사이
    # 구매자가 반품을 철회했거나 네이버가 상태를 넘겼으면 부르면 안 된다.
    stale = _stale_scope_guard(client, by_id, RETURN_REJECTABLE_STATUSES, what="반품 거부")
    if stale:
        # 조용히 빼지 않는다 — 뺀 라인마다 사유를 남기고 실패로 센다.
        _mark_failures(by_id, stale, action="return-reject", stamp=stamp)
        session.flush()
        by_id = {pid: row for pid, row in by_id.items() if pid not in stale}
        if not by_id:
            raise FulfillmentError("; ".join(sorted(set(stale.values()))))

    ok_ids: list[str] = []
    failures: dict[str, str] = dict(stale)
    for pid, row in by_id.items():
        try:
            response = client.reject_return_product_order(pid, reason=text)
        except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
            failures[pid] = str(exc)[:500]
            logger.error("[NAVER] 반품 거부 실패 link=%s pid=%s: %s", link_id, pid, exc,
                         exc_info=True)
            continue
        ok, fails = _split_result(response, [pid])
        ok_ids.extend(ok)
        failures.update(fails)

    for pid in ok_ids:
        _write_return_state(by_id[pid], {
            "rejected_at": stamp.isoformat(),
            "rejected_by": actor_user_id,
            # 보낸 문장 원문. 요약하지 않는다 — 분쟁에서 필요한 것은 요약이 아니다.
            "reject_reason": text,
        })
    if failures:
        _mark_failures(by_id, failures, action="return-reject", stamp=stamp)
    session.flush()

    # 부분 실패는 실패다(T3, 접수·승인과 같은 규율).
    if failures:
        detail_text = "; ".join(f"{pid}: {why}" for pid, why in failures.items())
        raise FulfillmentError(f"반품 거부가 실패했습니다 — {detail_text}")
    logger.info("[NAVER] 반품 거부 link=%s 성공=%d 실패=%d", link_id, len(ok_ids),
                len(failures))
    return {"rejected": ok_ids, "skipped": [pid for pid in failures]}
