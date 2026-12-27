"""주문이 바뀌었다는 도면 알림의 규칙."""

from __future__ import annotations

import json
from collections.abc import Callable
from itertools import zip_longest
from typing import Any, Dict, List, Optional, Sequence, Tuple

from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.order_change_text import (
    ITEM_FIELD_LABELS,
    dedupe_dimension_rows,
    flags_fingerprint,
    format_spec_rows_display,
    format_value_for_display,
    is_first_fill_change,
    norm_scalar,
    norm_scalar_plain,
    notes_object_fingerprint,
    party_name,
    party_phone,
    shipment_workers,
)
from foms.services.geocode_helpers import extract_address_from_structured_data
from foms.services.orders.erp_policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.manager_names import order_manager_label

ACTIVE_DRAWING_STATUSES = frozenset(
    {"IN_PROGRESS", "TRANSFERRED", "RETURNED", "CONFIRMED"}
)

STAGE_RANK = {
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


def stage_code(sd: dict) -> str:
    """``workflow.stage`` 를 단계 코드(DRAWING 따위)로 바꾼다."""
    raw = str(((sd or {}).get("workflow") or {}).get("stage") or "").strip()
    if not raw:
        return "RECEIVED"
    if raw in STAGE_LABELS:
        return raw
    mapped = STAGE_NAME_TO_CODE.get(raw)
    if mapped:
        return mapped
    return raw


def drawing_status(sd: dict) -> str:
    """도면 상태를 정한다. 맨 위 값이 먼저고, 없으면 옛 안쪽 값 ``drawing.status``, 둘 다 없으면 PENDING."""
    return effective_drawing_status(sd, default="PENDING")


def drawing_work_started(sd: dict, *, before_index: Optional[int] = None) -> bool:
    """도면 작업이 실제로 시작됐는지 가린다.

    단계(`workflow.stage`)만 보면 실측 승인 바로 뒤의 마무리 저장까지 "도면 이후 변경"이 된다
    (전달한 도면이 하나도 없는데도 그렇다). 도면팀이 이미 그린 도면이 틀어지는 사고는
    **전달(TRANSFER)이 있었거나 도면 상태가 진행 중**일 때부터다.

    Args:
        sd: structured_data.
        before_index: 주면 ``drawing_transfer_history`` 에서 그 자리 **앞**까지만 본다
            (지난 일을 그때 기준으로 가릴 때 쓴다).

    Returns:
        도면 작업이 시작된 뒤면 ``True``.
    """
    if before_index is None and drawing_status(sd) in ACTIVE_DRAWING_STATUSES:
        return True
    history = list((sd or {}).get("drawing_transfer_history") or [])
    if before_index is not None:
        history = history[:before_index]
    return any(
        isinstance(entry, dict) and str(entry.get("action") or "").upper() == "TRANSFER"
        for entry in history
    )


def _item_snapshot(item: Any) -> Dict[str, str]:
    """제품 한 줄에서 도면에 관한 칸만 뽑는다(보여 주고 견주는 글자). JSON 을 그대로 넣지 않는다."""
    if not isinstance(item, dict):
        return {"_raw": norm_scalar(item)}
    out: Dict[str, str] = {}
    for key in _ITEM_COMPARE_KEYS:
        if key in item:
            val = item.get(key)
            if key == "spec_rows":
                out[key] = format_spec_rows_display(val)
            elif isinstance(val, (list, dict)):
                out[key] = format_value_for_display(val)
            else:
                out[key] = norm_scalar_plain(val)
    if not out:
        out["_raw"] = norm_scalar(item.get("product_name") or item.get("name") or "항목")
    return out


def _item_field_changes(idx: int, old_it: dict, new_it: dict) -> List[Dict[str, str]]:
    """같은 자리 제품의 칸마다 전→후 줄을 만든다."""
    old_snap = _item_snapshot(old_it)
    new_snap = _item_snapshot(new_it)
    rows: List[Dict[str, str]] = []
    # ``spec`` 을 먼저 본다 — 같은 치수가 여러 칸에 담겼을 때 살아남는 줄이 '스펙'이 된다.
    for key in sorted(set(old_snap) | set(new_snap), key=lambda k: (k != "spec", k)):
        old_v, new_v = old_snap.get(key), new_snap.get(key)
        # 스펙 문자열과 동일하면 스펙행 행은 중복 — 숨김.
        if key == "spec_rows" and old_v == old_snap.get("spec") and new_v == new_snap.get("spec"):
            continue
        label = ITEM_FIELD_LABELS.get(key, "내용" if key.startswith("_") else key)
        _add_change(rows, f"items.{idx}.{key}", f"항목{idx + 1} {label}", old_v, new_v)
    return dedupe_dimension_rows(rows)


def _item_changes(idx: int, old_it: Any, new_it: Any, *, keep_item_add_rows: bool) -> List[Dict[str, str]]:
    """제품 한 자리의 변경 줄. 새로 생기거나 없어진 제품은 한 줄로만 적는다."""
    path, prefix = f"items.{idx}", f"항목{idx + 1}"
    if old_it is None and isinstance(new_it, dict):
        if not keep_item_add_rows:
            return []  # 도면 시작 전에 품목을 더한 것은 접수 내용을 채운 것(처음 적은 것)이다
        # 새로 생긴 제품은 칸마다 (없음)→값 줄을 남기지 않는다. 더했다는 줄 하나면 되고,
        # 나머지는 처음 적은 것이라 진짜 고친 것을 가린다.
        name = norm_scalar(new_it.get("product_name")) or f"#{idx + 1}"
        return [{"path": path, "label": f"{prefix} 추가", "from": "(없음)", "to": name}]
    if new_it is None and isinstance(old_it, dict):
        name = norm_scalar(old_it.get("product_name")) or f"#{idx + 1}"
        return [{"path": path, "label": f"{prefix} 삭제", "from": name, "to": "(없음)"}]
    if isinstance(old_it, dict) and isinstance(new_it, dict):
        return _item_field_changes(idx, old_it, new_it)
    rows: List[Dict[str, str]] = []
    _add_change(rows, path, prefix, old_it, new_it)
    return rows


def _append_item_field_changes(
    changes: List[Dict[str, str]],
    old_sd: dict,
    new_sd: dict,
    *,
    keep_item_add_rows: bool = True,
) -> None:
    """제품마다 바뀐 치수와 옵션의 전→후를 ``changes`` 에 더한다.

    Args:
        changes: 모으는 변경 목록(그 자리에 더한다).
        old_sd: 이전 structured_data.
        new_sd: 새 structured_data.
        keep_item_add_rows: ``False`` 면 ``항목N 추가`` 줄을 남기지 않는다(도면 시작 전 저장).
    """
    old_items = old_sd.get("items") if isinstance(old_sd.get("items"), list) else []
    new_items = new_sd.get("items") if isinstance(new_sd.get("items"), list) else []
    for idx, (old_it, new_it) in enumerate(zip_longest(old_items, new_items)):
        changes.extend(_item_changes(idx, old_it, new_it, keep_item_add_rows=keep_item_add_rows))

    old_spec, new_spec = old_sd.get("spec_rows"), new_sd.get("spec_rows")
    if _fingerprint(old_spec) != _fingerprint(new_spec):
        _add_change(
            changes, "spec_rows", "스펙행",
            format_spec_rows_display(old_spec) or "(없음)", format_spec_rows_display(new_spec) or "(없음)",
        )


def _fingerprint(value: Any) -> str:
    """값이 같은지 견줄 때 쓰는 글자(키 차례는 보지 않는다)."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _add_change(
    changes: List[Dict[str, str]],
    path: str,
    label: str,
    old: Any,
    new: Any,
) -> None:
    """전과 후가 다르면 ``changes`` 에 더한다. 전후 값은 늘 사람이 읽는 꼴이다(JSON 금지)."""
    old_s = format_value_for_display(old)
    new_s = format_value_for_display(new)
    if old_s == new_s:
        return
    if is_first_fill_change(path, old_s):
        return  # 처음 적은 것(빈칸 · '상담'에서 첫 값)은 변경이 아니다.
    changes.append({
        "path": path,
        "label": label,
        "from": old_s or "(없음)",
        "to": new_s or "(없음)",
    })


# 결제 묶음에서 사람이 읽을 값만 적는다. ``*_at``/``*_by``/``*_by_user_id`` 는 확인 단추를 누를 때
# 딸려 남는 값이라 적지 않는다(무엇이 바뀌었는지는 확인 여부 칸이 이미 말한다).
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
    """결제 값을 보여 주는 꼴로 바꾼다. 금액은 천 단위로 끊고, 확인 여부는 확인/미확인으로 적는다."""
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
    """결제 묶음을 칸마다 전→후로 남긴다.

    묶음 전체를 통째로 견주면 ``결제/금액 이전→변경됨`` 한 줄만 남아 무엇이 바뀌었는지 알 수 없고,
    첫 저장 때 폼이 묶음의 칸을 통째로 만들어서 **모든 주문에 늘** 떴다. 칸마다 적으면 처음 적은 줄은
    처음 적은 것을 거르는 규칙이 걷어 낸다.

    Args:
        changes: 모으는 변경 목록(그 자리에 더한다).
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


# 도면에 영향을 주는 변경 경로. 나머지(결제 · 시공일 · 시공 담당자 · 주소 표기 · 플래그 · 관계자)는
# 타임라인에는 남기되 알림으로는 올리지 않는다. 도면을 한 획도 바꾸지 않는 변경이 절반쯤 되어,
# 그런 알림에 수정 요청 알림이 묻혔다.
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
    """이 경로가 바뀌면 도면을 다시 그려야 하는지 본다.

    Args:
        path: ``compute_drawing_relevant_changes`` 가 낸 변경의 ``path``.

    Returns:
        알림으로 올려야 하면 True, 타임라인에만 남기면 False.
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
    """변경 목록에서 도면에 영향을 주는 것만 추린다.

    Args:
        changes: 이력과 알림에 쓰는 변경 목록.

    Returns:
        도면에 영향을 주는 변경들(원래 차례 그대로).
    """
    return [c for c in (changes or []) if is_drawing_impacting_path(c.get("path"))]


def _dict_at(sd: dict, key: str) -> dict:
    """``sd[key]`` 가 dict 면 그대로, 아니면 빈 dict."""
    value = sd.get(key)
    return value if isinstance(value, dict) else {}


def _schedule_reader(kind: str, field: str) -> Callable[[dict], Any]:
    """일정의 ``kind`` 묶음에서 ``field`` 칸을 읽는 함수를 만든다."""
    return lambda sd: _dict_at(_dict_at(sd, "schedule"), kind).get(field)


#: 제품보다 먼저 적는 칸: (경로, 이름표, 읽는 법). 이 차례대로 타임라인에 나온다.
_HEAD_FIELDS: Tuple[Tuple[str, str, Callable[[dict], Any]], ...] = (
    # 대표 말고 다른 담당자만 바뀌어도 알린다.
    ("parties.manager.name", "담당자", lambda sd: order_manager_label(sd) or party_name(sd, "manager")),
    ("parties.customer.name", "고객명", lambda sd: party_name(sd, "customer")),
    ("parties.customer.phone", "연락처", lambda sd: party_phone(sd, "customer")),
    ("parties.orderer.name", "발주사", lambda sd: party_name(sd, "orderer")),
    ("shipment.construction_workers", "시공 담당자", shipment_workers),
    ("site.address", "주소", extract_address_from_structured_data),
    ("schedule.measurement.date", "실측일", _schedule_reader("measurement", "date")),
    ("schedule.measurement.time", "실측시간", _schedule_reader("measurement", "time")),
    ("schedule.construction.date", "시공일", _schedule_reader("construction", "date")),
    ("schedule.construction.time", "시공시간", _schedule_reader("construction", "time")),
)

_NOTE_FIELDS = (
    ("phone_note", "연락처 특이사항"),
    ("address_note", "주소 특이사항"),
    ("measurement_note", "실측 특이사항"),
)

_FLAG_FIELDS = (
    ("urgent", "긴급"),
    ("urgent_reason", "긴급사유"),
    ("factory2", "라홈시스템 계약"),  # noqa: FOMS1 — 저장된 옛 알림과 같은 칸 이름이어야 한다
    ("self_measure", "자가실측"),
    ("special_notes", "특이사항"),
    ("special_note", "특이사항"),
)
#: 플래그 묶음에 있어도 따로 적지 않는 메모 칸.
_UNLISTED_FLAGS = frozenset({"memo", "remark", "notes"})


def _append_note_changes(changes: List[Dict[str, str]], old_sd: dict, new_sd: dict) -> None:
    """비고 묶음을 칸별로 적는다. 적을 칸이 없으면 묶음째 한 줄로 적는다."""
    if notes_object_fingerprint(old_sd) == notes_object_fingerprint(new_sd):
        return
    old_notes, new_notes = _dict_at(old_sd, "notes"), _dict_at(new_sd, "notes")
    rows: List[Dict[str, str]] = []
    for key, label in _NOTE_FIELDS:
        _add_change(rows, f"notes.{key}", label, old_notes.get(key), new_notes.get(key))
    if not rows:
        _add_change(rows, "notes.object", "비고(상세)", old_notes, new_notes)
    changes.extend(rows)


def _append_flag_changes(changes: List[Dict[str, str]], old_sd: dict, new_sd: dict) -> None:
    """플래그를 칸별로 적는다. 이름표가 없는 플래그는 이름 차례로 뒤에 적는다."""
    if flags_fingerprint(old_sd) == flags_fingerprint(new_sd):
        return
    old_flags, new_flags = _dict_at(old_sd, "flags"), _dict_at(new_sd, "flags")
    named = {key for key, _label in _FLAG_FIELDS}
    others = sorted((set(old_flags) | set(new_flags)) - named - _UNLISTED_FLAGS)
    for key, label in (*_FLAG_FIELDS, *((key, f"플래그({key})") for key in others)):
        _add_change(changes, f"flags.{key}", label, old_flags.get(key), new_flags.get(key))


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
    """ERP 주문 폼에서 바뀐 주문 내용을 도면 타임라인과 알림에 쓸 목록으로 만든다.

    도면 작업실에는 ERP에서 바뀐 **주문 내용 전부**가 보여야 한다
    (담당자 · 고객 · 일정 · 제품 · 메모 · 결제 등).
    drawing · quest · ``workflow.stage`` · 전달 이력처럼 프로그램이 운영에 쓰는 JSON 은 뺀다
    (단계가 바뀐 것은 단계 쪽 길로 따로 남긴다).
    """
    old_sd = old_sd if isinstance(old_sd, dict) else {}
    new_sd = new_sd if isinstance(new_sd, dict) else {}
    changes: List[Dict[str, str]] = []

    for path, label, read in _HEAD_FIELDS:
        _add_change(changes, path, label, read(old_sd), read(new_sd))
    _append_item_field_changes(
        changes,
        old_sd,
        new_sd,
        # 도면 시작 전이면 품목을 더한 것도 처음 적은 것이라 도면이 틀어지는 일이 아니다.
        keep_item_add_rows=drawing_work_started(new_sd),
    )
    _add_change(changes, "notes", "주문비고", old_notes, new_notes)
    _append_note_changes(changes, old_sd, new_sd)
    _append_flag_changes(changes, old_sd, new_sd)
    _append_payment_changes(changes, old_sd, new_sd)
    _add_change(changes, "is_regional", "지방주문", old_is_regional, new_is_regional)
    _add_change(changes, "construction_type", "지방시공유형", old_construction_type, new_construction_type)
    return changes
