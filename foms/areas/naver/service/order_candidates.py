"""네이버 주문에 붙일 만한 우리 주문을 찾는다."""

from __future__ import annotations

import logging

from datetime import timedelta
from typing import Any, Optional

from sqlalchemy import or_

from foms.areas.naver.service.claim_aggregate import recommended_relation
from foms.areas.naver.service.household_facts import (
    CANDIDATE_LIMIT,
    CANDIDATE_WINDOW_DAYS,
    NAME_SCAN_CAP,
    SCORE_ADDRESS_ONLY,
    SCORE_NAME_ADDRESS,
    SCORE_NAME_ONLY,
    SCORE_ORDERER_PHONE,
    SCORE_RECIPIENT_PHONE,
    SEARCH_LIMIT,
    SEARCH_MIN_LEN,
    SEARCH_SCAN_CAP,
    _name_match_key,
    _snapshot_keys,
    household_facts,
)
from foms.areas.naver.service.origin_facts import _naver_facts
from foms.areas.naver.service.repay_marks import stage_label
from foms.areas.naver.service.repay_reconcile import deposit_guidance
from foms.services.common.address_query import match_key as address_match_key, unit_address_key as _unit_address_key
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate
from foms.services.erp_display import erp_deposit_amount_from_structured, erp_shipping_price_from_structured
from foms.services.order_payment_history import last_deposit_changes
from foms.services.orders.soft_delete import read_order_trash
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink, Order

logger = logging.getLogger(__name__)


def _order_view(order: Order, *, score: int, reason: str,
                link_count: int, facts: Optional[dict[str, Any]] = None,
                new_amount: int = 0, current_claim_code: str) -> dict[str, Any]:
    """후보 1건을 화면용 dict 로 편다.

    Args:
        order: 후보 주문.
        score: 매칭 점수(검색 경로는 0 — 점수 축이 없다).
        reason: 무엇으로 걸렸는지 한 낱말.
        link_count: 이 주문에 붙어 있는 네이버 링크 수.
        facts: :func:`_naver_facts` 가 낸 **후보 주문에 붙은 네이버 링크 전체의 사실**.
            없으면 빈 dict.
        new_amount: 지금 집(붙이려는 수집분) 금액 합.
        current_claim_code: 지금 집의 클레임 집계 코드(:func:`household_facts`).
            **필수 키워드**다 — 빠뜨린 호출이 조용히 옛(후보 단독) 판정으로 떨어지면
            2026-09-07 사고가 그대로 재발한다.

    Returns:
        후보 표 1행 dict.
    """
    facts = facts or {}
    trash = read_order_trash(order)
    old_amount = int(facts.get("amount_total") or 0)
    # 이미 읽힌 행의 JSONB 에서 파생만 한다 — 추가 조회 없음.
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    return {
        "order_id": int(order.id),
        "customer_name": order.customer_name,
        # 우리 담당자(2026-09-30) — 새 수집분은 주문이 없어 담당자가 없다. 붙일 후보 주문의
        # 담당자가 "누구에게 물어볼지"를 말한다. 공백뿐이면 지정 안 된 것.
        "manager_name": (getattr(order, "manager_name", None) or "").strip() or None,
        "phone": order.phone,
        "address": order.address,
        "product": order.product,
        "received_date": order.received_date,
        "status": order.status,
        # 표시는 한글, 판정은 코드(`status`). 템플릿은 코드로만 분기한다.
        "status_label": stage_label(order.status),
        # 휴지통에 있는 주문인가(2026-09-07). 모집단에 넣되 **숨기지 않고 말한다** —
        # 붙이기는 서버가 거절하므로 화면도 같은 조건에서 버튼을 닫는다(한쪽만 열면
        # 눌린 버튼이 "붙일 주문을 찾을 수 없습니다"라는 엉뚱한 말을 받는다).
        # 판정·형식 모두 `read_order_trash` 한 벌을 쓴다(2026-09-07) — pane 머리줄·유령
        # 폐기 블록과 **같은 문자열**이 나와야 담당자가 두 화면을 견줄 수 있다.
        "trashed": trash["trashed"],
        "trashed_at": trash["trashed_at_text"],
        "payment_amount": order.payment_amount,
        "score": score,
        "reason": reason,
        # 이미 네이버 수집분이 붙어 있는 주문인지(재결제·추가결제 판단에 쓰인다).
        "naver_link_count": link_count,
        # --- R-1(2026-08-25): 판정 근거 2열 ---
        # ② 이 주문에 붙은 네이버 수집분이 취소됐는가 — 재결제/추가결제를 가르는 결정 신호.
        # **코드가 판정 축이고 라벨은 표시 축이다** — 템플릿은 코드로만 분기한다.
        "naver_claim_code": facts.get("claim_code") or "",
        "naver_claim_label": facts.get("claim_label") or "",
        # **지금 집**(붙이려는 수집분)의 집계 — 표 한 화면 안의 모든 행이 같은 값이다
        # (집은 하나뿐이므로). 템플릿이 '왜 재결제인지' 를 이 코드로 가른다.
        # 라벨은 싣지 않는다: 아무도 안 읽는 한국어 낱말을 payload 에 남기면 다음 사람이
        # 그걸로 분기한다 — 2026-08-28 회귀의 재료다(표시는 코드로 다시 만든다).
        "current_claim_code": str(current_claim_code or ""),
        # 신호 문구와 **버튼 강조**가 같은 판정을 읽게 한다(2026-09-04). 키는 **하나**다 —
        # 같은 값에 이름을 둘 붙이면 한쪽만 고치는 경로가 열리고, 그러면 화면이 `재결제
        # 신호` 라고 적어 놓고 추가결제 버튼을 강조하던 그 결함이 그대로 돌아온다.
        "recommended_relation": recommended_relation(
            current_claim_code=current_claim_code,
            candidate_claim_code=facts.get("claim_code") or ""),
        "naver_canceled_count": int(facts.get("canceled") or 0),
        # 네이버가 아직 확정하지 않은 클레임(취소 요청·처리중) 건수.
        "naver_pending_count": int(facts.get("pending") or 0),
        "naver_alive_count": int(facts.get("alive") or 0),
        # 살아 있는 옛 집 — 재결제로 붙인 뒤 **네이버에서 정리해야 할 대상**이다.
        # 행마다 ``link_id`` 를 실어 화면이 그 집 pane 으로 보낼 수 있게 한다(NVREPAY-01).
        "naver_alive_rows": list(facts.get("alive_rows") or []),
        # 옛 집을 **이 화면에서 승인**하기 위한 재료(2026-09-07). 집마다 한 칸이고
        # ``targets`` 는 서버 술어가 고른 건만 담는다.
        #
        # ``link_id`` 는 반드시 **옛 집의 링크**다. 승인 라우트
        # (``naver_ingest._enqueue_claim_approve``)는 받은 링크가 속한 집을 워커에서 다시
        # 모아 보내므로, 지금 집(붙이려는 새 결제) 링크를 넘기면 **엉뚱한 집**이 승인돼
        # 살아 있는 결제의 환불이 나간다. 되돌릴 수 없다 — 취소 승인에는 거절 API 가 없다.
        #
        # 승인 건수는 오직 ``targets`` 목록 길이로 센다. 따로 센 수를 같이 실으면 두 수가
        # 갈리고, 그 과대 진술이 불가역 경로에서 곧 사고다(집 전체 수는 다른 축인
        # ``product_order_count`` 로만 말한다).
        #
        # ``amount`` 는 카드 합계(``naver_amount_total``)와 **같은 리더**
        # (``productOrder.totalPaymentAmount``)를 쓴다 — 리더가 갈리면 모달 줄 금액의 합과
        # 카드에 적힌 합계가 서로 다른 수가 된다.
        "naver_cancel_approve_groups": list(facts.get("naver_cancel_approve_groups") or []),
        "naver_return_approve_groups": list(facts.get("naver_return_approve_groups") or []),
        # 취소·반품 상세 원문 — 고객 사유와 판매자의 고객 안내를 모두 포함한다.
        "naver_cancel_reasons": list(facts.get("cancel_reasons") or []),
        # ③ 금액 관계 — 집 전체끼리 견준다(대표 1건끼리 견주면 항상 작게 나온다).
        "naver_amount_total": old_amount,
        "new_amount_total": int(new_amount or 0),
        "amount_delta": int(new_amount or 0) - old_amount,
        # ④ 후보 주문의 ERP 금액(2026-11-08 사용자 요청) — 추가결제/재결제를 금액으로도
        # 가늠하게 한다: 예약금 + 새 결제 ≈ 총 견적이면 추가결제, 새 결제 ≈ 총 견적이면
        # 재결제. 총 견적 = 출고가(품목합 + 자유입력 − 할인, ERP 주문 탭과 같은 식).
        # 견적이 없는 주문(수기 접수 등)은 None — 화면이 "없음"으로 말한다.
        "erp_total": erp_shipping_price_from_structured(sd),
        "erp_deposit": erp_deposit_amount_from_structured(sd),
        # 예약금을 마지막으로 고친 사람·때(2026-11-11 사용자 요청, 운영 #5978 정순현) —
        # 새 결제를 붙이기 전에 담당자가 예약금을 총액으로 먼저 고쳐 두면 "누가 바꿨나"를
        # 운영 DB 까지 뒤져야 알았다. 값은 호출부가 :func:`foms.services.order_payment_history.last_deposit_changes` 로 채운다.
        "erp_deposit_changed": None,
    }


def find_order_candidates(session, link: ExternalOrderLink, *,
                          limit: int = CANDIDATE_LIMIT,
                          window_days: int = CANDIDATE_WINDOW_DAYS) -> list[dict[str, Any]]:
    """이 수집분이 붙을 만한 **기존 주문 후보**를 점수순으로 돌려준다.

    자동 판정이 아니다 — 사람이 고르라고 근거와 함께 늘어놓는 것이다.

    Args:
        session: DB 세션.
        link: 기준 수집 링크(원본 스냅샷에서 매칭 키를 뽑는다).
        limit: 최대 후보 수.
        window_days: 최근 며칠 안에 접수된 주문만 볼지.

    Returns:
        후보 dict 목록(점수 내림차순, 같으면 최근 주문 먼저). 단서가 없으면 빈 목록.
    """
    keys = _snapshot_keys(link.raw_snapshot)
    if not any(keys.values()):
        return []

    since = (now_utc_naive() - timedelta(days=window_days))
    # **휴지통 주문도 모집단에 넣는다**(2026-09-07). 전에는 `not_deleted_filter()` 로
    # 빼서, 취소돼 접힌 옛 주문이 후보 표에서 통째로 사라졌다 — 운영 실사고(이광헌)에서
    # 이번 집의 진짜 짝이던 #5163 이 휴지통이라 화면에는 새 주문 #5168 하나만 남았고,
    # 담당자는 "이 고객의 기존 주문 1건"이 그게 전부인 줄 읽었다. 존재했다는 사실 자체가
    # 판단 근거인 자리라 숨기면 안 된다. 붙이기(쓰기)는 여전히 막힌다 —
    # :func:`promotion.attach_link_to_order` 가 삭제된 주문을 거절하고, 화면도 버튼을
    # 닫고 이유를 말한다.
    base = session.query(Order).filter(
        Order.active_including_trashed_filter(),
        Order.created_at >= since,
    )
    if link.order_id:
        # 이미 이 링크가 붙은 주문은 후보가 아니다(자기 자신).
        base = base.filter(Order.id != int(link.order_id))

    scored: dict[int, tuple[int, str]] = {}

    phone_terms = []
    if keys["recipient_phone"]:
        phone_terms.append((keys["recipient_phone"], SCORE_RECIPIENT_PHONE, "수취인 전화 일치"))
    if keys["orderer_phone"] and keys["orderer_phone"] != keys["recipient_phone"]:
        phone_terms.append((keys["orderer_phone"], SCORE_ORDERER_PHONE, "주문자 전화 일치"))

    for digits, score, reason in phone_terms:
        # 전화축은 인덱스 컬럼 erp_phone_digits **단독**이다(P1-02).
        # 레거시 orders.phone 은 sync_erp_flat_columns 규약 밖이라 전화가 바뀌면 낡은
        # 값만 남고, 형식도 제각각이라 대개 안 물리는 죽은 갈래로 "축이 둘"이라는 착시만
        # 준다(2026-09-01 트리아지 자동 매칭 미스). 낡은 사본에 판정을 얹지 않는다
        # — tests/domains/test_naver_candidate_phone_axis.py 가 이 계약을 잠근다.
        rows = (
            base.filter(Order.erp_phone_digits == digits)
            .order_by(Order.created_at.desc())
            .limit(limit * 2)
            .all()
        )
        for order in rows:
            current = scored.get(int(order.id))
            if current is None or score > current[0]:
                scored[int(order.id)] = (score, reason)

    name_key = _name_match_key(keys["name"])
    if name_key:
        # 이름은 **표시 기호를 뗀 글자**로 견준다(2026-10-20 운영 강민주 건). 담당자가
        # ERP 이름을 `★강민주` 로 표시해 둔 사이 수집된 집이 후보 0건으로 떠서 같은 고객
        # 주문이 둘로 갈렸다. SQL 은 포함(LIKE)으로 넓게 줍고, 파이썬에서 같은 키만 남겨
        # `강민주희` 같은 다른 이름은 걸러 낸다. 주소도 파이썬에서 비교한다 — LIKE 는 인덱스가 없다.
        rows = [
            order for order in (
                base.filter(Order.customer_name.contains(name_key, autoescape=True))
                .order_by(Order.created_at.desc())
                .limit(NAME_SCAN_CAP)
                .all()
            )
            if _name_match_key(order.customer_name) == name_key
        ]
        if len(rows) >= NAME_SCAN_CAP:
            # 캡에 닿았다 = 이 뒤로 더 있는데 안 봤다. 조용히 자르면 "이게 전부"로 읽힌다.
            logger.warning("[NAVER] 후보 이름 스캔 캡(%d) 도달 — link_id=%s name=%s",
                           NAME_SCAN_CAP, getattr(link, "id", None), keys["name"])
        link_key = address_match_key(keys["address"])
        for order in rows:
            if int(order.id) in scored:
                continue
            order_key = address_match_key(order.address)
            if link_key and order_key and link_key == order_key:
                scored[int(order.id)] = (SCORE_NAME_ADDRESS, "이름·주소 일치")
            else:
                # 주소까지 바뀐 재주문(시공지 변경·가족 대리주문)이 실재한다. 이름만으로는
                # 동명이인을 만날 수 있으므로 **점수를 낮추고 근거를 그대로 적어** 사람이
                # 고르게 한다 — 일괄 발송처리 매칭이 이미 같은 축을 쓴다
                # (:func:`bulk_dispatch.find_unlinked_matches`, 운영 규칙 2026-09-01).
                scored[int(order.id)] = (SCORE_NAME_ONLY, "수령인명만 일치")

    # 주소축 — 이름이 달라도 **같은 집(도로명+건물번호+동·호)**이면 후보다(2026-10-20 운영
    # 이재천 건: 김세진 #5558 의 추가결제를 가족이 결제해 이름·전화가 모두 달랐다).
    # 동·호까지 요구한다 — 단지 하나에 수백 세대라 건물번호만으론 남의 집이 걸린다.
    unit_key = _unit_address_key(keys["address"])
    if unit_key:
        # SQL 은 도로명 앞마디(``판교로``)로만 줍는다 — ``256번길`` 은 띄어 쓰기도 한다.
        road_name = unit_key[0]
        rows = (
            base.filter(Order.address.contains(road_name, autoescape=True))
            .order_by(Order.created_at.desc())
            .limit(NAME_SCAN_CAP)
            .all()
        )
        for order in rows:
            if int(order.id) not in scored and _unit_address_key(order.address) == unit_key:
                scored[int(order.id)] = (SCORE_ADDRESS_ONLY, "주소(동·호)만 일치")

    if not scored:
        return []

    orders = {
        int(order.id): order
        for order in session.query(Order).filter(Order.id.in_(list(scored.keys()))).all()
    }
    # 링크 개수만 세던 조회를 **사실 수집**으로 바꾼다(R-1) — 같은 1회 조회로 개수·취소
    # 여부·금액을 함께 얻는다. 후보는 최대 5건이라 스냅샷을 읽어도 부하가 늘지 않는다.
    # ``with_approve`` 를 켜는 두 자리 중 하나 — 이 표가 옛 결제 승인 버튼을 낸다.
    # 집마다 조회가 붙으므로(집당 2회) 후보 상한(5건) 안에서만 켠다.
    facts = _naver_facts(session, list(scored.keys()), with_approve=True)
    # 지금 집의 금액과 클레임 집계를 **같은 1회 조회**로 얻는다 — 권고가 쌍 판정이 되면서
    # '지금 집이 전부 취소인가' 가 판정 입력이 됐다(2026-09-07). 조회 수는 늘지 않는다.
    current = household_facts(session, link)

    views = [
        _order_view(orders[order_id], score=score, reason=reason,
                    link_count=int(facts.get(order_id, {}).get("link_count") or 0),
                    facts=facts.get(order_id), new_amount=current["amount_total"],
                    current_claim_code=current["claim_code"])
        for order_id, (score, reason) in scored.items()
        if order_id in orders
    ]
    deposit_changes = last_deposit_changes(session, [row["order_id"] for row in views])
    for row in views:
        row["erp_deposit_changed"] = deposit_changes.get(row["order_id"])
    # 점수가 같으면 **살아 있는 주문이 먼저**다(2026-09-07). 휴지통 주문을 모집단에
    # 넣었으므로, 같은 근거로 걸린 두 주문 중 지금 쓸 수 있는 쪽이 위에 와야 한다.
    # 점수 자체는 건드리지 않는다 — 전화 일치 휴지통 주문이 이름만 일치하는 살아
    # 있는 주문보다 근거가 강한 것은 그대로 사실이다.
    views.sort(key=lambda row: (-row["score"], row["trashed"], -row["order_id"]))
    return views[:limit]


def _search_reason(order: Order, *, text: str, digits: str) -> str:
    """검색 결과 1건이 **무엇으로 걸렸는지** 한 낱말로 말한다.

    자동 매칭(:func:`find_order_candidates`)의 ``reason`` 과 같은 자리를 채운다 — 표가
    같은 열을 쓰므로 값도 같은 축이어야 한다. 근거를 안 적으면 담당자가 "왜 이 주문이
    떴는지" 를 확인하려고 주문을 하나씩 열어 본다.

    Args:
        order: 검색에 걸린 주문.
        text: 사람이 입력한 낱말(공백 제거 전 원문 trim).
        digits: 그 입력에서 뽑은 숫자열(없으면 빈 문자열).

    Returns:
        ``주문번호 일치``/``전화 일치``/``이름 일치``/``주소 일치``/``검색 일치``.
    """
    if digits and str(order.id) == digits:
        return "주문번호 일치"
    order_digits = (order.erp_phone_digits or normalize_phone_digits(order.phone) or "")
    if digits and digits in order_digits:
        return "전화 일치"
    needle = text.casefold()
    if needle and needle in (order.customer_name or "").casefold():
        return "이름 일치"
    if needle and needle in (order.address or "").casefold():
        return "주소 일치"
    # 고객명·주소가 structured_data 쪽에만 있는 주문이다(ERP 주문). 억지로 축을 만들지
    # 않는다 — 어느 칸이 걸렸는지 모르면서 "이름 일치"라고 적으면 그게 거짓말이다.
    return "검색 일치"


def _search_clauses(text: str) -> tuple[list[Any], str, bool]:
    """검색어 하나에서 **SQL 술어·숫자열·너무 짧음** 판정을 만든다.

    술어는 ERP 대시보드 검색과 **같은 것**을 쓴다
    (:func:`erp_order_dashboard_search_predicate`, ``customer_contact_only=True``) —
    고객명·전화·주소만 본다. 담당자 이름·품목까지 열면 "박 대리가 담당한 주문 200건"이
    붙이기 후보로 떠서 사람이 그중 하나를 고르게 된다.

    Args:
        text: 사람이 입력한 낱말(trim 완료).

    Returns:
        ``(clauses, digits, too_short)``. ``too_short`` 면 ``clauses`` 는 비어 있고
        호출자는 **조회하지 않는다**(빈 결과와 다른 말이다).
    """

    # 주문번호 직검색. 전화 자릿수 경로가 4자리 이상 숫자를 먼저 가로채므로(P1-02),
    # 따로 더하지 않으면 `4434` 가 자기 주문을 못 찾는다(통합검색이 같은 자리에서 데인
    # 결함이다 — foms_unified_search._order_id_prefilter). 화면이 `#1234` 로 보여 주므로
    # `#` 을 그대로 쳐도 같게 읽는다.
    bare = text.lstrip("#").strip()
    order_no = int(bare) if bare.isdigit() and len(bare) <= 10 else 0
    if not 0 < order_no <= 2_000_000_000:
        order_no = 0
    if len(text) < SEARCH_MIN_LEN and not order_no:
        # 한 글자 이름은 주문 전체를 훑는 것과 같다. **번호 한 자리는 다르다** —
        # 그건 정확 일치라 id 술어 하나로만 나간다.
        return [], "", True

    clauses: list[Any] = []
    if len(text) >= SEARCH_MIN_LEN:
        clauses.append(erp_order_dashboard_search_predicate(f"%{text}%",
                                                            customer_contact_only=True,
                                                            raw_query=text))
    if order_no:
        clauses.append(Order.id == order_no)
    return clauses, (normalize_phone_digits(text) or ""), False


def _search_views(session, link: ExternalOrderLink, orders: list[Order], *,
                  text: str, digits: str) -> list[dict[str, Any]]:
    """검색 결과 주문들을 **후보 표와 같은 모양**으로 편다.

    Args:
        session: DB 세션.
        link: 기준 수집 링크(금액 견주기의 새 금액).
        orders: 화면에 낼 주문(이미 상한만큼 잘려 있다).
        text: 사람이 친 낱말(근거 문구용).
        digits: 그 낱말의 숫자열(근거 문구용).

    Returns:
        :func:`_order_view` 결과 목록 — 각 행에 ``deposit`` 이 더 붙는다.
    """

    # 검색 경로도 같은 카드를 그리므로 승인 재료를 켠다(후보 표와 한 벌).
    facts = _naver_facts(session, [int(order.id) for order in orders],  # perf-ok: 화면 상한만큼
                         with_approve=True)
    # 검색 경로도 **같은 쌍 판정**을 쓴다 — 신호가 재결제인데 강조 버튼이 추가결제면
    # 2026-09-04 에 후보 표에서 고친 그 결함을 검색 경로가 그대로 재현한다(2026-09-07).
    current = household_facts(session, link)
    new_amount = current["amount_total"]
    views = []
    for order in orders:
        view = _order_view(order, score=0,
                           reason=_search_reason(order, text=text, digits=digits),
                           link_count=int(facts.get(int(order.id), {}).get("link_count") or 0),
                           facts=facts.get(int(order.id)), new_amount=new_amount,
                           current_claim_code=current["claim_code"])
        # 예약금 안내를 **여기서도** 싣는다(D-1: 시스템이 넣지 않고 사람이 옮겨 적는다).
        # 후보 표는 정리 계획 카드가 이 숫자를 말해 주는데, 검색으로 붙이면 그 카드를
        # 안 거친다 — 안 실으면 검색 경로만 그 숫자를 잃는다. DB 조회는 없다(순수 계산).
        view["deposit"] = {
            relation: deposit_guidance(order, new_amount=new_amount, relation=relation,
                                       current_claim_code=current["claim_code"])
            for relation in ("REPAY", "ADDON")
        }
        views.append(view)
    deposit_changes = last_deposit_changes(session, [view["order_id"] for view in views])
    for view in views:
        view["erp_deposit_changed"] = deposit_changes.get(view["order_id"])
    return views


def search_orders_for_attach(session, link: ExternalOrderLink, *, query: str,
                             limit: int = SEARCH_LIMIT) -> dict[str, Any]:
    """붙일 주문을 **사람이 직접 찾는다** — 후보 0건일 때의 진입점 (T2).

    자동 매칭은 세 축뿐이다(수취인 전화·주문자 전화·이름+주소). 재결제·추가결제가
    **다른 이름·다른 전화·다른 주소**로 들어오면 — 가족이 대신 결제했거나 시공지가
    바뀌었거나 새 번호로 샀거나 — 후보가 0건이고, 그러면 붙이기 버튼이 화면에 아예
    없다. 담당자는 새 주문을 만들고 **옛 주문은 유령이 된다**.

    막힌 것은 서버가 아니라 화면이었다: ``POST .../attach`` 는 후보 목록과 무관하게
    ``order_id`` 를 받는다. 그래서 이 함수는 **읽기 전용**이다 — 찾아서 늘어놓기만 하고,
    붙이는 것은 기존 라우트가 한다.

    Args:
        session: DB 세션.
        link: 붙일 대상 수집 링크(금액 견주기의 **새 금액** 기준).
        query: 사람이 입력한 낱말 — 이름·전화·주문번호.
        limit: 돌려줄 최대 건수.

    Returns:
        ``{"query", "rows", "truncated", "too_short"}``.
        ``rows`` 는 후보 표와 **같은 모양**이다(:func:`_order_view`) — 화면이 같은 열을
        쓰고, 같은 판정 근거(옛 결제 상태·금액 견주기)를 보여 준다.
        ``too_short`` 는 검색어가 짧아 **아예 조회하지 않았다**는 뜻이다(빈 결과와 다르다).
    """
    text = str(query or "").strip()
    empty = {"query": text, "rows": [], "truncated": False, "too_short": False}
    clauses, digits, too_short = _search_clauses(text)
    if too_short:
        empty["too_short"] = True
        return empty

    # **초안은 후보가 아니다.** 승격 전 draft 행에 집을 묶으면 주문 화면이 그 행을
    # 되살리는 레이스에 걸린다(2026-08 유령 주문 사고). 사람이 검색으로 부르면 draft 도
    # 이름으로 걸리므로 여기서 뺀다.
    # 휴지통 주문은 **뺀 채로 두지 않는다**(2026-09-07) — 자동 후보와 같은 모집단이다.
    # `#5163` 을 손으로 쳤는데 아무것도 안 나오면, 담당자는 그 주문이 없다고 읽는다.
    base = session.query(Order).filter(Order.active_including_trashed_filter(),
                                       or_(*clauses))
    if link.order_id:
        # 이미 이 링크가 붙은 주문은 붙일 대상이 아니다(자기 자신).
        base = base.filter(Order.id != int(link.order_id))
    rows = (base.order_by(Order.id.desc())
            .limit(SEARCH_SCAN_CAP)  # perf-ok: 사람이 누른 1회 검색(admin cold path)
            .all())
    if not rows:
        return empty

    # 주문번호를 그대로 친 사람에게는 **그 주문**이 첫 줄이어야 한다. 나머지는 최근 순이다
    # (검색은 점수 축이 없다 — 점수를 지어내면 자동 매칭의 100/80/60 과 뜻이 갈린다).
    exact_ids = {int(order.id) for order in rows if digits and str(order.id) == digits}
    ordered = ([order for order in rows if int(order.id) in exact_ids]
               + [order for order in rows if int(order.id) not in exact_ids])[:limit]
    return {"query": text, "rows": _search_views(session, link, ordered,
                                                 text=text, digits=digits),
            "truncated": len(rows) > len(ordered), "too_short": False}
