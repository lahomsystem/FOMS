"""네이버에서는 취소됐는데 우리 쪽에 남은 주문을 찾는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import selectinload

from foms.areas.naver.service.axes import CLAIM_KIND_LABELS
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE
from foms.areas.naver.service.link_mirror import snapshot_from_mirror
from foms.areas.naver.service.repay_marks import (
    DISCARDABLE_STATUSES,
    GHOST_CLAIM_KINDS,
    GHOST_CLAIM_PHASES,
    GHOST_LIST_LIMIT,
    PARTIAL_LIST_LIMIT,
    PARTIAL_PENDING_PHASES,
    REPAY_EXPECTED_BLOCK_TEXT,
    _claim_of,
    _ghost_snapshot_projection,
    read_repay_expected,
    read_repay_settled,
    stage_label,
)
from foms.services.erp_display import manager_display_name
from foms.services.orders.measure_progress import judge_measure_progress
from models import ExternalOrderLink, Order


def _new_bucket() -> dict[str, Any]:
    """주문 하나의 링크를 접어 담을 빈 버킷.

    Returns:
        빈 버킷 dict.
    """
    return {
        "link_count": 0, "canceled": 0, "amount_total": 0,
        # 클레임 링크만 더한 금액 — 부분 취소 띠가 집 안 일부 취소의 환불 예정액을 말할 때 쓴다.
        "canceled_amount": 0,
        "order_nos": [], "claim_labels": set(), "phases": set(), "kinds": set(),
        # 워크벤치 pane 으로 보낼 대표 링크. 띠에서 불가역 버튼을 누르게 하지
        # 않는 대신(같은 행에 휴지통 버튼과 환불 버튼이 나란히 서면 사고
        # 대기다), **판단 재료가 있는 자리로 보낸다**.
        "lead_link_id": None,
    }


def _fold_link(bucket: dict[str, Any], *, snapshot: Any, order_no: Any,
               link_id: Any) -> tuple[str, str, str]:
    """링크 한 줄을 버킷에 접는다 — 모집단 판정의 **유일한 셈법**.

    :func:`find_ghost_orders`(전 링크 스캔)와 :func:`judge_order_discard`(주문 1건)가
    이 함수 하나를 쓴다. 셈법이 두 벌이 되면 띠와 pane 이 같은 주문을 다르게 판정한다 —
    이 기능의 안전(살아 있는 추가결제 집이 있으면 모집단에서 빠진다)이 바로 그 셈법이다.

    Args:
        bucket: :func:`_new_bucket` 이 만든 버킷(제자리 수정).
        snapshot: ``ExternalOrderLink.raw_snapshot``.
        order_no: ``ExternalOrderLink.external_order_no``.
        link_id: ``ExternalOrderLink.id``.

    Returns:
        그 링크의 ``(클레임 상태 원문, 단계, 종류)``.
    """
    bucket["link_count"] += 1
    if bucket["lead_link_id"] is None:
        bucket["lead_link_id"] = int(link_id)
    claim, phase, kind = _claim_of(snapshot)
    if phase in GHOST_CLAIM_PHASES and kind in GHOST_CLAIM_KINDS:
        bucket["canceled"] += 1
        bucket["claim_labels"].add(claim)
        bucket["phases"].add(phase)
        bucket["kinds"].add(kind)
    product_order = snapshot.get("productOrder") if isinstance(snapshot, dict) else None
    if isinstance(product_order, dict):
        amount = product_order.get("totalPaymentAmount")
        if isinstance(amount, int):
            bucket["amount_total"] += amount
            if phase in GHOST_CLAIM_PHASES and kind in GHOST_CLAIM_KINDS:
                bucket["canceled_amount"] += amount
    text = str(order_no or "").strip()
    if text and text not in bucket["order_nos"]:
        bucket["order_nos"].append(text)
    return claim, phase, kind


def _discard_verdict(bucket: dict[str, Any], status: str, *,
                     repay_expected: bool = False) -> dict[str, Any]:
    """버킷 + 진행 단계 → **판정 3종과 표시 문구**.

    띠(:func:`find_ghost_orders`)와 pane(:func:`judge_order_discard`)이 같은 함수를 쓴다.

    판정 두 축을 분리한다(사용자 결정 2026-09-02·2026-09-04):

    * **열리는가** — 붙은 링크가 **전부** 확정 취소·반품일 때만 연다(돈 축).
    * **사유가 필요한가** — 접수 이후 단계는 관리자가 왜 접는지 적어야 한다(이력 축).
      잠그지는 않는다.

    Args:
        bucket: :func:`_fold_link` 로 접은 버킷.
        status: ``Order.status``.
        repay_expected: 사람이 켠 '재결제 예정' 표시가 있는가
            (:func:`read_repay_expected`). 있으면 휴지통을 잠근다.

    Returns:
        ``claim_kind``·``claim_phase``·``claim_text``·``can_discard``·
        ``discard_needs_reason``·``discard_block``·``status_label``.
        잠금 사유는 **살아 있는 결제 → 확정 전 → 재결제 표시** 순으로 고른다
        (사람이 먼저 알아야 할 사실이 앞이다).
    """
    # 반품과 취소를 한 낱말로 뭉치지 않는다 — 사람이 보는 사실이 다르다.
    # 판정 축은 ``claimType``(:func:`mapping.claim_kind`)이다. 예전에는 상태 이름
    # 접두어를 봐서 ``COLLECTING``·``COLLECT_DONE`` 이 **취소**로 떨어졌다(R-1).
    kind = CLAIM_KIND_LABELS.get(
        "RETURN" if "RETURN" in bucket["kinds"] else "CANCEL", "취소")
    phases = bucket["phases"]
    if phases == {CLAIM_PHASE_DONE}:
        claim_phase, claim_text = "done", f"{kind} 완료"
    elif CLAIM_PHASE_DONE in phases:
        claim_phase, claim_text = "mixed", f"{kind} — 확정 전 포함"
    elif phases:
        claim_phase, claim_text = "pending", f"{kind} 요청 — 확정 전"
    else:
        # 클레임이 하나도 없는 주문 — 띠에는 오지 않고 pane 에서만 온다.
        claim_phase, claim_text = "", ""
    # 붙은 링크가 **전부** 클레임일 때만 유령이다. 부분 취소는 정상 진행 중일 수 있고,
    # 살아 있는 추가결제 집이 붙어 있는 주문도 여기서 걸러진다 — 이 기능의 안전이다.
    whole = bool(bucket["link_count"]) and bucket["canceled"] == bucket["link_count"]
    # **확정된 취소에만** 폐기 버튼을 연다. 확정 전에 접으면 취소가 거부됐을 때
    # 살아 있어야 할 주문이 휴지통에 있다. 이 조건은 돈의 문제라 바뀌지 않는다.
    #
    # 사람이 켠 '재결제 예정' 표시도 같은 자리에서 잠근다(사용자 결정 2026-09-14).
    # 되돌릴 수 있는 표시라 문턱은 휴지통보다 낮다 — 표시를 풀면 다시 열린다.
    can_discard = whole and claim_phase == "done" and not repay_expected
    if not whole:
        # 문장은 부르는 쪽이 사실(건수·살아 있는 집)로 다시 쓴다. 여기서는 축만 말한다.
        discard_block = "이 주문에는 아직 살아 있는 결제가 있습니다"
    elif claim_phase != "done":
        # 꼬리 훈수(`확정 후에 접으세요`)만 뗀다 — 잠금 사유는 앞 절이 온전히 든다.
        # 마침표는 pane 587 이 붙인다(다른 갈래와 같은 규칙) — 여기서는 안 찍는다.
        discard_block = "네이버가 아직 취소를 확정하지 않았습니다"
    elif repay_expected:
        # 앞의 두 사실이 지난 뒤에만 표시가 잠금 사유가 된다. 살아 있는 결제·확정 전은
        # 시스템이 아는 사실이고, 재결제 예정은 사람이 적어 둔 사실이라 뒤에 온다.
        discard_block = REPAY_EXPECTED_BLOCK_TEXT
    else:
        discard_block = ""
    return {
        "claim_kind": kind,
        # 단계와 **완성 문구**를 함께 낸다. 템플릿이 `" 완료"` 를 덧붙이던 시절에는
        # 확정 전 취소가 화면에서 `취소 완료` 로 읽혔다(2026-08-28).
        "claim_phase": claim_phase,
        "claim_text": claim_text,
        "can_discard": can_discard,
        # 접수 이후 단계는 접히긴 하되 **관리자가 사유를 적어야** 한다(2026-09-02).
        # 실측 방문·치수 같은 이력이 붙은 주문을 조용히 지우지 않게 하는 관문이다.
        "discard_needs_reason": status not in DISCARDABLE_STATUSES,
        "discard_block": discard_block,
        "status_label": stage_label(status),
    }


def find_ghost_orders(session, *, limit: int = GHOST_LIST_LIMIT) -> dict[str, Any]:
    """네이버 결제가 전부 취소된 살아 있는 주문 목록 (R-2).

    Args:
        session: 요청 스코프 DB 세션.
        limit: 목록에 담을 최대 건수(수는 전체를 센다).

    Returns:
        ``{"count": 전체 건수, "rows": [...]}``. 각 행은 주문 요약 + 네이버 사실 +
        ``can_discard``(취소 처리 버튼을 열지) + ``discard_block``(못 여는 이유) +
        ``discard_needs_reason``(접으려면 관리자 사유 문장이 필요한지) +
        ``measure``(실측 전/후 표시 축 — 판정에는 안 쓴다) +
        ``repay_expected``(사람이 켠 재결제 예정 표시 dict 또는 ``None``).
    """
    # **사본 컬럼만 읽는다**(NVMIRROR-01). `raw_snapshot` 은 평균 2,194 bytes 로 TOAST 임계를
    # 넘어 그 컬럼을 건드리는 순간 행마다 TOAST 를 한 번 더 읽는다 — 운영 실측으로 같은 스캔이
    # 버퍼 14,736·50.5ms 대 249·0.95ms 였다. 사본으로 판정하면 그 읽기가 아예 없다.
    #
    # 판정은 **한 벌 그대로** 쓴다: 사본을 `snapshot_from_mirror` 로 같은 모양 문서로 되돌려
    # 기존 `_fold_link` 에 넣는다. `if 사본 else 스냅샷` 으로 술어를 갈라 쓰면 R-7 이 재발한다.
    # 링크 읽기는 :func:`_mirror_link_rows` 한 벌이다 — 부분 취소 띠와 같은 리더를 쓴다.
    # 쿼리를 두 벌 두면 "백필 전 행을 어떻게 읽는가"가 띠마다 갈린다.
    buckets: dict[int, dict[str, Any]] = {}
    for order_id, snapshot, order_no, link_id in _mirror_link_rows(session):
        bucket = buckets.setdefault(order_id, _new_bucket())
        _fold_link(bucket, snapshot=snapshot, order_no=order_no, link_id=link_id)

    # 전부 취소된 것만 남긴다(부분 취소 제외 — 정상 진행 중일 수 있다).
    ghost_ids = [order_id for order_id, bucket in buckets.items()
                 if bucket["link_count"] and bucket["canceled"] == bucket["link_count"]]
    if not ghost_ids:
        return {"count": 0, "rows": []}

    orders = (
        session.query(Order)
        .filter(Order.id.in_(ghost_ids), Order.not_deleted_filter())  # perf-ok: id batch
        # 실측 축(judge_measure_progress)이 schedule_dates 관계를 읽는다 — N+1 방지 필수.
        # 같은 이유·같은 패턴이 foms/services/measurement_undated.py 에 있다.
        .options(selectinload(Order.schedule_dates))
        .all()
    )
    if not orders:
        return {"count": 0, "rows": []}

    views: list[dict[str, Any]] = []
    for order in orders:
        bucket = buckets[int(order.id)]
        status = str(order.status or "")
        # 사람이 켠 '재결제 예정' 표시. **모집단에서 빼지 않는다**(사용자 결정 2026-09-14:
        # 숨기지 않는다) — 행은 띠에 그대로 남고 휴지통 버튼만 잠긴다.
        repay = read_repay_expected(order)
        # 사람이 손으로 끝낸 주문(계좌 입금 등)은 **띠에서 뺀다**(사용자 결정 2026-10-01).
        # 재결제 예정 표시가 있을 때만 끝낼 수 있으므로 표시 없는 기록은 무시한다 —
        # 표시를 푼 주문이 옛 기록 때문에 숨으면 안 된다.
        if repay and read_repay_settled(order):
            continue
        views.append({
            "order_id": int(order.id),
            "customer_name": order.customer_name or "",
            "sales_assignee_name": (
                manager_display_name(
                    (order.structured_data or {}).get("parties")
                    if isinstance(order.structured_data, dict) else None
                ) or str(order.manager_name or "").strip()
            ),
            "phone": order.phone or "",
            "status": status,
            "received_date": order.received_date or "",
            "payment_amount": order.payment_amount or 0,
            "naver_order_nos": bucket["order_nos"],
            "naver_link_count": bucket["link_count"],
            "lead_link_id": bucket["lead_link_id"],
            "naver_amount_total": bucket["amount_total"],
            # 표시 축만 추가한다 — 폐기 판정(_discard_verdict)은 이 값을 안 본다.
            "measure": judge_measure_progress(order),
            "repay_expected": repay,
            **_discard_verdict(bucket, status, repay_expected=bool(repay)),
        })

    # 금액 큰 것부터 — 돈이 큰 유령이 더 급하다.
    views.sort(key=lambda row: (-int(row["naver_amount_total"] or 0), -row["order_id"]))
    return {"count": len(views), "rows": views[:limit]}


def _mirror_link_rows(session) -> list[tuple]:
    """띠 두 개가 쓰는 **링크 한 벌** — 사본 컬럼만 읽는다(NVMIRROR-01).

    ``raw_snapshot`` 은 평균 2,194 bytes 로 TOAST 임계를 넘어, 그 컬럼을 건드리는 순간
    행마다 TOAST 를 한 번 더 읽는다(운영 실측: 같은 스캔이 버퍼 14,736·50.5ms 대
    249·0.95ms). 그래서 사본으로 판정하고, 사본이 아직 없는 행(``claim_status IS NULL``
    = 백필 전)만 투영 스냅샷을 따로 읽는다.

    Args:
        session: 요청 스코프 DB 세션.

    Returns:
        ``(order_id, snapshot, external_order_no, link_id)`` 목록 — 스냅샷은 사본을
        :func:`link_mirror.snapshot_from_mirror` 로 되돌린 **판정용 문서**다. 판정 함수를
        두 벌로 갈라 쓰지 않으려고 모양을 맞춰 돌려준다(R-7).
    """
    rows = (
        session.query(ExternalOrderLink.order_id, ExternalOrderLink.claim_status,
                      ExternalOrderLink.claim_type, ExternalOrderLink.payment_amount,
                      ExternalOrderLink.external_order_no, ExternalOrderLink.id)
        .filter(ExternalOrderLink.order_id.isnot(None))
        .all()
    )
    stale_ids = [int(link_id) for _oid, claim_status, _t, _a, _no, link_id in rows
                 if claim_status is None]
    stale_snapshots: dict[int, Any] = {}
    if stale_ids:
        stale_snapshots = {
            int(link_id): snapshot
            for link_id, snapshot in session.query(
                ExternalOrderLink.id,
                _ghost_snapshot_projection(session).label("raw_snapshot"))
            .filter(ExternalOrderLink.id.in_(stale_ids))  # perf-ok: 백필 전 행만
            .all()
        }
    out: list[tuple] = []
    for order_id, claim_status, claim_type, amount, order_no, link_id in rows:
        snapshot = (stale_snapshots.get(int(link_id)) if claim_status is None
                    else snapshot_from_mirror(claim_status=claim_status,
                                              claim_type=claim_type,
                                              payment_amount=amount))
        out.append((int(order_id), snapshot, order_no, link_id))
    return out


def find_partial_claim_orders(session, *,
                              limit: int = PARTIAL_LIST_LIMIT) -> dict[str, Any]:
    """**일부만** 취소·반품 요청된 주문 — 살아 있는 상품주문이 남은 주문 (2026-09-21).

    유령 띠(:func:`find_ghost_orders`)는 일부러 "붙은 링크가 전부 취소"만 센다 — 부분
    취소는 정상 진행 중일 수 있어서다. 그런데 그 제외가 **추가결제가 붙은 주문의 본품
    반품을 통째로 감췄다**: 운영 #5268(김현정)은 본품 5건이 전부 ``RETURN_REQUEST`` 인데
    추가결제 집 6건이 살아 있어 띠 밖이었고, 담당자가 그 반품을 볼 자리가 화면에 없었다
    (2026-09-21 사용자 보고 — "네이버엔 반품 2건인데 FOMS 엔 1건").

    그래서 유령 판정은 **한 글자도 건드리지 않고** 띠를 하나 더 둔다. 모집단은 둘 다 참일
    때다:

    * 같은 ERP 주문에 클레임이 **없는 링크가 하나라도** 살아 있고,
    * 클레임이 **아직 확정 전**(:data:`PARTIAL_PENDING_PHASES`)인 집이 하나라도 있다.

    2026-10-12: 예전에는 "집 하나가 **통째로** 취소"여야 했다. 그래서 **한 집 안에서 일부만**
    취소 요청된 주문이 두 띠 어디에도 안 떴다 — 운영 #5625(김나윤)는 상품주문 7건 중 6건이
    ``CANCEL_REQUEST``·1건이 ``CANCEL_REJECT`` 라 담당자가 승인·거부할 자리가 화면에 없었다.
    이제 집 안 일부 취소 요청도 센다(사용자 결정 2026-10-12).

    셋째 조건이 이 띠를 할 일 목록으로 만든다(근거는 그 상수에 적었다).

    **불가역 버튼은 내지 않는다** — 행이 주는 것은 ``lead_link_id`` 뿐이고, 승인·거부는
    그 집 pane 에서 한다(유령 띠의 `열어서 승인하기` 와 같은 규율).

    Args:
        session: 요청 스코프 DB 세션.
        limit: 목록에 담을 최대 건수(수는 전체를 센다).

    Returns:
        ``{"count": 전체 건수, "rows": [...]}``. 각 행은 주문 요약 + 죽은 집의 클레임
        문구(``claim_text``·``claim_phase``·``claim_kind``) + ``dead_order_nos`` +
        ``alive_link_count`` + ``lead_link_id`` + ``measure``(표시 축).
    """
    # 집 축으로 접는다 — 유령 띠는 주문 축이라 버킷을 공유할 수 없다. 셈법 자체는
    # `_fold_link` 한 벌이라 "무엇을 취소로 세는가"는 두 띠가 같다.
    households: dict[int, dict[str, dict[str, Any]]] = {}
    for order_id, snapshot, order_no, link_id in _mirror_link_rows(session):
        by_no = households.setdefault(order_id, {})
        key = str(order_no or "").strip() or f"link:{int(link_id)}"
        bucket = by_no.setdefault(key, _new_bucket())
        _fold_link(bucket, snapshot=snapshot, order_no=order_no, link_id=link_id)

    picked: dict[int, dict[str, Any]] = {}
    for order_id, by_no in households.items():
        # 클레임이 한 건이라도 있는 집. 통째로 죽은 집만 세면 집 안 일부 취소가 빠진다.
        dead = [bucket for bucket in by_no.values() if bucket["canceled"]]
        alive_links = sum(bucket["link_count"] - bucket["canceled"]
                          for bucket in by_no.values())
        if not dead or not alive_links:
            continue
        pending = [bucket for bucket in dead
                   if bucket["phases"] & set(PARTIAL_PENDING_PHASES)]
        if not pending:
            continue
        # 여러 집이 걸리면 **링크 id 가 가장 작은** 집을 대표로 쓴다 — 렌더마다 흔들리지
        # 않게(유령 띠의 `lead_link_id` 와 같은 결정론).
        lead = min(pending, key=lambda bucket: int(bucket["lead_link_id"] or 0))
        picked[order_id] = {"lead": lead, "dead": dead, "alive_links": int(alive_links)}

    if not picked:
        return {"count": 0, "rows": []}

    orders = (
        session.query(Order)
        .filter(Order.id.in_(list(picked.keys())), Order.not_deleted_filter())  # perf-ok: id batch
        # 실측 축(judge_measure_progress)이 schedule_dates 관계를 읽는다 — N+1 방지 필수.
        .options(selectinload(Order.schedule_dates))
        .all()
    )
    if not orders:
        return {"count": 0, "rows": []}

    views: list[dict[str, Any]] = []
    for order in orders:
        found = picked[int(order.id)]
        lead, dead = found["lead"], found["dead"]
        verdict = _discard_verdict(lead, str(order.status or ""))
        dead_order_nos: list[str] = []
        for bucket in dead:
            for text in bucket["order_nos"]:
                if text not in dead_order_nos:
                    dead_order_nos.append(text)
        views.append({
            "order_id": int(order.id),
            "customer_name": order.customer_name or "",
            "phone": order.phone or "",
            "status": str(order.status or ""),
            "status_label": verdict["status_label"],
            "payment_amount": order.payment_amount or 0,
            # 금액은 **클레임 링크**의 것이다 — 살아 있는 상품주문까지 더하면 환불 예정액을
            # 거짓말한다.
            "naver_amount_total": int(lead["canceled_amount"] or 0),
            "dead_order_nos": dead_order_nos,
            "dead_link_count": int(lead["canceled"]),
            # 대표 집이 통째로 클레임인가 — 화면이 `N건 전부` 와 `M건 중 N건` 을 가른다.
            "dead_whole_household": lead["canceled"] == lead["link_count"],
            "lead_household_link_count": int(lead["link_count"]),
            "alive_link_count": found["alive_links"],
            "lead_link_id": lead["lead_link_id"],
            "claim_kind": verdict["claim_kind"],
            "claim_phase": verdict["claim_phase"],
            "claim_text": verdict["claim_text"],
            # 표시 축만 낸다 — 유령 띠와 같이 모집단 판정은 이 값을 보지 않는다.
            "measure": judge_measure_progress(order),
        })

    # 돈이 큰 것부터 — 유령 띠와 같은 정렬이라 두 띠를 위아래로 읽어도 순서가 같다.
    views.sort(key=lambda row: (-int(row["naver_amount_total"] or 0), -row["order_id"]))
    return {"count": len(views), "rows": views[:limit]}
