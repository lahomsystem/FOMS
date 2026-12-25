"""전체 내역 한 줄의 상태 칸을 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.naver.service.claim_aggregate import aggregate_claim
from foms.areas.naver.service.claim_blocks import claim_reason_text, extract_cancel_axis
from foms.areas.naver.service.claim_phase import claim_kind, extract_claim, is_money_back_claim
from foms.areas.naver.service.run_view import dispatch_time_text
from foms.areas.naver_desk.schemas.labels import FULFILLMENT_ACTION_LABELS
from foms.areas.naver_desk.service.axis_views import dispatch_result_view, return_axis_view
from foms.services.datetime_kst import get_today_kst
from models import ExternalOrderLink

#: 취소 · 반품이 없는 연결 줄에 쓰는 빈 반품 값. 이런 줄에는 :func:`return_axis_view` 를 부르지 않는다.
#: 줄마다 부르면 빈 값을 만드는 헛일만 는다. 내역 표가 읽는 칸만 담는다.
_EMPTY_RETURN_AXIS: dict[str, Any] = {
    "return_completed_at": "",
    "refund_expected_at": "",
    "refund_expected_pending": False,
    "collect_completed_at": "",
    "refund_done": False,
}


def _history_claim_axis(link: ExternalOrderLink,
                        summary: dict[str, Any]) -> dict[str, Any]:
    """연결 줄 하나의 취소 · 반품 값.

    단계와 종류는 요약(``summary``)의 라벨과 같은 연결 줄에서 뽑는다. 서로 다른 줄에서 뽑으면
    화면이 '취소 요청'이라 적고 '확정됨'으로 칠한다.

    반품 값은 취소 · 반품 라벨이 있는 줄만 읽는다. 취소는 확정 시각과 환불 상태가 취소 블록에만
    있어 따로 읽는다. 반품 값에 취소 블록을 섞으면 취소 환불이 반품 진행으로 보인다.
    """
    claim = extract_claim(link.raw_snapshot or {})
    kind = claim_kind(claim)
    axis = return_axis_view(link) if summary["claim_label"] else _EMPTY_RETURN_AXIS
    cancel = (extract_cancel_axis(link.raw_snapshot or {})
              if summary["claim_label"] and kind == "CANCEL" else None)
    return {
        "claim_phase": claim["phase"],
        "claim_kind": kind,
        # 사유는 짧은 코드 라벨만 쓴다. 손님이 쓴 글은 길이가 정해져 있지 않아 좁은 칸에 못 싣는다.
        "claim_reason": claim_reason_text(claim["reason"]),
        # 시각은 한국 시각 `YYYY-MM-DD HH:MM` 이다. 환불이 끝난 집에는 '환불 예정'을 주지 않는다.
        "claim_done_at": (dispatch_time_text(cancel["cancel_completed_at"])
                          if cancel else axis["return_completed_at"]),
        "claim_refund_expected_at": ("" if cancel else axis["refund_expected_at"]
                                     if axis["refund_expected_pending"] else ""),
        # 취소에는 수거가 없다. 반품 값을 그대로 쓰면 취소 집에 '수거 완료'가 뜬다.
        "claim_collect_done_at": ("" if cancel else axis["collect_completed_at"]),
        "claim_refund_done": (cancel["refund_done"] if cancel else axis["refund_done"]),
    }


def history_member_axes(link: ExternalOrderLink,
                         summary: dict[str, Any]) -> dict[str, Any]:
    """연결 줄 하나에서 상태 칸의 재료만 뽑는다. DB 는 더 읽지 않는다.

    Args:
        link: 이미 읽어 둔 연결 줄.
        summary: 같은 줄의 :func:`summarize_snapshot` 결과.

    Returns:
        ``relation`` · ``claim_*`` · ``shipping_due`` · ``dispatch`` · ``fulfillment``.
    """
    return {
        "relation": (link.relation or "").strip().upper(),
        **_history_claim_axis(link, summary),
        "shipping_due": summary["shipping_due"],
        # 발송 판정은 오른쪽 칸과 같은 함수를 쓴다.
        "dispatch": dispatch_result_view(link),
        "fulfillment": (link.triage_state or {}).get("fulfillment") or {},
    }


def history_relation(members: list[dict[str, Any]]) -> tuple[str, Optional[int]]:
    """집이 새 주문인지 추가결제 · 재결제인지와, 그렇게 정한 줄의 주문 id.

    ``ADDON`` 이 하나라도 있으면 ``ADDON``, 없고 ``REPAY`` 가 있으면 ``REPAY``, 아니면 ``NEW`` 다.

    주문 id 는 대표 줄이 아니라 관계를 정한 줄에서 뽑는다. 대표는 금액이 가장 큰 줄이라, 일부만
    ``ADDON`` 인 집에서는 새 주문 줄일 수 있다. 그러면 화면이 엉뚱한 주문으로 데려간다.

    Args:
        members: 대표를 맨 앞에 둔 집의 줄 목록.

    Returns:
        ``(관계, 주문 id)``. ``NEW`` 이거나 관계 줄에 주문이 아직 없으면 id 는 ``None`` 이다.
    """
    for name in ("ADDON", "REPAY"):
        matched = [row for row in members if row["relation"] == name]
        if not matched:
            continue
        # 관계 멤버 중 주문이 붙은 첫 건. 전부 미생성이면 번호를 지어내지 않는다.
        linked = next((row["order_id"] for row in matched if row["order_id"]), None)
        return (name, int(linked) if linked else None)
    return ("NEW", None)


def history_fail(members: list[dict[str, Any]]) -> dict[str, str]:
    """집의 실패. 발주확인과 발송처리를 함께 본다.

    오류가 적힌 첫 줄(대표부터)을 쓴다. 어떤 일인지 안 적힌 기록은 발주확인으로 본다.
    실패 목록 화면과 같은 규칙이라야 두 화면이 같은 실패를 같은 이름으로 부른다.

    Args:
        members: 대표를 맨 앞에 둔 집의 줄 목록.

    Returns:
        ``{"action", "action_label", "reason", "at"}``. 실패가 없으면 모두 빈 글이다.
    """
    for row in members:
        state = row["fulfillment"]
        reason = str(state.get("last_error") or "").strip()
        if not reason:
            continue
        action = str(state.get("last_error_action") or "confirm").strip().lower()
        action = action if action in FULFILLMENT_ACTION_LABELS else "confirm"
        return {
            "action": action,
            "action_label": FULFILLMENT_ACTION_LABELS[action],
            "reason": reason,
            # 원문을 잘라 쓰면 세계 표준시가 그대로 찍혀 발송 시각과 9시간 어긋난다.
            "at": dispatch_time_text(state.get("last_error_at")),
        }
    return {"action": "", "action_label": "", "reason": "", "at": ""}


def history_dispatch(members: list[dict[str, Any]]) -> dict[str, Any]:
    """집의 발송 상황을 :func:`dispatch_result_view` 결과를 모아서 만든다.

    ``mismatch_ours_at`` 은 ``ours_at`` 과 따로 센다. 경고 줄은 어긋난 그 줄의 시각을 써야 한다.
    ``ours_at`` 을 쓰면 정상으로 보낸 다른 줄의 시각을 '네이버 기록 없음'이라고 말하게 된다.

    Args:
        members: 집의 줄 목록(차례는 상관없다).

    Returns:
        ``{"done_count", "total", "ours_at", "naver_at", "mismatch", "mismatch_ours_at"}``.
        시각은 빈 값이 아닌 것 가운데 가장 이른 값이고, 없으면 빈 글이다.
    """
    views = [row["dispatch"] for row in members]
    ours = [view["ours_at"] for view in views if view["ours_at"]]
    naver = [view["naver_at"] for view in views if view["naver_at"]]
    mismatch_ours = [view["ours_at"] for view in views
                     if view["mismatch"] and view["ours_at"]]
    return {
        "done_count": sum(1 for view in views if view["ours_at"] or view["naver_at"]),
        "total": len(members),
        "ours_at": min(ours) if ours else "",
        "naver_at": min(naver) if naver else "",
        # 우리는 보냈다는데 네이버가 침묵하는 링크가 하나라도 있으면 집 전체에 표식을 단다.
        "mismatch": any(view["mismatch"] for view in views),
        # 경고 줄이 쓰는 유일한 시각 — **어긋난 그 링크**의 우리 발송 시각이다.
        "mismatch_ours_at": min(mismatch_ours) if mismatch_ours else "",
    }


def history_shipping_due(members: list[dict[str, Any]]) -> dict[str, Any]:
    """집의 발송기한. 줄 가운데 가장 이른 기한이다.

    처리 탭은 첫 값을 쓰지만, 내역은 '이 집이 언제까지였나'를 보는 화면이라 가장 급한 날짜를 쓴다.
    날짜로 읽지 못하면 화면에 낼 글도 비운다. 원문은 ``shipping_due`` 에 그대로 남는다.

    Args:
        members: 집의 줄 목록(차례는 상관없다).

    Returns:
        ``{"shipping_due"(원문), "shipping_due_text"(MM-DD 또는 빈 글),
        "shipping_due_over_days"(지난 날 수, 0 아래로는 안 간다)}``.
    """
    dues = [row["shipping_due"] for row in members if row["shipping_due"]]
    due = min(dues) if dues else ""
    parsed: Optional[datetime.date] = None
    if due:
        try:
            parsed = datetime.date.fromisoformat(due)
        except (TypeError, ValueError):
            parsed = None
    if parsed is None:
        return {"shipping_due": due, "shipping_due_text": "", "shipping_due_over_days": 0}
    return {"shipping_due": due, "shipping_due_text": parsed.strftime("%m-%d"),
            "shipping_due_over_days": max(0, (get_today_kst() - parsed).days)}


def history_foms_state(lead: dict[str, Any], statuses: list[str]) -> str:
    """집의 주문 상태. 위에서부터 먼저 맞는 것을 고른다.

    읽어 둔 주문에는 지운 것도 들어 있다. 지운 주문을 '주문 만듦'이라 하면 살아 있는 것처럼 보여
    ``closed`` 로 가른다.

    Args:
        lead: 대표 줄(``order_id`` · ``_order`` 를 읽는다).
        statuses: 집 안 연결 줄 상태 목록(겹치는 것은 뺀 것).

    Returns:
        :data:`HISTORY_FOMS_LABELS` 의 키 하나.
    """
    if "FAILED" in statuses:
        return "failed"
    if "PENDING_REVIEW" in statuses:
        return "review"
    if not lead["order_id"]:
        return "collected"
    order = lead["_order"]
    # ``status`` · ``deleted_at`` 은 실제 칸이라 ``getattr`` 기본값을 두지 않는다. 칸 이름이 바뀌면 오류가 나야 한다.
    if order is None or str(order.status or "").upper() == "DELETED" or order.deleted_at:
        return "closed"
    return "linked"


def history_foms_badge_hidden(foms_state: str, relation: str,
                               related_order_id: Optional[int],
                               lead: dict[str, Any]) -> bool:
    """'주문 만듦' 배지를 숨길지 정한다.

    추가결제 · 재결제 집은 주문을 새로 만든 것이 아니라 있던 주문에 결제를 붙인 것이다.
    관계 배지가 대표 줄의 주문을 이미 가리키면 '주문 만듦'은 숨긴다. ``foms_state`` 와
    ``foms_label`` 은 바꾸지 않는다. 걸러 보기 단추와 숫자가 그 값을 센다.

    Returns:
        ``linked`` 이고 관계가 ``ADDON`` · ``REPAY`` 이며 관계 배지의 주문이 대표 줄의 주문일 때만 True.
    """
    if foms_state != "linked" or relation not in ("ADDON", "REPAY"):
        return False
    if not related_order_id or not lead["order_id"]:
        return False
    return int(lead["order_id"]) == int(related_order_id)


def household_claim_badge(claims: list[dict[str, Any]], *, fallback_label: str) -> dict[str, str]:
    """집의 취소 · 반품 배지 낱말. 첫 줄의 라벨이 아니라 집 전체를 모아 정한다.

    첫 라벨만 쓰면 일부만 반품한 집이 '반품 완료'로 보여, 환불이 남은 집을 끝난 것으로 읽게 된다.
    일부만 걸린 집(``partial``)만 모은 낱말을 쓰고, 집 전체가 같은 단계면 단계까지 말해 주는 줄
    라벨을 쓴다. 가르는 기준은 낱말이 아니라 ``claim_code`` 다.

    Args:
        claims: 집 줄들의 취소 · 반품 값(화면에 보이는 차례 그대로).
        fallback_label: 일부만 걸린 집이 아닐 때 쓸 줄 라벨.

    Returns:
        ``{"claim_code", "claim_kind", "claim_label"}``.
    """

    agg = aggregate_claim(claims)
    return {
        "claim_code": agg["claim_code"],
        "claim_kind": agg["claim_kind"],
        "claim_label": agg["claim_label"] if agg["claim_code"] == "partial" else fallback_label,
    }


def history_claim(members: list[dict[str, Any]]) -> dict[str, Any]:
    """집의 취소 · 반품. 라벨을 준 줄에서 단계 · 종류 · 사유를 함께 가져온다.

    Args:
        members: 집의 줄 목록. 화면에 보이는 차례 그대로여야 한다. 대표를 앞으로 옮기면 라벨이
            다른 줄의 것으로 바뀐다.

    Returns:
        ``{"label", "code", "phase", "kind", "money_back", "reason", "done_text",
        "refund_expected_text", "collect_done_text", "refund_done"}``.
        취소 · 반품이 없으면 글은 모두 비어 있다.
    """
    row = next((row for row in members if row["claim_label"]), None)
    if row is None:
        return {"label": "", "code": "alive", "phase": "", "kind": "", "reason": "",
                "money_back": False,
                "done_text": "", "refund_expected_text": "", "collect_done_text": "",
                "refund_done": False}
    # 배지 낱말만 집 전체를 모아 본 것으로 바꾼다. 단계 · 사유 · 날짜는 고른 줄의 사실 그대로다.
    # ``claim_kind`` 는 이미 풀어 둔 종류라 ``type`` 자리에 넣는다.
    aggregate = household_claim_badge(
        [{"phase": member["claim_phase"], "type": member["claim_kind"]} for member in members],
        fallback_label=row["claim_label"])
    return {
        "label": aggregate["claim_label"],
        # 코드가 판정 축이다 — 화면이 한국어 낱말을 ``==`` 로 비교하지 않게 함께 싣는다.
        "code": aggregate["claim_code"],
        "phase": row["claim_phase"],
        "kind": row["claim_kind"],
        # 배지 색은 돈이 돌아가는지로 정한다. 요청 · 처리 중 · 완료는 빨강이고 거부는 아니다.
        "money_back": is_money_back_claim({"phase": row["claim_phase"],
                                           "type": row["claim_kind"]}),
        "reason": row["claim_reason"],
        # 날짜로 못 읽으면 빈 글이라 화면이 그 조각을 안 낸다.
        "done_text": _history_month_day(row["claim_done_at"]),
        "refund_expected_text": _history_month_day(row["claim_refund_expected_at"]),
        "collect_done_text": _history_month_day(row["claim_collect_done_at"]),
        "refund_done": row["claim_refund_done"],
    }


def history_pipe_note(*, fail: dict[str, Any], dispatch_state: str,
                       dispatch: dict[str, Any], due: dict[str, Any]) -> tuple[str, str]:
    """진행 막대 옆 작은 글의 ``(종류, 낱말)``. 위에서부터 먼저 맞는 것 하나만 낸다.

    Args:
        fail: :func:`history_fail` 결과.
        dispatch_state: :func:`history_dispatch_step` 이 정한 상태 키.
        dispatch: :func:`history_dispatch` 결과.
        due: :func:`history_shipping_due` 결과.

    Returns:
        ``(종류, 낱말)``. 종류는 ``when``(보통 글) · ``over``(빨강 배지) · ``""``(안 낸다)이다.
        발송이 끝난 집은 우리가 보냈으면 '시각 · ERP발송', 판매자센터에서 보냈으면
        '시각 · 판매자센터'를 낸다.
    """
    if fail["action"] in ("confirm", "dispatch") and fail["at"]:
        return ("when", fail["at"])
    if dispatch_state == "done" and dispatch["ours_at"]:
        # 우리 기록이 있으면 우리가 보낸 것이다. 네이버가 적은 시각을 쓰면 보낸 쪽과 시각이 어긋난다.
        return ("when", f"{dispatch['ours_at']} · ERP발송")
    if dispatch_state == "done" and dispatch["naver_at"]:
        # 우리 기록이 없는 발송 = 판매자센터에서 직접 나간 것이다.
        return ("when", f"{dispatch['naver_at']} · 판매자센터")
    if dispatch_state == "done":
        return ("", "")
    if due["shipping_due_over_days"] > 0:
        return ("over", f"발송기한 {due['shipping_due_over_days']}일 지남")
    if due["shipping_due_text"]:
        return ("when", f"발송기한 {due['shipping_due_text']}")
    return ("", "")


def history_place_step(*, done: int, total: int, fail_action: str) -> tuple[str, str]:
    """발주확인 칸의 ``(상태 키, 낱말)``. 위에서부터 먼저 맞는 것 하나를 고른다.

    Args:
        done: 집 안에서 발주확인이 끝난 줄 수.
        total: 집 안 줄 수.
        fail_action: :func:`history_fail` 이 준 일 이름.

    Returns:
        ``(상태 키, 화면 낱말)``. 상태 키는 화면의 ``.wb-pipe__s--*`` 모양과 짝이다.
    """
    if fail_action == "confirm":
        return ("bad", "발주확인 실패")
    if done == total:
        # 여러 건이 묶인 집만 N/M 을 붙인다 — `1/1` 은 세는 재미밖에 없다.
        return ("done", f"발주확인 완료 {done}/{total}" if total > 1 else "발주확인 완료")
    if done > 0:
        return ("now", f"발주확인 {done}/{total}")
    return ("now", "발주확인 할 차례")


def history_dispatch_step(*, dispatch: dict[str, Any], moot: bool, fail_action: str,
                           place_done: int, place_total: int) -> tuple[str, str]:
    """발송 칸의 ``(상태 키, 낱말)``. 위에서부터 먼저 맞는 것 하나를 고른다.

    발송이 더 안 나가는 집은 회색 '발송 안 함'이다. '발송처리 할 차례'로 두면 지금 하라는 뜻이 되어
    되돌릴 수 없는 일을 부른다.

    Args:
        dispatch: :func:`history_dispatch` 결과.
        moot: 취소 · 반품이 걸려 발송이 더 안 나가는 집인지.
        fail_action: :func:`history_fail` 이 준 일 이름.
        place_done: 집 안에서 발주확인이 끝난 줄 수.
        place_total: 집 안 줄 수.

    Returns:
        ``(상태 키, 화면 낱말)``.
    """
    done, total = dispatch["done_count"], dispatch["total"]
    if fail_action == "dispatch":
        return ("bad", "발송처리 실패")
    if dispatch["mismatch"]:
        return ("bad", "네이버 기록 없음")
    if moot:
        return ("skip", "발송 안 함")
    if done == total and done > 0:
        return ("done", f"발송처리 완료 {done}/{total}" if total > 1 else "발송처리 완료")
    if done > 0:
        return ("now", f"발송처리 {done}/{total}")
    if place_done == place_total:
        return ("now", "발송처리 할 차례")
    return ("todo", "발송처리")


def _history_month_day(value: str) -> str:
    """``YYYY-MM-DD HH:MM`` 을 ``MM-DD`` 로 줄인다. 날짜로 읽히는 값만 줄인다.

    시각 칸에는 못 읽은 원문이 그대로 올 수 있어, 글자를 잘라 쓰면 엉뚱한 값이 날짜처럼 보인다.

    Args:
        value: 시각 글(빈 값이나 원문일 수 있다).

    Returns:
        ``MM-DD``. 날짜로 못 읽으면 빈 글이다.
    """
    text = (value or "").strip()
    if len(text) < 10:
        return ""
    try:
        parsed = datetime.date.fromisoformat(text[:10])
    except (TypeError, ValueError):
        return ""
    return parsed.strftime("%m-%d")
