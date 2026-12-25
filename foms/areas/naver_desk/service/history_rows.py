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
    """취소·반품 줄이 찍는 두 문자열 — 배지 낱말과 그 뒤 작은 글자(계약 §3.3).

    목업 확정본이 정본이다: 배지는 `반품 완료 08-26` 처럼 **확정 라벨 뒤에 날짜**를 달고,
    작은 글자는 `단순 변심 · 환불 예정 08-30` · `수거 완료 08-25 · 환불 완료` 처럼
    사유·수거·환불 조각을 잇는다. 서버가 조립하는 이유는 판정표와 같다 — 템플릿에 두면
    HTML 문자열 매칭 말고는 시험할 방법이 없다(2026-08-30 CEO 지적 4).

    **값이 있는 조각만 낸다.** 빈 조각을 빈 칸이나 ``–`` 로 채우면 "값이 없다"와 "우리가
    모른다"가 화면에서 같은 모양이 된다. 날짜는 **확정된 건에만** 붙인다 — 미확정 건에
    붙이면 아직 안 끝난 일에 끝난 날짜를 적는 셈이다.

    Args:
        claim: :func:`_history_claim` 결과.

    Returns:
        ``(배지 낱말, 작은 글자)``. 클레임이 없으면 둘 다 빈 문자열이다.
    """

    if not claim["label"]:
        return ("", "")
    badge = claim["label"]
    collect_text = claim["collect_done_text"]
    # `수거 완료` 집은 배지 낱말이 이미 그 사건이다. 꼬리에 `수거 완료 08-25` 를 또 적으면
    # 한 줄에 같은 낱말이 두 번 선다(2026-08-30 CEO 지적 3). 날짜는 배지로 올리고 꼬리에서
    # 뺀다 — 그 날짜는 **끝난 하위 사건의 시각**이라 미확정 건에 붙어도 거짓이 아니다.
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
    """네이버 축의 두 예외 판정(계약 §2.3-C·D).

    - ``dispatch_moot``: 발송이 0건인데 클레임이 걸려 **더 안 나가는** 집.
      ``발송처리 할 차례``(주황)로 두면 "지금 해라"는 뜻이 되어 되돌릴 수 없는 호출을 부른다.
    - ``naver_skipped``: 네이버 축에 말할 것이 **아예 없는** 집 — 수집 자체가 실패했거나,
      발주확인·발송 전에 취소가 확정됐다. 반대로 발주확인·발송이 이미 있었던 집(반품 완료)은
      파이프를 그대로 낸다 — 그 일은 실제로 일어났다.

    Args:
        place_done_count: 집 안 발주확인 완료 링크 수.
        dispatch: :func:`_history_dispatch` 결과.
        fail: :func:`_history_fail` 결과.
        claim: :func:`_history_claim` 결과.
        statuses: 집 안 링크 상태 목록(중복 제거된 것).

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
    """네이버 파이프 두 칸이 행에 싣는 필드 한 벌 — **재료와 판정 결과를 함께** 준다.

    판정(``*_state``·``*_text``)을 재료 옆에서 만드는 이유: 둘이 떨어지면 재료만 보고
    화면 낱말을 다시 짐작하는 코드가 다른 곳에 생긴다(그 짐작이 템플릿 ``{% set %}``
    사슬이었다 — 2026-08-30 CEO 지적).

    Args:
        group_size: 집 안 링크 수(발주확인·발송 분모).
        place_done_count: 집 안 발주확인 완료 링크 수.
        dispatch: :func:`_history_dispatch` 결과.
        fail: :func:`_history_fail` 결과.
        naver_axis: :func:`_history_naver_axis` 결과.

    Returns:
        ``place_*``·``dispatch_*``·``naver_skipped`` 필드 dict.
    """
    place_state, place_text = _history_place_step(
        done=place_done_count, total=group_size, fail_action=fail["action"])
    dispatch_state, dispatch_text = _history_dispatch_step(
        dispatch=dispatch, moot=naver_axis["dispatch_moot"], fail_action=fail["action"],
        place_done=place_done_count, place_total=group_size)
    note_kind, note_text = _history_pipe_note(
        fail=fail, dispatch_state=dispatch_state, dispatch=dispatch, due=due)
    return {
        # 발주확인 N/M — ``place_pending`` 과 **같은 재료**로 센다
        # (``place_pending == (place_done_count < place_total)`` 이 항상 참이어야 한다).
        "place_done_count": place_done_count,
        "place_total": group_size,
        "place_state": place_state,
        "place_text": place_text,
        # 두 시각과 N/M 은 행에 싣지 않는다 — 부속 문구(`pipe_note_*`)와 파이프 낱말
        # (`dispatch_text`)이 이미 그 값을 담고 있고, 화면이 안 읽는 값을 남기면 다음
        # 사람이 "화면에 이미 있다"고 오독한다(같은 지적이 세 번째다).
        "dispatch_mismatch": dispatch["mismatch"],
        # 경고 줄 전용 시각 — **어긋난 그 링크**의 것이다. ``dispatch_ours_at`` 을 쓰면
        # 정상 발송된 형제의 시각을 "네이버 기록 없음" 이라 말한다.
        "dispatch_mismatch_ours_at": dispatch["mismatch_ours_at"],
        "dispatch_state": dispatch_state,
        "dispatch_text": dispatch_text,
        # 파이프 옆 부속 문구 — 종류는 템플릿이 CSS 클래스로만 옮긴다.
        "pipe_note_kind": note_kind,
        "pipe_note_text": note_text,
        "naver_skipped": naver_axis["naver_skipped"],
    }


def _history_group_axes(group: list[dict[str, Any]], *, lead: dict[str, Any],
                        ordered: list[dict[str, Any]],
                        statuses: list[str]) -> dict[str, Any]:
    """상태 칸이 읽는 축 필드 한 벌(계약 §2.2) — 재료는 **이 집의 멤버뿐**이다.

    집계를 행 조립에서 떼어 놓는 이유: 축이 늘어날 때마다 행 dict 이 부풀면 "무엇이
    기존 필드고 무엇이 새 축인지"가 안 보이고, 축끼리의 판정 순서(실패 > 어긋남 > 해당
    없음)가 dict 리터럴 사이에 흩어진다.

    **판정 결과를 싣는다**(재료가 아니라): 발주확인·발송 칸의 상태 키와 낱말, 취소·반품
    줄의 두 문자열이 전부 여기서 정해진다. 템플릿은 상태 키 → CSS 클래스 대응만 한다
    (계약 §5 의 "레인 C 가 매핑" 은 클래스 대응을 뜻하지 판정 자체를 뜻하지 않는다).

    Args:
        group: 집 멤버 목록(**표시 순서 그대로** — 클레임 라벨 선택이 이 순서에 걸린다).
        lead: 대표(금액 최대) 멤버.
        ordered: **대표 먼저** 정렬한 같은 멤버 목록(관계·실패가 이 순서를 쓴다).
        statuses: 집 안 링크 상태 목록(중복 제거된 것).

    Returns:
        행 dict 에 그대로 합칠 축 필드들(``foms_*``·``relation*``·``place_*``·
        ``dispatch_*``·``fail``·``claim_*``·``shipping_due*``).
    """
    claim = _history_claim(group)
    fail = _history_fail(ordered)
    dispatch = _history_dispatch(group)
    due = _history_shipping_due(group)
    relation, related_order_id = _history_relation(ordered)
    place_done_count = sum(1 for row in group if row["place_confirmed"])
    foms_state = _history_foms_state(lead, statuses)
    naver_axis = _history_naver_axis(place_done_count=place_done_count, dispatch=dispatch,
                                     fail=fail, claim=claim, statuses=statuses)
    claim_badge_text, claim_tail_text = _history_claim_text(claim)
    return {
        # FOMS 축. 라벨은 **서버가 실어** 준다 — 템플릿이 dict 를 다시 뒤지지 않는다.
        "foms_state": foms_state,
        "foms_label": HISTORY_FOMS_LABELS[foms_state],
        # 관계 축. 이력 집은 신규도 ``NEW`` 다(처리 탭 집은 빈 문자열 — 규약이 다르다).
        "relation": relation,
        "relation_label": HISTORY_RELATION_LABELS[relation],
        "related_order_id": related_order_id,
        # `주문 만듦` 접기(2026-09-10) — 판정은 여기, 템플릿은 `if not row.foms_badge_hidden` 뿐.
        "foms_badge_hidden": _history_foms_badge_hidden(foms_state, relation, related_order_id, lead),
        # 네이버 파이프(발주확인·발송) 재료 + 판정 결과.
        **_history_pipe_fields(group_size=len(group), place_done_count=place_done_count,
                               dispatch=dispatch, fail=fail, naver_axis=naver_axis,
                               due=due),
        # 실패 축(발주확인·발송처리 공용). 실패가 없으면 네 값 모두 빈 문자열.
        "fail": fail,
        # 취소·반품 축 — 라벨·단계·사유가 전부 **같은 멤버**에서 나온 값들이다.
        # 화면이 읽는 것은 아래 넷뿐이다. 원재료(사유 코드·시각 3종)를 행에 또 실으면
        # 아무도 안 읽는 값이 되고, 다음 사람이 "화면에 이미 있다"고 오독한다.
        "claim_label": claim["label"],
        # 부분/전부 집계 코드(T5). 라벨은 표시 축이라 낱말이 바뀌고, 분기는 이쪽에 건다.
        "claim_code": claim["code"],
        "claim_phase": claim["phase"],
        # 상태 칸 배지 색(2026-09-03). 단계가 아니라 **돈의 축**으로 칠한다.
        "claim_money_back": claim["money_back"],
        "claim_badge_text": claim_badge_text,
        "claim_tail_text": claim_tail_text,
        # 발송기한은 부속 문구(`pipe_note_*`)가 이미 담는다 — 행에 따로 싣지 않는다.
    }


def _history_group_row(group: list[dict[str, Any]]) -> dict[str, Any]:
    """집(묶음) 하나를 이력 표의 **한 줄**로 접는다 — 재료는 ``group`` 뿐(추가 쿼리 0).

    Args:
        group: 한 집의 멤버 dict 목록(:func:`_link_rows` 가 이미 만들어 둔 것).

    Returns:
        이력 표 한 행. 기존 필드 + :func:`_history_group_axes` 의 축 필드.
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
        # 배지 색 축(2026-09-03) — 돈이 되돌아가는 건이 하나라도 있으면 집도 빨강이다.
        "claim_money_back": any(row["claim_money_back"] for row in group),
        # 발주확인은 상품주문 단위라 한 건만 남아도 그 집은 아직 끝난 게 아니다(T16-A).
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
