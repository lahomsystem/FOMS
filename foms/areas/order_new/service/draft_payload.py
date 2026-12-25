"""쓰다 만 주문을 주문 문서 모양으로 바꾼다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.order_new.service.draft_attachments import draft_attachment_folder
from foms.areas.order_new.service.drafts import (
    SEND_KIND_ALIMTALK,
    SEND_KIND_CHANNEL_MEASURE,
    format_updated_at,
    get_draft_send_history,
)
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.estimate_service import _parse_money_amount
from foms.services.orders.construction_type import normalize_regional_construction_type
from foms.services.orders.initial_workflow_stage import resolve_initial_workflow_stage
from foms.services.sidefx_outbox import enqueue_side_effect
from models import OrderDraft


def _items_total_from_draft_items(items: list[dict[str, Any]]) -> int:
    """Sum item price fields from wizard draft items."""
    total = 0
    for raw in items:
        if isinstance(raw, dict):
            total += _parse_money_amount(raw.get("price"))
    return total


def _draft_flags(data: dict[str, Any]) -> dict[str, Any]:
    """draft_v1.data.flags 를 정규화한다(주문 구분: 지방주문·라홈시스템·긴급).

    Args:
        data: draft_v1 payload 의 data 객체.

    Returns:
        {"regional_order": bool, "regional_construction_type": str,
         "factory2": bool, "urgent": bool, "urgent_reason": str}
        — 지방주문이 아니면 구분은 빈 문자열, 긴급이 아니면 사유는 빈 문자열.
    """
    raw = data.get("flags") if isinstance(data.get("flags"), dict) else {}
    regional = bool(raw.get("regional_order"))
    urgent = bool(raw.get("urgent"))
    return {
        "regional_order": regional,
        "regional_construction_type": (
            normalize_regional_construction_type(raw.get("regional_construction_type")) or ""
        )
        if regional
        else "",
        "factory2": bool(raw.get("factory2")),
        "urgent": urgent,
        "urgent_reason": str(raw.get("urgent_reason") or "").strip() if urgent else "",
    }


def _draft_load_date(data: dict[str, Any], flags: dict[str, Any]) -> str:
    """지방주문 상차일(YYYY-MM-DD)을 뽑는다.

    Args:
        data: draft_v1 payload 의 data 객체.
        flags: :func:`_draft_flags` 결과.

    Returns:
        지방주문이고 값이 있으면 상차일 문자열, 아니면 빈 문자열.
    """
    if not flags.get("regional_order"):
        return ""
    schedule = data.get("schedule") if isinstance(data.get("schedule"), dict) else {}
    return str(schedule.get("load_date") or "").strip()


def _draft_payload_to_structured(data: dict[str, Any]) -> dict[str, Any]:
    """Map draft_v1.data to ERP structured_data for order creation."""
    items_in = data.get("items") if isinstance(data.get("items"), list) else []
    items: list[dict[str, Any]] = []
    for raw in items_in:
        if not isinstance(raw, dict):
            continue
        spec_rows = raw.get("spec_rows") if isinstance(raw.get("spec_rows"), list) else []
        normalized_specs: list[dict[str, str]] = []
        for spec in spec_rows:
            if not isinstance(spec, dict):
                continue
            normalized_specs.append(
                {
                    "spec_width": str(spec.get("spec_width") or "").strip(),
                    "spec_depth": str(spec.get("spec_depth") or "").strip(),
                    "spec_height": str(spec.get("spec_height") or "").strip(),
                }
            )
        items.append(
            {
                "product_name": str(raw.get("product_name") or "").strip(),
                "spec_rows": normalized_specs,
                "internal": str(raw.get("internal") or "").strip(),
                "color": str(raw.get("color") or "").strip(),
                "option_detail": str(raw.get("option_detail") or "").strip(),
                "handle": str(raw.get("handle") or "").strip(),
                "misc": str(raw.get("misc") or "").strip(),
                "price": str(raw.get("price") or "").strip(),
                "measurement_date": str(raw.get("measurement_date") or "").strip(),
                "construction_date": str(raw.get("construction_date") or "").strip(),
                "extra_input": str(raw.get("extra_input") or "").strip(),
                "attachments": raw.get("attachments") if isinstance(raw.get("attachments"), list) else [],
            }
        )

    schedule_in = data.get("schedule") if isinstance(data.get("schedule"), dict) else {}
    orderer = str(data.get("orderer") or "").strip()
    initial_stage = resolve_initial_workflow_stage(
        orderer=orderer,
        schedule=schedule_in,
        items=items_in if isinstance(items_in, list) else [],
    )
    structured: dict[str, Any] = {
        "parties": {
            "customer": {
                "name": str(data.get("customer_name") or "").strip(),
                "phone": str(data.get("phone") or "").strip(),
            }
        },
        "site": {
            "address_full": str(data.get("address") or "").strip(),
        },
        "items": items,
        "workflow": {
            "stage": initial_stage,
            "stage_updated_at": now_utc_naive().isoformat(),
        },
        "schedule": {},
        "meta": {"wizard_v1": True},
    }
    if orderer:
        # canonical: parties.orderer = {"name": ...} (erp_display/listing이 .name으로 읽음).
        structured.setdefault("parties", {})["orderer"] = {"name": orderer}
    meas = str(schedule_in.get("measurement_date") or "").strip()
    cons = str(schedule_in.get("construction_date") or "").strip()
    if meas:
        structured["schedule"]["measurement"] = {"date": meas}
        if schedule_in.get("measurement_time"):
            structured["schedule"]["measurement"]["time"] = str(schedule_in.get("measurement_time")).strip()
    if cons:
        structured["schedule"]["construction"] = {"date": cons}
        if schedule_in.get("construction_time"):
            structured["schedule"]["construction"]["time"] = str(schedule_in.get("construction_time")).strip()
    # 상차일은 지방주문 전용 — 비지방 주문에 남은 값이 흘러들지 않게 여기서 잘라낸다.
    load_date = (
        str(schedule_in.get("load_date") or "").strip()
        if bool((data.get("flags") or {}).get("regional_order"))
        else ""
    )
    if load_date:
        structured["schedule"]["load"] = {"date": load_date}
    sales_mgr = str(schedule_in.get("sales_manager") or "").strip()
    if sales_mgr:
        # parties.manager.name → sync_erp_flat_columns가 order.manager_name으로 동기화.
        structured.setdefault("parties", {}).setdefault("manager", {})["name"] = sales_mgr
    cons_mgr = str(schedule_in.get("construction_manager") or "").strip()
    if cons_mgr:
        structured.setdefault("assignments", {})["construction_manager"] = cons_mgr
    notes = str(schedule_in.get("notes") or "").strip()
    if notes:
        structured["notes"] = notes

    # flags.urgent 는 sync_erp_flat_columns 가 order.erp_urgent 로, factory2 는
    # 대시보드 배지(라홈시스템)가 읽는 canonical 키다. 지방주문은 Order 컬럼이라 여기 없다.
    flags = _draft_flags(data)
    structured["flags"] = {
        "urgent": flags["urgent"],
        "urgent_reason": flags["urgent_reason"],
        "factory2": flags["factory2"],
    }

    deposit_amount = _parse_money_amount(data.get("deposit"))
    items_total = _items_total_from_draft_items(items)
    # 제품 가격 미입력(items_total=0) 단계에서 clamp 하면 예약금이 0으로 증발한다.
    if items_total > 0:
        deposit_amount = min(deposit_amount, items_total)
    balance_amount = max(0, items_total - deposit_amount)
    structured["payment"] = {"deposit": deposit_amount}
    structured["totals"] = {
        "items_total": items_total,
        "deposit_amount": deposit_amount,
        "discount_amount": 0,
        "balance_amount": balance_amount,
        "final_amount": balance_amount,
    }
    return structured


def _first_product_name(structured_data: dict[str, Any]) -> str:
    items = structured_data.get("items") or []
    if not isinstance(items, list):
        return ""
    for item in items:
        if isinstance(item, dict):
            name = (item.get("product_name") or "").strip()
            if name:
                return name
    return ""


def _draft_list_row(row: OrderDraft) -> dict[str, Any]:
    """초안 1건을 목록 카드 한 줄로 줄인다.

    고객명·주소는 등록(submit)이 읽는 것과 **같은 변환**(:func:`_draft_payload_to_structured`)
    으로 뽑는다. 두 경로가 갈리면 목록에 보이는 이름과 등록되는 이름이 달라진다.
    어느 칸이든 비어 있을 수 있으므로(초안이다) 없으면 ``None`` 이다.

    ``files_count`` 는 **payload 에 적힌** 첨부 수다 — 스토리지 실재 확인은 하지 않는다
    (목록 한 번에 수십 번의 객체 조회가 붙는다). 카드의 참고 숫자일 뿐이고, 실제 전송·승격
    판정은 여전히 ``collect_draft_measure_files``·``promote_draft_attachments`` 가 한다.
    """
    payload = row.payload if isinstance(row.payload, dict) else {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    structured = _draft_payload_to_structured(data)
    customer = ((structured.get("parties") or {}).get("customer") or {})
    name = (customer.get("name") or "").strip()
    address = ((structured.get("site") or {}).get("address_full") or "").strip()
    items = structured.get("items") if isinstance(structured.get("items"), list) else []

    files_count = 0
    raw_items = data.get("items") if isinstance(data.get("items"), list) else []
    for item in raw_items:
        if isinstance(item, dict) and isinstance(item.get("attachments"), list):
            files_count += len(item["attachments"])

    history = row.send_history if isinstance(row.send_history, dict) else {}
    # 시각 표시는 **서버가 KST 로 만들어 보낸다**. DB 값은 naive UTC 라 클라이언트가
    # Date 로 파싱하면 9시간이 밀리고, "만료까지 n일"이 하루씩 어긋난다.
    expires_in_days = None
    if row.expires_at is not None:
        expires_in_days = max(0, (row.expires_at - now_utc_naive()).days)
    return {
        "draft_key": row.draft_key,
        "step": row.step,
        "updated_at": format_updated_at(row.updated_at),
        "updated_label": format_datetime_kst(row.updated_at, "%m-%d %H:%M"),
        "expires_at": format_updated_at(row.expires_at),
        "expires_in_days": expires_in_days,
        "customer_name": name or None,
        "address": address or None,
        "items_count": len(items),
        "files_count": files_count,
        # 발송은 했는데 등록을 안 한 초안. 이 목록이 생긴 이유 그 자체라 카드에 배지로 세운다.
        "has_send_history": any(
            isinstance(entry, dict) and entry.get("pushed") or entry.get("sent")
            for entry in history.values()
        ),
    }


def _draft_attachment_tmp_keys(payload: Any, folder_prefix: str) -> list[str]:
    """Collect this draft's own uploaded attachment object keys from its payload.

    Only keys under ``folder_prefix`` (this draft's storage folder) are returned, so
    discard never targets a finalized order's or another draft's files.

    Args:
        payload: draft_v1 payload dict (``{"data": {"items": [...]}}``).
        folder_prefix: this draft's storage folder path plus trailing slash.

    Returns:
        List of draft-scoped tmp_key object keys (possibly empty).
    """
    data = payload.get("data") if isinstance(payload, dict) else None
    items = data.get("items") if isinstance(data, dict) else None
    keys: list[str] = []
    if not isinstance(items, list):
        return keys
    for item in items:
        if not isinstance(item, dict):
            continue
        attachments = item.get("attachments")
        if not isinstance(attachments, list):
            continue
        for raw in attachments:
            if not isinstance(raw, dict):
                continue
            tmp_key = str(raw.get("tmp_key") or "").strip()
            if tmp_key and tmp_key.startswith(folder_prefix):
                keys.append(tmp_key)
    return keys


def _enqueue_draft_attachment_cleanup(db: Any, uid: int, draft_key: str, row: Any) -> int:
    """Enqueue one STORAGE_DELETE outbox row per orphaned draft attachment (enqueue only).

    The wizard draft is a WIZARD_PENDING side-effect source; the actual R2 delete is
    performed by the SIDEFX worker's STORAGE_DELETE handler (not here).

    Args:
        db: business transaction session (caller owns commit).
        uid: owning user id (draft storage folder scope).
        draft_key: draft key (storage folder scope).
        row: the OrderDraft row being discarded.

    Returns:
        Number of STORAGE_DELETE rows enqueued.
    """
    folder_prefix = draft_attachment_folder(uid, draft_key) + "/"
    keys = _draft_attachment_tmp_keys(row.payload, folder_prefix)
    for index, object_key in enumerate(keys):
        enqueue_side_effect(
            db,
            source_domain="WIZARD_PENDING",
            source_id=row.id,
            effect_type="STORAGE_DELETE",
            payload={"object_key": object_key, "order_id": row.order_id},
            dedupe_key=f"order_draft:{row.id}:{index}",
            provider_idempotency_key=f"order_draft:{row.id}:{index}",
        )
    return len(keys)


def _inherit_draft_send_history(
    db: Session, *, draft_key: str, user_id: int, structured_data: dict[str, Any]
) -> dict[str, Any]:
    """초안 발송 이력을 **새 주문 sd 로 병합한 새 dict 를 돌려준다**(WIZ-SEND-01 D4').

    초안 행은 제출 끝에서 삭제되므로 여기서 옮기지 않으면 "등록 전에 보낸 안내"의 흔적이
    통째로 사라진다(화면 발송 흔적 칩·중복 발송 차단이 둘 다 이 키를 읽는다).

    **ORM 을 만지지 않는다.** ``create_order`` 앞에서 순수 dict 병합으로 끝내는 이유는
    두 가지다. (1) ``create_order`` 뒤에서 ``flag_modified(order, 'structured_data')`` 를
    하면 새 EXTERNAL order-mutation writer 로 잡혀 REV-99 릴리스 게이트가 red 가 된다.
    (2) ``_prepare_structured`` 는 sd 를 deepcopy 후 **가산만** 하므로 여기서 얹은 미지의
    최상위 키가 그대로 보존된다(foms/services/orders/order_create.py).

    이력은 성공·실패 구분 없이 **무변환 복사**한다. 멱등키를 새 주문 id 로 재작성하던
    옛 D4 는 폐기됐다 — 중복 차단은 이제 이력의 ``draft_schedule`` 서명이 담당한다
    (:func:`kakao_alimtalk._already_sent`).

    Args:
        db: 활성 세션(초안 이력 조회 전용 — 쓰기 없음).
        draft_key: 제출된 초안 키.
        user_id: 초안 소유자(= 제출자).
        structured_data: ``create_order`` 에 넘길 새 주문 structured_data.

    Returns:
        승계 키가 얹힌 structured_data. 승계할 이력이 없으면 인자를 그대로 돌려준다.
    """
    history = get_draft_send_history(db, draft_key=draft_key, user_id=user_id)
    if not history:
        return structured_data

    merged = copy.deepcopy(structured_data)
    for kind in (SEND_KIND_ALIMTALK, SEND_KIND_CHANNEL_MEASURE):
        entry = history.get(kind)
        if isinstance(entry, dict):
            merged[kind] = copy.deepcopy(entry)
    return merged
