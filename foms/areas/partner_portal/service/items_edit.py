"""협력사가 고치는 품목."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.partner_portal.queries.item_options import save_partner_options
from foms.areas.partner_portal.queries.items_edit import _notify_cs, _remap_item_attachments
from foms.areas.partner_portal.service.orders import (
    ATTRIBUTE_KEYS,
    PartnerOrderError,
    clean_partner_items,
    prepare_options_or_raise,
)
from foms.services.audit_writer import normalize_security_detail
from foms.services.auth.partner_scope import partner_can_read_order
from foms.services.datetime_kst import now_kst
from foms.services.order_hold.scope import drop_gone_items
from foms.services.orders.drawing_customer_send import drawing_round_info
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from foms.services.orders.structured_item_uid import ensure_item_uids, item_uid_of
from models import SecurityLog

ITEMS_EDIT_POLICY_ID = "PARTNER_ITEMS_EDIT"
ITEMS_EDIT_STAGES = frozenset({"RECEIVED", "MEASURE"})
EDIT_CLOSED_MESSAGE = "저희 도면팀이 도면을 보낸 뒤라 고칠 수 없습니다. 바꿀 곳은 도면 탭 \"수정 요청\"으로 보내 주세요."
MAX_EDIT_HISTORY = 20

# 협력사 화면이 고치는 품목 키. 우리 저장이 규격 첫 줄로 함께 쓰는 옛 칸(spec_width 등)은 아래에서 다시 맞춘다.
PARTNER_ITEM_KEYS = ("product_name", "spec_rows", "quantity", *ATTRIBUTE_KEYS, "extra_input")
_LEGACY_SPEC_KEYS = ("spec_width", "spec_depth", "spec_height")


class PartnerItemsError(PartnerOrderError):
    """화면에 그대로 보여 줄 수 있는 거부 사유. ``status`` 는 HTTP 코드."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _merge_item(old: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
    """옛 품목의 우리 쪽 키는 두고, 협력사 키만 새 값으로(빈 속성은 지운다)."""
    merged = copy.deepcopy(old) if old else {}
    for key in PARTNER_ITEM_KEYS:
        merged.pop(key, None)
    merged.update(new)
    if any(key in merged for key in (*_LEGACY_SPEC_KEYS, "spec")):
        first = merged["spec_rows"][0]
        for key in _LEGACY_SPEC_KEYS:
            merged[key] = first.get(key, "")
        lines = ["x".join(v for v in (r.get(k, "") for k in _LEGACY_SPEC_KEYS) if v) for r in merged["spec_rows"]]
        merged["spec"] = ", ".join(line for line in lines if line)
    return merged


def _intake_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """원문 사본 모양 — 협력사 키만, uid 없음(등록 때 사본과 같은 모양)."""
    return [{k: copy.deepcopy(it[k]) for k in PARTNER_ITEM_KEYS if k in it} for it in items]


def _record_intake(sd: dict[str, Any], user: Any) -> dict[str, Any]:
    """원문 사본을 새 품목으로 바꾸고 바꾸기 전 품목을 기록에 남긴다(in-place, 최근 20번)."""
    intake = sd.setdefault("partner_intake", {})
    history = list(intake.get("item_edits") or [])
    history.append({"at": now_kst().isoformat(), "by_user_id": user.id, "by_name": user.name,
                    "before": copy.deepcopy(intake.get("items") or [])})
    intake["item_edits"] = history[-MAX_EDIT_HISTORY:]
    intake["items"] = _intake_items(sd["items"])
    return intake


def partner_edit_open(order: Any) -> bool:
    """협력사가 정보 · 품목 · 실측 파일을 고칠 수 있는가 — 접수 확인 중이거나, 도면 단계에서 저희가 첫 도면을
    보내기 전(협력사 주문은 저장하면 바로 도면 단계라). 도면을 보낸 뒤는 수정 요청으로."""
    stage = (getattr(order, "erp_stage_code", None) or "").upper()
    if stage in ITEMS_EDIT_STAGES:
        return True
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    return stage == "DRAWING" and drawing_round_info(sd).transfer_count == 0


def partner_notice_team(order: Any) -> str:
    """협력사가 고친 내용을 알릴 팀 — 도면 단계면 작업 중인 도면팀, 그 전이면 CS."""
    return "DRAWING" if (getattr(order, "erp_stage_code", None) or "").upper() == "DRAWING" else "CS"


def _with_new_items(old_sd: dict[str, Any], old_items: list[dict[str, Any]], cleaned: list[dict[str, Any]]) -> dict[str, Any]:
    """품목을 바꾼 주문 문서의 사본. 있던 품목은 협력사가 모르는 칸을 물려받고, 지운 품목은 보류 목록에서도 빠진다."""
    sd = copy.deepcopy(old_sd)
    sd["items"] = cleaned
    ensure_item_uids(old_sd, sd)  # 이 주문에 있던 uid 만 인정, 나머지는 새로 발급
    by_uid = {item_uid_of(it): it for it in old_items if item_uid_of(it)}
    sd["items"] = [_merge_item(by_uid.get(item_uid_of(it)), it) for it in cleaned]
    drop_gone_items(sd)
    return sd


def update_partner_items(db, user: Any, order_id: int, payload: Any) -> list[dict[str, Any]]:
    """협력사 품목을 고친다(호출자가 commit). 저장된 품목(uid 포함)을 돌려준다.

    Raises:
        PartnerItemsError: 주문 없음(404) · 접수 확인이 끝남(409) · 품목 없음(400).
    """
    order = lock_order_row(db, order_id)
    if order is None or order.deleted_at is not None or not partner_can_read_order(user, order):
        raise PartnerItemsError("주문을 찾을 수 없습니다.", 404)
    if not partner_edit_open(order):
        raise PartnerItemsError(EDIT_CLOSED_MESSAGE, 409)
    data = payload if isinstance(payload, dict) else {}
    try:
        cleaned = clean_partner_items(data.get("items"), keep_uid=True)
    except PartnerOrderError as exc:
        raise PartnerItemsError(str(exc)) from exc

    old_sd = order.structured_data or {}
    old_items = [it for it in (old_sd.get("items") or []) if isinstance(it, dict)]
    sd = _with_new_items(old_sd, old_items, cleaned)
    options = prepare_options_or_raise(db, order.partner_org_id, data.get("items"), sd["items"], PartnerItemsError)

    intake = _record_intake(sd, user)

    def _write(locked):
        locked.structured_data = sd
        flag_modified(locked, "structured_data")
        locked.product = sd["items"][0]["product_name"]

    execute_single_order_write(db, order_id=order.id, actor_user_id=user.id, policy_id=ITEMS_EDIT_POLICY_ID,
                               payload={"items": intake["items"]}, write=_write)
    if options:  # 협력사 단가표가 있으면 품목 uid 마다 옵션 원문 · 지금 값
        save_partner_options(db, order.id, sd["items"], options[1], options[0].id, user.id)
    moved = _remap_item_attachments(db, order.id, old_items, sd["items"])
    db.add(SecurityLog(
        user_id=user.id,
        message=f"협력사 품목 고침: #{order.id}",
        action="PARTNER_ORDER_ITEMS_EDITED",
        target_type="order",
        target_id=order.id,
        detail=normalize_security_detail({"partner_org_id": order.partner_org_id, "before": len(old_items),
                                          "after": len(sd["items"]), "attachments_moved": moved}),
    ))
    customer = str(((sd.get("parties") or {}).get("customer") or {}).get("name") or "").strip()
    _notify_cs(db, user, order.id, customer, len(sd["items"]), partner_notice_team(order))
    return sd["items"]
