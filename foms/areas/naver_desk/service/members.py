"""묶음 안 상품주문 줄과 금액 · 쿠폰 · 발송 수를 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.axes import extract_partial_cancel
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    extract_claim,
    is_money_back_claim,
)
from foms.areas.naver.service.claim_state import cancel_sendable, return_sendable
from foms.areas.naver.service.detail import unwrap_detail
from foms.areas.naver.service.household import product_class_known
from foms.areas.naver.service.link_state import _naver_dispatched_at
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.order_fields import is_addon_detail
from foms.areas.naver.service.run_view import _dispatch_time_text
from models import ExternalOrderLink


def _link_payment_amount(link: ExternalOrderLink) -> int:
    """상품주문 1건의 **결제 금액**(원). 못 읽으면 0 (T9).

    승인 모달이 "무엇에 얼마가 걸려 있나"를 줄로 재진술할 때 쓴다. 원본
    ``totalPaymentAmount`` 는 **결제 시점 값**이라 환불 예정액과 정확히 같지 않다
    (부분 환불·배송비) — 그래서 화면은 "환불액"이 아니라 **결제 금액**이라고 적는다.

    Args:
        link: 수집 링크.

    Returns:
        결제 금액(원). 값이 없거나 형식이 다르면 0.
    """

    # ``unwrap_detail`` 은 dict 가 아니면 빈 tuple 을 준다 — 예외를 안 던지므로 넓은
    # try 로 감싸지 않는다(로거 없는 broad catch 는 fail-open 인벤토리 게이트에 걸린다).
    _, product_order, _ = unwrap_detail(link.raw_snapshot or {})
    amount = (product_order or {}).get("totalPaymentAmount")
    return int(amount) if isinstance(amount, int) else 0


def _member_claim_view(link: ExternalOrderLink) -> dict[str, Any]:
    """상품주문 **1건**의 클레임·반품 상태 — 라인 표의 칸이 읽는 값 (NVCLAIM-ORDER-01 2차).

    이 칸이 없던 시절 어느 화면도 "이 집 4건 중 무엇이 반품됐고 무엇이 안 됐나"를 답하지
    못했다. 집 배지는 집계 하나였고 pane 의 반품 축(:func:`_return_axis_view`)은 **펼친
    링크 1건**만 봤다 — 황민철 집(ERP 5026)이 추가상품 3건만 환불된 채로 `반품 완료` 로
    읽힌 자리다.

    **코드가 판정 축이고 라벨은 표시 축이다**(``order_candidates.py`` CLAIM_CODE_LABELS
    주석, 2026-08-28). 그래서 화면이 분기할 값은 전부 여기서 **불리언으로** 굳혀 내보낸다 —
    템플릿이 ``claim_label`` 같은 한국어 문자열을 ``==`` 로 비교하면 낱말 한 번 손보는
    순간 분기가 조용히 죽는다.

    ``return_requested_at`` 은 **우리가 보낸 접수**다. 네이버가 말하는 상태
    (``claim_*``)와 **다른 사실**이라 한 칸에 합치지 않는다 — 이번 사고는 정확히 그 둘의
    틈이었다(우리는 4건 다 보냈다고 믿었고 네이버는 3건만 받았다).

    Args:
        link: 그 상품주문의 링크(**추가 조회 없음** — 이미 읽어 둔 원본만 판다).

    Returns:
        ``is_addon``(:func:`mapping.is_addon_detail` — 클레임 호출 순서를 가르는 축) ·
        ``claim_code``(네이버 원문 대문자, 없으면 빈 문자열) · ``claim_label`` ·
        ``claim_blocking`` · ``claim_pending``(확정 전) · ``return_requested_at``(KST).
    """

    snapshot = link.raw_snapshot or {}
    claim = extract_claim(snapshot)
    ours = (link.triage_state or {}).get("return") or {}
    ours_cancel = (link.triage_state or {}).get("fulfillment") or {}

    return {
        "is_addon": is_addon_detail(snapshot),
        # 우리가 보낸 **취소**(NVCLAIM-PARTIAL-01). ``return_requested_at`` 과 같은 규율 —
        # 네이버가 말하는 클레임 상태와 다른 사실이라 한 칸에 합치지 않는다. ``cancel_scope``
        # 는 ``partial``(그 라인만) / ``household``(집 전체) / 빈 문자열(옛 표식 = 집 전체).
        "cancel_requested_at": _dispatch_time_text(ours_cancel.get("canceled_at")),
        "cancel_scope": str(ours_cancel.get("cancel_scope") or ""),
        # 라인 단위 "보낼 수 있나" — 서버 술어 한 벌(모달 체크박스가 이 값으로 열린다).
        "cancel_sendable": cancel_sendable(link),
        "return_sendable": return_sendable(link),
        # 판정에 **근거가 있는가**(감사 F12). ``productClass`` 가 없는 옛 수집분은 코드가
        # 본품으로 보는데(안전측 기본값), 화면이 그걸 `본품` 이라고 **단정**하면 담당자는
        # 없는 사실을 읽는다. 그 집은 호출 순서가 사실상 `id.asc` 이고 반품 범위 검사도
        # 추가구성상품을 못 세므로, 사람이 그 사실을 알아야 판매자센터를 볼 수 있다.
        "product_class_known": product_class_known(link),
        "claim_code": str(claim["status"] or "").upper(),
        "claim_label": claim["label"],
        "claim_blocking": bool(claim["blocking"]),
        # 배지 색 축 — 끝난 취소도 빨강, 거부는 빨강이 아니다(R-8).
        "claim_money_back": is_money_back_claim(claim),
        # 요청·처리중 = 네이버가 아직 확정하지 않았다. `반품 요청` 과 `반품 완료` 를
        # 같은 색으로 칠하면 환불 전 건이 끝난 것으로 읽힌다(2026-08-28 유령 사고).
        "claim_pending": claim["phase"] in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS),
        "return_requested_at": _dispatch_time_text(ours.get("requested_at")),
        # 접수 **실패** 기록(T3). `last_error` 와 다른 축이다 — 그쪽은 사람이 `확인함`
        # 으로 닫는 통지고, 이쪽은 닫아도 남는 사실이다. 이 칸이 없으면 띠를 닫은 뒤
        # "이 본품은 반품 접수가 실패한 채다"를 말하는 화면이 다시 0곳이 된다.
        "return_failed_at": _dispatch_time_text(ours.get("failed_at")),
        "return_failed_reason": str(ours.get("failed_reason") or ""),
    }


def _member_rows(db, selected_group: Optional[dict]) -> list[dict[str, Any]]:
    """선택한 집의 **상품주문 행 단위** 목록 (설계 결정 5·7).

    네이버는 본품과 구성 옵션을 각각 다른 상품주문으로 준다. 예전 화면은 pane 이
    링크 1건이라 6건 묶음을 다 보려면 페이지를 6번 열어야 했다. 여기서 한 번에 편다.

    대조표를 2단으로 나누는 이유도 같다 — 집 단위 값(수취인·주소·결제)과 상품주문 행
    단위 값(옵션 원문·금액)은 단위가 다르다. 한 표에 섞으면 "네이버 1건 vs FOMS 묶음
    합계"로 어긋난다(03 감사 결함 #7).

    Args:
        db: 요청 스코프 DB 세션.
        selected_group: :func:`_group_queue` 가 만든 묶음(없으면 빈 목록).

    Returns:
        상품주문 행 목록(대표 먼저). 옵션 원문은 **자르지 않는다** — 사람이 이걸 보고
        규격을 채운다(도메인 규칙 6). ``partial_cancel`` 은 부분취소 잔여
        (:func:`extract_partial_cancel`) — ``is_partial`` 인 행만 화면이 원래 수량을 낸다.
    """

    if not selected_group:
        return []
    link_ids = list(selected_group.get("link_ids") or [])
    if not link_ids:
        return []
    links = {
        row.id: row
        for row in db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id.in_(link_ids))  # perf-ok: 한 집(최대 십수 건) batch
        .all()
    }
    rows: list[dict[str, Any]] = []
    for member in selected_group.get("members") or []:
        link = links.get(member["id"])
        if link is None:
            continue
        summary = summarize_snapshot(link.raw_snapshot)
        rows.append({
            "link_id": link.id,
            "external_id": link.external_id,
            "product": summary["product"],
            "options": summary["options"],
            "quantity": summary["quantity"],
            "amount": summary["amount"],
            "is_lead": member.get("is_lead", False),
            "place_confirmed": summary["place_confirmed"],
            # 쿠폰(2026-08-25) — 금액 옆에서 같이 읽혀야 하는 사실이다.
            "coupon_known": summary["coupon_known"],
            "coupon_count": summary["coupon_count"],
            "coupon_discount": summary["coupon_discount"],
            "coupon_seller_burden": summary["coupon_seller_burden"],
            # 부분취소 잔여(F-3) — 한 집에서 일부만 취소되면 지금 수량이 "원래 몇 개였는지"
            # 를 화면이 말하지 못했다. **초기값과 잔여값이 실제로 다른 행에서만** 낸다
            # (281/281 이 이 필드를 갖고 있어 존재 여부로 판정하면 전부 부분취소로 보인다).
            "partial_cancel": extract_partial_cancel(link.raw_snapshot or {}),
            # 라인별 클레임·반품 칸(NVCLAIM-ORDER-01 2차). 집 배지·집 반품 축과 **단위가
            # 다르다** — 이 표만이 "4건 중 어느 것이 안 됐나"를 말할 수 있다.
            **_member_claim_view(link),
        })
    return rows


def _coupon_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """집 전체의 쿠폰 합계 — 상세 머리에서 한 줄로 말하기 위한 값 (2026-08-25).

    행마다 따로 보면 "이 집에 쿠폰이 붙었나"를 사람이 암산해야 한다. 집이 6건씩 오는
    화면이라 그 암산이 실제로 안 된다.

    Args:
        rows: :func:`_member_rows` 결과.

    Returns:
        ``known``(전 행의 원본을 읽었는가) · ``count`` · ``discount`` · ``seller_burden``.
        한 행이라도 못 읽었으면 ``known=False`` 다 — 부분 합계를 전체인 양 말하지 않는다.
    """
    if not rows:
        return {"known": False, "count": 0, "discount": 0, "seller_burden": 0}
    return {
        "known": all(row.get("coupon_known") for row in rows),
        "count": sum(int(row.get("coupon_count") or 0) for row in rows),
        "discount": sum(int(row.get("coupon_discount") or 0) for row in rows),
        "seller_burden": sum(int(row.get("coupon_seller_burden") or 0) for row in rows),
    }


def _amount_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """집 전체의 **금액 합계** — 상품주문 표 맨 아래에서 한 줄로 말하기 위한 값.

    행마다 금액은 나오는데 합계가 없어서 담당자가 3~6줄을 암산했다(2026-09-02 요청).
    합계는 표에 찍힌 ``금액`` 열(상품주문별 ``totalPaymentAmount``)을 그대로 더한 값이다
    — 화면에 없는 축을 새로 만들지 않는다.

    Args:
        rows: :func:`_member_rows` 결과.

    Returns:
        ``known``(전 행의 금액을 읽었는가) · ``total`` · ``quantity_total``
        · ``has_remain``(부분취소가 섞였는가) · ``remain_total``(그 경우의 잔여 합계).
        한 행이라도 금액이 ``None`` 이면 ``known=False`` 다 — 부분 합계를 전체인 양
        말하지 않는다(쿠폰 합계와 같은 규율).
    """
    if not rows:
        return {"known": False, "total": 0, "quantity_total": 0,
                "has_remain": False, "remain_total": 0}
    known = all(row.get("amount") is not None for row in rows)
    total = sum(int(row.get("amount") or 0) for row in rows)
    quantity_total = sum(int(row.get("quantity") or 0) for row in rows)
    has_remain = any((row.get("partial_cancel") or {}).get("amount_partial")
                     for row in rows)
    remain_total = 0
    for row in rows:
        partial = row.get("partial_cancel") or {}
        if partial.get("amount_partial"):
            remain_total += int(partial.get("remain_amount") or 0)
        else:
            remain_total += int(row.get("amount") or 0)
    return {
        "known": known,
        "total": total,
        "quantity_total": quantity_total,
        "has_remain": has_remain,
        "remain_total": remain_total,
    }


def _dispatched_count(links: list[ExternalOrderLink]) -> int:
    """이 링크들 중 **이미 발송처리가 나간** 상품주문 수.

    발송 표식은 링크(상품주문)마다 찍힌다 —
    :func:`fulfillment.dispatch_order` 가 건별로 성공/실패하기 때문에 한 집이
    "3건 중 2건만 나간" 상태로 남을 수 있다. 화면이 이 사실을 집 단위로 세지 않으면
    어느 형제로 상세를 열었느냐에 따라 취소 버튼이 있기도 없기도 한다(리뷰 M-4).

    Args:
        links: 한 집의 링크 목록.

    Returns:
        ``dispatched_at`` 표식이 있는 링크 수.
    """
    return sum(1 for row in links
               if ((row.triage_state or {}).get("fulfillment") or {}).get("dispatched_at"))


def _dispatched_any(links: list[ExternalOrderLink]) -> bool:
    """이 집에서 **하나라도 발송이 나갔나** — 취소/반품 갈래를 가르는 값.

    :func:`_dispatched_count` 와 달리 **신호를 둘 본다.** 우리 표식만 세면 판매자센터에서
    사람이 직접 발송한 집을 못 본다 — 그 집에서 화면은 취소 버튼을 열어 주고 반품 버튼은
    안 냈다. 정작 같은 화면의 정리 띠·관계 블록은 네이버 원본을 읽어 그 집을 "반품 건"
    이라고 부르고 있었다(2026-09-01 사용자 신고).

    서비스 쪽은 이미 두 신호를 본다 — :func:`fulfillment.is_return_pending`,
    ``dispatch_order``, ``_approve_returns``. 취소만 우리 표식뿐이었고 이 함수가 그 축을
    화면에서 맞춘다(``cancel_order`` 도 같은 날 두 신호로 고쳤다).

    Args:
        links: 한 집의 링크 목록.

    Returns:
        우리 표식이든 네이버 원본이든 발송 흔적이 하나라도 있으면 True.
    """

    return any(((row.triage_state or {}).get("fulfillment") or {}).get("dispatched_at")
               or _naver_dispatched_at(row)
               for row in links)


def _canceled_ours(link: ExternalOrderLink) -> bool:
    """우리가 취소 표식(``fulfillment.canceled_at``)을 찍은 상품주문인가.

    범위(``cancel_scope``)를 가리지 않는다 — 집 전체든 일부든 취소한 라인은 발주확인·
    발송 건수에서 빠진다(NVCLAIM-PARTIAL-01 결정 5: 서버 ``confirm_place_order``·
    ``dispatch_order`` 도 취소 표식 라인을 제외하고 보낸다).

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        취소 표식이 있으면 True.
    """
    return bool(((link.triage_state or {}).get("fulfillment") or {}).get("canceled_at"))
