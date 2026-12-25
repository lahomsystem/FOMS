"""취소 · 반품을 보내기 전에 어느 상품주문이 대상인지 미리 보여 준다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_phase import blocks_irreversible, extract_claim
from foms.areas.naver.service.claim_state import (
    _return_state,
    addon_return_covered,
    addon_return_gap,
    cancel_sendable,
    return_sendable,
)
from foms.areas.naver.service.household import claim_call_order, product_class_known
from foms.areas.naver.service.link_state import _is_addon_link, _naver_dispatched_at, _state
from models import ExternalOrderLink

#: :func:`plan_claim_scope` 가 아는 클레임 축과 사람 말.
_PLAN_ACTION_LABEL = {"cancel": "취소", "return": "반품"}


def _normalize_product_order_ids(values: Any) -> list[str]:
    """상품주문 id 목록을 정규화한다 — ``str(x).strip()``, 빈 값 제거, 순서 보존 중복 제거.

    Args:
        values: 호출자가 준 목록(문자열·정수가 섞여 올 수 있다). None 은 빈 목록으로 본다.

    Returns:
        정규화된 문자열 목록.
    """
    seen: set[str] = set()
    out: list[str] = []
    for value in values or ():
        pid = str(value if value is not None else "").strip()
        if not pid or pid in seen:
            continue
        seen.add(pid)
        out.append(pid)
    return out


def resolve_claim_scope(links: list[ExternalOrderLink],
                        product_order_ids: Optional[list[str]]
                        ) -> tuple[list[ExternalOrderLink], list[str]]:
    """호출자가 고른 상품주문 id 를 집의 행으로 푼다 (NVCLAIM-PARTIAL-01 §0).

    Args:
        links: 집 전체 링크(수집 순서).
        product_order_ids: ``None`` = 키 부재 = 집 전체. 목록이면 그 id 만(정규화는 여기서).

    Returns:
        ``(scope 행 목록 — links 순서, 이 집에 없는 id — 준 순서)``.
        None 이면 ``(list(links), [])``.
    """
    if product_order_ids is None:
        return list(links), []
    wanted = _normalize_product_order_ids(product_order_ids)
    known = {str(row.external_id) for row in links}
    unknown = [pid for pid in wanted if pid not in known]
    picked = set(wanted)
    return [row for row in links if str(row.external_id) in picked], unknown


def _claim_row_reason(link: ExternalOrderLink, action: str) -> tuple[str, str]:
    """상품주문 1건을 왜 보낼 수 없는지 — ``(reason, reason_code)``. 보낼 수 있으면 ``("", "")``.

    화면은 **reason_code 로만 분기**하고 reason 은 그대로 출력한다(계약 §1). 판정 순서는
    :func:`cancel_sendable` / :func:`return_sendable` 의 조건 순서와 같다.

    Args:
        link: 수집 링크.
        action: ``cancel`` / ``return``.

    Returns:
        ``(사람이 읽는 사유, 코드)``. 코드는 ``canceled_ours``·``dispatched``·``not_dispatched``·
        ``return_requested``·``claim``·``""`` 중 하나.
    """

    state = _state(link)
    dispatched = bool(state.get("dispatched_at") or _naver_dispatched_at(link))
    if action == "cancel":
        if state.get("canceled_at"):
            return "우리가 이미 취소한 상품주문입니다.", "canceled_ours"
        if dispatched:
            return "이미 발송처리된 상품주문입니다 — 취소가 아니라 반품입니다.", "dispatched"
    else:
        if _return_state(link).get("requested_at"):
            return "우리가 이미 반품 접수한 상품주문입니다.", "return_requested"
        if not dispatched:
            return "아직 발송처리 전입니다 — 반품이 아니라 취소입니다.", "not_dispatched"
    claim = extract_claim(link.raw_snapshot or {})
    if blocks_irreversible(claim):
        return (f"취소·반품·교환이 걸린 상품주문입니다({claim.get('label') or '클레임'}) — "
                "판매자센터에서 처리하세요."), "claim"
    return "", ""


def _plan_selection(links: list[ExternalOrderLink], *, action: str,
                    product_order_ids: Optional[list[str]]
                    ) -> tuple[dict[str, list[ExternalOrderLink]], list[str]]:
    """계약 §1 규칙 ①~⑦ — 행 묶음을 만든다(:func:`plan_claim_scope` 의 계산부).

    Args:
        links: 집 전체 링크.
        action: ``cancel`` / ``return``.
        product_order_ids: 세 의미(None / [] / 목록).

    Returns:
        ``({"selected","already","blocked","selected_ok","auto","todo","gap"}, unknown_ids)``.
    """
    sendable = cancel_sendable if action == "cancel" else return_sendable
    if action == "cancel":
        done = lambda row: bool(_state(row).get("canceled_at"))  # noqa: E731
    else:
        done = lambda row: bool(_return_state(row).get("requested_at"))  # noqa: E731
    scope, unknown = resolve_claim_scope(links, product_order_ids)
    # ① 키 부재 = 보낼 수 있는 전부(오늘 동작), 목록 = 그 행(막힌 것도 포함해 아래서 가른다).
    selected = [row for row in scope if sendable(row)] if product_order_ids is None else scope
    # ② 이미 우리가 처리한 행은 조용히 제외(멱등, C5). ③ 나머지 중 술어 거짓 = 막힘.
    already = [row for row in selected if done(row)]
    blocked = [row for row in selected if row not in already and not sendable(row)]
    selected_ok = [row for row in selected if row not in already and row not in blocked]
    # ⑤ 본품이 들었으면 남은 추가구성상품을 자동 동반(FAQ 3880 — 이미 처리된 것은 빼고).
    auto: list[ExternalOrderLink] = []
    if any(not _is_addon_link(row) for row in selected_ok):
        ok_ids = frozenset(str(row.external_id) for row in selected_ok)
        auto = [row for row in links
                if _is_addon_link(row) and row not in selected_ok and sendable(row)
                and not addon_return_covered(row, ok_ids)]
    # ⑥ 호출 순서(추가구성상품 먼저). ⑦ 범위 규격 재검사 — 자동 동반이 못 채운 구멍.
    todo = claim_call_order(selected_ok + auto)
    gap = addon_return_gap(links, todo)
    return ({"selected": selected, "already": already, "blocked": blocked,
             "selected_ok": selected_ok, "auto": auto, "todo": todo, "gap": gap}, unknown)


def _plan_message(plan: dict[str, Any]) -> str:
    """plan 의 상태를 사람 문장 하나로(우선순위: unknown → blocked → gap → 빈 대상 → "")."""
    label = _PLAN_ACTION_LABEL[plan["action"]]
    if plan["unknown"]:
        return "이 주문에 없는 상품주문입니다: " + ", ".join(plan["unknown"])
    if plan["blocked"]:
        return ("보낼 수 없는 상품주문이 선택됐습니다: "
                + ", ".join(row["external_id"] for row in plan["blocked"]))
    if plan["gap"]:
        return (f"함께 {label}해야 하는 추가구성상품 {len(plan['gap'])}건이 대상에서 "
                f"빠졌습니다({', '.join(plan['gap'])}) — 네이버는 본상품보다 그 추가구성상품을 "
                "먼저 처리하라고 요구합니다.")
    if not plan["todo"]:
        return "대상 상품주문을 고르세요."
    return ""


def _plan_row(link: ExternalOrderLink, *, action: str, sendable: bool,
              groups: dict[str, list[ExternalOrderLink]]) -> dict[str, Any]:
    """plan ``rows`` 의 한 줄 — 화면이 체크박스 한 줄을 그리는 데 필요한 것 전부."""
    reason, code = _claim_row_reason(link, action)
    auto = link in groups["auto"]
    if auto and not reason:
        reason = "본품과 함께 자동 포함"
    return {"external_id": str(link.external_id),
            "link_id": int(link.id) if link.id is not None else 0,
            "is_addon": _is_addon_link(link),
            "product_class_known": product_class_known(link),
            "sendable": sendable,
            "selected": link in groups["selected"],
            "auto": auto,
            "already": link in groups["already"],
            "reason": reason, "reason_code": code}


def plan_claim_scope(links: list[ExternalOrderLink], *, action: str,
                     product_order_ids: Optional[list[str]]) -> dict[str, Any]:
    """취소·반품 요청의 **대상 범위 계획** — 순수 함수(session·client·네이버 없음), NVCLAIM-PARTIAL-01 T5.

    화면 미리보기(``claim-plan`` 라우트)와 서버 처리(:func:`cancel_order`·:func:`request_return`)
    가 **같은 함수**로 대상을 계산한다 — 모달이 재진술하는 목록이 곧 서버 ``todo`` 다(계약 C1).

    Args:
        links: 집 전체 링크(수집 순서).
        action: ``cancel`` / ``return`` (그 밖은 :class:`ValueError`).
        product_order_ids: ``None`` = 키 부재 = 보낼 수 있는 전부 / ``[]`` = 빈 선택(``ok`` 거짓,
            "대상 상품주문을 고르세요.") / ``[id…]`` = 그 행만(+ 자동 동반).

    Returns:
        ``action`` · ``selected``(사용자가 고른 id — None 이면 selected 전체 id) · ``todo``(호출
        순서) · ``auto_added`` · ``already`` · ``gap`` · ``blocked``([{external_id, reason,
        reason_code}]) · ``unknown`` · ``ok`` · ``message`` · ``rows``(집 전체, claim_call_order 순).
    """
    if action not in _PLAN_ACTION_LABEL:
        raise ValueError(f"알 수 없는 클레임 축입니다: {action}")
    sendable = cancel_sendable if action == "cancel" else return_sendable
    groups, unknown = _plan_selection(links, action=action, product_order_ids=product_order_ids)
    ids = lambda rows: [str(row.external_id) for row in rows]  # noqa: E731
    blocked = []
    for row in groups["blocked"]:
        reason, code = _claim_row_reason(row, action)
        blocked.append({"external_id": str(row.external_id), "reason": reason,
                        "reason_code": code})
    plan: dict[str, Any] = {
        "action": action,
        "selected": (_normalize_product_order_ids(product_order_ids)
                     if product_order_ids is not None else ids(groups["selected"])),
        "todo": ids(groups["todo"]),
        "auto_added": ids(groups["auto"]),
        "already": ids(groups["already"]),
        "gap": ids(groups["gap"]),
        "blocked": blocked,
        "unknown": list(unknown),
    }
    plan["ok"] = (not unknown and not blocked and not groups["gap"] and bool(groups["todo"]))
    plan["message"] = "" if plan["ok"] else _plan_message(plan)
    plan["rows"] = [_plan_row(row, action=action, sendable=sendable(row), groups=groups)
                    for row in claim_call_order(list(links))]
    return plan
