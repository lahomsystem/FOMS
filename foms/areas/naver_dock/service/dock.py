"""주문 고치기 화면의 네이버 창에 보일 값을 모은다."""

from __future__ import annotations

from typing import Any, Optional

from flask import url_for

from foms.areas.naver.service.claim_aggregate import aggregate_claim
from foms.areas.naver.service.constants import ADDON_PRODUCT_CLASS, CHANNEL
from foms.areas.naver_dock.schemas.option_copy import ASSIGN_COMMON, _text, option_copy_chips, split_option_copies
from foms.areas.naver_dock.service.coupon_view import build_coupon_view
from foms.areas.naver_dock.service.dock_household import (
    _deposit_hint,
    _household_amounts,
    _household_facts,
    _household_settled,
    _main_entries,
)
from foms.areas.naver_dock.service.dock_rows import (
    _apply_attribution,
    _extra_payment_summary,
    _row_source,
    _row_width_facts,
    build_width_hint,
)
from foms.services.feature_flags import is_naver_workbench_enabled
from models import ExternalOrderLink

#: 도크에서 워크벤치 **처리 pane** 으로 가는 링크를 낼 수 있는 역할 (R2).
#:
#: 도크가 실리는 ``/edit/<id>`` 는 ADMIN·MANAGER·STAFF 가 연다
#: (``foms/web/orders/edit.py`` ``edit_order`` 의 ``role_required``). 반면 그 링크가
#: 여는 워크벤치 처리 pane 은 발주확인·발송처리·취소처리 같은 **불가역** 버튼이 무장된
#: 화면이다. 링크를 무조건 내면 STAFF 가 자기가 여는 **모든** 네이버 주문에서 클릭 두
#: 번으로 거기 닿는다. 계약(2026-08-23 v3 §0-3)이 규제하는 것은 권한이 아니라 **통로**라,
#: 통로 자체를 두 역할에만 만든다 — 화면에서 숨기는 게 아니라 응답에 싣지 않는다(§0-4).
WORKBENCH_LINK_ROLES = ("ADMIN", "MANAGER")


def _workbench_link_url(viewer: Any, rows: list[dict[str, Any]]) -> Optional[str]:
    """도크 머리말에 낼 **워크벤치 처리 탭 링크** 주소 (R2 · 2026-08-24 스펙 §6).

    필요한 이유: 재결제 집은 발주확인과 발송처리 사이에 며칠이 뜬다. 그 사이 담당자가
    ``확인 완료 — 큐에서 빼기`` 를 먼저 누르면 그 집이 목록 두 원천에서 모두 빠져
    발송처리 버튼에 도달할 길이 주소 수기밖에 남지 않는다(스펙 §5 함정 1).

    어느 집을 여는가: **가장 나중에 수집된 링크**(``rows`` 는 ``link.id`` 오름차순)를
    가리킨다. 워크벤치 pane 은 링크가 속한 집을 ``external_order_no`` 로 되찾으므로
    (``naver_ingest.py`` ``_household_of_link``) 집 안에서는 어느 링크든 같다. 주문에
    집이 둘 이상 붙은 경우(재결제·추가결제로 나중에 붙인 집)에는 **나중에 온 집**이
    아직 처리가 남은 쪽이다 — 원 주문 집은 이미 주문으로 승격돼 있다.

    Args:
        viewer: 지금 편집 화면을 연 :class:`models.User` (미인증이면 None).
        rows: :func:`build_dock_payload` 가 만든 행 목록(``link.id`` 오름차순).

    Returns:
        ``/admin/naver-ingest/triage?tab=work&link_id=<N>``. 역할이 아니거나 워크벤치
        게이트가 꺼져 있으면 ``None`` (그러면 화면에 앵커가 아예 생기지 않는다).
    """
    if not rows or viewer is None:
        return None
    role = str(getattr(viewer, "role", "") or "").strip().upper()
    if role not in WORKBENCH_LINK_ROLES:
        return None

    if not is_naver_workbench_enabled(getattr(viewer, "id", None)):
        return None

    return url_for("admin.naver_ingest_triage", tab="work", link_id=rows[-1]["link_id"])


def _workbench_order_no(links: list[Any], rows: list[dict[str, Any]]) -> Optional[str]:
    """``_workbench_link_url`` 이 여는 집의 주문번호(없으면 None).

    ``_workbench_link_url`` 과 **같은 행**(``rows[-1]``)에서 값을 끌어온다. 머리말이
    말하는 집과 링크가 여는 집이 갈리던 결함(2026-08-25)의 재발 방지다 — 한쪽만
    고치면 다음 사람이 반대쪽을 바꿔 다시 어긋난다.

    Args:
        links: 이 주문의 :class:`models.ExternalOrderLink` 들(``id`` 오름차순).
        rows: 그 링크들로 만든 행 목록(같은 순서).

    Returns:
        집 주문번호 문자열. 행이 없거나 값이 비면 None.
    """
    if not rows:
        return None
    target = rows[-1]["link_id"]
    for link in links:
        if link.id == target:
            return _text(link.external_order_no) or None
    return None


def _household_claim(claims: list[dict[str, str]], *, fallback_label: str,
                     fallback_money_back: bool) -> dict[str, Any]:
    """도크 머리말의 취소·반품 낱말 — **첫 라벨이 아니라 집계**다 (NVCLAIM-ORDER-01 A-7).

    첫 라벨 채택(first-non-empty-wins)은 4건 중 3건만 반품된 집에서 `반품 완료` 를 내놓는다.
    담당자는 그 낱말을 보고 집을 끝난 것으로 읽었고, 본품 ``2026082754601551`` 은
    ``DELIVERING`` 인 채 환불되지 않았다(2026-09-01 황민철, ERP 주문 5026). 트리아지 집
    배지는 555cfe8d7 에서 고쳤고 **도크는 그 배에서 이월된 같은 결함**이다.

    집계 규칙과 낱말표는 트리아지 배지(:func:`naver_ingest._household_claim`)와 **같은
    모듈 한 벌**을 쓴다(:func:`order_candidates.aggregate_claim`) — 두 벌로 두면 같은 집을
    두 화면이 다르게 부른다. 세는 것은 **돈이 되돌아가는 종류**뿐이라, 대체품을 기다리는
    교환 집이 `전부 취소 완료` 가 되지 않는다(R-2, 2026-08-28).

    라벨을 **``partial`` 에서만** 집계 낱말로 바꾸는 이유는 트리아지 배지와 같다: 집 전체가
    같은 단계인 집은 라인 라벨이 더 정확하다(`수거 중`·`환불 대기`처럼 단계까지 말한다).
    첫 라벨이 거짓말을 하는 것은 **부분 상태 하나뿐**이라, 고치는 것도 거기 하나다.

    세는 모집단은 이 ERP 주문의 **링크 전부**다 — 첫 라벨이 보던 집합과 같다. 대체된 옛 집
    (``superseded``)을 빼면, 재결제로 새 집이 붙은 바로 그 사고 모양에서 반품이 통째로
    모집단 밖으로 나가 결함이 그대로 남는다.

    Args:
        claims: 링크별 ``{"phase", "type"}`` 목록(``_row_source`` 의 ``claim_phase`` ·
            ``claim_kind``). ``type`` 에는 이미 풀린 종류를 넣는다 —
            :func:`mapping.claim_kind` 가 ``type`` 을 먼저 본다.
        fallback_label: 부분 상태가 아닐 때 쓸 라인 라벨(기존 first-non-empty 값).
        fallback_money_back: 그 라벨과 **짝인** 환불 판정.

    Returns:
        ``{"claim_code", "claim_label", "claim_money_back"}``. 판정 축은 ``claim_code`` 다 —
        화면이 한국어 낱말을 ``==`` 로 비교하다 데인 적이 있다(order_candidates.py:235).
    """

    aggregate = aggregate_claim(claims)
    partial = aggregate["claim_code"] == "partial"
    return {
        "claim_code": aggregate["claim_code"],
        "claim_label": aggregate["claim_label"] if partial else fallback_label,
        # 라벨과 판정은 **짝으로** 바뀐다. ``partial`` 은 돈이 되돌아가는 종류만 세어 나온
        # 코드라 환불이 반드시 하나 이상 있다 — 첫 라벨이 `반품 거부`(환불 없음)인 집에서
        # 짝을 안 맞추면 화면이 `일부 반품` 이라 적으면서 ⚠ 를 떼는 모순이 난다.
        "claim_money_back": True if partial else fallback_money_back,
    }


def build_dock_payload(db: Any, order: Any, *,
                       viewer: Any = None) -> Optional[dict[str, Any]]:
    """주문의 네이버 수집 링크들을 도크 표시용 payload 로 만든다.

    Args:
        db: 요청 스코프 DB 세션.
        order: 대상 :class:`models.Order`.
        viewer: 지금 화면을 연 :class:`models.User`. 워크벤치 링크를 낼지 판정하는 데만
            쓴다(R2) — 넘기지 않으면 링크는 ``None`` 이다.

    Returns:
        도크 payload dict. 네이버 수집 링크가 없으면 ``None`` (도크 미렌더).
    """

    links = (
        db.query(ExternalOrderLink)
        .filter(
            ExternalOrderLink.channel == CHANNEL,
            ExternalOrderLink.order_id == order.id,
        )
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )
    if not links:
        return None

    rows: list[dict[str, Any]] = []
    recipient_name = ""
    orderer_name = ""
    claim_label = ""
    claim_money_back = False
    recipient_tel2 = ""
    paid_at = ""
    pay_means = ""
    discount = 0
    coupons: list[dict[str, Any]] = []
    coupon_known = True
    memos: list[str] = []
    # 집계용 클레임 축(A-7). 라벨 한 개가 아니라 **전부** 모은다.
    claims: list[dict[str, str]] = []
    # 집별 클레임 축(2026-09-16) — 죽은 집 판정의 돈 축 입력(:func:`_household_settled`).
    # 여기서 모으는 이유: 원본 파싱은 링크마다 한 번뿐이고(``_row_source``), 판정 자리에서
    # 다시 파싱하면 큰 집에서 그 비용이 두 배가 된다.
    claims_by_no: dict[str, list[dict[str, str]]] = {}
    for link in links:
        source = _row_source(link)
        recipient_name = recipient_name or source["recipient_name"]
        orderer_name = orderer_name or source["orderer_name"]
        # 라벨과 그 판정을 **함께** 집는다 — 따로 집으면 A 건의 라벨에 B 건의 판정이 붙는다.
        if not claim_label and source["claim_label"]:
            claim_label = source["claim_label"]
            claim_money_back = source["claim_money_back"]
        entry = {"phase": source["claim_phase"], "type": source["claim_kind"]}
        claims.append(entry)
        claims_by_no.setdefault(_text(link.external_order_no), []).append(entry)
        recipient_tel2 = recipient_tel2 or source["recipient_tel2"]
        paid_at = paid_at or source["paid_at"]
        pay_means = pay_means or source["pay_means"]
        discount += source["discount"]
        coupons.extend(source["coupons"])
        coupon_known = coupon_known and source["coupon_known"]
        # 상품주문마다 메모가 다를 수 있다 — 다른 값은 전부 보존한다(중복만 제거).
        if source["shipping_memo"] and source["shipping_memo"] not in memos:
            memos.append(source["shipping_memo"])
        is_addon = source["product_class"] == ADDON_PRODUCT_CLASS
        state = link.triage_state if isinstance(link.triage_state, dict) else {}
        quantity = source["quantity"]
        name_chip = source["product_name"]
        if name_chip and quantity and quantity > 1:
            name_chip = f"{name_chip} ×{quantity}"
        rows.append({
            "link_id": link.id,
            "external_id": link.external_id,
            # 이 행이 **어느 집에서 왔는가**(N2). 예전에는 집 번호가 payload 최상위에만
            # 있어서, 집이 둘인 주문에서 화면은 행을 집별로 가를 근거가 없었다.
            "external_order_no": _text(link.external_order_no),
            # 관계 정본은 링크 컬럼이다(models.ExternalOrderLink.relation —
            # NEW/ADDON/REPAY). 행 단위로 실어 화면이 추측하지 않게 한다.
            "relation": _text(link.relation).upper() or "NEW",
            "role": "addon" if is_addon else "main",
            "product_name": source["product_name"],
            "option_text": source["option_text"],
            "quantity": quantity,
            "amount": source["amount"],
            "seller_product_code": source["seller_product_code"],
            # 본품 = 옵션 원문 값들, 추가옵션 = 이름(+수량) 칩 하나.
            "copies": (split_option_copies(source["option_text"])
                       if not is_addon else ([name_chip] if name_chip else [])),
            # 같은 칩을 target(들어갈 칸)까지 달아 한 번 더 싣는다. copies 를 dict 목록으로
            # 바꾸지 않고 덧붙이는 이유: SW 가 staticCacheFirst 라 배포 직후 "옛 JS + 새
            # payload" 창이 반드시 생기고, 그때 옛 JS 는 칩을 전부 [object Object] 로 그린다.
            # 추가옵션 이름 칩은 `… ×3` 수량 꼬리가 붙은 구성 이름이라 ERP 제품명이 아니다.
            "copy_chips": (option_copy_chips(source["option_text"])
                           if not is_addon
                           else ([{"value": name_chip, "target": ""}] if name_chip else [])),
            "checked": bool(state.get("checked")),
            "assigned_main": state.get("assigned_main"),
            "reviewed": link.reviewed_at is not None,
            # 쿠폰은 상품주문(행)마다 붙는다 — 집 합계는 이 값들을 더해서 만든다.
            "coupon_count": source["coupon_count"],
            "coupon_discount": source["coupon_discount"],
            "coupon_seller_burden": source["coupon_seller_burden"],
        })

    # 머리말 낱말은 첫 라벨이 아니라 집계다(A-7) — 위에서 모은 첫 라벨은 부분 상태가
    # 아닐 때의 폴백으로만 남는다. 3/4 만 반품된 집이 `반품 완료` 라 읽히던 자리다.
    household_claim = _household_claim(claims, fallback_label=claim_label,
                                       fallback_money_back=claim_money_back)
    claim_label = household_claim["claim_label"]
    claim_money_back = household_claim["claim_money_back"]

    mains = [row for row in rows if row["role"] == "main"]
    if not mains and rows:
        # productClass 가 없거나 전부 추가옵션으로 온 비정상 원본 — 금액 최대를 본품으로
        # 간주한다(map_group 의 대표 선정 규칙과 동일한 폴백).
        lead = max(rows, key=lambda row: row["amount"] or 0)
        lead["role"] = "main"
        mains = [lead]

    # 총폭 조각(W1) — 행마다 싣는다. 화면이 사람 재귀속 뒤에 총폭을 **다시** 세는 근거이고,
    # 길이 해석은 여기 서버에 남는다. `role` 폴백이 끝난 **뒤**에 찍어야 승격된 행이
    # 본품 규칙(길이추가 힌트 없이도 길이를 읽는다)으로 계산된다.
    for row in rows:
        row.update(_row_width_facts(row, is_main=row["role"] != "addon"))

    _apply_attribution(rows)

    # 본품별 총폭 힌트(T14-I) — 귀속은 사람 지정 > 추정 순으로 본다(화면과 같은 규칙).
    # **로드 시점 값**이다. 사람이 귀속을 옮긴 뒤의 총폭은 화면이 행 조각(`width_unit_mm`
    # 등)으로 다시 센다(W1) — 이 dict 는 조각이 없는 옛 화면·옛 응답의 폴백으로 남는다.
    width_hints: dict[str, Any] = {}
    for main in mains:
        addons = [row for row in rows
                  if row["role"] == "addon"
                  and (row["assigned_main"] or row.get("guess_main")) == main["external_id"]]
        hint = build_width_hint(main, addons)
        if hint:
            width_hints[main["external_id"]] = hint

    # 집 번호는 **여러 개일 수 있다**. 주문 하나에 재결제·추가결제 집이 나중에 붙으면
    # 도크는 두 집의 행을 함께 싣는데, 머리말은 그중 첫 집 번호만 말했다. 그런데
    # `워크벤치에서 열기` 는 **가장 나중 집**을 연다(위 _workbench_link_url) — 담당자가
    # 읽은 번호와 눌러서 열리는 집이 어긋나던 자리다(2026-08-25 수정). 순서는 링크
    # id 오름차순(= 수집 순서)이고 중복은 접는다.
    order_nos: list[str] = []
    for link in links:
        text = _text(link.external_order_no)
        if text and text not in order_nos:
            order_nos.append(text)
    order_no = order_nos[0] if order_nos else ""
    # 집마다 관계·대체 여부를 판정하고, 그 사실을 **행에도** 찍는다(N2). 행 단위로 찍는
    # 이유: 귀속(추가옵션이 어느 본품 소속인가)은 집 경계를 넘을 수 있어, 화면이 그룹
    # 머리말만 보고 흐리면 살아 있는 집의 행까지 함께 흐려진다.
    households = _household_facts(links, order_nos, _household_settled(claims_by_no))
    superseded_nos = {fact["order_no"] for fact in households if fact["superseded"]}
    for row in rows:
        row["superseded"] = row["external_order_no"] in superseded_nos
    # 집 단위 결제액(D3). 못 읽은 금액은 0 으로 더하지 않고 센다 — 조용히 작아진 합계가
    # 예약금(선금)을 타고 잔금 과다 청구로 흘러가는 것을 막는다.
    amounts = _household_amounts(rows)
    for fact in households:
        fact.update(amounts.get(fact["order_no"],
                                {"amount_total": 0, "amount_unknown": 0}))
    extra = _extra_payment_summary(order)
    return {
        # 추가결제(차액)·재결제 기록 — 금액은 기록만 하고 출고가·잔금은 사람이 반영한다(T16-F).
        # 아래 둘은 **관계 무시 합계**다(하위호환 — 화면 게이트가 이 숫자를 본다).
        "extra_payment_count": extra["count"],
        "extra_payment_total": extra["total"],
        # 관계별 분해(R1) — 도크가 ADDON/REPAY 를 다른 문구로 말하기 위한 자리.
        "extra_payment_by_relation": {"addon": extra["addon"], "repay": extra["repay"]},
        # 집 전체 쿠폰 합계. 행마다 흩어 두면 사람이 암산해야 한다.
        "coupon_count": sum(int(row["coupon_count"] or 0) for row in rows),
        "coupon_discount": sum(int(row["coupon_discount"] or 0) for row in rows),
        "coupon_seller_burden": sum(int(row["coupon_seller_burden"] or 0) for row in rows),
        # 예약금 옆 쿠폰 그림 · 한 줄 · 내역(2026-11-24). 낱말 · 돈 표기는 서버가 만든다.
        # 안 쓴 주문은 None — 화면에 아무것도 안 생긴다.
        "coupon_view": build_coupon_view(coupons, known=coupon_known),
        "order_no": order_no,
        # 집이 둘 이상인 주문에서 머리말이 사실을 말하게 하는 자리. 화면은 이 목록을
        # 쓰고, `order_no`(첫 집)는 하위호환으로만 남긴다.
        "order_nos": order_nos,
        # 집마다의 관계·라벨(N2). 화면은 이 목록으로 **이전 주문 / 이번 주문**을 가른다.
        # 집이 하나면 라벨이 전부 빈 문자열이라 화면이 오늘과 똑같이 그려진다.
        "households": households,
        # 네이버 결제 금액 카드(2026-09-10) — 낱말(relation_label)·돈 표기(live_total_display)는 서버가
        # 만들고 화면은 노드 2개만 그린다. 예약금 목표액·문장 키는 2026-09-11 에 걷어냈다(읽는 곳 0).
        "deposit_hint": _deposit_hint(households),
        # 위 `workbench_url` 이 실제로 여는 집의 번호. 머리말에서 그 집을 표시해
        # "읽은 번호 != 열리는 집" 을 없앤다. **주소와 같은 행에서 끌어온다** — 둘이
        # 갈리면 이 수정이 무의미해지므로 `rows[-1]` 을 공통 출처로 못박는다.
        "workbench_order_no": _workbench_order_no(links, rows),
        # 워크벤치 처리 탭으로 돌아가는 길(R2). 역할·게이트가 아니면 **None 이 실린다** —
        # 화면에서 숨기는 게 아니라 주소를 만들지 않는다(계약 §0-4).
        "workbench_url": _workbench_link_url(viewer, rows),
        "rows": rows,
        # 본품 항목 — 이름이 겹치는 것끼리는 꼬리표로 갈라 말한다(N2).
        "mains": _main_entries(mains, households),
        "assign_common": ASSIGN_COMMON,
        "recipient_name": recipient_name,
        "orderer_name": orderer_name,
        # 대리주문 표식. 둘 다 값이 있고 다를 때만 참 — 빈 값은 "다름"이 아니다.
        "orderer_differs": bool(recipient_name and orderer_name
                                and recipient_name != orderer_name),
        "shipping_memo": "\n".join(memos),
        "claim_label": claim_label,
        # **판정 축**. 낱말은 표시용이라 분기에 쓰면 문구 한 글자에 로직이 죽는다 —
        # 화면·후속 코드는 이 코드로 가른다(order_candidates.CLAIM_CODE_LABELS 의 키).
        "claim_code": household_claim["claim_code"],
        # 화면이 ⚠ 경고를 붙일지 가르는 값. 라벨 존재만 보면 거부 건에도 경고가 붙는다(R-8).
        "claim_money_back": claim_money_back,
        # 로드 시점 총폭(하위호환 폴백). 지금 화면의 총폭은 행마다 실린 `width_unit_mm`·
        # `width_label`·`width_axes` 로 화면이 다시 만든다(W1).
        "width_hints": width_hints,
        "recipient_tel2": recipient_tel2,
        "paid_at": paid_at,
        "pay_means": pay_means,
        # 묶음이면 상품주문별 할인의 합이 그 집의 총 할인이다.
        "discount": discount,
    }
