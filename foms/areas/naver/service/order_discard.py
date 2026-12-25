"""남은 주문을 버려도 되는지 가린다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.axes import RELATION_LABELS
from foms.areas.naver.service.ghost_orders import _discard_verdict, _fold_link, _new_bucket
from foms.areas.naver.service.grouping import resolve_group_key
from foms.areas.naver.service.repay_marks import (
    GHOST_CLAIM_KINDS,
    GHOST_CLAIM_PHASES,
    _claim_of,
    read_repay_expected,
    read_repay_settled,
)
from foms.services.orders.measure_progress import judge_measure_progress
from foms.services.orders.soft_delete import read_order_trash
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink, Order


def find_repay_candidate_links(session, phones: list[str]) -> dict[str, list[dict[str, Any]]]:
    """유령 주문의 전화번호로 **아직 아무 주문에도 안 붙은 집**을 찾는다 (재결제 짝 후보).

    유령 주문 옆에 "8/24 집이 큐에 대기 중" 이 함께 보이면 담당자가 그 자리에서
    재결제로 정리할지 판단할 수 있다. 실데이터 3건 중 2건(#4462·#4466)에 짝이 있었다.

    Args:
        session: DB 세션.
        phones: 유령 주문의 전화번호 목록.

    Returns:
        ``{전화번호: [{external_order_no, created_at, link_id}]}``.
    """

    wanted = {normalize_phone_digits(phone) for phone in phones if phone}
    wanted.discard("")
    if not wanted:
        return {}

    pairs: dict[str, list[dict[str, Any]]] = {}
    rows = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.order_id.is_(None),
                ExternalOrderLink.sync_status == "COLLECTED")
        .order_by(ExternalOrderLink.id.desc())
        .limit(500)  # perf-ok: 미연결 집만, 최신 우선
        .all()
    )
    for link in rows:
        snapshot = link.raw_snapshot if isinstance(link.raw_snapshot, dict) else {}
        product_order = snapshot.get("productOrder")
        if not isinstance(product_order, dict):
            continue
        shipping = product_order.get("shippingAddress")
        tel = normalize_phone_digits((shipping or {}).get("tel1")) if isinstance(shipping, dict) else ""
        if not tel or tel not in wanted:
            continue
        # 이미 취소된 집은 재결제 짝이 아니다 — 그것도 유령이다. 확정 전 취소도 같이
        # 뺀다(동작 불변). 거부·철회는 살아 있는 집이라 이제 후보에 남는다.
        if _claim_of(snapshot)[1] in GHOST_CLAIM_PHASES:
            continue
        seen = pairs.setdefault(tel, [])
        order_no = str(link.external_order_no or "")
        if any(row["external_order_no"] == order_no for row in seen):
            continue
        seen.append({
            "external_order_no": order_no,
            "link_id": int(link.id),
            "created_at": link.created_at,
        })
    return pairs


def attach_repay_candidates(session, ghosts: dict[str, Any]) -> None:
    """유령 목록 각 행에 재결제 짝 후보를 붙인다(제자리 수정).

    Args:
        session: DB 세션.
        ghosts: :func:`find_ghost_orders` 결과.

    Returns:
        None.
    """

    rows = ghosts.get("rows") or []
    if not rows:
        return
    pairs = find_repay_candidate_links(session, [row["phone"] for row in rows])
    for row in rows:
        digits = normalize_phone_digits(row["phone"]) or ""
        row["repay_candidates"] = pairs.get(digits, [])


def _alive_house_text(houses: list[dict[str, Any]]) -> str:
    """살아 있는 집 목록 → 사람이 읽는 한 토막(최대 2집 + 나머지 건수).

    Args:
        houses: ``external_order_no``·``relation``·``amount`` 를 가진 집 목록.

    Returns:
        ``"추가결제 2026...(1,082,140원)"`` 꼴. 목록이 비면 빈 문자열.
    """
    if not houses:
        return ""
    shown = [
        f"{RELATION_LABELS.get(house['relation'], '결제')} {house['external_order_no']}"
        f"({house['amount']:,}원)"
        for house in houses[:2]
    ]
    text = ", ".join(shown)
    if len(houses) > 2:
        text = f"{text} 외 {len(houses) - 2}집"
    return text


def _pair_amounts(session, order_nos: list[str]) -> dict[str, int]:
    """재결제 짝 후보 집의 **정확한 금액 합계**.

    :func:`find_repay_candidate_links` 는 최신 500행만 훑고 주문번호로 중복을 접는다 —
    거기서 금액을 세면 집이 상한에 걸려 잘렸을 때 화면이 **틀린 돈**을 말한다. 후보로
    뽑힌 주문번호만 다시 정확히 센다(후보는 많아야 몇 건이다).

    Args:
        session: DB 세션.
        order_nos: 후보 집의 네이버 주문번호 목록.

    Returns:
        ``{주문번호: 합계}``.
    """
    if not order_nos:
        return {}
    rows = (
        session.query(ExternalOrderLink.external_order_no, ExternalOrderLink.raw_snapshot)
        .filter(ExternalOrderLink.external_order_no.in_(order_nos),  # perf-ok: 후보 몇 건
                ExternalOrderLink.order_id.is_(None))
        .all()
    )
    totals: dict[str, int] = {}
    for order_no, snapshot in rows:
        product_order = snapshot.get("productOrder") if isinstance(snapshot, dict) else None
        amount = product_order.get("totalPaymentAmount") if isinstance(product_order, dict) else None
        totals[str(order_no or "")] = totals.get(str(order_no or ""), 0) + (
            amount if isinstance(amount, int) else 0)
    return totals


def _partial_discard_text(*, alive: dict[str, dict[str, Any]], house_keys: set[str],
                          group_key: str, bucket: dict[str, Any]) -> str:
    """부분 취소 주문의 **닫힌 사유 문장** — 세 갈래.

    왜 세 갈래인가: 한 주문에 옛 결제(취소된 집)와 재결제(살아 있는 집)가 함께 붙는다.
    예전에는 링크 축 한 줄로만 말해서 ``14건 중 9건만 취소됐습니다`` 가 나왔는데 사실은
    9건이 옛 집이고 5건이 지금 받은 새 결제였다. **링크 수와 집 수를 한 문장에 섞지
    않는다** — 집 축으로 말할 사실이 있을 때만 집 축으로 말한다. 죽은 집이 0집이면
    집 축은 ``3집 중 0집이 취소됐고`` 라는 헛소리가 되므로 링크 축으로 떨어뜨린다.

    문장 전용이라 **판정(``can_discard``)은 보지도 않는다** — 판정 축을 한 글자도
    바꾸지 않았다.

    Args:
        alive: 살아 있는 링크가 1건 이상인 집(묶음키 → 집 요약).
        house_keys: 이 주문에 붙은 **모든** 집의 묶음키(취소된 집 포함).
        group_key: pane 이 지금 열고 있는 집의 묶음키(없을 수 있다).
        bucket: :func:`_fold_link` 로 접은 버킷(링크 축 사실).

    Returns:
        화면에 그대로 찍히는 한 문장.
    """
    house_total = len(house_keys)
    alive_house_count = len(alive)
    dead_house_count = house_total - alive_house_count
    # 문장은 짧을수록 읽힌다(2026-09-08 담당자 지적) — 앞머리 설명과 맺음말을 걷어내고
    # 사실만 남긴다. 무엇을 해야 하는지는 버튼과 꼬리표가 이미 말한다.
    link_axis = ("부분 취소 건 — 상품주문 "
                 f"{bucket['link_count']}건 중 {bucket['canceled']}건만 취소됐습니다")
    if not group_key or group_key not in house_keys:
        # 이 주문에 없는 집이면 집 축으로 말할 사실이 없다.
        return link_axis
    if group_key not in alive:
        # 앞머리는 뒤 절의 요약이라 뺐다 — 판정을 먼저 놓는다(2026-09-08).
        # `이 집만` 이 아니라 `이전 주문` 이라고 말하는 이유(2026-09-08 담당자 지시):
        # 이 자리는 재결제가 살아 있고 지금 열려 있는 집이 죽은 갈래다. 담당자가 보는 것은
        # `집` 이 아니라 **옛 주문**이라, 화면 낱말이 사람 낱말을 따라간다.
        return ("이전 주문 취소 됐습니다 — "
                f"{_alive_house_text(list(alive.values()))}은 살아 있습니다")
    if dead_house_count >= 1:
        # 맺음말은 `정리 계획 열기` 버튼이 같은 화면에서 이미 말한다 — 숫자만 남긴다.
        return ("이 주문에 붙은 "
                f"{house_total}집 중 {dead_house_count}집만 취소됐습니다 — 이 집을 포함한 "
                f"{alive_house_count}집은 살아 있습니다")
    return link_axis


def judge_order_discard(session, order_id: int, *, group_key: str = "") -> dict[str, Any]:
    """**주문 하나**만 판정한다 — 워크벤치 집 pane 의 휴지통 버튼용.

    왜 따로 두는가
    --------------
    pane 은 '집' 화면이지만 휴지통은 **주문**을 접는다. pane 이 자기 축(집 단위)으로
    판정식을 새로 만들면 :func:`find_ghost_orders` 가 지키던 안전 —
    ``canceled == link_count`` 라서 살아 있는 추가결제 집이 붙어 있는 주문은 모집단에서
    자동으로 빠진다 — 이 사라진다. 그래서 셈법(:func:`_fold_link`)과 판정
    (:func:`_discard_verdict`)은 띠와 **같은 함수**를 쓰고, 이 함수가 바꾸는 것은
    조회 범위뿐이다(전 링크 스캔은 pane 마다 돌리기 무겁다).

    Args:
        session: 요청 스코프 DB 세션.
        order_id: 판정할 ERP 주문 id.
        group_key: pane 이 지금 열고 있는 집의 묶음키. **판정에는 쓰지 않는다** —
            닫힌 사유 문장이 '부분 취소'인지 '살아 있는 집 동거'인지 가르는 데만 쓴다.

    Returns:
        ``applicable``(이 주문에 클레임이 하나라도 있어 이 블록을 그릴지) ·
        ``can_discard`` · ``discard_needs_reason`` · ``discard_block`` 과
        화면이 재진술할 사실(``status_label``·``link_count``·``canceled_count``·
        ``claim_kind``·``repay_candidates``·``measure``·``repay_expected``·
        ``in_ghost_band``).
    """
    rows = (
        session.query(ExternalOrderLink.id, ExternalOrderLink.raw_snapshot,
                      ExternalOrderLink.external_order_no, ExternalOrderLink.group_key,
                      ExternalOrderLink.relation)
        .filter(ExternalOrderLink.order_id == int(order_id))  # perf-ok: 주문 1건
        .all()
    )
    # 블록을 안 그리는 경로라 휴지통 3종도 고정값이다. "이 주문이 휴지통인가" 의 화면
    # 정본은 pane 머리줄의 독립 키(``order_trashed``)이고, 여기 값은 **블록이 그려질 때만**
    # 사실을 말한다.
    blank = {"applicable": False, "can_discard": False, "discard_needs_reason": False,
             "discard_block": "", "repay_candidates": [], "repay_expected": None,
             "repay_settled": None, "in_ghost_band": False,
             "trashed": False, "trashed_at_text": "", "trashed_note": ""}
    if not rows:
        return blank

    bucket = _new_bucket()
    alive: dict[str, dict[str, Any]] = {}
    # 취소된 링크의 집 키까지 **전부** 모은다 — 문장이 "몇 집 중 몇 집" 을 말하려면 죽은
    # 집도 세야 하기 때문이다. 이 집합은 **문장 전용**이고, 모집단 판정
    # (``canceled == link_count``)은 여전히 링크 축이라 판정 축은 그대로다.
    house_keys: set[str] = set()
    for link in rows:
        _, phase, kind = _fold_link(bucket, snapshot=link.raw_snapshot,
                                    order_no=link.external_order_no, link_id=link.id)
        house_key = resolve_group_key(link)
        house_keys.add(house_key)
        if phase in GHOST_CLAIM_PHASES and kind in GHOST_CLAIM_KINDS:
            continue
        # 살아 있는 링크(클레임이 없거나 거부·철회)는 **집 단위로** 모은다. 문장이
        # 상품주문마다 한 줄씩 나오면 사람이 몇 집인지 못 읽는다.
        house = alive.setdefault(house_key, {
            "external_order_no": str(link.external_order_no or ""),
            "relation": str(link.relation or "NEW"),
            "amount": 0,
        })
        product_order = (link.raw_snapshot.get("productOrder")
                         if isinstance(link.raw_snapshot, dict) else None)
        amount = product_order.get("totalPaymentAmount") if isinstance(product_order, dict) else None
        if isinstance(amount, int):
            house["amount"] += amount

    order = session.get(Order, int(order_id))
    # 휴지통 조건을 여기서 뺐다(2026-09-07). 접힌 순간 블록이 통째로 사라져 화면이
    # "휴지통으로 보냈다" 는 사실을 아무 데서도 말하지 않았다 — 모집단·판정식은 그대로다.
    if order is None or not bucket["canceled"]:
        # 클레임이 하나도 없는 주문에는 이 블록을 그리지 않는다 — pane 마다
        # `지금은 안 됨` 버튼이 상시로 서 있으면 그 자리는 아무도 안 읽는다.
        return blank

    status = str(order.status or "")
    # 띠와 **같은 값·같은 함수**. 표시가 있으면 판정이 잠기고 문구가 바뀐다.
    repay = read_repay_expected(order)
    settled = read_repay_settled(order) if repay else None
    verdict = _discard_verdict(bucket, status, repay_expected=bool(repay))
    trash = read_order_trash(order)
    whole = bucket["canceled"] == bucket["link_count"]
    if not whole:
        # 여기서만 문장을 사실로 다시 쓴다. **판정은 바꾸지 않는다.**
        verdict["discard_block"] = _partial_discard_text(
            alive=alive, house_keys=house_keys, group_key=group_key, bucket=bucket)
    if settled:
        # 받음 처리한 주문에 "결제가 들어오면 저절로 풀립니다" 가 남으면 거짓말이다.
        verdict["discard_block"] = "재결제를 받음 처리했습니다 — 되돌리면 다시 재결제 기다림이 됩니다"
    if trash["trashed"]:
        # 휴지통 사실이 가장 먼저 읽혀야 한다. 이 덮어쓰기는 **좁히기만** 한다(True→False):
        # 라우트(``naver_ingest_ghost_discard``)는 이미 휴지통을 뺀 모집단으로 막고 있었고,
        # 이제 화면이 라우트와 같은 말을 한다. ``can_discard=False`` 라 아래 재결제 짝
        # 조회도 돌지 않는다.
        verdict["can_discard"] = False
        verdict["discard_block"] = "이미 휴지통에 있습니다 — 주문 목록 휴지통에서 되돌립니다"

    # 재결제 짝은 **열린 버튼에만** 경고로 붙인다(사용자 결정: 잠그지 않는다).
    # 닫힌 상태에서는 그릴 자리가 없으므로 조회도 하지 않는다.
    candidates: list[dict[str, Any]] = []
    if verdict["can_discard"]:
        pairs = find_repay_candidate_links(session, [order.phone or ""])
        candidates = pairs.get(normalize_phone_digits(order.phone or "") or "", [])
        totals = _pair_amounts(session, [row["external_order_no"] for row in candidates])
        for row in candidates:
            row["amount"] = totals.get(row["external_order_no"], 0)

    return {
        "applicable": True,
        "order_id": int(order.id),
        "customer_name": order.customer_name or "",
        "status": status,
        "link_count": bucket["link_count"],
        "canceled_count": bucket["canceled"],
        "repay_candidates": candidates,
        # 띠와 **같은 함수·같은 문구**. pane 용으로 다시 만들지 않는다.
        "measure": judge_measure_progress(order),
        # 사람이 켠 재결제 예정 표시 — 띠와 같은 키·같은 모양. 없으면 ``None`` 이다
        # (모양이 갈리면 pane 이 없는 값을 읽는다).
        "repay_expected": repay,
        # 손으로 끝낸 재결제 기록(2026-10-01) — 있으면 띠에서 빠지고 pane 이 되돌리기를 연다.
        "repay_settled": settled,
        # 이 주문이 지금 유령 띠 모집단에 들어 있는가 — 라우트(:func:`find_ghost_orders`:
        # 링크가 있고 전부 취소이며 휴지통이 아닌 주문)와 **같은 술어**를 서버가 한 벌로
        # 내려 준다. 화면이 ``link_count == canceled_count`` 를 손으로 다시 세면 판정 축이
        # 두 벌이 되어 pane 버튼이 라우트와 다른 말을 하게 된다.
        "in_ghost_band": (bool(bucket["link_count"]) and whole and not trash["trashed"]
                          and not settled),
        # 표기 전용 사실을 먼저 깔고 **판정 키를 마지막에** 싣는다(기존 모양 유지).
        **trash,
        **verdict,
    }
