"""전체 내역 한 줄의 상태 칸을 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.naver.service.claim_aggregate import aggregate_claim
from foms.areas.naver.service.claim_blocks import claim_reason_text, extract_cancel_axis
from foms.areas.naver.service.claim_phase import claim_kind, extract_claim, is_money_back_claim
from foms.areas.naver.service.run_view import _dispatch_time_text
from foms.areas.naver_desk.schemas.labels import FULFILLMENT_ACTION_LABELS
from foms.areas.naver_desk.service.axis_views import _dispatch_view, _return_axis_view
from foms.services.datetime_kst import get_today_kst
from models import ExternalOrderLink

#: 클레임이 없는 링크가 쓰는 반품 축 자리값 — :func:`_return_axis_view` 를 **부르지
#: 않기 위한** 것이다. 링크마다 부르면 쪽당 50집 × 멤버 수만큼 빈 값을 만드는 헛일이
#: 붙는다(2026-08-30 CEO 지적 — 링크당 파싱). 키는 이력 표가 읽는 것만 담는다.
_EMPTY_RETURN_AXIS: dict[str, Any] = {
    "return_completed_at": "",
    "refund_expected_at": "",
    "refund_expected_pending": False,
    "collect_completed_at": "",
    "refund_done": False,
}


def _history_member_axes(link: ExternalOrderLink,
                         summary: dict[str, Any]) -> dict[str, Any]:
    """이력 멤버(링크) 한 건의 축 원재료 — 집계에 쓸 값만 뽑는다(**추가 쿼리 0**).

    ``claim_label``(이미 실려 있다)·``claim_phase``·``claim_kind`` 는 **같은 링크의 같은**
    :func:`mapping.extract_claim` **결과**여야 한다. 라벨은 A 링크에서, 단계는 B 링크에서
    뽑으면 화면이 "취소 요청"이라 적으면서 "확정됨"으로 칠한다(계약 §2.1).

    :func:`extract_claim` 은 :func:`promotion.summarize_snapshot` 안에서 이미 한 번 돈다.
    여기서 한 번 더 부르는 것은 **순수 파이썬 파싱**이라 쿼리가 0이고, 대신 여러 화면이
    공유하는 ``summarize_snapshot`` 을 안 건드린다(레인 격리).

    Args:
        link: 이력 페이지가 **이미 읽어 둔** 링크(여기서 새로 조회하지 않는다).
        summary: 같은 링크의 :func:`promotion.summarize_snapshot` 결과(재계산 금지).
            ``claim_label`` 이 비어 있으면 반품 축을 **아예 파싱하지 않는다**.

    Returns:
        멤버 dict 에 합칠 축 값들 — ``relation``·``claim_*``·``shipping_due``·
        ``dispatch``(:func:`_dispatch_view` 결과 그대로)·``fulfillment``.
    """

    claim = extract_claim(link.raw_snapshot or {})
    kind = claim_kind(claim)
    # 반품 축은 **클레임이 있는 링크에만** 판다. 판정에 쓰는 술어(``claim_label``)는
    # :func:`_history_claim` 이 멤버를 고를 때 쓰는 것과 **같은 값**이라, 라벨을 준 멤버는
    # 반드시 축도 갖는다(둘이 갈리면 화면이 라벨만 있고 날짜가 없는 집을 만든다).
    axis = _return_axis_view(link) if summary["claim_label"] else _EMPTY_RETURN_AXIS
    # 취소 축은 **따로** 판다. 반품 축이 ``cancel`` 블록을 일부러 빼기 때문에(취소 블록의
    # 환불 필드가 반품 진행으로 새던 결함) 순수 취소 건은 확정 시각도 환불 상태도 영영
    # 빈 값이었다 — 목업의 `취소 완료 08-27` 이 그래서 안 나왔다(2026-08-30).
    # 반품 축에 ``cancel`` 을 도로 넣지 않는다: 고친 누출을 되살리는 짓이다.
    cancel = (extract_cancel_axis(link.raw_snapshot or {})
              if summary["claim_label"] and kind == "CANCEL" else None)
    return {
        "relation": (link.relation or "").strip().upper(),
        "claim_phase": claim["phase"],
        "claim_kind": kind,
        # 사유는 **코드 라벨**이다 — 목업 확정본의 `단순 변심`·`색상·사이즈 변경` 이
        # :data:`mapping.CLAIM_REASON_LABELS` 의 낱말이다. 고객이 쓴 원문
        # (``detailed_reason``)은 길이가 안 정해져 있어 좁은 상태 칸에 못 싣는다 —
        # 원문은 pane 이 그대로 낸다(축이 다르다).
        "claim_reason": claim_reason_text(claim["reason"]),
        # 반품 축 시각 3종 — 이미 KST `YYYY-MM-DD HH:MM` 로 펴진 값이다.
        # "끝난 뒤의 환불 예정"은 미래형 거짓말이라 확정된 집에서는 빈 값으로 준다.
        "claim_done_at": (_dispatch_time_text(cancel["cancel_completed_at"])
                          if cancel else axis["return_completed_at"]),
        "claim_refund_expected_at": ("" if cancel else axis["refund_expected_at"]
                                     if axis["refund_expected_pending"] else ""),
        # 취소 건에는 수거가 없다 — 반품 축 값을 그대로 쓰면 취소 집에 `수거 완료` 가 뜬다
        # (2026-08-27 에 고친 누출의 거울상). 취소로 판정된 멤버는 반품 조각을 안 낸다.
        "claim_collect_done_at": ("" if cancel else axis["collect_completed_at"]),
        # 환불 완료도 축을 따라간다 — 취소 건의 환불 상태는 취소 블록에만 있다.
        "claim_refund_done": (cancel["refund_done"] if cancel else axis["refund_done"]),
        "shipping_due": summary["shipping_due"],
        # 발송 판정은 **재작성하지 않는다** — pane 과 같은 파서를 그대로 접는다.
        "dispatch": _dispatch_view(link),
        "fulfillment": (link.triage_state or {}).get("fulfillment") or {},
    }


def _history_relation(members: list[dict[str, Any]]) -> tuple[str, Optional[int]]:
    """집의 관계 축 — ``NEW``/``ADDON``/``REPAY`` 와 **그 관계를 정한 멤버**의 주문 id.

    우선순위는 처리 탭(:func:`_group_queue`)과 같다: ``ADDON`` 이 하나라도 있으면 ``ADDON``,
    없고 ``REPAY`` 가 있으면 ``REPAY``, 아니면 ``NEW``.

    상대 주문번호는 **대표(lead)가 아니라 관계를 정한 그 멤버**에서 뽑는다. 대표는 금액
    최대 링크라, 형제 일부만 ADDON 인 섞인 집에서는 ``NEW`` 형제일 수 있다. 그러면 화면이
    "추가결제 → #(엉뚱한 주문번호)"를 찍는데 사람이 눌러서 실제로 들어가는 번호다
    (2026-08-30 CEO 지적 2). 백필 전 데이터는 형제 일부만 값이 있어 섞인 집이 실재한다.

    Args:
        members: **대표 먼저** 정렬된 집 멤버 목록.

    Returns:
        ``(relation, related_order_id)``. ``NEW`` 이거나 관계 멤버에 아직 주문이 없으면
        두 번째 값은 ``None`` — 그때 화면은 화살표와 번호를 **아예 내지 않는다**(배지 낱말만).
    """
    for name in ("ADDON", "REPAY"):
        matched = [row for row in members if row["relation"] == name]
        if not matched:
            continue
        # 관계 멤버 중 주문이 붙은 첫 건. 전부 미생성이면 번호를 지어내지 않는다.
        linked = next((row["order_id"] for row in matched if row["order_id"]), None)
        return (name, int(linked) if linked else None)
    return ("NEW", None)


def _history_fail(members: list[dict[str, Any]]) -> dict[str, str]:
    """집의 실패 축 — 발주확인·발송처리 공용(계약 §2.3-E).

    ``fulfillment['last_error']`` 가 비어 있지 않은 **첫 멤버**(대표 먼저)를 쓴다. 작업이
    안 적힌 옛 기록은 ``confirm`` 으로 본다 — :func:`_failure_rows` 와 **같은 규칙**이다
    (규칙이 두 벌이 되면 같은 실패를 두 화면이 다른 작업 이름으로 부른다).

    Args:
        members: **대표 먼저** 정렬된 집 멤버 목록.

    Returns:
        ``{"action", "action_label", "reason", "at"}``. 실패가 없으면 네 값 모두 빈 문자열.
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
            # 시각 파서는 한 벌이다. 원문을 슬라이스하면 ① UTC 를 그대로 찍어
            # 같은 칸의 발송 시각(KST)과 9시간 어긋나고 ② 못 읽는 값도 잘라 낸다.
            "at": _dispatch_time_text(state.get("last_error_at")),
        }
    return {"action": "", "action_label": "", "reason": "", "at": ""}


def _history_dispatch(members: list[dict[str, Any]]) -> dict[str, Any]:
    """집의 발송 축 집계 — :func:`_dispatch_view` 결과를 **그대로 접는다**.

    새 파서를 만들지 않는 이유: 우리 표식과 네이버 ``sendDate`` 를 나란히 놓는 규칙이 두
    벌이 되면 pane 과 이력 표가 서로 다른 발송 사실을 말한다.

    Args:
        members: 집 멤버 목록(순서 무관 — 전부 합·최솟값·any 다).

    ``mismatch_ours_at`` 을 ``ours_at`` 과 **따로** 센다: 경고 줄이 둘을 한 문장에 붙이는데,
    멤버가 [정상 발송 09:00, 어긋남 16:02] 이면 접힌 ``ours_at`` 은 09:00 이고 화면은
    **네이버가 기록한 그 09:00** 을 "네이버 기록 없음" 이라 말한다(2026-08-30 CEO 지적).
    되돌릴 수 없는 호출의 유실 자리를 가리키는 문장이라 틀린 시각이 특히 나쁘다.

    Returns:
        ``{"done_count", "total", "ours_at", "naver_at", "mismatch", "mismatch_ours_at"}``.
        시각은 빈 값이 아닌 것 중 **가장 이른 값**이고, 하나도 없으면 빈 문자열.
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


def _history_shipping_due(members: list[dict[str, Any]]) -> dict[str, Any]:
    """집의 발송기한 — 멤버 중 **가장 이른 기한**(계약 §2.2).

    처리 탭(:func:`_group_queue`)은 ``next()``(첫 값)를 쓰지만 이력은 가장 이른 값이다 —
    이력은 "이 집이 언제까지였나"를 묻는 화면이라 제일 급한 날짜가 답이다.

    Args:
        members: 집 멤버 목록(순서 무관).

    날짜는 **한 번만** 판다. 예전에는 초과일수만 ``try`` 로 감싸고 표시값은 무방비
    슬라이스(``due[5:]``)라, ``due='20260902'`` 같은 값이 오면 화면에 `발송기한 902` 가
    찍혔다 — 못 읽는 값을 "지났다"고 단정하지 않겠다는 의도가 옆 필드에서 샜다
    (2026-08-30 CEO 지적). 못 읽으면 **표시값도 빈 값**이고 원문은 ``shipping_due`` 에
    그대로 남는다.

    Returns:
        ``{"shipping_due"(원문 그대로), "shipping_due_text"(MM-DD|""),
        "shipping_due_over_days"(int, 음수는 0)}``.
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


def _history_foms_state(lead: dict[str, Any], statuses: list[str]) -> str:
    """집의 FOMS 축 상태(계약 §2.3-A) — 위에서부터 먼저 맞는 것.

    3번(``closed``)은 :func:`_link_rows` 가 **이미 읽어 둔** ``Order`` 객체로 판정한다
    (추가 쿼리 0). 그 조회는 soft delete 를 안 거르므로 삭제된 주문도 객체로 잡히는데,
    화면이 그것을 ``주문 만듦`` 이라 말하면 접힌 주문이 살아 있는 것처럼 보인다.

    Args:
        lead: 대표 멤버 dict(``order_id``·``_order`` 를 읽는다).
        statuses: 집 안 링크 상태 목록(중복 제거된 것).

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
    # ``status``·``deleted_at`` 은 :class:`models.Order` 의 **실제 컬럼**이라 기본값이
    # 붙는 ``getattr`` 은 영영 안 쓰이고, 컬럼 이름이 바뀌면 예외 대신 조용히
    # ``linked`` 로 떨어진다(2026-08-30 CEO 지적). 없을 수 있는 것은 주문 자체뿐이다.
    if order is None or str(order.status or "").upper() == "DELETED" or order.deleted_at:
        return "closed"
    return "linked"


def _history_foms_badge_hidden(foms_state: str, relation: str,
                               related_order_id: Optional[int],
                               lead: dict[str, Any]) -> bool:
    """FOMS 축 `주문 만듦` 배지를 **접을지** — 관계 배지가 같은 주문을 이미 가리킬 때.

    추가결제·재결제 집은 주문을 **만든** 것이 아니라 기존 주문에 **붙인** 결제다. 그 행에
    `주문 만듦` 과 `추가결제 → #5206` 이 나란히 서면 화면이 거짓말을 한다(2026-09-10 사용자
    지시, 주문 #5206 김도희 캡처). ``foms_state``·``foms_label`` 은 건드리지 않는다 — 필터
    칩과 카운트가 그 축을 센다. 판정은 여기(서버)뿐이고 템플릿은 분기 하나만 한다.

    Args:
        foms_state: :func:`_history_foms_state` 결과.
        relation: 집의 관계(``NEW``/``ADDON``/``REPAY``).
        related_order_id: 관계 배지가 가리키는 주문 id(없으면 None).
        lead: 대표 멤버 dict(``order_id`` 를 읽는다).

    Returns:
        ``linked`` 이고 관계가 ``ADDON``/``REPAY`` 이고 관계 배지가 **대표가 붙은 그 주문**을
        가리킬 때만 True. 섞인 집(대표는 다른 주문)·``closed``·``review``·``failed``·
        ``collected``·``NEW``·상대 주문 없음은 전부 False — 그 신호는 관계 배지가 대신
        말해 주지 않는다.
    """
    if foms_state != "linked" or relation not in ("ADDON", "REPAY"):
        return False
    if not related_order_id or not lead["order_id"]:
        return False
    return int(lead["order_id"]) == int(related_order_id)


def _household_claim(claims: list[dict[str, Any]], *, fallback_label: str) -> dict[str, str]:
    """집의 취소·반품 배지 — **첫 라벨이 아니라 집계**다 (NVCLAIM-ORDER-01 T5).

    ``next((s["claim_label"] for s in members if s["claim_label"]), "")`` 는 4건 중 3건만
    반품된 집에서 `반품 완료` 를 내놓는다. 담당자는 그 배지를 보고 집을 끝난 것으로 읽었고,
    본품 1건은 ``DELIVERING`` 인 채 환불되지 않았다(2026-09-01 황민철, ERP 주문 5026).
    **화면 문구가 아니라 사고의 직접 원인이라 배지를 집계로 바꾼다.**

    집계 규칙과 낱말표는 취소 띠와 **같은 모듈 한 벌**을 쓴다
    (:func:`order_candidates.aggregate_claim`) — 두 벌로 두면 같은 집을 두 화면이 다르게
    부른다.

    라벨을 **``partial`` 에서만** 집계 낱말로 바꾸는 이유: 집 전체가 같은 단계인 집은
    라인 라벨이 더 정확하다(`수거 중`·`환불 대기`처럼 단계까지 말한다). 첫 라벨이 거짓말을
    하는 것은 **부분 상태 하나뿐**이라, 고치는 것도 거기 하나다. 판정 축은 라벨이 아니라
    ``claim_code`` 다 — 낱말이 바뀌어도 분기가 안 죽는다(order_candidates.py:235).

    Args:
        claims: 집 멤버의 :func:`mapping.extract_claim` 결과 목록(**표시 순서 그대로**).
        fallback_label: 부분 상태가 아닐 때 쓸 라인 라벨(기존 first-non-empty 값).

    Returns:
        ``{"claim_code", "claim_kind", "claim_label"}``.
    """

    agg = aggregate_claim(claims)
    return {
        "claim_code": agg["claim_code"],
        "claim_kind": agg["claim_kind"],
        "claim_label": agg["claim_label"] if agg["claim_code"] == "partial" else fallback_label,
    }


def _history_claim(members: list[dict[str, Any]]) -> dict[str, Any]:
    """집의 취소·반품 축 — **라벨을 준 그 멤버**의 단계·종류·사유를 함께 가져온다.

    라벨은 A 링크, 단계는 B 링크에서 뽑으면 화면이 "취소 요청"이라 적으면서 "확정됨"으로
    칠한다(계약 §2.1). 그래서 멤버를 먼저 고르고 그 멤버에서 전부 뽑는다.

    날짜·사유는 순수 파싱이라 **추가 쿼리가 0**이다(목업 확정본의 ``반품 완료 08-26`` ·
    ``단순 변심 · 환불 예정 08-30`` 이 이 값들이다 — 2026-08-30 CEO 지적 4).

    Args:
        members: 집 멤버 목록. 순서는 **기존 ``claim_label`` 선택과 같아야** 한다
            (표시 순서 그대로 — 대표 먼저로 바꾸면 라벨이 조용히 다른 건으로 바뀐다).

    Returns:
        ``{"label","phase","kind","reason","done_text","refund_expected_text",
        "collect_done_text","refund_done"}``. 클레임이 없으면 문자열은 전부 빈 값이다.
    """
    row = next((row for row in members if row["claim_label"]), None)
    if row is None:
        return {"label": "", "code": "alive", "phase": "", "kind": "", "reason": "",
                "money_back": False,
                "done_text": "", "refund_expected_text": "", "collect_done_text": "",
                "refund_done": False}
    # 배지 낱말만 집계로 바꾼다(T5) — 단계·사유·날짜는 **그 멤버의 사실**이라 그대로 둔다.
    # ``claim_kind`` 는 이미 풀린 종류라 ``type`` 자리에 그대로 넣는다
    # (:func:`mapping.claim_kind` 가 ``type`` 을 먼저 본다).
    aggregate = _household_claim(
        [{"phase": member["claim_phase"], "type": member["claim_kind"]} for member in members],
        fallback_label=row["claim_label"])
    return {
        "label": aggregate["claim_label"],
        # 코드가 판정 축이다 — 화면이 한국어 낱말을 ``==`` 로 비교하지 않게 함께 싣는다.
        "code": aggregate["claim_code"],
        "phase": row["claim_phase"],
        "kind": row["claim_kind"],
        # 배지 색 축(2026-09-03) — 요청·처리중·완료는 빨강, 거부는 아니다(R-8).
        # ``is_money_back_claim`` 은 ``type`` 자리에서 종류를 읽으므로 그 이름으로 넘긴다
        # (:func:`_household_claim` 호출과 같은 규약).
        "money_back": is_money_back_claim({"phase": row["claim_phase"],
                                           "type": row["claim_kind"]}),
        "reason": row["claim_reason"],
        # `YYYY-MM-DD HH:MM` → `MM-DD`. 날짜로 못 읽으면 빈 문자열이라 화면이 줄을 안 낸다
        # (슬라이스로 자르면 원문 그대로 온 값이 잘려 거짓 날짜가 된다 — CEO 지적 7).
        "done_text": _history_month_day(row["claim_done_at"]),
        "refund_expected_text": _history_month_day(row["claim_refund_expected_at"]),
        "collect_done_text": _history_month_day(row["claim_collect_done_at"]),
        "refund_done": row["claim_refund_done"],
    }


def _history_pipe_note(*, fail: dict[str, Any], dispatch_state: str,
                       dispatch: dict[str, Any], due: dict[str, Any]) -> tuple[str, str]:
    """파이프 옆 부속 문구 ``(종류, 낱말)`` — 위에서부터 먼저 맞는 것 **하나만**(계약 §3.2).

    판정표와 같은 이유로 서버가 정한다: 템플릿 ``{% elif %}`` 사슬에 두면 HTML 문자열
    매칭 말고는 시험할 방법이 없다(2026-08-30 CEO 지적 4 — 판정을 옮기고도 이 다섯 줄이
    템플릿에 남아 있었다).

    Args:
        fail: :func:`_history_fail` 결과.
        dispatch_state: :func:`_history_dispatch_step` 이 정한 상태 키.
        dispatch: :func:`_history_dispatch` 결과.
        due: :func:`_history_shipping_due` 결과.

    Returns:
        ``(종류, 낱말)``. 종류는 ``when``(문장 톤) · ``over``(빨강 배지) · ``""``(안 낸다).
        발송이 끝난 집의 꼬리는 **시각 + 출처 한 낱말**이다 — 우리가 보냈으면
        ``{ours_at} · ERP발송``, 판매자센터에서 나갔으면 ``{naver_at} · 판매자센터``.
    """
    if fail["action"] in ("confirm", "dispatch") and fail["at"]:
        return ("when", fail["at"])
    if dispatch_state == "done" and dispatch["ours_at"]:
        # 우리 기록이 있으면 **우리가 보낸 것**이다 — 시각도 우리 기록의 시각을 쓴다.
        # 네이버 sendDate 를 쓰면 "ERP발송" 이라 적어 놓고 네이버가 적은 시각을 보여
        # 주체와 시각이 갈린다(2026-08-31 사용자 결정: 시각 + 출처 한 낱말로 단순화).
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


def _history_place_step(*, done: int, total: int, fail_action: str) -> tuple[str, str]:
    """발주확인 칸의 ``(상태 키, 낱말)`` — 위에서부터 먼저 맞는 것 하나(계약 §2.3-B).

    판정을 템플릿 ``{% set %}`` 사슬에 두면 HTML 문자열 매칭 말고는 시험할 방법이 없고,
    같은 부품이 처리 탭·도크에 실릴 때 판정이 두 벌이 된다(2026-08-30 CEO 지적).
    낱말은 목업 확정본이 정본이라 **한 글자도 바꾸지 않는다**.

    Args:
        done: 집 안 발주확인 완료 링크 수.
        total: 집 안 링크 수.
        fail_action: :func:`_history_fail` 이 준 작업 이름(``confirm``·``dispatch``·…).

    Returns:
        ``(상태 키, 화면 낱말)``. 상태 키는 레인 B 의 ``.wb-pipe__s--*`` 와 짝이다.
    """
    if fail_action == "confirm":
        return ("bad", "발주확인 실패")
    if done == total:
        # 여러 건이 묶인 집만 N/M 을 붙인다 — `1/1` 은 세는 재미밖에 없다.
        return ("done", f"발주확인 완료 {done}/{total}" if total > 1 else "발주확인 완료")
    if done > 0:
        return ("now", f"발주확인 {done}/{total}")
    return ("now", "발주확인 할 차례")


def _history_dispatch_step(*, dispatch: dict[str, Any], moot: bool, fail_action: str,
                           place_done: int, place_total: int) -> tuple[str, str]:
    """발송 칸의 ``(상태 키, 낱말)`` — 위에서부터 먼저 맞는 것 하나(계약 §2.3-C).

    완료를 **글자로** 낸다: "배지가 없으면 완료" 는 화면 규칙을 외운 사람만 읽는다.
    ``moot`` 인 집은 ``발송 안 함``(회색)이다 — ``발송처리 할 차례``(주황)로 두면
    "지금 해라"는 뜻이 되어 되돌릴 수 없는 호출을 부른다.

    Args:
        dispatch: :func:`_history_dispatch` 결과.
        moot: 클레임이 걸려 이제 발송이 안 나가는 집인가(:func:`_history_naver_axis`).
        fail_action: :func:`_history_fail` 이 준 작업 이름.
        place_done: 집 안 발주확인 완료 링크 수.
        place_total: 집 안 링크 수.

    Returns:
        ``(상태 키, 화면 낱말)``. ``todo`` 는 **회색 이름만** 내는 자리라 클래스가 없다.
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
    """``YYYY-MM-DD HH:MM`` 을 ``MM-DD`` 로 줄인다 — **읽히는 값만**.

    :func:`_history_shipping_due` 가 이미 같은 함정을 한 번 밟았다(2026-08-30 CEO 지적 7):
    ``[5:10]`` 슬라이스는 날짜가 아닌 값도 잘라 낸다. 시각은 못 읽으면 원문을 그대로
    남기는 규약이라(:func:`_dispatch_time_text`) ``PENDING_REFUND_2026`` 같은 원문이
    그대로 올 수 있고, 그때 화면은 ``반품 완료 NG_RE`` 라고 적는다.

    Args:
        value: ``_dispatch_time_text`` 가 준 문자열(빈 값·원문일 수 있다).

    Returns:
        ``MM-DD``. 날짜로 못 읽으면 빈 문자열 — 화면은 그 조각을 통째로 안 낸다.
    """
    text = (value or "").strip()
    if len(text) < 10:
        return ""
    try:
        parsed = datetime.date.fromisoformat(text[:10])
    except (TypeError, ValueError):
        return ""
    return parsed.strftime("%m-%d")
