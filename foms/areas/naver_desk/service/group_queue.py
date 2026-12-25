"""모아 둔 연결 줄을 처리할 묶음으로 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_approve import is_cancel_approvable, is_return_approvable
from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.claim_reasons import CLOSE_NOW_RELATIONS
from foms.areas.naver.service.claim_state import (
    addon_return_gap,
    cancel_lock,
    cancel_sendable,
    claim_blocked_rows,
    is_partial_canceled,
    is_purchase_decided,
    is_return_pending,
    return_sendable,
)
from foms.areas.naver.service.household import household_exchange_in_flight, is_dispatch_pending, is_place_pending
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.promotion import is_promotable
from foms.areas.naver.service.return_reject import is_return_rejectable
from foms.areas.naver_desk.schemas.labels import PAGE_SIZE
from foms.areas.naver_desk.service.axis_views import _place_view
from foms.areas.naver_desk.service.history_axes import _household_claim
from foms.areas.naver_desk.service.members import (
    _canceled_ours,
    _dispatched_any,
    _dispatched_count,
    _link_payment_amount,
)
from foms.areas.naver_desk.service.order_facts import order_has_spec_rows
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink


def _group_queue(links: list[ExternalOrderLink], orders: dict,
                 *, truncated: bool, limit: Optional[int] = None,
                 orders_loaded: bool = True) -> list[dict[str, Any]]:
    """확인 대기 링크를 **한 집 = 한 줄**로 묶는다 (T14-C).

    네이버는 본품과 구성 옵션을 각각 다른 상품주문으로 준다. 링크 1건 = 1행으로 두면
    같은 사람 이름이 3~4번 반복돼 몇 집이 밀렸는지 세지 못한다. 묶음 판정은 주문 생성과
    **같은 키**(:func:`mapping.group_key`)를 쓴다 — 화면과 실제 생성 결과가 갈리면
    "한 줄인데 주문 2건" 같은 사고가 난다.

    대표(본품)는 금액 최대 건이다(``map_group`` 규칙과 동일 — 0원 구성이 대표가 되면
    목록에 길이추가 옵션이 제목으로 뜬다).

    Args:
        links: 확인 대기 링크(최신순).
        orders: ``{order_id: Order}`` — FOMS 현재 값 우선 표시용.
        truncated: 조회 상한에 걸렸는지. 걸렸으면 마지막 묶음은 잘렸을 수 있어 버린다.
        limit: 돌려줄 묶음 수 상한(기본 :data:`PAGE_SIZE`). 호출자가 잘림을 알아채려면
            ``PAGE_SIZE + 1`` 을 주고 길이를 보면 된다.
        orders_loaded: ``orders`` 가 **실제로 읽힌** 값인가. 얇은 경로(nav 뱃지)는 주문을
            안 읽으므로 빈 dict 가 오는데, 그때 규격 유무를 ``False`` 로 적으면 화면이
            "규격이 없다"고 **틀린 말**을 들고 있게 된다(지금은 읽는 곳이 없어 무해하지만
            값이 틀린 것은 그대로다 — 2026-09-09 CEO 리뷰 low). 안 읽었으면 ``None``
            (모른다)으로 두고 ``next_step`` 도 비운다.

    Returns:
        묶음 목록(최신 수집순). 각 항목은 대표 정보 + 구성 링크 목록.
    """
    # 집 키는 워커와 **같은 함수**로 만든다. 예전에는 여기서 group_key 를 직접 부르고
    # 실패 폴백을 따로 적어 뒀는데, `household_key` 에만 있던 두 번째 폴백(키가 통째로
    # 비면 링크 단독으로 센다)이 화면에는 없었다 — 서로 다른 빈 원본이 화면에서만 한 집으로
    # 붙어 보이고 워커는 따로 처리하는 갈라짐이었다(리뷰 L-1). 폴백을 한 벌만 둔다.

    groups: dict[tuple, list[ExternalOrderLink]] = {}
    order_of_key: list[tuple] = []
    for link in links:
        key = household_key(link)
        if key not in groups:
            groups[key] = []
            order_of_key.append(key)
        groups[key].append(link)

    if truncated and order_of_key:
        # 상한에 걸리면 마지막 묶음은 구성 일부만 실려 왔을 수 있다 — 반쪽을 보여주느니 뺀다.
        order_of_key.pop()

    queue: list[dict[str, Any]] = []
    for key in order_of_key[:(limit if limit is not None else PAGE_SIZE)]:
        members = groups[key]
        lead = max(members, key=lambda row: (summarize_snapshot(row.raw_snapshot)["amount"] or 0,
                                             -row.id))
        order = orders.get(int(lead.order_id or 0))
        lead_summary = summarize_snapshot(lead.raw_snapshot)
        rest = [row for row in members if row.id != lead.id]
        # summarize_snapshot 은 원본 JSON 을 푸는 일이라 공짜가 아니다 — 멤버당 1회만 부르고
        # 아래 표식(클레임·발주)들이 같은 결과를 나눠 쓴다.
        ordered_summaries = [summarize_snapshot(row.raw_snapshot) for row in [lead, *rest]]
        member_summaries = ordered_summaries
        # 집 배지는 **집계**다(T5). 재료는 표시 순서(대표 먼저) 그대로 — 부분 상태가 아닐 때
        # 되돌아갈 라인 라벨이 예전 first-non-empty 값과 같아야 한다.
        household_claim = _household_claim(
            [extract_claim(row.raw_snapshot or {}) for row in [lead, *rest]],
            fallback_label=next((s["claim_label"] for s in member_summaries
                                 if s["claim_label"]), ""))
        dispatched_n = _dispatched_count(members)
        # 발송처리가 **실제로 나갈** 건수. 술어는 서버와 한 벌
        # (:func:`fulfillment.is_dispatch_pending` — 우리 표식 + 네이버 원본 sendDate).
        # `member_count - dispatched_count` 로 재진술하면 판매자센터에서 사람이 직접 보낸
        # 형제를 안 빼서 "3건 보냅니다"라고 읽히는데 서버는 1건만 보낸다. 불가역 경로의
        # 과대 진술이라 그 자체가 사고다(설계서 2026-08-29 §7-E).
        # 우리가 취소한 라인은 발송 대상에서 빠진다(결정 5 — 서버 dispatch_order 와 한 벌).
        dispatch_pending_n = sum(1 for row in members
                                 if is_dispatch_pending(row) and not _canceled_ours(row))
        # 구매자가 네이버에서 직접 낸 클레임이 걸린 라인도 발송 대상이 아니다
        # (NVCLAIM-PARTIAL-02, 2026-09-14 — 서버 ``dispatch_order`` 와 한 벌).
        # 우리가 낸 부분 취소와 **따로** 센다: 화면이 '클레임 N건은 빼고 보냅니다' 를
        # 말하는 근거이고, 두 축을 합치면 담당자가 누가 취소했는지 못 읽는다.
        claim_blocked = claim_blocked_rows(members)
        dispatch_claim_excluded_n = sum(
            1 for row in claim_blocked
            if is_dispatch_pending(row) and not _canceled_ours(row))
        dispatch_pending_n -= dispatch_claim_excluded_n

        queue.append({
            "id": lead.id,
            # 묶음키 그대로 — 호출자가 이 집에 다른 판정(형제까지 본 클레임 등)을 붙일 때 쓴다.
            "key": key,
            "external_id": lead.external_id,
            # 네이버 주문번호 — 목록에서 집을 찾는 유일한 확실한 열쇠다(화면 글자에는
            # 안 나오고 '주문 #N' 배지는 FOMS 주문 id 라 서로 다른 번호다).
            "external_order_no": lead.external_order_no or "",
            # 목록은 접수순 정렬이라 **날짜·시각**은 필요하지만 초와 연도는 아무 결정도
            # 바꾸지 않는다. 이름 줄 오른쪽에 붙는 값이라 19자를 그대로 쓰면 긴 고객명이
            # 잘린다(2026-08-23 CEO 검수). 상세·이력 표의 시각 표기는 그대로 둔다.
            "created_at": format_datetime_kst(lead.created_at, "%m-%d %H:%M"),
            # 정렬 전용 원본 시각. 화면 문자열("%m-%d %H:%M")로 정렬하면 **연말에 뒤집힌다**
            # (12-31 > 01-02). 렌더에는 쓰지 않는다.
            "created_sort": lead.created_at,
            "customer_name": (getattr(order, "customer_name", None)
                              or lead_summary["customer_name"]),
            "product": lead_summary["product"],
            "order_id": lead.order_id,
            "sync_status": lead.sync_status,
            "count": len(members),
            "extra_count": len(rest),
            # 집 배지는 **집계**다(T5, NVCLAIM-ORDER-01). 예전에는 첫 라벨을 그대로 썼고,
            # 4건 중 3건만 반품된 집이 `반품 완료` 로 떠서 담당자가 집을 끝난 것으로 읽었다
            # (2026-09-01 황민철 — 본품 1건 미환불). 판정은 ``claim_code`` 로 한다.
            "claim_label": household_claim["claim_label"],
            "claim_code": household_claim["claim_code"],
            "claim_kind": household_claim["claim_kind"],
            # 우리가 **일부 취소**한 라인의 클레임은 집을 잠그지 않는다(NVCLAIM-PARTIAL-01
            # 결정 5) — 그 클레임은 우리가 낸 것이고 남은 라인은 발주확인·발송을 계속한다.
            "claim_blocking": any(s["claim_blocking"]
                                  for s, row in zip(ordered_summaries, [lead, *rest])
                                  if not is_partial_canceled(row)),
            "claim_money_back": any(s["claim_money_back"] for s in member_summaries),
            # 발주확인은 상품주문 단위다 — 하나라도 남아 있으면 그 집은 "발주확인 전"이다(T16-A).
            # 우리가 취소한 라인은 세지 않는다(결정 5 — 서버 confirm_place_order 도 뺀다).
            "place_pending": any(not _place_view(row)["confirmed"]
                                 for row in members if not _canceled_ours(row)),
            # 관계 축(추가결제·재결제) — 이 값은 **배지 라벨**이다. 붙이기는 집 전체를 함께
            # 붙이지만(attach_link_to_order) 백필 전 데이터는 형제 일부만 값이 있을 수 있어
            # 멤버 전체를 본다. 둘이 섞이면 ADDON 을 대표로 적는다 — **표기 우선순위일 뿐**
            # 버튼 동작은 바꾸지 않는다(옛 주석은 "ADDON 이 더 강한 제약"이라 했는데,
            # close_now 대상이 ADDON 뿐이라 사실이 아니다 — D1 개정 2026-08-24).
            # 아래 close_now 는 **집 전체**를 보므로 섞인 집은 어차피 close_now 가 아니다.
            "relation": ("ADDON" if any((row.relation or "") == "ADDON" for row in members)
                         else next((row.relation for row in members
                                    if (row.relation or "") == "REPAY"), "")),
            # 발주확인 전에도 발송처리 버튼을 열지 여부는 **집 전체가** CLOSE_NOW_RELATIONS 일
            # 때만이다(서버 dispatch_order 와 **같은 상수·같은 all 규칙** — any 로 두면
            # 섞인 집의 NEW 형제까지 발주확인 없이 나간다). 튜플을 여기 손으로 다시 적으면
            # 다음 개정에서 서버와 화면이 조용히 갈린다 — 실제로 갈릴 뻔했다(D1 개정
            # 2026-08-24: REPAY 를 뺄 때 이 자리가 하드코딩이었다).
            "close_now": all((row.relation or "").upper() in CLOSE_NOW_RELATIONS
                             for row in members),
            # 우리가 취소한 집은 더 손대지 않는다 — 버튼·모달·발주확인 전 탭에서 함께 뺀다.
            # 뜻은 **집 잠금**이다(NVCLAIM-PARTIAL-01): 집 전체 취소(옛 표식 포함)거나
            # 모든 라인이 취소됐을 때만 참. 일부 취소는 라인만 빼고 집은 열어 둔다(결정 5).
            "canceled": cancel_lock(members),
            # 취소를 **실제로 보낼 수 있는** 라인 수 — 서버 술어 한 벌
            # (:func:`fulfillment.cancel_sendable`). 반품의 `return_sendable_count` 와 같은 규율.
            "cancel_sendable_count": sum(1 for row in members if cancel_sendable(row)),
            # 취소 축의 범위 규격(FAQ 3880, 결정 4 — 안전측): 보낼 수 있는 전부를 대상으로
            # 잡았을 때 함께 가지 않는 추가구성상품. 서버가 0건 전송으로 거절하는 조건이다.
            "cancel_scope_gap": [row.external_id for row in addon_return_gap(
                members, [row for row in members if cancel_sendable(row)])],
            # 우리가 **일부 취소**한 라인 수 — 화면이 "N건은 취소됨" 을 말하는 근거.
            "canceled_partial_count": sum(1 for row in members if is_partial_canceled(row)),
            # 발송처리는 **상품주문(링크)마다** 찍힌다 — 워커가 건별로 성공/실패해서 한 집이
            # 부분 발송으로 남을 수 있다. pane 이 링크 1건의 표식만 보면 어느 형제로 열었느냐에
            # 따라 취소 버튼이 있기도 없기도 한다(리뷰 M-4). 판정을 집 단위로 한 번만 한다.
            #  · dispatched      = 집 전체가 나갔다(워커 dispatch_order 가 전부 skip 하는 상태)
            #  · dispatched_any  = 하나라도 나갔다(취소는 이 순간부터 반품 흐름 — 서버가 거절한다)
            "dispatched_count": dispatched_n,
            # `dispatched` 는 **우리가 다 보냈나**로 남긴다(2026-09-02 재확인). 두 신호로
            # 바꾸면 판매자센터가 보낸 집이 초록 '발송처리 완료' 배지로 덮이고, 잠금 사유
            # (누가·언제 보냈나 + "판매자센터에서 확인하세요")를 말하던 자리가 사라진다 —
            # 그 문장이 2026-08-26 T5 의 결과물이다. 네이버 신호는 `naver_sent_at`(잠금)과
            # `dispatch_pending_count`(건수)가 각각 맡는다.
            "dispatched": dispatched_n == len(members) and bool(members),
            # 갈래 판정은 **두 신호**다(우리 표식 + 네이버 원본) — `dispatched_count` 는
            # "우리가 눌러서 나간 수"라 뜻이 다르다. 섞으면 발송처리 모달 재진술이 흔들린다.
            "dispatched_any": _dispatched_any(members),
            # 모달 재진술이 읽는 값(위 계산 자리의 주석 참조) — 화면이 약속하는 건수는
            # 서버가 보낼 건수와 **같은 술어**에서 나온다.
            "dispatch_pending_count": dispatch_pending_n,
            # 구매자 클레임 때문에 뺀 건수 — 화면이 "클레임 N건은 빼고 보냅니다" 로
            # 말하는 근거(벌크 띠의 ``claim_excluded`` 와 같은 뜻·같은 문장).
            "dispatch_claim_excluded_count": dispatch_claim_excluded_n,
            # **발송 축 전용 잠금**(NVCLAIM-PARTIAL-02). 집 잠금(``claim_blocking``)은
            # 주문 만들기·발주확인·취소 버튼도 함께 닫는데, 발송만은 남은 라인이 있으면
            # 열려야 한다 — 판매자센터가 그걸 허용하고 서버 ``dispatch_order`` 도
            # 2026-09-14 부터 남은 라인만 보낸다. 보낼 것이 하나도 없을 때만 참이다.
            "dispatch_claim_locked": bool(claim_blocked) and dispatch_pending_n == 0,
            # 주문 만들기가 **실제로 옮길** 형제 수. 집 전체 수(count)로 재진술하면 이미
            # 주문이 붙은 형제까지 세어 "3건을 주문 1건으로" 라고 읽히는데 서버는 2건만
            # 옮긴다(리뷰 M-2). 술어는 promotion 모듈 한 벌을 그대로 쓴다.
            "promotable_count": sum(1 for row in members if is_promotable(row)),
            # 발주확인이 **실제로 나갈** 건수. 서버 confirm_place_order 는 이미 확인된
            # 형제를 빼고 보낸다 — 집 전체 수로 재진술하면 과대 진술이 된다(계약 §0-2).
            # 우리가 취소한 라인은 세지 않는다(결정 5 — 서버도 취소 표식 라인을 뺀다).
            "place_pending_count": sum(1 for row in members
                                       if is_place_pending(row) and not _canceled_ours(row)),
            # 반품 접수가 **실제로 나갈** 건수(T8-S1). 술어는 서버와 한 벌
            # (:func:`fulfillment.is_return_pending`) — 부분 발송 집에서 집 전체 수로
            # 재진술하면 "3건 반품 접수합니다"라고 읽히는데 서버는 나간 1건만 보낸다.
            # **불가역 경로라 그 과대 진술이 그대로 사고다**(2026-08-27 CEO 지적).
            "return_pending_count": sum(1 for row in members if is_return_pending(row)),
            # 반품 접수가 **정말 나갈** 건수(T6). ``return_pending_count`` 와 다르다 —
            # 그쪽은 우리 표식만 보는 멱등 판정이라, 형제가 이미 클레임에 걸려 서버
            # 라인 가드가 거절할 건까지 센다. 버튼·모달은 **이 값**에 건다
            # (:func:`fulfillment.return_sendable` — 서버와 한 벌).
            "return_sendable_count": sum(1 for row in members if return_sendable(row)),
            # 구매확정이라 네이버가 클레임을 안 받는 건수(2026-09-22). 버튼을 닫는 일은
            # 이미 ``is_return_pending`` 이 하고, 이 값은 **왜 닫혔는지 적기 위한 것**이다 —
            # 숫자가 없으면 화면은 "보낼 상품주문이 없습니다"라는 틀린 이유를 말한다.
            "purchase_decided_count": sum(1 for row in members if is_purchase_decided(row)),
            # 진행 중인 교환이 있는 집은 반품을 보내지 않는다(안전측). 화면 술어를
            # ``claim_blocking`` 으로 대신하면 안 된다 — 그쪽은 ``BLOCKING_CLAIM_STATUSES``
            # 라 ``EXCHANGE_*`` 를 담지 않아 서버보다 느슨하다(mapping.py:429).
            "exchange_in_flight": household_exchange_in_flight(members),
            # **범위 규격**(판매자센터 FAQ 3880, 감사 F2): 본품을 반품하려면 그 집의
            # 추가구성상품이 전부 처리돼 있어야 한다. 서버는 이 조건이 깨지면 한 건도
            # 안 보내고 거절하므로(:func:`fulfillment.addon_return_gap`), 화면도 같은
            # 술어로 버튼을 닫는다 — 갈리면 열린 버튼이 예외를 받는다. 대상 범위는
            # 서버가 고르는 것과 같은 술어(`return_sendable`)로 만든다.
            "return_scope_gap": [row.external_id for row in addon_return_gap(
                members, [row for row in members if return_sendable(row)])],
            # 거부가 **실제로 나갈** 건수(T8-S3). 접수와 같은 규율로 서버 술어
            # (:func:`fulfillment.is_return_rejectable`)를 그대로 쓴다 — 보류 걸린 건과
            # 이미 처리한 건은 여기서 빠진다.
            "return_rejectable_count": sum(1 for row in members if is_return_rejectable(row)),
            # 승인이 **실제로 나갈** 건수(T9). 거부와 같은 규율로 서버 술어를 그대로 쓴다.
            # 반품 승인은 ``return_awaiting_approval`` 이 아니라 이 술어에 건다 — 그 목록은
            # **우리가 접수한 건**만 담아서, 고객이 먼저 낸 반품(독립 승인의 주 대상)이
            # 통째로 빠진다.
            "cancel_approvable_count": sum(1 for row in members if is_cancel_approvable(row)),
            "return_approvable_count": sum(1 for row in members if is_return_approvable(row)),
            # 모달이 **건수가 아니라 목록**을 재진술한다(CEO 판정 2026-09-01). 집 하나에
            # 상품주문이 여럿이고 이 프로젝트는 집 묶기에서 이미 데였다 — "3건"만 쓰면
            # 살아 있어야 할 라인이 섞여도 사람이 못 본다. 금액은 결제 시점 값이라
            # 환불 예정액과 정확히 같지는 않다(부분 환불·배송비) — 그래서 화면이
            # "결제 금액"이라고 적는다.
            "cancel_approve_targets": [
                {"external_id": row.external_id,
                 "amount": _link_payment_amount(row)}
                for row in members if is_cancel_approvable(row)],
            "return_approve_targets": [
                {"external_id": row.external_id,
                 "amount": _link_payment_amount(row)}
                for row in members if is_return_approvable(row)],
            # 이미 우리가 접수한 건수 — 버튼을 닫고 "접수함"을 말하는 근거.
            "return_requested_count": sum(
                1 for row in members
                if ((row.triage_state or {}).get("return") or {}).get("requested_at")),
            # 승인까지 끝난 건수 (T8-S2).
            "return_approved_count": sum(
                1 for row in members
                if ((row.triage_state or {}).get("return") or {}).get("approved_at")),
            # **접수는 됐는데 승인이 안 된 건** — 이 상태가 제일 위험하다. 아무도 말 안 하면
            # 환불이 안 나간 채 잊힌다. 사유(보류·상태 미도달·호출 실패)를 함께 낸다.
            "return_awaiting_approval": [
                {"external_id": row.external_id,
                 "reason": str((((row.triage_state or {}).get("return") or {})
                                .get("approve_skipped_reason")) or "")}
                for row in members
                if (((row.triage_state or {}).get("return") or {}).get("requested_at")
                    and not ((row.triage_state or {}).get("return") or {}).get("approved_at")
                    and (((row.triage_state or {}).get("return") or {})
                         .get("approve_skipped_reason")))
            ],
            # 우리 취소 호출이 **고객 클레임에 밀린** 상품주문 (2026-09-04). 빨간 실패가
            # 아니라 "다음 할 일은 승인"이라는 안내다 — 승인 전까지 환불은 안 나가고,
            # 접수된 사유도 우리가 고른 값이 아니라 고객이 고른 값이라 삼키면 안 된다.
            # 승인이 끝난 상품주문은 목록에서 빠진다(할 일이 없으면 말하지 않는다).
            "cancel_superseded": [
                {"external_id": row.external_id,
                 "status": str((((row.triage_state or {}).get("cancel") or {})
                                .get("superseded_status")) or ""),
                 "note": str((((row.triage_state or {}).get("cancel") or {})
                              .get("superseded_note")) or "")}
                for row in members
                if ((((row.triage_state or {}).get("cancel") or {}).get("superseded_at"))
                    and not ((row.triage_state or {}).get("cancel") or {}).get("approved_at"))
            ],
            # 주문 만들기 POST 가 나갈 링크. 대표(최고금액)가 **이미 주문을 가진** 집에서
            # 대표 id 로 보내면 promote_link_to_order 가 그 주문을 멱등 반환만 하고
            # 형제는 하나도 안 옮긴다 — 화면은 "N건을 옮깁니다" 라고 말한 뒤 0건이 움직인다
            # (2026-08-23 CEO 검수 상). 승격 대상 중 최고금액 건을 기준으로 보낸다.
            "promotable_lead_id": next(
                (row.id for row, _ in sorted(
                    ((row, summary) for row, summary in zip([lead, *rest], ordered_summaries)
                     if is_promotable(row)),
                    key=lambda pair: (pair[1]["amount"] or 0, -pair[0].id), reverse=True)),
                None),
            # 집의 발송기한은 멤버 중 **가장 이른 값**이다 — 이력 탭
            # (:func:`_history_shipping_due`, 계약 §2.2)과 같은 규칙. 예전에는 첫 값을
            # 그대로 썼는데(first-wins), 멤버 순서는 대표(최고금액) 우선이라 기한과 아무
            # 상관이 없다. 그래서 같은 집이 두 화면에서 다른 날짜를 말할 수 있었고,
            # `임박순` 정렬(:func:`_sort_groups`)이 이 값을 키로 쓰므로 **더 급한 집이
            # 아래로 내려간다** — 기한을 넘기면 네이버가 자동 취소하는 축이라 그 어긋남이
            # 그대로 손실이다. 값은 ISO 날짜 문자열이라 사전순 최소 = 가장 이른 날짜다.
            "shipping_due": min((s["shipping_due"] for s in member_summaries
                                 if s["shipping_due"]), default=""),
            # CS 가 다음에 할 일을 목록에서 바로 알아보게 한다. 주문을 안 읽은 얇은
            # 경로에서는 아무 말도 안 한다 — "규격 입력"이라고 적으면 그건 거짓이다.
            "next_step": (("주문 만들기" if not lead.order_id
                           else ("규격 입력" if not order_has_spec_rows(order) else ""))
                          if orders_loaded else ""),
            # 규격 유무는 **값 축으로 따로** 낸다. 화면이 위 ``next_step`` 문자열을
            # 비교해 규격 유무를 읽으면 낱말을 다듬는 순간 조용히 어긋난다.
            # ``None`` 은 "모른다"다(얇은 경로) — ``False``("규격 없음")와 다른 뜻이다.
            "spec_filled": order_has_spec_rows(order) if orders_loaded else None,
            "link_ids": [row.id for row in members],
            # 펼침 목록도 **대표 먼저** — 사람이 처음 보는 줄이 0원 구성 옵션이면 본품을
            # 찾아 헤맨다(map_group·도크와 같은 순서 규칙).
            "members": [
                {"id": row.id,
                 "product": summary["product"],
                 "place_confirmed": summary["place_confirmed"],
                 "is_lead": row.id == lead.id}
                for row, summary in zip([lead, *rest], ordered_summaries)
            ],
        })
    return queue
