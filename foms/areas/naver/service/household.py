"""한 집에 묶인 상품주문과 부를 차례를 정한다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.areas.naver.service.axes import CONFIRMED_PLACE_STATUSES
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_PROGRESS, CLAIM_PHASE_REQUESTED, claim_kind, extract_claim
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import unwrap_detail
from foms.areas.naver.service.link_state import (
    FulfillmentError,
    _is_addon_link,
    _naver_dispatched_at,
    _state,
    household_key,
)
from models import ExternalOrderLink


def is_place_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **발주확인이 아직 남았는가** — 화면 재진술과 서버 처리의 공통 술어.

    :func:`confirm_place_order` 가 실제로 보낼 대상(``todo``)을 고르는 조건 그대로다.
    화면이 이 술어를 안 쓰고 집 전체 수로 재진술하면 "3건 보냅니다"라고 읽히는데 2건만
    나간다 — 계약 §0-2(모달 재진술 == 서버가 처리할 건수) 위반이다(2026-08-23 CEO 검수).

    판매자센터에서 손으로 확인한 건은 우리 상태 표식(``place_confirmed_at``)이 없고
    컬럼만 ``OK`` 라, 둘을 함께 본다.

    Args:
        link: 수집 링크.

    Returns:
        아직 발주확인이 안 된 건이면 True.
    """
    return not (_state(link).get("place_confirmed_at")
                or (link.place_order_status or "").strip().upper()
                in CONFIRMED_PLACE_STATUSES)


def is_dispatch_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **발송처리가 아직 남았는가** — 화면 재진술과 서버 처리의 공통 술어.

    :func:`dispatch_order` 가 실제로 보낼 대상(``todo``)을 고르는 조건 그대로다.
    신호는 **두 벌**이다 — ①우리 표식(``dispatched_at``) ②네이버 원본
    ``delivery.sendDate``(:func:`_naver_dispatched_at` — 판매자센터에서 사람이 직접 보낸
    발송). ②를 빼고 화면이 우리 표식만 세면 "3건을 발송처리로 보냅니다"라고 읽히는데
    서버는 1건만 보낸다 — 계약 §0-2(모달 재진술 == 서버가 처리할 건수) 위반이고,
    되돌릴 수 없는 경로의 과대 진술은 그 자체가 사고다
    (설계서 ``2026-08-29-naver-origin-cleanup-strip_SPEC.md`` §7-E 에 남아 있던 결함,
    2026-09-02 수정).

    :func:`bulk_dispatch.dispatch_pending_clause` 는 같은 축의 **SQL** 술어다(부분 인덱스
    조건식과 글자까지 같아야 해서 별도로 있다). 파이썬 판정은 이 함수 하나뿐이다.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        아직 발송처리가 나가지 않은 건이면 True.
    """
    return not (_state(link).get("dispatched_at") or _naver_dispatched_at(link))


def _links_of_group(session: Session, link_id: int) -> list[ExternalOrderLink]:
    """같은 **집**의 링크 전부(한 집은 통째로 처리한다).

    1차로 같은 네이버 주문번호를 모으고(인덱스 있는 축), 그중 :func:`household_key` 가
    같은 것만 남긴다. 분할배송에서 화면이 가른 집과 서버가 처리하는 대상이 어긋나지 않게
    하는 자리다.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
    if link is None:
        raise FulfillmentError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    order_no = (link.external_order_no or "").strip()
    if not order_no:
        return [link]
    rows = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.external_order_no == order_no)
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )
    base_key = household_key(link)
    same_house = [row for row in rows if household_key(row) == base_key]
    return same_house or [link]


def links_of_group(session: Session, link_id: int) -> list[ExternalOrderLink]:
    """같은 **집**의 링크 전부 — 모듈 밖에서 쓰는 공개 이름.

    발주확인·발송처리·취소가 쓰는 집 판정(:func:`_links_of_group`)을 그대로 내보낸다.
    "다시 읽기"(T4)가 같은 집을 대상으로 삼아야 화면이 가른 집과 어긋나지 않는다 —
    집 판정을 부르는 쪽에서 다시 짜면 분할배송에서 남의 집이 섞인다.

    Args:
        session: DB 세션(읽기만 한다).
        link_id: 기준 수집 링크 id.

    Returns:
        같은 집의 링크 목록(수집 순서). 링크가 없으면 :class:`FulfillmentError`.
    """
    return _links_of_group(session, link_id)


def product_class_known(link: ExternalOrderLink) -> bool:
    """이 상품주문의 **본품/추가구성상품 판정에 근거가 있는가** (감사 F12).

    :func:`_is_addon_link` 은 ``productClass`` 가 없으면 **본품으로 본다** — 모르면 뒤로
    보낸다는 안전측 기본값이다(클레임에서는 나중, 발송에서는 먼저). 문제는 그 기본값이
    화면에서 `본품` 이라는 **단정**으로 읽힌다는 것이다. 옛 수집분에는 이 필드가 없고,
    그 집에서는 호출 순서가 사실상 ``id.asc`` 로 돌아가며 반품 범위 검사
    (:func:`addon_return_gap`)도 추가구성상품을 세지 못해 **덜 막는** 쪽으로 샌다.

    판정을 바꾸지는 않는다(모르는 값을 추가구성상품으로 단정하면 반대 방향으로 틀린다).
    대신 **모른다는 사실을 값으로 만든다** — 화면이 `구성 미상` 이라고 말할 수 있게.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        ``productClass`` 원문이 있으면 True.
    """

    _order, product_order, _shipping = unwrap_detail(link.raw_snapshot or {})
    return bool(str(product_order.get("productClass") or "").strip())


def claim_call_order(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """클레임 **요청·승인** 호출 순서 — 추가구성상품 먼저, 본품 나중 (NVCLAIM-ORDER-01).

    근거(네이버 공식 FAQ, GitHub Discussion #1321, author ``commerce-api-naver``,
    https://github.com/commerce-api-naver/commerce-api/discussions/1321 — 원문):

        발송 처리(취소 철회)는 "본상품 → 추가구성상품" 순서로, 클레임 요청/승인은
        "추가구성상품 → 본상품" 순서로 호출해야 합니다.

        **클레임 요청/승인** — 조건: 모두 취소 요청, 취소 요청 승인, 반품 요청, 반품 승인,
        교환 재배송 처리를 진행하려는 경우. 처리 순서: 1. 추가상품 상품주문번호
        2. 본상품 상품주문번호

    2026-09-01 사고: 황민철 집(ERP 5026)에서 본품이 먼저 나가 네이버가
    ``추가상품 반품진행 후, 본 상품 반품진행을 할 수 있습니다.`` 로 거절했고, 추가상품 3건만
    환불 확정된 채 본품이 남았다. 순서는 **호출자 책임**이다 — 커머스API 는 1회 호출에
    상품주문 1건만 받는다(Discussion #1410).

    **왜 집 전체를 한 줄로 세워도 되는가(초집합 증명).** 규격이 요구하는 것은 "각 본품보다
    그 본품의 추가상품이 먼저"라는 **본품별** 선행조건이다. ``[추가상품 전부…, 본품 전부…]``
    라는 평평한 순서는 어떤 본품을 골라도 그 본품의 추가상품이 **전부 앞부분(prefix)** 에
    들어가므로, 본품별 선행조건을 하나도 빠짐없이 만족한다. 즉 본품별 끼워넣기(interleaving)
    없이도 규격의 초집합이다.

    **본품별 끼워넣기로 "개선"하지 말 것.** 어느 추가상품이 어느 본품의 것인지는
    :mod:`...attribution` 의 **추정**이다 — 갈리면
    :data:`attribution.REASON_UNRESOLVED` ("본품 사양이 갈린다 — 선택 필요")를 돌려주고,
    :func:`mapping.split_main_groups` 는 그 미정 옵션을 ``fallback_index`` 의 **아무 본품에나**
    붙인다. 끼워넣기를 도입하면 **되돌릴 수 없는 호출 순서**가 그 추정에 묶인다. 추정이 틀린
    집에서는 본품이 자기 추가상품보다 먼저 나가고, 그건 바로 위 사고의 재현이다.
    평평한 순서는 추정이 틀려도 절대 그렇게 되지 않는다.

    Args:
        links: 한 집(또는 그 부분집합)의 링크들 — 호출자가 보낼 순서로 준 목록.

    Returns:
        추가구성상품이 앞, 본품이 뒤인 새 목록. **안정정렬**이라 같은 부류 안에서는
        받은 순서(수집 순서 ``id asc``)가 그대로 보존된다.
    """
    return sorted(links, key=lambda row: 0 if _is_addon_link(row) else 1)


def dispatch_call_order(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """**발주확인·발송처리** 호출 순서 — 본품 먼저, 추가구성상품 나중 (NVCLAIM-ORDER-01).

    :func:`claim_call_order` 와 **반대 방향**이고, 근거는 같은 문서다(Discussion #1321):

        발송 처리 (취소 철회(거부)) — 처리 순서: 1. 본상품 상품주문번호
        2. 추가상품 상품주문번호

    **이건 무해한 정리가 아니라 잠재 결함을 막는 것이다.** 지금 본품이 먼저 나가는 것은
    :func:`_links_of_group` 의 ``ORDER BY id ASC`` (:file:`fulfillment.py` 의 ``id.asc()``)가
    수집 순서와 우연히 일치해서일 뿐, 어디에도 규격으로 적혀 있지 않다. 변경 피드 재수집으로
    추가상품 행이 본품보다 **낮은 id** 를 받는 집이 만들어지면 발송처리가 그 순간 규격을
    위반하고, 발송처리는 되돌릴 수 없다(구매자에게 '배송 시작'이 뜨고 정산 시계가 돈다).

    Args:
        links: 한 집(또는 그 부분집합)의 링크들 — 호출자가 보낼 순서로 준 목록.

    Returns:
        본품이 앞, 추가구성상품이 뒤인 새 목록(안정정렬 — 부류 안 순서는 보존).
    """
    return sorted(links, key=lambda row: 1 if _is_addon_link(row) else 0)


def household_exchange_in_flight(links: list[ExternalOrderLink]) -> bool:
    """집 안에 **진행 중인 교환**이 있는가 (NVCLAIM-ORDER-01 T4).

    가드를 라인 스코프로 좁히면서 **집 단위로 남겨 둬야 하는 유일한 축**이다. 교환은
    본품과 추가구성상품이 한 덩어리로 재배송되는 흐름이라, 형제 한 건에 교환이 돌면 그 집의
    다른 라인에 반품을 거는 것 자체가 어긋난다(#1321 도 교환 재배송을 클레임 순서 조건에
    함께 적는다).

    판정은 :func:`mapping.extract_claim` 의 **단계(phase)** + **종류(kind)** 로 한다.
    :data:`mapping.BLOCKING_CLAIM_STATUSES` 를 재사용하지 **않는다** — 그 집합에는
    ``EXCHANGE_*`` 가 아예 없고(:func:`_claim_guard` 도스트링이 R-4, 2026-08-28 로 기록),
    축도 다르다("주문을 만들면 안 되는가").

    Args:
        links: 한 집의 링크 전부.

    Returns:
        요청됨(``requested``)·처리중(``in_progress``) 단계의 교환이 하나라도 있으면 True.
        완료·거부된 교환은 진행 중이 아니다.
    """

    for row in links:
        claim = extract_claim(row.raw_snapshot or {})
        if claim_kind(claim) != "EXCHANGE":
            continue
        if (claim.get("phase") or "") in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS):
            return True
    return False
