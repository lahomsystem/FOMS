"""우리 주문에 안 붙은 네이버 주문 가운데 그날 실측과 맞는 것을 찾는다."""

from __future__ import annotations

import logging

from datetime import timedelta
from typing import Any

from sqlalchemy import false, or_
from sqlalchemy.orm import Session

from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.dispatch_day import all_money_back_settled
from foms.areas.naver.service.dispatch_targets import _measurement_order_ids
from foms.areas.naver.service.household_facts import _snapshot_keys
from foms.areas.naver.service.refresh_all import TERMINAL_ORDER_STATUSES
from foms.services.datetime_kst import now_utc_naive
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink, Order

logger = logging.getLogger("foms.services.integrations.naver_commerce.bulk_dispatch")

#: 안 붙은 수집분을 얼마나 뒤로 훑을지(일). 이보다 오래된 미연결분은 오늘 실측 건의
#: 짝일 가능성이 낮고, 훑는 값이 커지면 대시보드 렌더가 그만큼 느려진다.
UNLINKED_WINDOW_DAYS = 60

#: 한 번에 훑을 미연결 수집분 상한. **닿으면 로그로 말한다** — 조용히 자르면 화면이
#: "붙일 게 없다"고 거짓말한다.
UNLINKED_SCAN_CAP = 300


class UnlinkedMatchList(list):
    """짚은 집 목록 + **뺀 집 수**를 함께 나르는 목록.

    목록 계약(``list[dict]``)은 종전 그대로다 — 읽는 쪽을 깨지 않으려고 목록을 물려받는다.
    거기에 ``excluded_claims`` 하나를 얹어, 취소·반품 확정이라 뺀 집이 **몇 집인지 화면이
    말할 수 있게** 한다. 조용히 줄이면 "짚을 게 없다"와 "빼서 없다"가 구분되지 않고,
    그 구분이 안 되는 것이 이 저장소가 이미 밟은 실패 모양이다
    (:data:`UNLINKED_SCAN_CAP` 주석 참고).

    슬라이스·복사하면 이 값은 따라가지 않는다(파이썬 목록 규칙). 세는 쪽은
    :func:`build_preview` 하나뿐이고 받은 자리에서 바로 읽는다.
    """

    #: 취소·반품 확정이라 후보에서 뺀 집 수.
    excluded_claims: int = 0

    #: 네이버에서 **이미 끝난** 집(구매확정 등)이라 뺀 집 수 (2026-09-04).
    #: ``excluded_claims`` 와 **합치지 않는다** — 합치면 화면이 구매확정 집을 두고
    #: "취소·반품 확정"이라고 거짓 라벨을 말한다. 카운터도 문구도 따로 간다.
    excluded_closed: int = 0

    #: 종결이라 뺀 집이 짚고 있던 ERP 주문 id 들. "못 보내는 건" 갈래가 이 주문들을
    #: ``네이버 주문이 아닙니다``(foreign)로 부르지 않게 하는 재료다 — 축(전화·이름)은
    #: 실제로 맞았고 원본도 있다. 없는 사실을 말하지 않으려면 **모른다**로 보내야 한다.
    closed_order_ids: frozenset = frozenset()


def _is_closed_snapshot(snapshot: Any) -> bool:
    """이 상품주문이 네이버에서 **이미 끝났는가** — 구매확정·취소·반품 완료 (2026-09-04).

    판정 상수는 :data:`claim_watch.TERMINAL_ORDER_STATUSES` 를 그대로 쓴다. 같은 질문
    ("이 상품주문이 더 변하지 않는 자리에 있는가")에 답하는 SSOT 가 이미 있는데 여기서
    새로 정의하면, 한쪽만 고쳐지는 날 두 화면이 다른 집을 짚는다.

    **모르는 값은 종결이 아니다.** 키가 없거나 빈 값이거나 처음 보는 코드는 전부 "살아
    있다"로 기운다 — 헛짚기는 사람이 한 번 안 붙이면 끝이고, 잘못 빼면 집이 화면에서
    통째로 사라진다(그 침묵은 "짚을 게 없다"와 구분되지 않는다).

    Args:
        snapshot: ``ExternalOrderLink.raw_snapshot``. 중첩(``productOrder`` 아래)·평평
            두 모양을 다 받는다 — 옛 수집분이 평평하게 들어와 있다.

    Returns:
        종결이면 True.
    """

    if not isinstance(snapshot, dict):
        return False
    product_order = snapshot.get("productOrder")
    status = ""
    if isinstance(product_order, dict):
        status = str(product_order.get("productOrderStatus") or "")
    if not status:
        status = str(snapshot.get("productOrderStatus") or "")
    return status.strip().upper() in TERMINAL_ORDER_STATUSES


def _finished_order_nos(session: Session,
                        order_nos: set[str]) -> tuple[set[str], set[str]]:
    """그 주문번호들 중 **집 전체가 끝난** 것을 두 갈래로 골라낸다.

    판정 재료는 그 집의 **모든** 링크다 — 매칭에 걸린 링크만 보면 형제가 살아 있는 부분
    취소 집을 통째로 취소된 집으로 오독한다.

    두 갈래를 한 번의 조회로 함께 낸다. 종결 축을 따로 조회하면 대시보드 렌더에 같은
    스냅샷을 두 번 읽는 쿼리가 붙는다.

    Args:
        session: DB 세션.
        order_nos: 네이버 묶음 주문번호 집합.

    Returns:
        ``(취소·반품 확정 집, 그 밖에 이미 끝난 집)``. 두 집합은 **겹치지 않는다** —
        취소·반품 확정은 종결이기도 하므로, 겹치면 화면이 같은 집을 두 줄로 센다.
    """
    if not order_nos:
        return (set(), set())
    rows = (
        session.query(ExternalOrderLink.external_order_no,
                      ExternalOrderLink.raw_snapshot)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.external_order_no.in_(sorted(order_nos)))  # perf-ok: 후보 집 수만큼
        .all()
    )
    by_no: dict[str, list[Any]] = {}
    for order_no, snapshot in rows:
        by_no.setdefault(str(order_no or "").strip(), []).append(snapshot)
    settled = {order_no for order_no, snapshots in by_no.items()
               if all_money_back_settled(snapshots)}
    closed = {order_no for order_no, snapshots in by_no.items()
              if order_no not in settled
              and all(_is_closed_snapshot(snapshot) for snapshot in snapshots)}
    return (settled, closed)


def find_unlinked_matches(session: Session, *, on_date: str) -> UnlinkedMatchList:
    """오늘 실측 주문에 **아직 안 붙은** 네이버 수집분을 전화로 짚어 준다 — 읽기 전용.

    2026-09-01 운영에서 실제로 밟은 자리다: 주문 #5054(천화진)는 오늘 실측인데 발송 대상에
    없었다. 수집은 08-28 에 끝나 있었고(링크 5행) **주문에 붙지 않았을 뿐**이다. 발송 대상
    판정의 유일한 축이 "링크가 그 주문에 붙어 있는가" 라서, 안 붙은 집은 화면 어디에도
    나타나지 않는다 — 사람은 그 집이 빠진 줄도 모른다.

    **자동으로 붙이지 않는다.** 붙이기는 사람이 워크벤치에서 후보를 보고 고르는 일이고
    (:func:`order_candidates.find_order_candidates`), 이 함수는 그 자리로 가라고 말할 뿐이다.

    판정 축은 둘이다:

    1. **전화**(수취인 → 주문자 순).
    2. **네이버 수령인명 == ERP 고객명** — 수집분을 ERP에 입력할 때 고객명을 네이버
       **수령인명**으로 넣는 것이 운영 규칙이다(사용자 확정 2026-09-01). 주문자명은 축이
       아니다: 운영 실데이터에 ``문기범/문유주``·``김유리/김병준`` 처럼 둘이 갈리는 집이
       있고, ERP에 들어간 이름은 **수령인명 쪽**이었다.

    어느 축으로 걸렸는지 ``reason`` 에 적어 함께 돌려준다. 사람이 붙이기 전에 근거를 보고
    판단해야 하기 때문이다 — 이름 축은 동명이인을 만날 수 있다.

    **이미 끝난 집은 짚지 않는다**(2026-09-04). 네이버가 구매확정(:data:`claim_watch.
    TERMINAL_ORDER_STATUSES`)이라고 말하는 집은 붙일 짝이 아니다 — 옛 주문이 소급 백필로
    들어오면 ``created_at`` 창 안에 통째로 들어오고(운영 실측 2026-09-04: 60일 창 미연결
    구매확정 556집), 그중 이름이 겹치는 집이 오늘 실측 주문에 권해졌다(집
    ``2026053135109771`` — 6월에 배송이 끝난 동명이인 건). 뺀 수는
    :attr:`UnlinkedMatchList.excluded_closed` 로 세어 **취소·반품과 다른 문장**으로 말한다.

    **취소·반품이 확정된 집은 짚지 않는다**(2026-09-02). 축은 전화·이름 둘뿐이라 같은
    고객의 옛 취소 집이 살아 있는 주문의 짝으로 권해졌다 — 붙이면 그 주문은 링크가 전부
    취소가 되어 유령으로 분류되고 **폐기(soft delete) 버튼이 열린다**. 판정은
    :func:`all_money_back_settled` 를 그대로 쓴다(집 요약 ``all_canceled`` 와 같은 축).
    뺀 집은 :attr:`UnlinkedMatchList.excluded_claims` 로 세어 화면이 말한다 — 조용히
    줄이면 사람은 뺀 줄도 모른다.

    Args:
        session: DB 세션.
        on_date: ``YYYY-MM-DD``.

    Returns:
        집 단위 dict 목록(:class:`UnlinkedMatchList`) —
        ``{"order_no", "link_id", "links", "order_id", "customer", "reason"}``.
        짚을 게 없으면 빈 목록. ``excluded_claims`` 에 취소·반품 확정이라 뺀 집 수.
    """

    # 키 뽑기는 붙이기 후보 화면과 **같은 함수**를 쓴다. 정규화 규칙을 두 벌 두면 한쪽만
    # 고쳐지는 날 두 화면이 다른 집을 짚는다.

    order_ids = _measurement_order_ids(session, on_date=on_date)
    if not order_ids:
        return UnlinkedMatchList()
    linked = {
        row[0] for row in session.query(ExternalOrderLink.order_id)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.order_id.in_(order_ids))  # perf-ok: 당일 실측분 batch
        .distinct().all()
    }
    waiting = [oid for oid in order_ids if oid not in linked]
    if not waiting:
        return UnlinkedMatchList()

    rows = (
        session.query(Order.id, Order.customer_name, Order.erp_phone_digits, Order.phone)
        .filter(Order.id.in_(waiting))  # perf-ok: 당일 실측분 batch
        .all()
    )
    by_digits: dict[str, tuple[int, str]] = {}
    by_name: dict[str, tuple[int, str]] = {}
    for oid, name, erp_digits, phone in rows:
        for value in (erp_digits, normalize_phone_digits(phone)):
            if value:
                by_digits.setdefault(str(value), (int(oid), str(name or "")))
        label = str(name or "").strip()
        if label:
            by_name.setdefault(label, (int(oid), label))
    if not by_digits and not by_name:
        return UnlinkedMatchList()

    since = now_utc_naive() - timedelta(days=UNLINKED_WINDOW_DAYS)
    base = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.order_id.is_(None),
                ExternalOrderLink.created_at >= since)
    )
    # 축 사본이 있는 행은 **SQL 이 직접 좁힌다**(부분 인덱스). 예전에는 미연결 링크를 최신
    # 300행만 훑었는데, 과거 소급 수집으로 미연결이 1,500행대가 되면 그 300칸을 소급분이
    # 다 차지해 띠가 조용히 잘렸다 — 잘린 자리는 "짚을 게 없다"와 구분되지 않는다.
    digits = [value for value in by_digits if value]
    names = [value for value in by_name if value]
    narrowed = (
        base.filter(or_(
            ExternalOrderLink.recipient_phone_digits.in_(digits) if digits else false(),
            ExternalOrderLink.orderer_phone_digits.in_(digits) if digits else false(),
            ExternalOrderLink.recipient_name.in_(names) if names else false(),
        )).all()  # perf-ok: 오늘 실측 미연결 주문 수만큼의 IN 목록 + 부분 인덱스
        if (digits or names) else []
    )
    # 사본이 없는 옛 행(컬럼이 생기기 전 수집분)은 종전 스캔으로 폴백한다. 채움 스크립트
    # (``tools/ops/backfill_link_match_keys.py``)가 돌고 나면 이 갈래는 비어 간다.
    legacy = (
        base.filter(ExternalOrderLink.recipient_name.is_(None),
                    ExternalOrderLink.recipient_phone_digits.is_(None),
                    ExternalOrderLink.orderer_phone_digits.is_(None))
        .order_by(ExternalOrderLink.id.desc())
        .limit(UNLINKED_SCAN_CAP)
        .all()
    )
    if len(legacy) >= UNLINKED_SCAN_CAP:
        logger.warning("[NAVER] 사본 없는 옛 수집분이 상한 %d행에 닿았다 — 채움 스크립트를 "
                       "돌려야 한다 (%s)", UNLINKED_SCAN_CAP, on_date)
    seen_link_ids: set[int] = set()
    loose = []
    for link in list(narrowed) + list(legacy):
        if int(link.id) in seen_link_ids:
            continue
        seen_link_ids.add(int(link.id))
        loose.append(link)

    found: dict[str, dict[str, Any]] = {}
    for link in loose:
        keys = _snapshot_keys(link.raw_snapshot)
        hit, why = None, ""
        for axis in ("recipient_phone", "orderer_phone"):
            hit = by_digits.get(str(keys.get(axis) or ""))
            if hit:
                why = "전화 일치"
                break
        if not hit:
            # 수령인명 축(운영 규칙). 주문자명은 안 본다 — 둘이 갈리는 집에서 ERP 에
            # 들어간 이름은 수령인명 쪽이었다.
            hit = by_name.get(str(keys.get("name") or "").strip())
            why = "수령인명 일치" if hit else ""
        if not hit:
            continue
        order_no = (link.external_order_no or "").strip()
        row = found.setdefault(order_no, {"order_no": order_no, "link_id": link.id,
                                          "links": 0, "order_id": hit[0],
                                          "customer": hit[1], "reason": why})
        row["links"] += 1
        row["link_id"] = min(row["link_id"], link.id)
        # 한 집 안에서 축이 갈리면 **더 강한 축**을 남긴다(전화가 이름을 이긴다).
        if why == "전화 일치":
            row["reason"] = why
            row["order_id"], row["customer"] = hit[0], hit[1]
    # 취소·반품이 **확정**된 집은 붙일 짝이 아니다 — 붙이면 살아 있는 주문이 유령으로
    # 분류되고 폐기 버튼이 열린다(2026-09-02 운영에서 실제로 권유가 떴다). 판정은
    # :func:`all_money_back_settled` 하나로 한다(집 요약의 ``all_canceled`` 와 같은 축).
    settled, closed = _finished_order_nos(session, set(found))
    dropped = settled | closed
    out = UnlinkedMatchList(sorted((row for order_no, row in found.items()
                                    if order_no not in dropped),
                                   key=lambda row: row["link_id"]))
    out.excluded_claims = len(settled)
    out.excluded_closed = len(closed)
    out.closed_order_ids = frozenset(int(row["order_id"]) for order_no, row in found.items()
                                     if order_no in closed)
    if settled:
        logger.info("[NAVER] %s 안 붙은 수집분 중 취소·반품 확정 %d집은 후보에서 뺐다 (%s)",
                    on_date, len(settled), ", ".join(sorted(settled)))
    if closed:
        logger.info("[NAVER] %s 안 붙은 수집분 중 이미 끝난 집 %d집은 후보에서 뺐다 (%s)",
                    on_date, len(closed), ", ".join(sorted(closed)))
    if out:
        logger.info("[NAVER] %s 실측분 중 안 붙은 수집분 %d집 — 붙이면 발송 대상이 된다",
                    on_date, len(out))
    return out
