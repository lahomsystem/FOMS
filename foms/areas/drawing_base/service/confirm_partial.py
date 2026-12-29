"""제품별 도면 확정의 규칙."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from foms.services.order_hold.scope import drop_gone_items
from foms.services.orders.structured_item_uid import ITEM_UID_KEY, item_uid_of

__all__ = [
    "CANCEL_REASONS",
    "CANCEL_SOURCE_AFTER_CONFIRM",
    "CANCEL_SOURCE_DRAWING_CONFIRM",
    "EXCLUDE_REASON_ITEM_CANCELLED",
    "EXCLUDE_REASON_ITEM_CANCELLED_AFTER",
    "EXCLUDE_REASON_NOT_SELECTED",
    "PartialConfirmError",
    "PartialConfirmPlan",
    "active_items",
    "apply_partial_confirm",
    "drop_cancelled",
    "file_item_uids",
    "cancel_event_payload",
    "is_item_cancelled",
    "plan_after_confirm_cancel",
    "plan_partial_confirm",
    "preserve_item_cancel_state",
]

#: 취소 사유. 고객 변심 · 기타(메모를 꼭 적는다).
CANCEL_REASONS = ("customer_change", "other")
CANCEL_NOTE_MAX = 200
CANCEL_SOURCE_DRAWING_CONFIRM = "drawing_confirm"
CANCEL_SOURCE_AFTER_CONFIRM = "after_confirm"
EXCLUDE_REASON_ITEM_CANCELLED = "item_cancelled"
EXCLUDE_REASON_NOT_SELECTED = "not_selected"


class PartialConfirmError(ValueError):
    """제품별 확정에 넣은 값이 규칙에 어긋났다. ``code`` 는 API 응답 코드, 메시지는 사용자에게 보일 글이다."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class PartialConfirmPlan:
    """확인을 통과한 제품별 확정 계획."""

    final_keys: list[str]
    excluded: list[dict[str, Any]] = field(default_factory=list)
    cancels: list[dict[str, Any]] = field(default_factory=list)

    @property
    def cancelled_uids(self) -> list[str]:
        return [c["uid"] for c in self.cancels]


def is_item_cancelled(item: Any) -> bool:
    """품목에 취소 표시(``cancel`` dict)가 있는가."""
    return isinstance(item, dict) and isinstance(item.get("cancel"), dict)


def drop_cancelled(items: Any) -> list[Any]:
    """품목 목록에서 취소한 품목만 뺀다(차례와 나머지는 그대로). 목록이 아니면 빈 목록."""
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        return []
    return [it for it in items if not is_item_cancelled(it)]


def active_items(structured_data: Any) -> list[dict[str, Any]]:
    """취소하지 않은 품목 목록(생산 · 출고 · 일정 · 안내 대상). 꼴이 틀리면 빈 목록.

    ``items`` 가 비면 옛 다른 이름(``products`` · ``product_items``)을 본다. 생산 표시와 같은 규칙이다.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    items = sd.get("items") or sd.get("products") or sd.get("product_items") or []
    return [it for it in drop_cancelled(items) if isinstance(it, dict)]


def file_key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


#: ``uid`` 가 아직 없는 옛 품목을 임시로 가리키는 앞머리(``idx:<배열 위치>``). ``uid`` 는 ERP 폼을
#: 저장할 때만 붙어서, 마법사로 만든 주문이나 진행 중이던 주문의 품목에는 없다.
#: 취소를 적용할 때 그 품목에 ``uid`` 를 새로 매긴다.
_IDX_PREFIX = "idx:"


def item_ref(items: list[Any], index: int) -> str:
    """품목을 가리키는 값. ``uid`` 가 있으면 ``uid``, 없으면 ``idx:<위치>``."""
    item = items[index] if 0 <= index < len(items) else None
    return item_uid_of(item) or f"{_IDX_PREFIX}{index}"


def items_by_ref(sd: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    return {item_ref(raw, i): it for i, it in enumerate(raw) if isinstance(it, dict)}


def _explicit_item_uids(entry: dict[str, Any]) -> list[str]:
    raw = entry.get("item_uids")
    if not isinstance(raw, list):
        return []
    return [u.strip() for u in raw if isinstance(u, str) and u.strip()]


def _wizard_sheet_item_uid(sd: dict[str, Any], sheet_id: Any) -> str | None:
    """마법사 시트(``drawing_wizard.sheets[].id``)의 ``product_index`` 에서 그 품목의 ``uid`` 를 찾는다.

    마법사는 제품 칸에서 시트를 만들 때 ``product_index`` 를 시트에 저장한다(wizard.js 의
    ``currentSheet().product_index``). 그 뒤 품목 차례가 바뀌면 어긋날 수 있어, 번호가 범위 밖이거나
    ``uid`` 가 없으면 잇지 않는다(모르면 저절로 빼지 않는 것이 안전하다).
    """
    sid = str(sheet_id or "").strip()
    wizard = sd.get("drawing_wizard") if isinstance(sd.get("drawing_wizard"), dict) else {}
    if not sid:
        return None
    for sheet in wizard.get("sheets") or []:
        if not isinstance(sheet, dict) or str(sheet.get("id") or "") != sid:
            continue
        idx = sheet.get("product_index")
        items = sd.get("items") if isinstance(sd.get("items"), list) else []
        if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(items):
            return item_ref(items, idx)
        return None
    return None


def file_item_uids(sd: dict[str, Any], entry: dict[str, Any]) -> list[str]:
    """도면 항목에 묶인 품목 ``uid`` 목록. 적어 둔 값(``item_uids``)이 먼저고, 없으면 마법사 시트에서 찾는다."""
    explicit = _explicit_item_uids(entry)
    if explicit:
        return explicit
    uid = _wizard_sheet_item_uid(sd, entry.get("sheet_id"))
    return [uid] if uid else []


def _parse_cancel_items(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise PartialConfirmError("INVALID_CANCEL_ITEMS", "취소할 제품 목록 형식이 올바르지 않아요.")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise PartialConfirmError("INVALID_CANCEL_ITEMS", "취소할 제품 목록 형식이 올바르지 않아요.")
        uid = str(entry.get("uid") or "").strip()
        reason = str(entry.get("reason") or "").strip()
        note = str(entry.get("note") or "").strip()[:CANCEL_NOTE_MAX] or None
        if not uid:
            raise PartialConfirmError("INVALID_CANCEL_ITEMS", "취소할 제품이 지정되지 않았어요.")
        if reason not in CANCEL_REASONS:
            raise PartialConfirmError("INVALID_CANCEL_REASON", "취소 사유를 골라 주세요.")
        if reason == "other" and not note:
            raise PartialConfirmError("CANCEL_NOTE_REQUIRED", "'기타' 사유는 메모를 적어 주세요.")
        if uid in seen:
            continue
        seen.add(uid)
        out.append({"uid": uid, "reason": reason, "note": note})
    return out


def _check_cancel_targets(sd: dict[str, Any], cancels: list[dict[str, Any]]) -> None:
    """취소할 제품이 이 주문에 살아 있고, 취소한 뒤에도 만들 제품이 남는지 본다. 아니면 거절한다."""
    by_ref = items_by_ref(sd)
    for c in cancels:
        item = by_ref.get(c["uid"])
        if item is None:
            raise PartialConfirmError("UNKNOWN_ITEM", "이 주문에 없는 제품이에요. 화면을 새로 고쳐 주세요.")
        if is_item_cancelled(item):
            raise PartialConfirmError("ITEM_ALREADY_CANCELLED", "이미 취소된 제품이에요.")

    cancel_uids = {c["uid"] for c in cancels}
    remaining = [it for ref, it in by_ref.items() if not is_item_cancelled(it) and ref not in cancel_uids]
    if by_ref and not remaining:
        raise PartialConfirmError(
            "NO_ITEMS_LEFT", "생산할 제품이 없어요. 전부 취소라면 주문 취소로 처리해 주세요.")


def _selected_keys(current_keys: list[str], final_drawing_keys: Any) -> list[str]:
    """최종 도면으로 고른 key 목록. 도면 번호 순서를 지키고, ``None`` 이면 지금 도면 모두다."""
    if final_drawing_keys is None:
        return list(current_keys)
    if not isinstance(final_drawing_keys, list):
        raise PartialConfirmError("INVALID_FINAL_DRAWINGS", "최종 도면 목록 형식이 올바르지 않아요.")
    wanted = {str(k or "").strip() for k in final_drawing_keys} - {""}
    if wanted - set(current_keys):
        raise PartialConfirmError(
            "UNKNOWN_DRAWING", "지금 도면 목록에 없는 도면이 있어요. 화면을 새로 고쳐 주세요.")
    return [k for k in current_keys if k in wanted]


def _split_final_and_excluded(
    sd: dict[str, Any], current: list[dict[str, Any]], selected: list[str], cancel_uids: set[str], *, picked: bool,
) -> tuple[list[str], list[dict[str, Any]]]:
    """지금 도면을 공장으로 갈 key 와 빠질 도면으로 가른다. ``picked`` 는 사람이 최종 도면을 직접 골랐는지다."""
    excluded: list[dict[str, Any]] = []
    final_keys: list[str] = []
    for entry in current:
        key = file_key(entry)
        linked = file_item_uids(sd, entry)
        only_cancelled = bool(linked) and all(u in cancel_uids for u in linked)
        if only_cancelled and picked and key in selected:
            raise PartialConfirmError(
                "CANCELLED_ITEM_DRAWING_SELECTED", "취소한 제품의 도면은 최종 도면에 넣을 수 없어요.")
        if only_cancelled:
            excluded.append({"key": key, "reason": EXCLUDE_REASON_ITEM_CANCELLED, "item_uids": linked})
        elif key in selected:
            final_keys.append(key)
        else:
            excluded.append({"key": key, "reason": EXCLUDE_REASON_NOT_SELECTED, "item_uids": linked})
    return final_keys, excluded


def plan_partial_confirm(
    structured_data: dict[str, Any],
    final_drawing_keys: Any,
    cancel_items: Any,
) -> PartialConfirmPlan | None:
    """제품별 확정에 넣은 값을 확인하고 계획을 만든다. 아무것도 바꾸지 않는다.

    Args:
        structured_data: 주문 ``structured_data``(읽기만).
        final_drawing_keys: 최종 생산 도면 key 목록. ``None`` 이면 도면 모두.
        cancel_items: ``[{uid, reason, note?}]``. ``None`` 이나 빈 목록이면 취소 없음.

    Returns:
        두 값이 모두 비었으면 ``None``(원래 확정과 똑같이 움직인다). 아니면 계획.

    Raises:
        PartialConfirmError: 규칙에 어긋남(사용자에게 보일 글이 담긴다).
    """
    cancels = _parse_cancel_items(cancel_items)
    if final_drawing_keys is None and not cancels:
        return None

    sd = structured_data if isinstance(structured_data, dict) else {}
    current = [f for f in (sd.get("drawing_current_files") or []) if file_key(f)]
    _check_cancel_targets(sd, cancels)
    selected = _selected_keys([file_key(f) for f in current], final_drawing_keys)
    final_keys, excluded = _split_final_and_excluded(
        sd, current, selected, {c["uid"] for c in cancels}, picked=final_drawing_keys is not None)
    if current and not final_keys:
        raise PartialConfirmError("NO_FINAL_DRAWING", "공장으로 갈 도면을 하나 이상 골라 주세요.")

    return PartialConfirmPlan(final_keys=final_keys, excluded=excluded, cancels=cancels)


def _mark_cancelled_items(
    structured_data: dict[str, Any], plan: PartialConfirmPlan, *, actor_user_id: int | None, at_iso: str, source: str,
) -> dict[str, str]:
    """취소한 제품에 취소 표시를 남긴다. uid 가 없던 제품에는 새로 매기고 ``{idx:N: 새 uid}`` 를 돌려준다."""
    by_ref = {c["uid"]: c for c in plan.cancels}
    minted: dict[str, str] = {}
    raw_items = structured_data.get("items") if isinstance(structured_data.get("items"), list) else []
    for i, item in enumerate(raw_items):
        ref = item_ref(raw_items, i)
        if ref in by_ref and isinstance(item, dict):
            c = by_ref[ref]
            if ref.startswith(_IDX_PREFIX):
                item[ITEM_UID_KEY] = minted.setdefault(ref, str(uuid.uuid4()))
            item["cancel"] = {
                "at": at_iso, "by_user_id": actor_user_id,
                "reason": c["reason"], "note": c["note"], "source": source,
            }
    return minted


def _move_excluded_files(structured_data: dict[str, Any], plan: PartialConfirmPlan, at_iso: str) -> list[Any]:
    """최종 도면만 현재 목록에 남기고, 빠진 도면을 까닭과 함께 덧붙인 목록을 돌려준다."""
    current = [f for f in (structured_data.get("drawing_current_files") or []) if file_key(f)]
    excluded_by_key = {e["key"]: e for e in plan.excluded}
    keep = set(plan.final_keys)
    structured_data["drawing_current_files"] = [f for f in current if file_key(f) in keep]

    moved = list(structured_data.get("drawing_excluded_files") or [])
    for f in current:
        key = file_key(f)
        if key in excluded_by_key:
            moved.append(dict(f, excluded_reason=excluded_by_key[key]["reason"], excluded_at=at_iso))
    return moved


def apply_partial_confirm(
    structured_data: dict[str, Any],
    plan: PartialConfirmPlan,
    *,
    actor_user_id: int | None,
    at_iso: str,
    source: str = CANCEL_SOURCE_DRAWING_CONFIRM,
) -> dict[str, Any]:
    """계획을 ``structured_data`` 에 그 자리에서 적용한다(부르는 쪽이 깊은 복사한 dict).

    Returns:
        확정 이력 항목에 붙일 요약 ``{final_drawing_keys, excluded_drawings,
        cancelled_item_uids, estimate_needs_update}``.
    """
    minted = _mark_cancelled_items(
        structured_data, plan, actor_user_id=actor_user_id, at_iso=at_iso, source=source)
    drop_gone_items(structured_data)  # 취소한 제품은 보류 목록에서도 뺀다
    moved = _move_excluded_files(structured_data, plan, at_iso)
    for e in plan.excluded:
        e["item_uids"] = [minted.get(u, u) for u in e.get("item_uids") or []]
    for c in plan.cancels:
        c["uid"] = minted.get(c["uid"], c["uid"])
    if moved:
        structured_data["drawing_excluded_files"] = moved

    needs_estimate = bool(plan.cancels)
    if needs_estimate:
        flags = dict(structured_data.get("flags") or {})
        flags["estimate_needs_update"] = True
        structured_data["flags"] = flags

    return {
        "final_drawing_keys": list(plan.final_keys),
        "excluded_drawings": [dict(e) for e in plan.excluded],
        "cancelled_item_uids": plan.cancelled_uids,
        "estimate_needs_update": needs_estimate,
    }


def preserve_item_cancel_state(old_sd: Any, new_sd: Any) -> int:
    """폼 저장 때 지워진, 서버만 쓰는 취소 상태를 되살린다(그 자리에서).

    ERP 폼은 품목과 ``flags`` 를 통째로 보내므로 ``items[].cancel`` 과
    ``flags.estimate_needs_update`` 를 모른다. ``ensure_item_uids`` **뒤에** 불러 ``uid`` 로
    짝을 맞춘다. 위치로 맞추면 품목 하나를 끼울 때 취소 표시가 옆 품목으로 옮겨 간다.
    화면이 보낸 ``cancel`` 은 믿지 않는다(취소는 전용 API 만 쓴다).

    Returns:
        되살린 품목 취소 수.
    """
    if not isinstance(new_sd, dict):
        return 0
    old = old_sd if isinstance(old_sd, dict) else {}
    old_cancels = {
        item_uid_of(it): it["cancel"]
        for it in (old.get("items") or [])
        if is_item_cancelled(it) and item_uid_of(it)
    }
    restored = 0
    for item in new_sd.get("items") or []:
        if not isinstance(item, dict):
            continue
        prev = old_cancels.get(item_uid_of(item))
        if prev is not None:
            item["cancel"] = dict(prev)
            restored += 1
        else:
            item.pop("cancel", None)

    old_flags = old.get("flags") if isinstance(old.get("flags"), dict) else {}
    new_flags = new_sd.get("flags")
    if isinstance(new_flags, dict):
        if old_flags.get("estimate_needs_update"):
            new_flags["estimate_needs_update"] = True
        else:
            new_flags.pop("estimate_needs_update", None)
    return restored


def cancel_event_payload(plan: PartialConfirmPlan, summary: dict[str, Any]) -> dict[str, Any]:
    """``ITEM_CANCELLED_AT_CONFIRM`` 주문 이력에 담을 내용."""
    return {
        "domain": "SALES_DOMAIN",
        "cancels": [dict(c) for c in plan.cancels],
        "excluded_drawings": summary["excluded_drawings"],
        "change_method": "API",
        "source_screen": "erp_drawing_workbench",
    }


EXCLUDE_REASON_ITEM_CANCELLED_AFTER = "item_cancelled_after_confirm"


def plan_after_confirm_cancel(
    structured_data: dict[str, Any], uid: str, reason: Any, note: Any, exclude_drawing_keys: Any = None,
) -> PartialConfirmPlan:
    """확정한 뒤 품목 하나를 취소하는 계획. 그 품목에만 묶인 최종 도면은 뺄 대상이 된다.

    ``exclude_drawing_keys`` 로 함께 뺄 최종 도면을 직접 고른다. 직접 올린 도면은 품목 연결이 없어
    저절로 빠지지 않기 때문이다(예: 화장대를 취소해도 화장대 도면이 공장 도면에 남았다).
    ``None`` 이면 연결된 도면만 저절로 뺀다.

    Raises:
        PartialConfirmError: 확정 전, 없는 품목, 이미 취소함, 생산할 품목 0개, 도면 0장, 사유 오류.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    if sd.get("drawing_status") != "CONFIRMED":
        raise PartialConfirmError("NOT_CONFIRMED", "도면 확정 뒤에만 쓸 수 있어요. 확정 전에는 확정 창에서 고르세요.")
    cancels = _parse_cancel_items([{"uid": uid, "reason": reason, "note": note}])
    final_keys = None
    if exclude_drawing_keys is not None:
        if not isinstance(exclude_drawing_keys, list):
            raise PartialConfirmError("INVALID_FINAL_DRAWINGS", "뺄 도면 목록 형식이 올바르지 않아요.")
        drop = {str(k or "").strip() for k in exclude_drawing_keys}
        current = [file_key(f) for f in (sd.get("drawing_current_files") or []) if file_key(f)]
        unknown = drop - set(current) - {""}
        if unknown:
            raise PartialConfirmError("UNKNOWN_DRAWING", "지금 도면 목록에 없는 도면이 있어요. 화면을 새로 고쳐 주세요.")
        final_keys = [k for k in current if k not in drop]
    plan = plan_partial_confirm(sd, final_keys, cancels)
    for e in plan.excluded:
        e["reason"] = EXCLUDE_REASON_ITEM_CANCELLED_AFTER
    return plan
