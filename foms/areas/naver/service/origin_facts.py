"""주문에 붙은 네이버 원본의 사실과 정리할 것을 모은다."""

from __future__ import annotations

import logging

from typing import Any, Optional

from foms.areas.naver.service.claim_aggregate import CLAIM_CODE_LABELS, claim_aggregate_code
from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS, extract_claim_settlement_facts
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE, CLAIM_PHASE_PROGRESS, CLAIM_PHASE_REQUESTED
from foms.areas.naver.service.household_facts import (
    ORIGIN_CLEANUP_LIMIT,
    _add_alive_row,
    _add_approve_group,
    _approve_group_key,
    _approve_groups_view,
    _claim_facts,
    _return_pending,
)
from foms.areas.naver.service.repay_marks import stage_label
from models import ExternalOrderLink, Order

logger = logging.getLogger(__name__)


def _dispatch_facts(raw_snapshot: Any, triage_state: Any, created_at: Any) -> dict[str, Any]:
    """링크 1건의 **발송 여부와 마지막 조회 시각**을 꺼낸다 (2026-08-28 NVREPAY-01).

    발송 신호를 **둘** 본다. 우리 표식(``triage_state['fulfillment']['dispatched_at']``)은
    우리가 눌러서 나간 발송만 알고, 판매자센터에서 사람이 직접 발송처리한 집은 우리 쪽에
    흔적이 없다. 그래서 네이버 원본의 ``delivery.sendDate`` 도 함께 본다 — 서버 가드가
    이미 같은 두 신호를 보므로(:func:`fulfillment._naver_dispatched_at`), 화면이 다른 축으로
    말하면 "취소 버튼이 열려 있는데 눌렀더니 거절"이 된다.

    추출은 :func:`mapping.extract_delivery` 한 곳에만 맡긴다 — 같은 값을 두 벌로 읽으면
    화면과 서버가 갈린다.

    **``read_at`` 은 ``claim_sync.refreshed_at`` 하나가 아니다.** 그 값은 ``claim_watch`` 가
    이 링크를 **다시** 읽었을 때만 찍힌다(:mod:`claim_watch`) — 방금 수집된 링크에는 아예
    없다. 그런데 수집도 네이버를 읽은 것이고 그 시각이 ``created_at`` 이다. 둘 중 **늦은**
    쪽이 "우리가 마지막으로 네이버를 본 시각"이다. 이 구분을 놓치면 "읽은 기록 없음"이
    정상 신규 건에도 붙어서, 담당자가 그 경고를 아무 데서나 보고 무시하게 된다.
    재수집으로 스냅샷이 갱신된 경우 ``created_at`` 은 실제보다 **이르게** 잡히는데,
    신선도를 과소평가하는 방향이라 안전하다.

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.
        triage_state: ``ExternalOrderLink.triage_state``.
        created_at: ``ExternalOrderLink.created_at`` (수집 시각).

    Returns:
        ``{"dispatched": bool, "read_at": str}``. ``read_at`` 은 ISO(naive UTC) 문자열.
    """
    state = triage_state if isinstance(triage_state, dict) else {}
    fulfillment_state = state.get("fulfillment")
    ours = ""
    if isinstance(fulfillment_state, dict):
        ours = str(fulfillment_state.get("dispatched_at") or "").strip()
    claim_state = state.get("claim_sync")
    refreshed_at = ""
    if isinstance(claim_state, dict):
        refreshed_at = str(claim_state.get("refreshed_at") or "").strip()
    collected_at = created_at.isoformat() if hasattr(created_at, "isoformat") else ""
    read_at = max(refreshed_at, collected_at) if (refreshed_at and collected_at) \
        else (refreshed_at or collected_at)

    theirs = ""
    if isinstance(raw_snapshot, dict) and raw_snapshot:
        try:
            from foms.services.integrations.naver_commerce.mapping import extract_delivery

            theirs = str(extract_delivery(raw_snapshot).get("send_date") or "").strip()
        except (ValueError, TypeError, AttributeError) as exc:  # 표시용 보조라 흐름을 막지 않는다
            logger.warning("[NAVER] 후보 발송 추출 실패: %s", exc)
    return {"dispatched": bool(ours or theirs), "read_at": read_at}


def _naver_facts(session, order_ids: list[int], *,
                 exclude_link_ids: Optional[set[int]] = None,
                 relations: Optional[tuple[str, ...]] = None,
                 with_approve: bool = False) -> dict[int, dict[str, Any]]:
    """후보 주문마다 **붙어 있는 네이버 집의 사실**을 모은다 (2026-08-25 R-1).

    지금까지 화면은 링크 **개수**만 냈다. 그런데 재결제·추가결제를 가르는 결정적 신호는
    개수가 아니라 **그 결제가 취소됐는가**다(취소됐으면 재결제, 살아 있으면 추가결제).
    담당자는 그걸 확인하려고 네이버를 따로 열고 있었다.

    ``cancel_reasons`` 는 고객 사유 또는 판매자의 고객 안내가 담긴 취소·반품 상세 원문이다. 클레임
    라벨(`전부 취소`)은 *무엇이* 일어났는지만 말하고 *왜* 를 말하지 못한다. 그런데 이 표는
    재결제냐 추가결제냐를 가르는 자리이고, 실데이터의 사유 원문이 바로 그 답을 적고 있다 —
    스테이징 실측: `일시불 재결제 예정` · `취소 재결제` · `재주문예정` · `재결제` 는 재결제,
    `사이즈 재측정후 주문할께요` 는 아니다. pane 위쪽(F-1)은 **지금 수집분**의 사유를 내는데,
    판정이 실제로 일어나는 자리는 **옛 집**을 놓고 고르는 이 표라 여기까지 올린다.

    Args:
        session: DB 세션.
        order_ids: 후보 주문 id 목록.
        exclude_link_ids: 셈에서 뺄 링크 id. **지금 보고 있는 집을 빼고 옛 집만 보려고**
            쓴다(:func:`origin_facts`) — 재결제로 붙인 뒤에는 새 집도 같은 주문에 달려
            있어서, 빼지 않으면 "옛 주문이 살아 있다"가 자기 자신을 가리킨다.
        relations: 셈에 넣을 ``relation`` 값. 주면 그 값만 본다(:func:`origin_facts` 가
            ``NEW`` 만 쓴다). 후보 표는 관계를 가리지 않으므로 기본은 None 이다.
        with_approve: 옛 집 **승인 재료**까지 낼 것인가. **기본은 끔**이다 — 켜면 집마다
            :func:`fulfillment.links_of_group` 조회가 붙는다(집당 2회). 켜는 곳은 승인
            버튼을 실제로 내는 **두 곳뿐**이다: 후보 표(:func:`find_order_candidates`)와
            검색(:func:`_search_views`). 특히 :func:`pending_origin_cleanup` 은 재결제가
            붙은 주문 **전체**를 워크벤치 목록을 그릴 때마다 돌면서 ``alive_rows`` 만
            읽으므로, 여기서 켜면 그 조회가 '재결제 붙은 주문 수'에 비례해 붙는다.

    Returns:
        ``{order_id: {link_count, canceled, alive, amount_total, claim_label, alive_rows,
        cancel_reasons}}``.
        ``claim_label`` 은 화면 문구다: 전부 취소 / 일부 취소 / 살아 있음 / 빈 문자열(네이버 아님).
        ``alive_rows`` 는 **살아 있는 옛 집**을 주문번호로 묶은 목록이다. 각 행은
        ``{link_id, external_order_no, product_order_ids, amount_total,
        product_order_count, dispatched, read_at}`` 이다 — 화면이 그 집을
        **가리키고**(``link_id``), **취소냐 반품이냐를 가르고**(``dispatched``),
        **언제 읽은 값인지 말하기**(``read_at``) 위해서다(2026-08-28 NVREPAY-01).
        ``cancel_reasons`` 는 중복을 뺀 사유 원문 목록이다(본품·옵션이 같은 문장을 들고 온다).

        ``naver_cancel_approve_groups``·``naver_return_approve_groups`` 는 **옛 집을 이
        화면에서 승인**하기 위한 재료다(2026-09-07). 각 칸은
        ``{link_id, external_order_no, product_order_count, targets}`` 이고, ``targets`` 는
        **서버와 같은 모집단**(:func:`fulfillment.links_of_group`) 위에서 서버 술어
        (:func:`fulfillment.is_cancel_approvable` /
        :func:`~fulfillment.is_return_approvable`)가 고른 건만 담는다
        (:func:`_approve_groups_view`). ``with_approve`` 가 꺼져 있으면 두 키는 **빈
        목록**이다 — 계약 모양만 유지하고 조회는 내지 않는다.
    """
    facts: dict[int, dict[str, Any]] = {}
    if not order_ids:
        return facts
    #: 후보 주문 id → 집 키 → 누적 집 칸. 승인은 **집 단위**라 행을 접어 둔다.
    approve_groups: dict[int, dict[Any, dict[str, Any]]] = {}
    query = (session.query(ExternalOrderLink.order_id, ExternalOrderLink.raw_snapshot,
                           ExternalOrderLink.external_order_no, ExternalOrderLink.id,
                           ExternalOrderLink.external_id, ExternalOrderLink.triage_state,
                           ExternalOrderLink.created_at)
             .filter(ExternalOrderLink.order_id.in_(order_ids)))  # perf-ok: 후보 5건 batch
    if relations:
        query = query.filter(ExternalOrderLink.relation.in_(relations))
    rows = query.all()
    skip = exclude_link_ids or set()
    for (order_id, snapshot, external_order_no, link_id, external_id, triage_state,
         created_at) in rows:
        if int(link_id) in skip:
            continue
        bucket = facts.setdefault(int(order_id), {
            "link_count": 0, "canceled": 0, "pending": 0, "alive": 0, "amount_total": 0,
            "claim_label": "", "claim_code": "", "alive_rows": [], "cancel_reasons": [],
            "naver_cancel_approve_groups": [], "naver_return_approve_groups": [],
            # 확정된 클레임의 도장 재료(2026-09-09 P-4) — 확정 시각과 돌아간 돈.
            # 시각은 집 안에서 **가장 늦은 값**이다(본품·옵션이 따로 확정될 수 있고,
            # 담당자가 알아야 하는 것은 "이 집이 언제 끝났나"다).
            "claim_done_at": "", "refund_total": 0, "refund_known": False,
        })
        bucket["link_count"] += 1
        # --- 옛 집 승인 재료(2026-09-07) ---
        # **``productOrder`` 래퍼 가드보다 위**다. 승인 축은 래퍼 유무와 무관하고
        # (:func:`mapping.unwrap_detail` 이 평평한 원본도 받아 준다), 서버 술어는
        # ``raw_snapshot`` 을 그 함수로 풀어 읽는다. 가드 아래에 두면 **평평하게 들어온
        # 링크가 통째로 빠져** 화면 대상이 서버 대상보다 적어진다 — 되돌릴 수 없는 환불에서
        # 사람이 모르는 1건이 나가는 자리다.
        #
        # 여기서 고르는 것은 **집뿐**이다. 대상 선별은 :func:`_approve_groups_view` 가
        # 서버와 같은 모집단(:func:`fulfillment.links_of_group`) 위에서 한 번만 한다.
        if with_approve:
            _add_approve_group(
                approve_groups.setdefault(int(order_id), {}),
                key=_approve_group_key(link_id, snapshot),
                link_id=int(link_id), external_order_no=external_order_no)
        product_order = snapshot.get("productOrder") if isinstance(snapshot, dict) else None
        if not isinstance(product_order, dict):
            continue
        amount = product_order.get("totalPaymentAmount")
        if isinstance(amount, int):
            bucket["amount_total"] += amount
        # 클레임 **단계**로 가른다. 예전에는 "claimStatus 가 비어 있지 않은가" 한 비트라
        # 승인 전 취소(CANCEL_REQUEST)와 취소 **거부**(CANCEL_REJECT — 주문은 살아 있다)가
        # 확정 취소와 같은 칸에 들어갔다(2026-08-28).
        # 종류도 본다. 교환은 **돈이 되돌아가지 않는다** — 대체품을 보내야 하는 살아 있는
        # 결제인데 `EXCHANGE_DONE` 이 `done` 이라는 이유로 `전부 취소 완료` 로 세어졌다
        # (R-2, 2026-08-28). 유령 목록과 **같은 술어**를 쓴다.
        phase = _claim_facts(snapshot)
        if (phase["phase"] in (CLAIM_PHASE_DONE, CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)
                and phase["kind"] in MONEY_BACK_CLAIM_KINDS):
            if phase["phase"] == CLAIM_PHASE_DONE:
                bucket["canceled"] += 1
                # 돈이 실제로 돌아간 건만 센다 — 요청·진행 중인 건을 더하면 화면이
                # 아직 안 나간 환불을 "환불 N원"이라고 확정해 말한다.
                settle = extract_claim_settlement_facts(snapshot)
                if settle["completed_at"] > bucket["claim_done_at"]:
                    bucket["claim_done_at"] = settle["completed_at"]
                if settle["refunded_amount"] is not None:
                    bucket["refund_total"] += settle["refunded_amount"]
                    bucket["refund_known"] = True
            else:
                bucket["pending"] += 1
            # 왜 취소했는지는 고객이 써 놨다. 본품·옵션이 같은 문장을 각각 들고 오므로
            # 중복은 뺀다 — 같은 말을 세 번 늘어놓으면 표가 읽히지 않는다.
            reason = phase["detailed_reason"]
            if reason and reason not in bucket["cancel_reasons"]:
                bucket["cancel_reasons"].append(reason)
        else:
            # 거부·철회·클레임 없음은 전부 **살아 있는 결제**다.
            bucket["alive"] += 1
            # 상품주문 단위가 아니라 **집** 단위로 말한다 — 본품·옵션이 따로 들어와
            # 건별로 늘어놓으면 담당자가 같은 집을 여러 건으로 읽는다.
            dispatch = _dispatch_facts(snapshot, triage_state, created_at)
            _add_alive_row(bucket["alive_rows"], link_id=int(link_id),
                           external_order_no=external_order_no, external_id=external_id,
                           amount=amount if isinstance(amount, int) else 0,
                           dispatched=dispatch["dispatched"],
                           return_pending=_return_pending(snapshot, triage_state),
                           read_at=dispatch["read_at"])
    for order_id, bucket in facts.items():
        # 승인 재료는 집계 코드보다 **먼저** 싣는다. 버튼 조건은 코드(``all_pending`` 이든
        # ``all_done`` 이든)와 무관하게 '대상 1건 이상' 하나뿐이라, 코드 계산 갈래 안에
        # 두면 언젠가 코드 규칙을 고치는 사람이 승인 재료까지 함께 끊는다.
        #
        # ``with_approve`` 가 꺼져 있으면 ``approve_groups`` 가 비어 있어 두 키는 빈 목록
        # 그대로다 — 계약 모양은 유지하고 조회만 안 낸다.
        order_groups = approve_groups.get(order_id) or {}
        bucket["naver_cancel_approve_groups"] = _approve_groups_view(session, order_groups,
                                                                    "cancel")
        bucket["naver_return_approve_groups"] = _approve_groups_view(session, order_groups,
                                                                    "return")
        if not bucket["link_count"]:
            continue
        done, pending, alive = bucket["canceled"], bucket["pending"], bucket["alive"]
        # 판정은 :func:`claim_aggregate_code` 한 곳이다 — 트리아지 집 배지가 같은 함수를
        # 쓴다(NVCLAIM-ORDER-01 T5). 여기 다섯 줄을 손으로 다시 적으면 두 화면이 같은
        # 집을 다르게 부른다.
        code = claim_aggregate_code(done=done, pending=pending, alive=alive)
        bucket["claim_code"] = code
        bucket["claim_label"] = CLAIM_CODE_LABELS[code]
    return facts


def origin_facts(session, order_id: Any, *, exclude_link_ids: set[int],
                 since_at: Any = None) -> dict[str, Any]:
    """붙인 뒤에도 **옛 네이버 주문**의 사실을 낸다 (2026-08-28 NVREPAY-01).

    재결제를 주문에 붙이고 나면 화면에서 옛 결제 정보가 통째로 사라졌다 — 후보 표는
    `아직 안 붙은 집` 갈래에서만 렌더되기 때문이다. 그런데 담당자가 옛 주문을 취소·반품해야
    하는 시점은 **붙인 다음**이다. 그래서 같은 사실을 관계 블록에서 다시 쓸 수 있게 연다.

    지금 보고 있는 집은 빼고 센다. 빼지 않으면 "옛 주문이 살아 있습니다"가 방금 붙인
    새 결제 자신을 가리킨다.

    **``NEW`` 집만 본다**(2026-08-28 운영 실데이터에서 잡은 결함). 한 주문에는 재결제
    말고 **추가결제(ADDON)** 도 함께 붙어 있을 수 있다. 그건 차액만 더 받은 살아 있는
    결제이지 **대체된 옛 주문이 아니다.** 관계를 안 가렸더니 운영 주문 #4854 에서
    배송 중인 25,000원 추가결제를 "옛 주문이 살아 있습니다 — 반품으로 처리하세요"로
    지목했다. 판정 축은 도크와 같다 — ``superseded = has_repay and relation == "NEW"``
    (:func:`dock._household_facts`).

    Args:
        session: DB 세션.
        order_id: 이 수집분이 붙어 있는 FOMS 주문 id.
        exclude_link_ids: 지금 집의 링크 id 전부(형제 포함).
        since_at: 이 수집분의 수집 시각. 주면 각 행에 ``stale`` 을 채운다 —
            **새 결제를 받은 뒤로 옛 주문을 한 번도 안 읽었는가**(SPEC §5.4 R2′).

    Returns:
        ``{"link_count", "claim_code", "claim_label", "alive_rows", "stale_any"}``.
        붙은 주문이 없거나 **``NEW`` 집이 없으면** ``link_count == 0`` — 화면은 그때
        "네이버 주문 확인 안 됨"이라고 말한다(**"없습니다"라고 말하지 않는다**).
        추가결제만 함께 붙어 있는 주문도 여기 해당하며, 그게 맞다: 대체된 옛 주문이 없다.
    """
    empty = {"link_count": 0, "claim_code": "", "claim_label": "",
             "alive_rows": [], "stale_any": False,
             "claim_done_at": "", "refund_total": 0, "refund_known": False}
    try:
        oid = int(order_id)
    except (TypeError, ValueError):
        return empty
    facts = _naver_facts(session, [oid], exclude_link_ids=set(exclude_link_ids or set()),
                         relations=("NEW",))
    bucket = facts.get(oid)
    if not bucket:
        return empty
    since = since_at.isoformat() if hasattr(since_at, "isoformat") else ""
    rows = list(bucket.get("alive_rows") or [])
    stale_any = False
    for row in rows:
        # 읽은 시각이 새 결제 수집보다 이르면, 그 뒤로 이 옛 주문을 본 적이 없다는 뜻이다.
        row["stale"] = bool(since and row.get("read_at") and row["read_at"] < since)
        stale_any = stale_any or row["stale"]
    return {
        "link_count": int(bucket.get("link_count") or 0),
        "claim_code": bucket.get("claim_code") or "",
        "claim_label": bucket.get("claim_label") or "",
        "alive_rows": rows,
        "stale_any": stale_any,
        # 확정된 클레임의 도장 재료 — 화면은 `claim_label` 을 낼 때만 함께 읽는다.
        "claim_done_at": bucket.get("claim_done_at") or "",
        "refund_total": int(bucket.get("refund_total") or 0),
        "refund_known": bool(bucket.get("refund_known")),
    }


def pending_origin_cleanup(session, *, limit: int = ORIGIN_CLEANUP_LIMIT) -> dict[str, Any]:
    """재결제를 붙인 뒤 **아직 네이버에서 정리 안 된 옛 주문**을 전수로 모은다 (NVREPAY-02).

    :func:`origin_facts` 는 담당자가 **그 주문 pane 을 열었을 때만** 말한다. 그런데 옛
    주문을 취소·반품하지 않으면 고객은 같은 물건값을 두 번 낸 상태로 남고, 옛 주문은
    네이버에서 정산·발송이 그대로 돈다. **아무도 pane 을 안 열면 아무도 모른다** — 목록
    어디에도 그 수가 없었다. 이 함수는 그 수를 화면이 늘 말할 수 있게 한다.

    판정 술어는 pane 과 **같은 것**을 쓴다(:func:`_naver_facts` 의 ``relations=("NEW",)``).
    한 벌 더 쓰면 띠와 pane 이 다른 말을 한다. 재결제 집 자체는 관계 필터가 이미 걷어내므로
    ``exclude_link_ids`` 를 따로 넘기지 않는다.

    ``stale`` 은 **새 결제를 받은 뒤로 그 옛 주문을 한 번도 안 읽었는가**다(SPEC §5.4 R2′).
    기준 시각은 그 주문에 붙은 재결제 링크 중 **가장 늦게 수집된** 것이다 — 여러 번 붙였으면
    마지막 결제 이후를 봐야 한다.

    Args:
        session: DB 세션.
        limit: 돌려줄 최대 집 수.

    Returns:
        ``{"count", "rows", "truncated"}``. ``count`` 는 **자르기 전 전체 수**이고
        ``rows`` 는 ``{order_id, customer_name, status, link_id, external_order_no,
        amount_total, product_order_count, return_pending_count, dispatched, read_at,
        stale}`` 목록이다.
        재결제가 붙은 주문이 없거나 옛 주문이 전부 정리됐으면 ``count == 0``.
    """
    repay_rows = (session.query(ExternalOrderLink.order_id, ExternalOrderLink.created_at)
                  .filter(ExternalOrderLink.relation == "REPAY",
                          ExternalOrderLink.order_id.isnot(None))
                  .all())
    if not repay_rows:
        return {"count": 0, "rows": [], "truncated": False}
    since_by_order: dict[int, str] = {}
    for order_id, created_at in repay_rows:
        stamp = created_at.isoformat() if hasattr(created_at, "isoformat") else ""
        key = int(order_id)
        if stamp > since_by_order.get(key, ""):
            since_by_order[key] = stamp
    order_ids = sorted(since_by_order)

    facts = _naver_facts(session, order_ids, relations=("NEW",))  # perf-ok: 재결제 붙은 주문만
    pending: list[tuple[int, dict[str, Any]]] = []
    for order_id in order_ids:
        bucket = facts.get(order_id)
        if not bucket:
            continue
        since = since_by_order.get(order_id, "")
        for row in bucket.get("alive_rows") or []:
            row = dict(row)
            row["stale"] = bool(since and row.get("read_at") and row["read_at"] < since)
            pending.append((order_id, row))
    if not pending:
        return {"count": 0, "rows": [], "truncated": False}

    orders = {order.id: order for order in session.query(Order)
              .filter(Order.id.in_({oid for oid, _row in pending})).all()}  # perf-ok: 소수 batch
    rows = []
    # 손이 급한 것부터 — 미확인(stale)이 위, 그다음 최근 주문.
    for order_id, row in sorted(pending, key=lambda item: (not item[1]["stale"], -item[0])):
        order = orders.get(order_id)
        rows.append({
            "order_id": order_id,
            "customer_name": getattr(order, "customer_name", "") or "",
            "status": getattr(order, "status", "") or "",
            # 표시는 한글, 판정은 코드. 화면이 `MEASURE` 를 그대로 찍던 자리다(2026-09-04).
            "status_label": stage_label(getattr(order, "status", "")),
            "link_id": row.get("link_id"),
            "external_order_no": row.get("external_order_no"),
            "amount_total": int(row.get("amount_total") or 0),
            "product_order_count": int(row.get("product_order_count") or 0),
            # 반품이 **실제로 나갈** 건수(2026-09-02). 집 전체 수로 모달을 쓰면 분할 발송
            # 집에서 과대 진술이 된다 — 술어는 서버와 한 벌(`is_return_pending`).
            "return_pending_count": int(row.get("return_pending_count") or 0),
            "dispatched": bool(row.get("dispatched")),
            "read_at": row.get("read_at") or "",
            "stale": bool(row.get("stale")),
        })
    return {"count": len(rows), "rows": rows[:limit], "truncated": len(rows) > limit}
