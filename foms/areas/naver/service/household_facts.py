"""한 집의 네이버 사실(결제 · 반품 대기 · 승인할 묶음)을 모은다."""

from __future__ import annotations

import logging

from types import SimpleNamespace
from typing import Any

from foms.areas.naver.service.claim_aggregate import aggregate_claim
from foms.areas.naver.service.claim_approve import is_cancel_approvable, is_return_approvable
from foms.areas.naver.service.claim_state import is_return_pending
from foms.areas.naver.service.detail import unwrap_detail
from foms.areas.naver.service.household import links_of_group
from foms.areas.naver.service.link_state import household_key
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink

logger = logging.getLogger(__name__)

#: 후보를 찾는 기간(일). 가구는 실측·제작·시공까지 몇 달이 걸려 차액 결제가 늦게 온다.
CANDIDATE_WINDOW_DAYS = 180

#: 화면에 보여줄 최대 후보 수. 더 많으면 사람이 못 고른다.
CANDIDATE_LIMIT = 5

#: 정리 대기 띠에 실을 최대 집 수(NVREPAY-02). 넘으면 잘라내고 **잘랐다고 말한다** —
#: 조용한 절단은 "이게 전부"로 읽힌다.
ORIGIN_CLEANUP_LIMIT = 20

#: 찾아서 붙이기(T2) 검색 결과 상한. 후보 표(5)보다 넓다 — 사람이 낱말로 좁힐 수 있으니
#: 조금 더 보여 주고, 넘치면 **넘쳤다고 말한다**(조용한 절단은 "이게 전부"로 읽힌다).
SEARCH_LIMIT = 10

#: 검색어 최소 길이. 한 글자(성씨 `김`)는 주문 전체를 훑는 것과 같다.
SEARCH_MIN_LEN = 2

#: SQL 후보 상한. 화면은 ``SEARCH_LIMIT`` 만 보지만, 잘렸는지 알려면 한 건 더 읽어야 한다.
SEARCH_SCAN_CAP = 60

#: 점수 — 값 자체보다 순서가 의미다.
SCORE_RECIPIENT_PHONE = 100
SCORE_ORDERER_PHONE = 80
SCORE_NAME_ADDRESS = 60

#: 수령인명만 맞고 주소는 다른 경우. 동명이인을 만날 수 있어 **가장 약한 단서**다 —
#: 그래도 보여 준다: 안 보여 주면 사람이 "기존 주문 없음"으로 읽고 중복 주문을 만든다.
SCORE_NAME_ONLY = 40

#: 이름·전화는 다르고 집(도로명+건물번호+동·호)만 같은 경우 — 가족 대리결제·추가결제.
SCORE_ADDRESS_ONLY = 30

#: 후보 스캔 상한. 이름+주소 규칙은 인덱스가 이름까지만 걸려 후보가 많아질 수 있다.
NAME_SCAN_CAP = 200


def _name_match_key(name: Any) -> str:
    """이름 비교 키 — 글자(한글·영문)와 숫자만 남긴다.

    ``★강민주``·``강 민주`` 처럼 담당자가 붙인 기호·띄어쓰기를 떼고 견주려는 것이다.
    ``강민주님`` 같은 낱말 덧붙임은 그대로 남아 다른 키가 된다(동명이인 오탐을 늘리지 않는다).

    Args:
        name: 이름 원문(None 허용).

    Returns:
        비교 키. 남는 글자가 없으면 빈 문자열.
    """
    return "".join(ch for ch in str(name or "") if ch.isalnum())


def _snapshot_keys(raw_snapshot: Any) -> dict[str, str]:
    """원본에서 매칭 키(수취인/주문자 전화·이름·주소)를 뽑는다.

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        ``{"recipient_phone", "orderer_phone", "name", "address"}`` — digits 정규화 완료.
        읽을 수 없으면 전부 빈 문자열.
    """
    empty = {"recipient_phone": "", "orderer_phone": "", "name": "", "address": ""}
    if not isinstance(raw_snapshot, dict) or not raw_snapshot:
        return empty
    try:
        from foms.services.integrations.naver_commerce.mapping import (
            build_address,
            unwrap_detail,
        )

        order, _product_order, shipping = unwrap_detail(raw_snapshot)
    except (ValueError, TypeError, AttributeError) as exc:  # 표시용 보조라 흐름을 막지 않는다
        logger.warning("[NAVER] 후보 매칭 키 추출 실패: %s", exc)
        return empty
    return {
        "recipient_phone": normalize_phone_digits(shipping.get("tel1")) or "",
        "orderer_phone": normalize_phone_digits((order or {}).get("ordererTel")) or "",
        "name": str(shipping.get("name") or "").strip(),
        "address": build_address(shipping or {}),
    }


def household_facts(session, link: ExternalOrderLink) -> dict[str, Any]:
    """**지금 집**(같은 ``group_key``)의 금액 합과 클레임 집계를 **같은 1회 조회**로 낸다.

    금액만 세던 자리다. 2026-09-07 운영 사고로 클레임 집계가
    같이 필요해졌다: 후보 표의 권고가 **후보 쪽 하나**만 보고 나와서, 지금 붙이려는 집이
    `전부 취소 완료` 인데도 `살아 있음 · 추가결제 신호` 라고 적었다(고객 이광헌, 집
    ``2026090658033751`` 6건 전부 ``CANCEL_DONE``). 판정 축에 지금 집이 없었던 것이다.
    조회를 하나 더 붙이지 않고 **읽던 스냅샷에서 함께** 뽑는다 — 이 함수는 이미 집 전체를
    한 번 읽고 있었다.

    집의 범위는 금액을 세던 규칙 그대로다(``channel`` + ``group_key`` 있으면 ``group_key``,
    없으면 ``external_order_no``). 클레임을 세는 식은 손으로 다시 적지 않고
    :func:`aggregate_claim` (SSOT)에 넘긴다 — 두 벌로 두면 돈이 되돌아가는 종류·확정 여부
    판정이 갈려서 같은 집을 화면마다 다르게 부른다(2026-09-01 황민철 사고와 같은 모양).

    읽을 수 없는 스냅샷은 클레임 없음(살아 있음)으로 센다. 집을 한 행도 못 읽으면
    :func:`aggregate_claim` 이 ``alive`` 를 낸다 — **못 읽었다고 재결제를 권하지 않는다**
    (옛 동작과 같아진다). 재결제 권고는 :func:`repay_reconcile.deposit_guidance` 의
    '바꾸기'로 흘러 **고객 청구액**까지 가므로, 모르는 쪽은 권하지 않는 것이 맞다.

    Args:
        session: DB 세션.
        link: 기준 수집 링크(이 링크가 속한 집을 본다).

    Returns:
        ``{"amount_total": 집 전체 금액 합(원), "claim_code": 집계 코드,
        "claim_kind": 집계에 실제로 센 클레임 종류, "claim_label": 표시용 낱말}``.
        ``claim_label`` 은 **표시 전용**이다 — 판정은 언제나 ``claim_code`` 로 한다
        (한국어 낱말을 ``==`` 로 비교하던 시절의 회귀, 2026-08-28).
    """
    key = link.group_key or link.external_order_no
    if not key:
        # 집 키가 없으면 형제를 모을 수 없다. 금액 0 · 클레임은 빈 목록 집계(``alive``).
        return {"amount_total": 0, **aggregate_claim([])}
    column = ExternalOrderLink.group_key if link.group_key else ExternalOrderLink.external_order_no
    rows = (session.query(ExternalOrderLink.raw_snapshot)
            .filter(ExternalOrderLink.channel == link.channel, column == key)
            .all())
    total = 0
    claims: list[dict[str, Any]] = []
    for (snapshot,) in rows:
        # 집 멤버는 상품주문 1건이 1개다 — 금액을 못 읽는 행도 클레임 집계에는 **센다**.
        # 추출은 :func:`_claim_facts` 한 곳이고, 거기서 이미 종류까지 풀린 값이 나오므로
        # ``type`` 에 그대로 실어 넘긴다(:func:`mapping.claim_kind` 가 같은 값을 낸다).
        claim = _claim_facts(snapshot)
        claims.append({"phase": claim["phase"], "type": claim["kind"]})
        if not isinstance(snapshot, dict):
            continue
        product_order = snapshot.get("productOrder")
        if not isinstance(product_order, dict):
            continue
        amount = product_order.get("totalPaymentAmount")
        if isinstance(amount, int):
            total += amount
    return {"amount_total": total, **aggregate_claim(claims)}


def _merge_read_at(current: str, incoming: str) -> str:
    """집 안에서 **가장 오래된** 조회 시각을 남긴다.

    화면이 이 값으로 "이 상태는 언제 읽은 것"이라고 말한다. 낙관적으로 고르면 안 된다 —
    형제 중 한 건만 최근에 읽혔어도 집 전체가 최신인 것처럼 보이면, 정작 취소가 나갈
    다른 건은 낡은 값 위에서 나간다.

    Args:
        current: 지금까지 누적된 값(빈 문자열이면 없음).
        incoming: 새로 합칠 값(빈 문자열이면 없음).

    Returns:
        둘 다 있으면 더 이른 쪽, 하나만 있으면 그것.
    """
    if not current:
        return incoming
    if not incoming:
        return current
    return min(current, incoming)


def _return_pending(raw_snapshot: Any, triage_state: Any) -> bool:
    """이 상품주문에 **반품 접수가 실제로 나갈** 것인가 — 서버 술어를 그대로 부른다.

    띠는 ORM 인스턴스가 아니라 투영 행(스냅샷·상태 두 칸)만 들고 있다. 그렇다고 조건을
    여기 손으로 다시 적으면 `request_return` 과 갈린다 — 갈리는 순간 띠 모달이
    "상품주문 2건을 반품 접수합니다"라고 말하고 서버는 1건만 보낸다(불가역 경로의 과대
    진술). 술어는 :func:`fulfillment.is_return_pending` 한 벌이고, 그 함수가 읽는 것은
    ``raw_snapshot``·``triage_state`` 두 속성뿐이라 얇은 대역 객체로 그대로 통과한다
    (`naver_ingest._ThinLink` 와 같은 수법).

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.
        triage_state: ``ExternalOrderLink.triage_state``.

    Returns:
        반품 접수 대상이면 True.
    """

    return is_return_pending(SimpleNamespace(raw_snapshot=raw_snapshot,
                                             triage_state=triage_state))


def _approve_group_key(link_id: Any, raw_snapshot: Any) -> tuple[str, str, str]:
    """이 상품주문이 속한 **집 키** — 승인 버튼을 접는 단위 (2026-09-07).

    승인은 집 단위다. 주문번호만으로 접으면 분할배송(같은 주문번호·다른 주소)에서 서로
    다른 두 집이 한 버튼에 합쳐진다 — 모달은 두 집을 전부 재진술하고 서버는 그중 한 집
    몫만 보낸다. 그래서 서버가 쓰는 :func:`fulfillment.household_key` 를 **그대로** 부른다.

    **여기서 승인 대상 여부는 판정하지 않는다.** 이 루프의 모집단은 *이 후보 주문에 붙은*
    링크뿐인데, 서버(:func:`fulfillment._links_of_group`)는 같은 집을 주문번호로 다시
    모으므로 **다른 FOMS 주문에 붙은 형제**와 **아직 아무 데도 안 붙은 형제**까지 포함한다.
    여기서 대상을 고르면 화면은 2건이라 적고 서버는 3건을 보낸다 — 불가역 경로의 과대
    진술이 곧 사고다. 대상 선별은 :func:`_approve_groups_view` 가 **서버와 같은 모집단**
    위에서 한 번만 한다.

    :func:`fulfillment.household_key` 는 ``raw_snapshot`` 과, 원본이 깨졌을 때의 폴백으로
    ``id`` 하나를 읽는다. 그래서 두 칸짜리 얇은 대역 객체로 그대로 통과한다
    (``naver_ingest._ThinLink`` 와 같은 수법). ``id`` 를 빼면 폴백 갈래에서만
    ``AttributeError`` 가 나는데, 그 갈래는 원본이 깨진 링크에서만 밟히므로 평시 테스트로는
    안 잡힌다 — 그래서 처음부터 싣는다.

    Args:
        link_id: 이 상품주문의 링크 id(집 키 폴백에만 쓰인다).
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        같은 값이면 같은 집.
    """

    return household_key(SimpleNamespace(id=link_id, raw_snapshot=raw_snapshot))


def _add_approve_group(groups: dict[Any, dict[str, Any]], *, key: Any, link_id: int,
                       external_order_no: Any) -> None:
    """상품주문 1건이 가리키는 **옛 집**을 한 칸으로 접는다(대상은 아직 안 고른다).

    이 함수가 만드는 것은 집의 **주소**뿐이다 — 어느 집이고(``external_order_no``), 그 집을
    서버에서 다시 모을 때 넘길 기준 링크가 무엇인가(``link_id``). 대상 목록과 건수는
    :func:`_approve_groups_view` 가 서버와 같은 모집단 위에서 만든다.

    ``link_id`` 는 그 집의 **대표 1건**이자 승인 라우트가 받는 주소다. 조회에 ``ORDER BY``
    가 없어 순서에 흔들리지 않도록 **집 안 최소 링크 id** 로 결정론적으로 고른다 — 라우트가
    받은 링크의 형제를 다시 모으므로 어느 형제를 넘겨도 결과는 같지만, 화면 모달 id 가 이
    값으로 만들어져서 값이 흔들리면 같은 집이 렌더마다 다른 모달을 연다.

    Args:
        groups: 이 후보 주문의 누적 집 표(제자리 수정). 키는 집 키.
        key: 집 키(:func:`_approve_group_key` 가 낸 값).
        link_id: 이 상품주문의 링크 id.
        external_order_no: 네이버 주문번호(모달이 "어느 집인가"를 말하는 자리).

    Returns:
        None.
    """
    group = groups.get(key)
    if group is None:
        groups[key] = {"link_id": int(link_id),
                       "external_order_no": str(external_order_no or "").strip()}
        return
    group["link_id"] = min(group["link_id"], int(link_id))


def _approve_amount(raw_snapshot: Any) -> int:
    """이 상품주문의 **결제 금액** — 승인 모달 줄이 읽는 값.

    ``naver_ingest._link_payment_amount`` 와 **같은 리더**다(:func:`mapping.unwrap_detail`
    로 푼 ``productOrder.totalPaymentAmount``). 지금 집 승인 모달은 그 함수로 줄을 만드는데,
    여기서 ``raw_snapshot["productOrder"]`` 를 직접 읽으면 **평평하게 들어온 원본**에서만
    두 모달의 금액이 갈린다(:func:`mapping.unwrap_detail` 이 양쪽 모양을 다 받아 주는 이유가
    그것이다). 같은 집을 놓고 화면 두 곳이 다른 돈을 말하면 사람은 어느 쪽이 맞는지 알 수 없다.

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        결제 금액(원). 값이 없거나 형식이 다르면 0.
    """

    _order, product_order, _shipping = unwrap_detail(raw_snapshot or {})
    amount = (product_order or {}).get("totalPaymentAmount")
    return int(amount) if isinstance(amount, int) else 0


def _approve_groups_view(session, groups: dict[Any, dict[str, Any]],
                         axis: str) -> list[dict[str, Any]]:
    """집 표를 한 축(취소/반품)의 **화면용 목록**으로 편다 — 대상은 서버 모집단에서 고른다.

    **모집단부터 서버와 같게 만든다.** 집마다 :func:`fulfillment.links_of_group` 을 한 번
    부르고, 그 ORM 행에 서버 술어(:func:`fulfillment.is_cancel_approvable` /
    :func:`~fulfillment.is_return_approvable`)를 그대로 건다. 승인 라우트
    (``naver_ingest._enqueue_claim_approve`` → :func:`fulfillment.approve_cancel`)가 하는
    일이 정확히 이것이라, 화면 대상과 서버 대상은 이제 **정의상** 같다 — 같은 함수·같은 술어.

    앞 루프의 모집단(이 후보 주문에 붙은 링크)으로 세면 실제로 갈렸다: 같은 집 형제가
    **다른 FOMS 주문에 붙어 있거나** **아직 아무 데도 안 붙어 있으면** 그 형제가 화면에서
    통째로 빠진다. 화면은 2건이라 적고 서버는 3건을 보낸다 — 되돌릴 수 없는 환불에서
    사람이 모르는 1건이 나가는 자리다.

    조회는 이 함수에서만 는다(집마다 :func:`fulfillment._links_of_group` 의 2회). 그래서
    :func:`_naver_facts` 는 ``with_approve`` 가 켜졌을 때만 여기까지 온다 — 승인 버튼을
    안 내는 자리(관계 블록·워크벤치 목록)는 이 비용을 내지 않는다.

    **빈 집은 싣지 않는다.** 버튼 조건이 '대상 1건 이상'이라 어차피 안 열리는데, 빈 칸을
    실으면 템플릿이 같은 조건을 두 벌로 적게 되고 그 두 벌이 언젠가 갈린다.

    집도 대상도 링크 id 로 정렬한다 — 조회에 ``ORDER BY`` 가 없어서, 정렬하지 않으면
    같은 데이터가 렌더마다 다른 순서로 나온다.

    Args:
        session: DB 세션(읽기만 한다).
        groups: :func:`_add_approve_group` 이 누적한 집 표.
        axis: ``"cancel"`` 또는 ``"return"``.

    Returns:
        ``[{"link_id", "external_order_no", "product_order_count", "targets"}]``.
        ``targets`` 는 ``{"link_id", "external_id", "amount"}`` 목록이고, 건수는 언제나
        이 목록의 길이로 센다 — 따로 센 수를 함께 실으면 두 수가 갈린다.
    """

    approvable = is_cancel_approvable if axis == "cancel" else is_return_approvable
    rows: list[dict[str, Any]] = []
    for group in sorted(groups.values(), key=lambda item: item["link_id"]):
        household = links_of_group(session, group["link_id"])
        targets = [{"link_id": int(row.id),
                    "external_id": str(row.external_id or "").strip(),
                    "amount": _approve_amount(row.raw_snapshot)}
                   for row in household if approvable(row)]
        if not targets:
            continue
        rows.append({
            "link_id": group["link_id"],
            "external_order_no": group["external_order_no"],
            # 집 **전체** 링크 수 — 승인 대상 수와 **다른 축**이라, 모달이 '나머지 N건은
            # 이번에 안 나갑니다'를 이 수로만 말할 수 있다. 서버가 세는 집과 같은 집이다.
            "product_order_count": len(household),
            "targets": sorted(targets, key=lambda item: item["link_id"]),
        })
    return rows


def _add_alive_row(rows: list[dict[str, Any]], *, link_id: int, external_order_no: Any,
                   external_id: Any, amount: int, dispatched: bool,
                   return_pending: bool, read_at: str) -> None:
    """살아 있는 옛 집 하나를 주문번호로 묶어 넣는다(같은 집이면 금액만 더한다).

    **식별자를 함께 싣는다**(2026-08-28 NVREPAY-01). 예전에는 주문번호·금액·건수만 남기고
    ``link_id`` 와 ``external_id`` 를 버렸다. 그런데 취소·반품 라우트는 ``link_id`` 로만
    주소를 잡아서, 화면이 "옛 주문이 살아 있습니다"라고 말하면서 **그 주문을 가리킬 수는
    없었다** — 담당자는 판매자센터를 따로 열어 주문번호로 찾아 들어가고 있었다.
    ``link_id`` 는 집 대표 1건이면 충분하다. 옛 집 pane 이 ``_group_of_link`` 로 형제
    전체를 다시 모으기 때문이다.

    ``dispatched`` 는 **취소냐 반품이냐**를 가른다(발송 전은 취소, 발송 후는 반품).
    집 안에서 하나라도 나갔으면 집 전체를 발송으로 본다 — 서버 가드가 부분 발송 집의
    취소를 집 단위로 거절하므로(``fulfillment.cancel_order``) 화면이 그와 같은 축으로
    말해야 한다.

    Args:
        rows: 누적 목록(제자리 수정).
        link_id: 이 상품주문의 링크 id(집 대표로 첫 건만 남는다).
        external_order_no: 네이버 주문번호(집 키).
        external_id: 네이버 상품주문번호(productOrderId).
        amount: 이 상품주문 결제 금액.
        dispatched: 이 상품주문이 발송 처리됐는가.
        return_pending: 이 상품주문에 **반품 접수가 실제로 나갈** 것인가
            (:func:`fulfillment.is_return_pending` — 나갔고 아직 우리가 접수 안 한 건).
            띠 모달이 "몇 건이 나가는가"를 이 수로만 말한다.
        read_at: 이 링크를 네이버에서 **마지막으로 읽은** 시각(ISO, naive UTC).

    Returns:
        None.
    """
    order_no = str(external_order_no or "").strip()
    if not order_no:
        return
    product_order_id = str(external_id or "").strip()
    for row in rows:
        if row["external_order_no"] == order_no:
            row["amount_total"] += int(amount or 0)
            row["product_order_count"] += 1
            if product_order_id and product_order_id not in row["product_order_ids"]:
                row["product_order_ids"].append(product_order_id)
            row["dispatched"] = row["dispatched"] or bool(dispatched)
            row["return_pending_count"] += 1 if return_pending else 0
            row["read_at"] = _merge_read_at(row["read_at"], read_at)
            return
    rows.append({
        "link_id": int(link_id),
        "external_order_no": order_no,
        "product_order_ids": [product_order_id] if product_order_id else [],
        "amount_total": int(amount or 0),
        "product_order_count": 1,
        "dispatched": bool(dispatched),
        # 집 전체 수와 **다른 축**이다 — 분할 발송 집에서 반품이 나갈 수는 이쪽뿐이다.
        "return_pending_count": 1 if return_pending else 0,
        "read_at": read_at,
    })


def _claim_facts(raw_snapshot: Any) -> dict[str, str]:
    """스냅샷 1건에서 **클레임 단계와 사유 원문**을 꺼낸다.

    추출 규칙은 :func:`mapping.extract_claim` 한 곳에만 둔다 — 같은 값을 두 벌로 읽으면
    pane 위쪽(F-1)과 후보 표가 서로 다른 문장을 말하게 된다. 예전에는 이 함수가 사유
    원문만 꺼내고 ``phase``·``status`` 를 버려서, 정작 판정은 "claimStatus 가 비어 있지
    않은가" 한 비트로 따로 돌았다(2026-08-28 결함).

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        ``{"phase": 단계, "kind": 종류, "detailed_reason": 사유 원문}``. 읽을 수 없으면
        전부 빈 문자열 (**빈 값은 화면이 줄을 안 내고, 빈 단계는 취소로 세지 않는다**).
    """
    empty = {"phase": "", "kind": "", "detailed_reason": ""}
    if not isinstance(raw_snapshot, dict) or not raw_snapshot:
        return empty
    try:
        from foms.services.integrations.naver_commerce.mapping import (
            claim_kind, extract_claim,
        )

        claim = extract_claim(raw_snapshot)
        return {
            "phase": str(claim.get("phase") or ""),
            "kind": claim_kind(claim),
            "detailed_reason": str(claim.get("detailed_reason") or "").strip(),
        }
    except (ValueError, TypeError, AttributeError) as exc:  # 표시용 보조라 흐름을 막지 않는다
        logger.warning("[NAVER] 후보 클레임 추출 실패: %s", exc)
        return empty
