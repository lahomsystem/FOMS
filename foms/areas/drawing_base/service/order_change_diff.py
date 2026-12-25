"""주문이 바뀌었다는 도면 알림의 규칙."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence, Tuple

from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.order_change_text import (
    _ITEM_FIELD_LABELS,
    _flags_fingerprint,
    _norm_scalar,
    _norm_scalar_plain,
    _notes_object_fingerprint,
    _party_name,
    _party_phone,
    _shipment_workers,
    dedupe_dimension_rows,
    format_spec_rows_display,
    format_value_for_display,
    is_first_fill_change,
)
from foms.services.geocode_helpers import extract_address_from_structured_data
from foms.services.orders.erp_policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.manager_names import order_manager_label

_ACTIVE_DRAWING_STATUSES = frozenset(
    {"IN_PROGRESS", "TRANSFERRED", "RETURNED", "CONFIRMED"}
)

_STAGE_RANK = {
    "RECEIVED": 0,
    "MEASURE": 1,
    "DRAWING": 2,
    "CONFIRM": 3,
    "PRODUCTION": 4,
    "CONSTRUCTION": 5,
    "CS": 6,
    "COMPLETED": 7,
}

_ITEM_COMPARE_KEYS = (
    "product_name",
    "width",
    "depth",
    "height",
    "w",
    "d",
    "h",
    "spec_width",
    "spec_depth",
    "spec_height",
    "color",
    "interior",
    "option",
    "handle",
    "material",
    "spec",
    "note",
    "memo",
    "internal",
    "options",
    "spec_rows",
)


def _stage_code(sd: dict) -> str:
    """workflow.stage → canonical code (DRAWING 등)."""
    raw = str(((sd or {}).get("workflow") or {}).get("stage") or "").strip()
    if not raw:
        return "RECEIVED"
    if raw in STAGE_LABELS:
        return raw
    mapped = STAGE_NAME_TO_CODE.get(raw)
    if mapped:
        return mapped
    return raw


def _drawing_status(sd: dict) -> str:
    """도면 상태 — 판정 정본(최상위 우선, 없으면 옛 중첩 drawing.status, 둘 다 없으면 PENDING)."""
    return effective_drawing_status(sd, default="PENDING")


def drawing_work_started(sd: dict, *, before_index: Optional[int] = None) -> bool:
    """도면 작업이 실제로 시작됐는지 판정한다.

    단계(`workflow.stage`)만 보면 실측 승인 직후의 마무리 저장까지 "도면 이후 변경"이 된다
    (실제로 있던 일: 실측 최종 승인 3분 15초 뒤 저장 — 도면 전달 이력 0건).
    도면팀이 이미 그린 도면이 틀어지는 사고는 **전달(TRANSFER)이 있었거나 도면 상태가 진행 중**
    일 때부터다.

    Args:
        sd: structured_data.
        before_index: 주면 ``drawing_transfer_history`` 의 그 인덱스 **앞**까지만 본다
            (과거 이벤트를 그 시점 기준으로 판정할 때 쓴다).

    Returns:
        도면 작업이 시작된 뒤면 ``True``.
    """
    if before_index is None and _drawing_status(sd) in _ACTIVE_DRAWING_STATUSES:
        return True
    history = list((sd or {}).get("drawing_transfer_history") or [])
    if before_index is not None:
        history = history[:before_index]
    return any(
        isinstance(entry, dict) and str(entry.get("action") or "").upper() == "TRANSFER"
        for entry in history
    )


def _item_snapshot(item: Any) -> Dict[str, str]:
    """제품 행에서 도면 관련 키만 추출(표시·비교용 문자열). JSON 덤프 금지."""
    if not isinstance(item, dict):
        return {"_raw": _norm_scalar(item)}
    out: Dict[str, str] = {}
    for key in _ITEM_COMPARE_KEYS:
        if key in item:
            val = item.get(key)
            if key == "spec_rows":
                out[key] = format_spec_rows_display(val)
            elif isinstance(val, (list, dict)):
                out[key] = format_value_for_display(val)
            else:
                out[key] = _norm_scalar_plain(val)
    if not out:
        out["_raw"] = _norm_scalar(item.get("product_name") or item.get("name") or "항목")
    return out


def _append_item_field_changes(
    changes: List[Dict[str, str]],
    old_sd: dict,
    new_sd: dict,
    *,
    keep_item_add_rows: bool = True,
) -> None:
    """제품 행별 치수·옵션 before→after를 changes에 추가.

    Args:
        changes: 누적 변경 목록(제자리 추가).
        old_sd: 이전 structured_data.
        new_sd: 새 structured_data.
        keep_item_add_rows: ``False`` 면 ``항목N 추가`` 줄을 남기지 않는다(도면 착수 전 저장).
    """
    old_items = old_sd.get("items") if isinstance(old_sd.get("items"), list) else []
    new_items = new_sd.get("items") if isinstance(new_sd.get("items"), list) else []
    max_n = max(len(old_items), len(new_items))
    for idx in range(max_n):
        old_it = old_items[idx] if idx < len(old_items) else None
        new_it = new_items[idx] if idx < len(new_items) else None
        prefix = f"항목{idx + 1}"
        if old_it is None and isinstance(new_it, dict):
            if not keep_item_add_rows:
                continue  # 도면 착수 전 품목 추가 = 접수 내용 채우기(최초 입력)
            name = _norm_scalar(new_it.get("product_name")) or f"#{idx + 1}"
            changes.append({
                "path": f"items.{idx}",
                "label": f"{prefix} 추가",
                "from": "(없음)",
                "to": name,
            })
            # 신규 행의 필드별 (없음)→값 줄은 남기지 않는다 — 추가 줄 하나로 충분하고,
            # 나머지는 최초 입력이라 진짜 수정을 가린다.
            continue
        if new_it is None and isinstance(old_it, dict):
            name = _norm_scalar(old_it.get("product_name")) or f"#{idx + 1}"
            changes.append({
                "path": f"items.{idx}",
                "label": f"{prefix} 삭제",
                "from": name,
                "to": "(없음)",
            })
            continue
        if not isinstance(old_it, dict) or not isinstance(new_it, dict):
            _add_change(
                changes,
                f"items.{idx}",
                prefix,
                old_it,
                new_it,
            )
            continue
        old_snap = _item_snapshot(old_it)
        new_snap = _item_snapshot(new_it)
        item_rows: List[Dict[str, str]] = []
        # ``spec`` 을 먼저 본다 — 같은 치수가 여러 칸에 담겼을 때 살아남는 줄이 '스펙'이 된다.
        for key in sorted(set(old_snap) | set(new_snap), key=lambda k: (k != "spec", k)):
            label_key = _ITEM_FIELD_LABELS.get(key, key if not key.startswith("_") else "내용")
            old_v = old_snap.get(key)
            new_v = new_snap.get(key)
            # 스펙 문자열과 동일하면 스펙행 행은 중복 — 숨김.
            if key == "spec_rows":
                if old_v == old_snap.get("spec") and new_v == new_snap.get("spec"):
                    continue
            _add_change(
                item_rows,
                f"items.{idx}.{key}",
                f"{prefix} {label_key}",
                old_v,
                new_v,
            )
        changes.extend(dedupe_dimension_rows(item_rows))

    old_spec = old_sd.get("spec_rows")
    new_spec = new_sd.get("spec_rows")
    if json.dumps(old_spec, ensure_ascii=False, sort_keys=True, default=str) != json.dumps(
        new_spec, ensure_ascii=False, sort_keys=True, default=str
    ):
        _add_change(
            changes,
            "spec_rows",
            "스펙행",
            format_spec_rows_display(old_spec) or "(없음)",
            format_spec_rows_display(new_spec) or "(없음)",
        )


def _add_change(
    changes: List[Dict[str, str]],
    path: str,
    label: str,
    old: Any,
    new: Any,
) -> None:
    """from≠to 이면 changes에 추가. from/to 는 항상 사람 표기(JSON 금지)."""
    old_s = format_value_for_display(old)
    new_s = format_value_for_display(new)
    if old_s == new_s:
        return
    if is_first_fill_change(path, old_s):
        return  # 최초 입력(빈칸·'상담' → 첫 값)은 변경이 아니다.
    changes.append({
        "path": path,
        "label": label,
        "from": old_s or "(없음)",
        "to": new_s or "(없음)",
    })


# 결제 블록에서 사람이 읽을 값만. ``*_at``/``*_by``/``*_by_user_id`` 는 확인 버튼이 남기는
# 부산물이라 표기하지 않는다(내용은 확인 플래그가 이미 말한다).
_PAYMENT_FIELD_LABELS: Dict[str, str] = {
    "deposit": "예약금",
    "discount": "할인",
    "free_input": "자유입력 금액",
    "balance_note": "잔금 비고",
    "cash_receipt": "현금영수증",
    "deposit_confirmed": "예약금 확인",
    "balance_confirmed": "잔금 확인",
}
_PAYMENT_MONEY_KEYS = frozenset({"deposit", "discount"})


def _payment_display(key: str, value: Any) -> Any:
    """결제 값 표시형. 금액은 천단위 구분, 확인 플래그는 확인/미확인."""
    if key in ("deposit_confirmed", "balance_confirmed"):
        if value is None or value == "":
            return None
        return "확인" if bool(value) else "미확인"
    if key in _PAYMENT_MONEY_KEYS:
        text = str(value if value is not None else "").strip()
        if not text:
            return None
        try:
            number = int(float(text))
        except (TypeError, ValueError):
            return text
        return f"{number:,}"
    return value


def _append_payment_changes(
    changes: List[Dict[str, str]],
    old_sd: dict,
    new_sd: dict,
) -> None:
    """결제 블록을 필드별 before→after 로 남긴다.

    블록 전체 지문 비교는 ``결제/금액 이전→변경됨`` 한 줄만 남겨 무엇이 바뀐지 알 수 없었고,
    첫 저장에서 폼이 블록 13키를 통째로 만들기 때문에 **모든 주문에 항상** 떴다
    (운영 실측). 필드별로 적으면 최초 입력 줄은 first-fill 필터가 걷어낸다.

    Args:
        changes: 누적 변경 목록(제자리 추가).
        old_sd: 이전 structured_data.
        new_sd: 새 structured_data.
    """
    old_pay = (old_sd or {}).get("payment") if isinstance((old_sd or {}).get("payment"), dict) else {}
    new_pay = (new_sd or {}).get("payment") if isinstance((new_sd or {}).get("payment"), dict) else {}
    for key, label in _PAYMENT_FIELD_LABELS.items():
        _add_change(
            changes,
            f"payment.{key}",
            label,
            _payment_display(key, old_pay.get(key)),
            _payment_display(key, new_pay.get(key)),
        )


# 도면에 영향을 주는 변경 경로. 나머지(결제·시공일·시공담당자·주소표기·플래그·당사자)는
# 타임라인에는 남기되 알림으로는 올리지 않는다 — 실측에서 90일 변경 61건 중
# 31건이 도면을 한 획도 바꾸지 않는 변경이었고, 그 소음이 수정 요청 알림을 묻었다.
_ALERT_WORTHY_PREFIXES: Tuple[str, ...] = ("items",)

_ALERT_WORTHY_PATHS = frozenset(
    {
        # 비고 계열은 "몰딩 간섭" 같은 도면 지시가 들어오는 통로다.
        "notes",
        "notes.object",
        "notes.measurement_note",
        # 지방 시공유형은 도면 양식 자체를 바꾼다.
        "construction_type",
    }
)


def is_drawing_impacting_path(path: Any) -> bool:
    """이 변경 경로가 도면을 다시 그리게 만드는가.

    Args:
        path: ``compute_drawing_relevant_changes`` 가 낸 change 의 ``path``.

    Returns:
        알림으로 올려야 하면 True, 타임라인 기록만 하면 False.
    """
    text = str(path or "")
    if not text:
        return False
    if text in _ALERT_WORTHY_PATHS:
        return True
    head = text.split(".", 1)[0].split("[", 1)[0]
    return head in _ALERT_WORTHY_PREFIXES


def drawing_impacting_changes(
    changes: Sequence[Dict[str, str]]
) -> List[Dict[str, str]]:
    """변경 목록에서 도면 영향 항목만 추린다.

    Args:
        changes: history/알림용 change 목록.

    Returns:
        도면 영향 change 들(원본 순서 유지).
    """
    return [c for c in (changes or []) if is_drawing_impacting_path(c.get("path"))]


def compute_drawing_relevant_changes(
    old_sd: dict,
    new_sd: dict,
    *,
    old_notes: Any = None,
    new_notes: Any = None,
    old_is_regional: Any = None,
    new_is_regional: Any = None,
    old_construction_type: Any = None,
    new_construction_type: Any = None,
) -> List[Dict[str, str]]:
    """ERP Order 폼·주문 내용 diff → 도면 타임라인/알림용.

    도면 작업실에는 ERP에서 바뀐 **주문 내용 전부**가 보여야 한다
    (담당자·고객·일정·제품·메모·결제 등).
    제외: drawing/quest/workflow.stage/전달이력 등 운영 전용 JSON
    (단계 변경은 STAGE 전용 경로 유지).
    """
    old_sd = old_sd if isinstance(old_sd, dict) else {}
    new_sd = new_sd if isinstance(new_sd, dict) else {}
    changes: List[Dict[str, str]] = []

    # --- 당사자 ---
    _add_change(
        changes,
        "parties.manager.name",
        "담당자",
        # MULTI-MGR-01: 대표 말고 다른 담당자만 바뀌어도 알린다.
        order_manager_label(old_sd) or _party_name(old_sd, "manager"),
        order_manager_label(new_sd) or _party_name(new_sd, "manager"),
    )
    _add_change(
        changes,
        "parties.customer.name",
        "고객명",
        _party_name(old_sd, "customer"),
        _party_name(new_sd, "customer"),
    )
    _add_change(
        changes,
        "parties.customer.phone",
        "연락처",
        _party_phone(old_sd, "customer"),
        _party_phone(new_sd, "customer"),
    )
    _add_change(
        changes,
        "parties.orderer.name",
        "발주사",
        _party_name(old_sd, "orderer"),
        _party_name(new_sd, "orderer"),
    )
    _add_change(
        changes,
        "shipment.construction_workers",
        "시공 담당자",
        _shipment_workers(old_sd),
        _shipment_workers(new_sd),
    )

    # --- 주소·일정 ---
    _add_change(
        changes,
        "site.address",
        "주소",
        extract_address_from_structured_data(old_sd),
        extract_address_from_structured_data(new_sd),
    )
    old_sched = old_sd.get("schedule") if isinstance(old_sd.get("schedule"), dict) else {}
    new_sched = new_sd.get("schedule") if isinstance(new_sd.get("schedule"), dict) else {}
    old_meas = old_sched.get("measurement") if isinstance(old_sched.get("measurement"), dict) else {}
    new_meas = new_sched.get("measurement") if isinstance(new_sched.get("measurement"), dict) else {}
    old_cons = old_sched.get("construction") if isinstance(old_sched.get("construction"), dict) else {}
    new_cons = new_sched.get("construction") if isinstance(new_sched.get("construction"), dict) else {}
    _add_change(changes, "schedule.measurement.date", "실측일", old_meas.get("date"), new_meas.get("date"))
    _add_change(changes, "schedule.measurement.time", "실측시간", old_meas.get("time"), new_meas.get("time"))
    _add_change(changes, "schedule.construction.date", "시공일", old_cons.get("date"), new_cons.get("date"))
    _add_change(changes, "schedule.construction.time", "시공시간", old_cons.get("time"), new_cons.get("time"))

    # --- 제품/스펙 (필드별 before→after) ---
    _append_item_field_changes(
        changes,
        old_sd,
        new_sd,
        # 도면 착수 전이면 품목 추가도 최초 입력이다 — 도면이 틀어지는 사고가 아니다.
        keep_item_add_rows=drawing_work_started(new_sd),
    )

    # --- 메모·플래그·결제·지방 ---
    _add_change(changes, "notes", "주문비고", old_notes, new_notes)
    if _notes_object_fingerprint(old_sd) != _notes_object_fingerprint(new_sd):
        # 세부 필드별 표기 (연락처/주소/실측 비고)
        old_notes_obj = old_sd.get("notes") if isinstance(old_sd.get("notes"), dict) else {}
        new_notes_obj = new_sd.get("notes") if isinstance(new_sd.get("notes"), dict) else {}
        for key, label in (
            ("phone_note", "연락처 특이사항"),
            ("address_note", "주소 특이사항"),
            ("measurement_note", "실측 특이사항"),
        ):
            _add_change(
                changes,
                f"notes.{key}",
                label,
                old_notes_obj.get(key) if isinstance(old_notes_obj, dict) else None,
                new_notes_obj.get(key) if isinstance(new_notes_obj, dict) else None,
            )
        # dict가 아니거나 위 키 외 변경만 있으면 묶음
        if not any(c.get("path", "").startswith("notes.") for c in changes):
            _add_change(
                changes,
                "notes.object",
                "비고(상세)",
                old_notes_obj if isinstance(old_notes_obj, dict) else old_sd.get("notes"),
                new_notes_obj if isinstance(new_notes_obj, dict) else new_sd.get("notes"),
            )

    if _flags_fingerprint(old_sd) != _flags_fingerprint(new_sd):
        old_flags = old_sd.get("flags") if isinstance(old_sd.get("flags"), dict) else {}
        new_flags = new_sd.get("flags") if isinstance(new_sd.get("flags"), dict) else {}
        for key, label in (
            ("urgent", "긴급"),
            ("urgent_reason", "긴급사유"),
            ("factory2", "라홈시스템 계약"),  # noqa: FOMS1 — 저장된 옛 알림과 같은 칸 이름이어야 한다
            ("self_measure", "자가실측"),
            ("special_notes", "특이사항"),
            ("special_note", "특이사항"),
        ):
            _add_change(changes, f"flags.{key}", label, old_flags.get(key), new_flags.get(key))
        # 남은 flags 키
        all_keys = set(old_flags) | set(new_flags)
        covered = {
            "urgent", "urgent_reason", "factory2", "self_measure",
            "special_notes", "special_note", "memo", "remark", "notes",
        }
        for key in sorted(all_keys - covered):
            _add_change(changes, f"flags.{key}", f"플래그({key})", old_flags.get(key), new_flags.get(key))

    _append_payment_changes(changes, old_sd, new_sd)

    _add_change(changes, "is_regional", "지방주문", old_is_regional, new_is_regional)
    _add_change(
        changes,
        "construction_type",
        "지방시공유형",
        old_construction_type,
        new_construction_type,
    )
    return changes
