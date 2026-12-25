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

#: :func:`plan_claim_scope` 가 받는 일과 화면에 쓰는 말.
_PLAN_ACTION_LABEL = {"cancel": "취소", "return": "반품"}


def _normalize_product_order_ids(values: Any) -> list[str]:
    """상품주문번호를 글자로 다듬는다. 빈 값과 겹친 값은 빼고 차례는 지킨다."""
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
    """고른 상품주문번호에 맞는 연결 줄을 찾는다.

    Args:
        links: 한 집의 연결 줄 전부.
        product_order_ids: ``None`` 이면 집 전체, 목록이면 그 상품주문만.

    Returns:
        ``(고른 줄, 이 집에 없는 번호)``. 줄은 ``links`` 차례, 번호는 받은 차례다.
    """
    if product_order_ids is None:
        return list(links), []
    wanted = _normalize_product_order_ids(product_order_ids)
    known = {str(row.external_id) for row in links}
    unknown = [pid for pid in wanted if pid not in known]
    picked = set(wanted)
    return [row for row in links if str(row.external_id) in picked], unknown


def _claim_row_reason(link: ExternalOrderLink, action: str) -> tuple[str, str]:
    """이 상품주문을 보낼 수 없는 까닭과 그 코드를 준다. 보낼 수 있으면 둘 다 빈 글자다.

    :func:`cancel_sendable` · :func:`return_sendable` 과 같은 차례로 따진다. 화면은 코드로 갈라 보여 준다.

    Args:
        link: 연결 줄.
        action: ``cancel`` / ``return``.

    Returns:
        ``(까닭, 코드)``. 코드는 ``canceled_ours`` · ``dispatched`` · ``not_dispatched`` ·
        ``return_requested`` · ``claim`` 가운데 하나다.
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


def _already_sent(link: ExternalOrderLink, action: str) -> bool:
    """우리가 이미 취소했거나 반품을 접수한 상품주문인지 본다."""
    if action == "cancel":
        return bool(_state(link).get("canceled_at"))
    return bool(_return_state(link).get("requested_at"))


def _ids(rows: list[ExternalOrderLink]) -> list[str]:
    """연결 줄의 상품주문번호 목록을 준다."""
    return [str(row.external_id) for row in rows]


def _plan_selection(links: list[ExternalOrderLink], *, action: str,
                    product_order_ids: Optional[list[str]]
                    ) -> tuple[dict[str, list[ExternalOrderLink]], list[str]]:
    """고른 줄을 이미 보낸 것 · 막힌 것 · 보낼 것으로 가른다.

    Returns:
        ``(묶음 이름마다의 줄, 이 집에 없는 번호)``. ``auto`` 는 본품을 따라 저절로 든 추가구성상품,
        ``todo`` 는 네이버를 부를 차례대로 세운 보낼 줄, ``gap`` 은 함께 보내야 하는데 빠진 추가구성상품이다.
    """
    sendable = cancel_sendable if action == "cancel" else return_sendable
    scope, unknown = resolve_claim_scope(links, product_order_ids)
    selected = [row for row in scope if sendable(row)] if product_order_ids is None else scope
    already = [row for row in selected if _already_sent(row, action)]
    blocked = [row for row in selected if row not in already and not sendable(row)]
    selected_ok = [row for row in selected if row not in already and row not in blocked]
    # 네이버는 본품보다 그 추가구성상품을 먼저 처리하라고 요구한다. 본품이 들었으면 남은 것을 함께 보낸다.
    auto: list[ExternalOrderLink] = []
    if any(not _is_addon_link(row) for row in selected_ok):
        ok_ids = frozenset(str(row.external_id) for row in selected_ok)
        auto = [row for row in links
                if _is_addon_link(row) and row not in selected_ok and sendable(row)
                and not addon_return_covered(row, ok_ids)]
    todo = claim_call_order(selected_ok + auto)
    gap = addon_return_gap(links, todo)
    return ({"selected": selected, "already": already, "blocked": blocked,
             "selected_ok": selected_ok, "auto": auto, "todo": todo, "gap": gap}, unknown)


def _plan_message(plan: dict[str, Any]) -> str:
    """보낼 수 없는 까닭을 한 문장으로 준다. 까닭이 여럿이면 가장 먼저 풀어야 할 것만 말한다."""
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
    """상품주문 하나를 화면의 고르는 줄로 만든다."""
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
    """취소 · 반품을 보낼 상품주문을 정한다. 화면의 미리 보기와 실제로 보내는 쪽이 함께 쓴다.

    Args:
        links: 한 집의 연결 줄 전부.
        action: ``cancel`` / ``return``.
        product_order_ids: ``None`` 이면 보낼 수 있는 것 전부, 목록이면 그 상품주문만. 빈 목록이면
            ``ok`` 가 거짓이다. 본품을 고르면 남은 추가구성상품이 저절로 든다.

    Returns:
        상품주문번호 목록 ``selected`` · ``todo``(부를 차례) · ``auto_added`` · ``already`` · ``gap`` · ``unknown``,
        막힌 줄과 까닭 ``blocked``, 보내도 되는지 ``ok``, 안 되는 까닭 ``message``, 화면에 그릴 줄 ``rows``.

    Raises:
        ValueError: ``action`` 이 다른 값일 때.
    """
    if action not in _PLAN_ACTION_LABEL:
        raise ValueError(f"알 수 없는 클레임 축입니다: {action}")
    sendable = cancel_sendable if action == "cancel" else return_sendable
    groups, unknown = _plan_selection(links, action=action, product_order_ids=product_order_ids)
    blocked = []
    for row in groups["blocked"]:
        reason, code = _claim_row_reason(row, action)
        blocked.append({"external_id": str(row.external_id), "reason": reason,
                        "reason_code": code})
    plan: dict[str, Any] = {
        "action": action,
        "selected": (_normalize_product_order_ids(product_order_ids)
                     if product_order_ids is not None else _ids(groups["selected"])),
        "todo": _ids(groups["todo"]),
        "auto_added": _ids(groups["auto"]),
        "already": _ids(groups["already"]),
        "gap": _ids(groups["gap"]),
        "blocked": blocked,
        "unknown": list(unknown),
    }
    plan["ok"] = (not unknown and not blocked and not groups["gap"] and bool(groups["todo"]))
    plan["message"] = "" if plan["ok"] else _plan_message(plan)
    plan["rows"] = [_plan_row(row, action=action, sendable=sendable(row), groups=groups)
                    for row in claim_call_order(list(links))]
    return plan
