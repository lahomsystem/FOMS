"""네이버 창에 보일 한 집의 상태 · 금액 · 예약금 도움말을 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS
from foms.areas.naver_dock.schemas.option_copy import _text

#: 재결제로 대체된 옛 집 행에 붙는 설명 — 화면이 그대로 읽는다.
_SUPERSEDED_NOTE = "재결제로 대체된 이전 주문 — 옛 결제는 환불됐습니다"

#: 취소·반품이 **확정된** 집에 붙는 사유 문구. :data:`_SUPERSEDED_NOTE` 와 갈라 쓴다 —
#: 대체된 집(옛 결제가 환불됨)과 취소된 집은 담당자가 할 일이 다르다.
_SETTLED_NOTE = "취소·반품이 확정된 결제입니다 — 환불 완료"


def _household_settled(claims_by_no: dict[str, list[dict[str, str]]]) -> dict[str, bool]:
    """집마다 **결제가 전부 환불 확정인가** — 죽은 집 판정의 돈 축 (2026-09-16).

    왜 필요한가: 죽은 집 판정이 관계(``relation``) 한 축뿐이라, 재결제가 **두 번** 일어난
    주문에서 먼저 온 재결제 집이 이미 취소 확정돼도 살아 있는 것으로 셌다. 운영 #5158
    김선미에서 도크가 09-14 에 취소된 집(1,134,200원)을 `이번 주문(재결제)` 로 부르고
    금액 카드도 그 돈을 함께 더해, 담당자가 청구액을 10만원 틀리게 읽었다.

    판정은 **확정된 환불만** 센다(``phase == "done"`` 이고 돈이 되돌아가는 종류). 확정 전
    취소 요청은 거부될 수 있어 죽은 집이 아니다 — 거기서 죽었다고 말하면 살아 있는 청구가
    화면에서 사라진다(유령 주문 띠와 같은 규율).

    Args:
        claims_by_no: ``{집 주문번호: [{"phase", "type"}, ...]}`` — 그 집 상품주문들의
            클레임 축(:func:`_row_source` 의 ``claim_phase``·``claim_kind``).

    Returns:
        ``{집 주문번호: 전부 환불 확정인가}``. 행이 없는 집은 ``False``(모르면 살아 있는
        것으로 읽는다).
    """

    settled: dict[str, bool] = {}
    for order_no, entries in claims_by_no.items():
        settled[order_no] = bool(entries) and all(
            _text(entry.get("phase")) == "done"
            and _text(entry.get("type")) in MONEY_BACK_CLAIM_KINDS
            for entry in entries
        )
    return settled


def _household_relations(links: list[Any]) -> dict[str, str]:
    """집(``external_order_no``)마다 관계 하나 — ``NEW`` 가 아닌 값이 이긴다.

    한 집의 형제 링크가 관계를 섞어 갖는 경우가 있다: 붙이기는 집 전체를 함께 찍지만
    **붙인 뒤에 수집된 형제**는 ``server_default='NEW'`` 로 들어온다(같은 사실을
    ``fulfillment.py`` 의 ``close_now`` 판정도 다룬다). 표시용으로는 "이 집이 왜 붙었나"가
    사실이므로 비-``NEW`` 값을 그 집의 관계로 본다.

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 오름차순).

    Returns:
        ``{집 주문번호: 관계}``. 관계는 ``NEW``/``ADDON``/``REPAY`` 대문자.
    """
    relations: dict[str, str] = {}
    for link in links:
        key = _text(link.external_order_no)
        value = _text(link.relation).upper() or "NEW"
        if relations.get(key) in (None, "NEW"):
            relations[key] = value
    return relations


def _household_facts(links: list[Any], order_nos: list[str],
                     settled_by_no: Optional[dict[str, bool]] = None) -> list[dict[str, Any]]:
    """집마다 관계·대체 여부·화면 라벨을 판정한다 (N2 · 2026-08-26).

    왜 필요한가: 재결제로 집이 둘 붙은 주문에서 화면이 두 집을 **같은 톤으로** 세워,
    담당자가 이미 취소된 옛 집의 옵션 원문을 이번 규격으로 읽을 수 있었다. 반대로
    추가결제는 옛 집이 살아 있다 — ``repay_reconcile.deposit_guidance`` 가 근거다
    (재결제는 예약금을 **바꾸고**, 추가결제는 **더한다**). 두 관계를 같게 다루면 살아
    있는 원 주문을 죽은 것으로 그리게 된다.

    집이 하나뿐이면 라벨을 만들지 않는다 — 보통 주문 화면에 무게를 더하지 않는다.
    관계가 전부 ``NEW`` 인 옛 데이터도 라벨이 없다(재결제로 **추정**하지 않는다).

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 오름차순).
        order_nos: 수집 순서의 집 주문번호 목록(중복 접음).

    Returns:
        ``[{"order_no", "relation", "superseded", "label", "note"}]`` — ``order_nos`` 와
        같은 순서.
    """
    relations = _household_relations(links)
    settled_map = settled_by_no or {}
    values = [relations.get(order_no, "NEW") for order_no in order_nos]
    multi = len(order_nos) > 1
    has_repay = "REPAY" in values
    has_addon = "ADDON" in values
    # 살아 있는 재결제 집 중 **마지막에 수집된 것**만 `이번 주문` 이다. 재결제가 두 번
    # 일어나면(첫 재결제도 취소되고 다시 결제) 옛 재결제 집이 취소 확정이라 여기서 빠진다.
    live_repays = [no for no, rel in zip(order_nos, values)
                   if rel == "REPAY" and not settled_map.get(no)]
    current_repay = live_repays[-1] if live_repays else ""
    facts: list[dict[str, Any]] = []
    for order_no, relation in zip(order_nos, values):
        settled = bool(settled_map.get(order_no))
        # 죽은 집 축은 둘이다: **돈이 끝난 집**(취소·반품 확정)과 **재결제로 대체된 집**.
        # 앞의 것이 관계를 이긴다 — 취소 확정된 재결제 집도 죽은 집이다(2026-09-16 #5158).
        superseded = settled or (has_repay and relation == "NEW")
        label = ""
        if multi:
            label = _household_label(relation, superseded=superseded, has_addon=has_addon,
                                     settled=settled,
                                     is_current_repay=order_no == current_repay)
        facts.append({"order_no": order_no, "relation": relation,
                      "superseded": superseded, "settled": settled, "label": label,
                      "note": _SETTLED_NOTE if settled
                              else (_SUPERSEDED_NOTE if superseded else "")})
    return facts


def _household_label(relation: str, *, superseded: bool, has_addon: bool,
                     settled: bool = False, is_current_repay: bool = True) -> str:
    """집 하나가 화면에서 불릴 이름 — 관계마다 문구가 다르다.

    Args:
        relation: 그 집의 관계(``NEW``/``ADDON``/``REPAY``).
        superseded: 재결제로 대체된 옛 집인가.
        has_addon: 이 주문에 추가결제 집이 있는가(그때만 원 주문을 굳이 이름 붙인다).

    Returns:
        화면 라벨. 이름 붙일 근거가 없으면 빈 문자열.
    """
    # 취소·반품이 확정된 집은 관계와 무관하게 **취소된 결제**다. 그 집을 `이번 주문` 이라
    # 부르면 화면이 이미 환불된 돈을 이번 청구로 말한다(#5158).
    if settled:
        return "취소된 결제"
    if relation == "REPAY":
        # 살아 있는 재결제가 둘 이상이면 마지막 집만 `이번 주문` 이다 — 둘 다 그렇게 부르면
        # 어느 쪽이 이번 결제인지 화면이 말하지 못한다.
        return "이번 주문(재결제)" if is_current_repay else "재결제분"
    if relation == "ADDON":
        return "추가결제분"
    if superseded:
        return "이전 주문"
    return "원 주문" if has_addon else ""


def _household_amounts(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """집(``external_order_no``)마다 상품주문 결제액 합계와 **못 읽은 건수** (D3).

    ``amount`` 는 원본 ``totalPaymentAmount`` 가 int 일 때만 실린다(:func:`_row_source` —
    원본 파손이면 그 행 전체가 빈 값으로 온다). 못 읽은 행을 0 으로 더하면 합계가 **조용히
    작아지고**, 그 숫자가 예약금(선금)을 타고 ``잔금 = 출고가 − 예약금`` 으로 흘러가
    고객에게 과다 청구된다. 그래서 더하지 않고 **센다** — 화면·안내가 "모름 N건"을
    말할 수 있으면 사람이 원본을 열어 본다.

    Args:
        rows: :func:`build_dock_payload` 가 만든 행 목록.

    Returns:
        ``{집 주문번호: {"amount_total": int, "amount_unknown": int}}``.
    """
    totals: dict[str, dict[str, int]] = {}
    for row in rows:
        key = _text(row.get("external_order_no"))
        bucket = totals.setdefault(key, {"amount_total": 0, "amount_unknown": 0})
        amount = row.get("amount")
        if isinstance(amount, int):
            bucket["amount_total"] += amount
        else:
            bucket["amount_unknown"] += 1
    return totals


#: 예약금(선금) 안내 상태 4종 — 화면은 이 값으로만 분기한다.
DEPOSIT_HINT_STATES = ("match", "differs", "over", "unknown")


def _deposit_target(households: list[dict[str, Any]]) -> tuple[int, int]:
    """살아 있는 집(대체되지 않은 집)들의 결제액 합계와 못 읽은 건수.

    Args:
        households: :func:`_household_facts` 결과에 :func:`_household_amounts` 가 병합된 목록.

    Returns:
        ``(합계, 모름 건수)``.
    """
    live = [fact for fact in households if not fact.get("superseded")]
    return (sum(int(fact.get("amount_total") or 0) for fact in live),
            sum(int(fact.get("amount_unknown") or 0) for fact in live))


def _deposit_relation_label(households: list[dict[str, Any]]) -> str:
    """도크 금액 카드의 머리말 낱말 — 살아 있는 집들의 관계로 정한다 (2026-09-10).

    사용자 지시로 예약금 목표액·대조 줄·안내문을 걷어내고 "결제 금액 한 줄"만 남겼다.
    낱말은 서버가 정한다 — 화면이 관계 값으로 문구를 조립하면 워크벤치와 두 벌이 된다.

    Args:
        households: :func:`_household_facts` 결과(``relation``·``superseded`` 를 읽는다).

    Returns:
        살아 있는 집이 전부 ``ADDON`` 이면 ``"추가 결제"``, 전부 ``REPAY`` 면 ``"재결제"``,
        ``ADDON``/``REPAY`` 가 ``NEW`` 나 서로 섞이면 ``"네이버 결제"``, 관계 집이 하나도
        없으면(보통 주문) 빈 문자열 — 그때는 카드가 서지 않는다.
    """
    kinds = {_text(fact.get("relation")).upper() or "NEW"
             for fact in households if not fact.get("superseded")}
    if not kinds & {"ADDON", "REPAY"}:
        return ""
    if kinds == {"ADDON"}:
        return "추가 결제"
    if kinds == {"REPAY"}:
        return "재결제"
    return "네이버 결제"


def _deposit_hint(households: list[dict[str, Any]]) -> dict[str, Any]:
    """네이버 결제 금액 카드의 재료 — 낱말과 돈 표기를 **서버가** 만든다 (2026-09-10).

    2026-09-10 까지는 예약금(선금) 목표액·대조 상태·"지금 값에 더해 고치세요" 문장·복사값·
    환불 단서(``state``·``current``·``target``·``target_display``·``diff``·``sentence``·
    ``copy_value``·``note``·``base``)까지 실었다. 사용자 지시로 화면이 그 설명문을 전부 걷고
    **낱말 + 금액 한 줄**만 그리게 되자 읽는 곳이 0 이 됐고, 2026-09-11 에 키·헬퍼
    (``_deposit_note``·``_deposit_base``·``deposit_guidance`` 호출)를 함께 걷어냈다. 예약금 목표액
    셈(옛 예약금 바닥값 + 네이버 결제액)은 워크벤치 정리 카드의 :func:`repay_reconcile.deposit_guidance`
    에만 남아 있고, 붙일 때 새기는 :data:`promotion.NAVER_DEPOSIT_BASE_KEY` 는 그대로다(읽는 곳 없음 —
    별도 판단).

    Args:
        households: ``amount_total``·``amount_unknown``·``relation``·``superseded`` 가 병합된 집 사실 목록.

    Returns:
        ``{"unknown_count", "live_total", "relation_label", "live_total_display"}``.
        ``live_total`` 은 살아 있는(대체되지 않은) 집들의 네이버 결제액 합(원), ``live_total_display``
        는 그 표기(``"1,290,850원"``, 못 읽은 건이 하나라도 있으면 빈 문자열 — 숫자를 못 내는 날엔 숫자를
        말하지 않는다). ``relation_label`` 은 :func:`_deposit_relation_label` 이 정한 카드 머리말
        (``추가 결제``/``재결제``/``네이버 결제``/빈 문자열=카드 없음).
    """
    live_total, unknown = _deposit_target(households)
    return {
        "unknown_count": unknown,
        "live_total": live_total,
        "relation_label": _deposit_relation_label(households),
        "live_total_display": "" if unknown else f"{live_total:,}원",
    }


def _main_qualifier(row: dict[str, Any], fact: dict[str, Any]) -> str:
    """이름이 겹치는 본품을 갈라 말하는 짧은 꼬리표.

    집 라벨이 있으면 그것부터, 그 뒤에 **실제로 있는 번호**의 뒤 4자리를 붙인다. 값을
    지어내지 않는다 — 집 번호가 비면 상품주문번호 뒤 4자리로 떨어진다(둘 다 원본 값이다).

    Args:
        row: 본품 행.
        fact: 그 행이 속한 집의 사실(:func:`_household_facts` 항목). 없으면 빈 dict.

    Returns:
        ``"이전 주문 …4381"`` 같은 문자열. 붙일 근거가 없으면 빈 문자열.
    """
    tail = _text(row.get("external_order_no")) or _text(row.get("external_id"))
    parts = [part for part in (_text(fact.get("label")),
                               f"…{tail[-4:]}" if tail else "") if part]
    return " ".join(parts)


def _main_entries(mains: list[dict[str, Any]],
                  facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """귀속 드롭다운·머리말이 읽는 본품 항목 — 이름이 겹치면 갈라 말한다 (N2).

    실화면 결함(2026-08-26): 집이 둘인 주문에서 본품 선택지 두 개의 이름이 **글자 하나까지
    같아**, 고르는 사람이 어느 쪽인지 분간할 근거가 화면에 없었다. 이름은 원문 그대로 두고
    (복사·검색이 깨지면 안 된다) 꼬리표를 따로 실어 화면이 이름 **앞에** 붙여 읽게 한다 —
    뒤에 붙이면 좁은 select 에서 잘려 다시 같아진다.

    Args:
        mains: 본품 행 목록.
        facts: :func:`_household_facts` 결과.

    Returns:
        ``[{"external_id", "label", "order_no", "relation", "superseded", "qualifier"}]``.
    """
    by_no = {fact["order_no"]: fact for fact in facts}
    labels = [row["product_name"] or row["external_id"] for row in mains]
    entries: list[dict[str, Any]] = []
    for row, label in zip(mains, labels):
        fact = by_no.get(row.get("external_order_no", "")) or {}
        entries.append({
            "external_id": row["external_id"],
            "label": label,
            "order_no": row.get("external_order_no", ""),
            "relation": fact.get("relation", "NEW"),
            "superseded": bool(fact.get("superseded")),
            # 이름이 유일하면 덧붙이지 않는다 — 이미 이름이 구분한다.
            "qualifier": _main_qualifier(row, fact) if labels.count(label) > 1 else "",
        })
    return entries
