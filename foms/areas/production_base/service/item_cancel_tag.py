"""도면을 확정한 뒤 취소한 품목을 찾아 표와 '바뀐 것' 줄로 만든다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.areas.production_base.service.lang import KO, t
from foms.services.orders.drawing_confirm_partial import (
    CANCEL_SOURCE_AFTER_CONFIRM,
    EXCLUDE_REASON_ITEM_CANCELLED,
    EXCLUDE_REASON_ITEM_CANCELLED_AFTER,
    is_item_cancelled,
)
from foms.services.orders.drawing_confirm_partial_view import _REASON_LABELS
from foms.services.orders.structured_item_uid import item_uid_of

#: 품목 취소로 확정 도면에서 빠진 까닭. '최종 도면에서 뺌'(``not_selected``)은 취소가 아니라 넣지 않는다.
_CANCEL_EXCLUDE_REASONS = (EXCLUDE_REASON_ITEM_CANCELLED, EXCLUDE_REASON_ITEM_CANCELLED_AFTER)

#: 확정 뒤 품목 취소 사건 이름. ``erp_orders_item_cancel`` 이 남긴다.
ITEM_CANCEL_EVENT = "ITEM_CANCELLED_AFTER_CONFIRM"

#: '바뀐 것' 줄의 종류와 큰 글.
ITEM_CANCEL_KIND = "item_cancel"
ITEM_CANCEL_LABEL = "품목 취소"


def _name(item: dict[str, Any]) -> str:
    return str(item.get("product_name") or item.get("name") or "").strip() or "품목"


def _items(sd: Any) -> list[dict[str, Any]]:
    raw = sd.get("items") if isinstance(sd, dict) else None
    return [it for it in raw if isinstance(it, dict)] if isinstance(raw, list) else []


def cancelled_after_confirm(sd: Any) -> list[dict[str, Any]]:
    """도면을 확정한 뒤에 취소한 품목. 확정하면서 뺀 품목(``drawing_confirm``)은 넣지 않는다."""
    return [it for it in _items(sd) if is_item_cancelled(it) and it["cancel"].get("source") == CANCEL_SOURCE_AFTER_CONFIRM]


def cancel_names(sd: Any) -> list[str]:
    """확정 뒤 취소한 품목 이름(이름이 없으면 '품목')."""
    return [_name(it) for it in cancelled_after_confirm(sd)]


def cancelled_drawing_keys(sd: Any) -> list[str]:
    """품목 취소로 확정 도면에서 빠진 도면 key. 화면이 이 도면을 "취소된 도면"으로 부른다.

    도면이 새것으로 바뀌어 옛 도면이 된 것은 들어 있지 않다.
    """
    raw = sd.get("drawing_excluded_files") if isinstance(sd, dict) else None
    files = [f for f in raw if isinstance(f, dict)] if isinstance(raw, list) else []
    keys = (str(f.get("key") or "").strip() for f in files if f.get("excluded_reason") in _CANCEL_EXCLUDE_REASONS)
    return list(dict.fromkeys(k for k in keys if k))


def cancel_tag(names: Iterable[str], lang: str = KO) -> str:
    """표 글 — 하나면 "화장대 취소", 둘 이상이면 "화장대 외 1 취소", 없으면 빈 글. 품목 이름은 번역하지 않는다."""
    found = [n for n in names if n]
    if not found:
        return ""
    if len(found) == 1:
        return t("{name} 취소", lang, name=found[0])
    return t("{name} 외 {n} 취소", lang, name=found[0], n=len(found) - 1)


def cancel_short(names: Iterable[str], lang: str = KO) -> str:
    """작은 칸에 쓰는 짧은 표 글("취소 2"). 없으면 빈 글."""
    found = [n for n in names if n]
    return t("취소 {n}", lang, n=len(found)) if found else ""


def _reason(cancel: dict[str, Any]) -> str:
    """취소 사유 글('고객 변심' · '기타(메모)'). 모르는 사유는 메모만 쓴다."""
    label = _REASON_LABELS.get(str(cancel.get("reason") or ""), "")
    note = str(cancel.get("note") or "").strip()
    if label and note:
        return f"{label}({note})"
    return label or note


def cancel_line(payload: Any, sd: Any, by_id: Any) -> dict[str, Any] | None:
    """취소 사건 한 건을 '바뀐 것' 줄 ``{kind, label, names, detail, by_id, by_name}`` 로. 취소 목록이 없으면 None.

    품목 이름은 지금 주문에서 uid 로 찾고, ``detail`` 에는 사유를 쓴다.
    """
    cancels = [c for c in (payload.get("cancels") or []) if isinstance(c, dict)] if isinstance(payload, dict) else []
    if not cancels:
        return None
    by_uid = {item_uid_of(it): it for it in _items(sd) if item_uid_of(it)}
    names = [_name(by_uid[c.get("uid")]) if c.get("uid") in by_uid else "품목" for c in cancels]
    reasons = dict.fromkeys(r for r in (_reason(c) for c in cancels) if r)
    return {
        "kind": ITEM_CANCEL_KIND, "label": ITEM_CANCEL_LABEL, "names": ", ".join(names), "detail": " · ".join(reasons),
        "by_id": by_id if isinstance(by_id, int) and not isinstance(by_id, bool) else None, "by_name": "",
    }


def drop_cancel_lines(alerts: Iterable[Any], row: dict[str, Any]) -> list[Any]:
    """취소 표가 붙은 행이면 '바뀐 것'에서 품목 취소 줄을 뺀다. 같은 말을 두 번 하지 않게 한다."""
    items = list(alerts or [])
    if not row.get("item_cancel_tag"):
        return items
    return [a for a in items if not (isinstance(a, dict) and a.get("kind") == ITEM_CANCEL_KIND)]


def line_alerts(row: dict[str, Any], alerts: Iterable[Any]) -> list[Any]:
    """주문 줄에 보일 '바뀐 것'. 취소 표를 붙이는 줄은 :func:`drop_cancel_lines` 를 거치고, 표가 없는 PC 줄은 그대로 둔다."""
    return list(alerts or []) if "pc_due" in row and not row.get("pc_tag_slot") else drop_cancel_lines(alerts, row)
