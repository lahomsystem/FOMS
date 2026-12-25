"""전체 내역의 한 집 한 줄을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE, CLAIM_PHASE_PROGRESS, CLAIM_PHASE_REQUESTED
from foms.areas.naver_desk.schemas.labels import HISTORY_FOMS_LABELS, HISTORY_RELATION_LABELS
from foms.areas.naver_desk.service.history_axes import (
    _history_claim,
    _history_dispatch,
    _history_dispatch_step,
    _history_fail,
    _history_foms_badge_hidden,
    _history_foms_state,
    _history_pipe_note,
    _history_place_step,
    _history_relation,
    _history_shipping_due,
)

#: 클레임 배지에 붙는 미확정 꼬리(목업 `취소 요청 · 확정 전`). 네이버가 아직 확정하지
#: 않은 두 단계에만 붙고, 라벨 자체는 손대지 않는다 — 정본은 ``CLAIM_STATUS_LABELS`` 다.
_CLAIM_UNSETTLED_TAIL = " · 확정 전"

#: 수거 완료 배지 낱말(``CLAIM_STATUS_LABELS['COLLECT_DONE']``). 꼬리와 겹치는지 볼 때 쓴다.
_CLAIM_COLLECT_DONE_LABEL = "수거 완료"


def _history_claim_text(claim: dict[str, Any]) -> tuple[str, str]:
    """취소 · 반품 줄에 찍는 배지 낱말과 그 뒤 작은 글.

    배지는 '반품 완료 08-26'처럼 확정된 라벨 뒤에 날짜를 달고, 작은 글은 사유 · 수거 · 환불을 잇는다.
    값이 있는 조각만 낸다. 빈 칸을 채우면 '없다'와 '모른다'가 같아 보인다. 날짜는 확정된 것에만 붙인다.

    Args:
        claim: :func:`_history_claim` 결과.

    Returns:
        ``(배지 낱말, 작은 글)``. 취소 · 반품이 없으면 둘 다 빈 글이다.
    """

    if not claim["label"]:
        return ("", "")
    badge = claim["label"]
    collect_text = claim["collect_done_text"]
    # '수거 완료' 배지에는 그 날짜를 배지에 붙이고 작은 글에서는 뺀다. 같은 말이 두 번 서지 않게 한다.
    collect_on_badge = bool(collect_text) and badge.startswith(_CLAIM_COLLECT_DONE_LABEL)
    if collect_on_badge:
        badge += " " + collect_text
    if claim["phase"] in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS):
        badge += _CLAIM_UNSETTLED_TAIL
    elif claim["done_text"]:
        badge += " " + claim["done_text"]
    parts = [part for part in (
        claim["reason"],
        f"수거 완료 {collect_text}" if collect_text and not collect_on_badge else "",
        f"환불 예정 {claim['refund_expected_text']}" if claim["refund_expected_text"] else "",
        "환불 완료" if claim["refund_done"] else "",
    ) if part]
    return (badge, " · ".join(parts))


def _history_naver_axis(*, place_done_count: int, dispatch: dict[str, Any],
                        fail: dict[str, str], claim: dict[str, Any],
                        statuses: list[str]) -> dict[str, bool]:
    """네이버 진행 막대의 두 예외를 정한다.

    - ``dispatch_moot``: 보낸 것이 없는데 취소 · 반품이 걸려 더 안 나가는 집.
    - ``naver_skipped``: 네이버 쪽에 말할 것이 아예 없는 집. 수집이 실패했거나, 발주확인 · 발송
      전에 취소가 확정된 집이다. 이미 발주확인 · 발송을 한 집은 막대를 그대로 낸다.

    Args:
        place_done_count: 집 안에서 발주확인이 끝난 줄 수.
        dispatch: :func:`_history_dispatch` 결과.
        fail: :func:`_history_fail` 결과.
        claim: :func:`_history_claim` 결과.
        statuses: 집 안 연결 줄 상태 목록(겹치는 것은 뺀 것).

    Returns:
        ``{"dispatch_moot": bool, "naver_skipped": bool}``.
    """

    phase = claim["phase"]
    moot = dispatch["done_count"] == 0 and phase in (
        CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS, CLAIM_PHASE_DONE)
    quiet = (place_done_count == 0 and dispatch["done_count"] == 0
             and not fail["action"]) and (
        all(status == "FAILED" for status in statuses)
        or (phase == CLAIM_PHASE_DONE and claim["kind"] in ("CANCEL", "RETURN")))
    return {"dispatch_moot": moot, "naver_skipped": quiet}


def _history_pipe_fields(*, group_size: int, place_done_count: int,
                         dispatch: dict[str, Any], fail: dict[str, str],
                         naver_axis: dict[str, bool],
                         due: dict[str, Any]) -> dict[str, Any]:
    """발주확인 · 발송 두 칸이 집 한 줄에 싣는 값.

    Args:
        group_size: 집 안 줄 수.
        place_done_count: 집 안에서 발주확인이 끝난 줄 수.
        dispatch: :func:`_history_dispatch` 결과.
        fail: :func:`_history_fail` 결과.
        naver_axis: :func:`_history_naver_axis` 결과.
        due: :func:`_history_shipping_due` 결과.

    Returns:
        ``place_*`` · ``dispatch_*`` · ``pipe_note_*`` · ``naver_skipped``.
    """
    place_state, place_text = _history_place_step(
        done=place_done_count, total=group_size, fail_action=fail["action"])
    dispatch_state, dispatch_text = _history_dispatch_step(
        dispatch=dispatch, moot=naver_axis["dispatch_moot"], fail_action=fail["action"],
        place_done=place_done_count, place_total=group_size)
    note_kind, note_text = _history_pipe_note(
        fail=fail, dispatch_state=dispatch_state, dispatch=dispatch, due=due)
    return {
        # ``place_pending`` 과 같은 재료로 센다. 끝난 수가 전체보다 적으면 늘 남은 것이 있다.
        "place_done_count": place_done_count,
        "place_total": group_size,
        "place_state": place_state,
        "place_text": place_text,
        # 두 시각과 끝난 수는 줄에 따로 싣지 않는다. 작은 글과 발송 낱말에 이미 담겨 있다.
        "dispatch_mismatch": dispatch["mismatch"],
        # 경고 줄에는 어긋난 그 줄의 시각을 쓴다.
        "dispatch_mismatch_ours_at": dispatch["mismatch_ours_at"],
        "dispatch_state": dispatch_state,
        "dispatch_text": dispatch_text,
        # 파이프 옆 부속 문구 — 종류는 템플릿이 CSS 클래스로만 옮긴다.
        "pipe_note_kind": note_kind,
        "pipe_note_text": note_text,
        "naver_skipped": naver_axis["naver_skipped"],
    }


def _history_foms_fields(lead: dict[str, Any], ordered: list[dict[str, Any]],
                         statuses: list[str]) -> dict[str, Any]:
    """집 한 줄의 주문 상태 칸과 관계 배지."""
    relation, related_order_id = _history_relation(ordered)
    foms_state = _history_foms_state(lead, statuses)
    return {
        "foms_state": foms_state,
        "foms_label": HISTORY_FOMS_LABELS[foms_state],
        # 내역에서는 새 주문 집도 ``NEW`` 다. 처리 탭은 빈 글을 쓴다.
        "relation": relation,
        "relation_label": HISTORY_RELATION_LABELS[relation],
        "related_order_id": related_order_id,
        "foms_badge_hidden": _history_foms_badge_hidden(foms_state, relation, related_order_id, lead),
    }


def _history_claim_fields(claim: dict[str, Any]) -> dict[str, Any]:
    """집 한 줄의 취소 · 반품 칸. 화면이 읽는 값만 싣는다."""
    badge_text, tail_text = _history_claim_text(claim)
    return {
        "claim_label": claim["label"],
        # 일부인지 전부인지 가르는 코드다. 라벨의 낱말은 바뀔 수 있어 이것으로 가른다.
        "claim_code": claim["code"],
        "claim_phase": claim["phase"],
        # 배지 색은 단계가 아니라 돈이 돌아가는지로 칠한다.
        "claim_money_back": claim["money_back"],
        "claim_badge_text": badge_text,
        "claim_tail_text": tail_text,
    }


def _history_group_axes(group: list[dict[str, Any]], *, lead: dict[str, Any],
                        ordered: list[dict[str, Any]],
                        statuses: list[str]) -> dict[str, Any]:
    """상태 칸이 읽는 값 한 벌. 재료는 이 집의 줄뿐이다.

    화면에 낼 상태 키와 낱말까지 여기서 정한다. 템플릿은 상태 키에 맞는 모양만 고른다.

    Args:
        group: 집의 줄 목록(화면에 보이는 차례. 취소 · 반품 라벨이 이 차례로 정해진다).
        lead: 금액이 가장 큰 대표 줄.
        ordered: 대표를 맨 앞에 둔 같은 줄 목록.
        statuses: 집 안 연결 줄 상태 목록(겹치는 것은 뺀 것).

    Returns:
        집 한 줄에 그대로 합칠 값(``foms_*`` · ``relation*`` · ``place_*`` · ``dispatch_*`` ·
        ``fail`` · ``claim_*``).
    """
    claim = _history_claim(group)
    fail = _history_fail(ordered)
    dispatch = _history_dispatch(group)
    due = _history_shipping_due(group)
    place_done_count = sum(1 for row in group if row["place_confirmed"])
    naver_axis = _history_naver_axis(place_done_count=place_done_count, dispatch=dispatch,
                                     fail=fail, claim=claim, statuses=statuses)
    return {
        **_history_foms_fields(lead, ordered, statuses),
        **_history_pipe_fields(group_size=len(group), place_done_count=place_done_count,
                               dispatch=dispatch, fail=fail, naver_axis=naver_axis,
                               due=due),
        # 발주확인과 발송처리를 함께 보는 실패다.
        "fail": fail,
        **_history_claim_fields(claim),
    }


def _history_group_row(group: list[dict[str, Any]]) -> dict[str, Any]:
    """한 집의 줄들을 내역 표의 한 줄로 접는다. DB 는 더 읽지 않는다.

    Args:
        group: 한 집의 줄 목록.

    Returns:
        내역 표 한 줄.
    """
    # 대표(본품) = 금액 최대. 0원 구성이 제목이 되면 무슨 주문인지 알 수 없다.
    lead = max(group, key=lambda row: (row["amount"] or 0, -row["id"]))
    rest = [row for row in group if row["id"] != lead["id"]]
    amounts = [row["amount"] for row in group if row["amount"] is not None]
    quantities = [row["quantity"] for row in group if row["quantity"] is not None]
    pending = [row for row in group if not row["order_id"]
               and row["sync_status"] in ("COLLECTED", "PENDING_REVIEW")]
    # 묶음 안 상태를 중복 없이(표시 순서 유지) — 한 집에 성공/실패가 섞일 수 있다.
    statuses = list(dict.fromkeys(row["sync_status"] for row in group))
    return {
        "id": lead["id"],
        "external_id": lead["external_id"],
        "external_order_no": lead["external_order_no"],
        "sync_status": lead["sync_status"],
        "created_at": lead["created_at"],
        "order_id": lead["order_id"],
        "customer_name": lead["customer_name"],
        "product": lead["product"],
        "quantity": sum(quantities) if quantities else None,
        "amount": sum(amounts) if amounts else None,
        "payment": lead["payment"],
        # 승격은 집 단위다 — 한 건이라도 취소·반품이면 promote_link_to_order 가 막는다
        # (promotion.py). 화면도 같은 판정으로 버튼을 잠가야 헛클릭이 안 난다.
        "claim_blocking": any(row["claim_blocking"] for row in group),
        # 돈이 돌아가는 줄이 하나라도 있으면 집도 빨강이다.
        "claim_money_back": any(row["claim_money_back"] for row in group),
        # 발주확인은 상품주문마다 하므로 하나라도 남으면 그 집은 아직 끝나지 않았다.
        "place_pending": any(not row["place_confirmed"] for row in group),
        "failure_reason": next((row["failure_reason"] for row in group
                                if row["failure_reason"]), ""),
        "count": len(group),
        "extra_count": len(rest),
        "statuses": statuses,
        **_history_group_axes(group, lead=lead, ordered=[lead, *rest],
                              statuses=statuses),
        "pending_link_id": pending[0]["id"] if pending else None,
        "pending_count": len(pending),
        # 펼침 목록도 대표 먼저(map_group·도크·확인 화면과 같은 순서 규칙).
        "members": [lead, *rest],
    }
