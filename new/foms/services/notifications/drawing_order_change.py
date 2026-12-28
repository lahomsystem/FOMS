"""ERP Order 변경 → 도면팀 알림·워크벤치 타임라인·목록 배지 SSOT.

실측/CS가 주문 필드를 바꾸면 도면 담당이 모르고 옛 도면을 전달하는 사고를 막는다.
패턴: ``erp_orders_revision`` (history + Notification + fan_out + push + realtime).
"""
from __future__ import annotations

import copy
import datetime as _dt

from foms.services.datetime_kst import now_utc_naive
import json
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from models import Notification, Order
from foms.services.geocode_helpers import extract_address_from_structured_data
from foms.services.orders.erp_policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.erp_policy import get_assignee_ids
from foms.services.notifications.facts import make_facts
from foms.services.orders.manager_names import order_manager_label

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE = "ERP_ORDER_CHANGED"
HISTORY_ACTION = "ERP_ORDER_CHANGED"
DEBOUNCE_SECONDS = 60
NOTE_MAX_LEN = 200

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


def _now_str() -> str:
    """타임라인 at 필드용 naive UTC 시각 문자열(프로젝트 naive=UTC 규약)."""
    return now_utc_naive().strftime("%Y-%m-%d %H:%M:%S")


def _parse_history_at(raw: Any) -> Optional[_dt.datetime]:
    """history.at 파싱. 실패 시 None."""
    text = str(raw or "").strip()
    if not text:
        return None
    cleaned = text.replace("Z", "").split(".")[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(cleaned[:19] if "T" in cleaned or " " in cleaned else cleaned[:10], fmt)
        except ValueError:
            continue
    try:
        return _dt.datetime.fromisoformat(cleaned)
    except ValueError:
        return None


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


def should_alert_drawing_team(order: Order, sd: dict) -> bool:
    """도면팀 알림 게이트. 미충족이면 history/Notification/목록 배지 전부 생략."""
    if _drawing_status(sd) in _ACTIVE_DRAWING_STATUSES:
        return True
    try:
        if get_assignee_ids(order, "DRAWING_DOMAIN"):
            return True
    except Exception:
        logger.warning("get_assignee_ids failed order=%s", getattr(order, "id", None), exc_info=True)
    rank = _STAGE_RANK.get(_stage_code(sd), -1)
    return rank >= _STAGE_RANK["DRAWING"]


def _norm_scalar(value: Any) -> str:
    """비교용 스칼라 정규화(구조체 금지 — 구조는 format_value_for_display)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (dict, list)):
        return format_value_for_display(value)
    return str(value).strip()


def format_spec_rows_display(val: Any) -> str:
    """스펙행 사람 표기. JSON 금지 — ``WxDxH`` (복수 행은 `` / ``)."""
    if val is None or val == "":
        return ""
    raw: Any = val
    if isinstance(val, str):
        s = val.strip()
        if not s or s == "(없음)":
            return "" if s != "(없음)" else "(없음)"
        if s.startswith("["):
            try:
                raw = json.loads(s)
            except (TypeError, ValueError, json.JSONDecodeError):
                return s
        else:
            return s
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        return _norm_scalar_plain(raw)

    lines: List[str] = []
    for row in raw:
        if not isinstance(row, dict):
            piece = _norm_scalar_plain(row)
            if piece:
                lines.append(piece)
            continue
        w = str(row.get("spec_width") or row.get("w") or row.get("width") or "").strip()
        d = str(row.get("spec_depth") or row.get("d") or row.get("depth") or "").strip()
        h = str(row.get("spec_height") or row.get("h") or row.get("height") or "").strip()
        parts = [p for p in (w, d, h) if p]
        if parts:
            lines.append("x".join(parts))
    return " / ".join(lines)


def _norm_scalar_plain(value: Any) -> str:
    """재귀 없는 스칼라 문자열(format_value_for_display 내부용)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    return str(value).strip()


_STRUCT_FIELD_LABELS: Dict[str, str] = {
    "name": "이름",
    "phone": "전화",
    "amount": "금액",
    "raw": "금액",
    "deposit": "계약금",
    "balance": "잔금",
    "total": "합계",
    "method": "결제방법",
    "status": "상태",
    "memo": "메모",
    "note": "비고",
    "text": "내용",
    "special": "특이",
    "remark": "비고",
    "phone_note": "연락처 특이사항",
    "address_note": "주소 특이사항",
    "measurement_note": "실측 특이사항",
    "construction_note": "시공 특이사항",
    "urgent": "긴급",
    "urgent_reason": "긴급사유",
    "factory2": "라홈시스템 계약",
    "self_measure": "자가실측",
    "special_notes": "특이사항",
    "special_note": "특이사항",
}


def format_value_for_display(val: Any) -> str:
    """변경 이력 from/to 표기 SSOT. JSON·dict/list repr 절대 금지."""
    if val is None:
        return ""
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        s = val.strip()
        if not s or s == "(없음)":
            return s
        if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
            try:
                parsed = json.loads(s)
            except (TypeError, ValueError, json.JSONDecodeError):
                return s
            formatted = format_value_for_display(parsed)
            return formatted if formatted else "(구조 변경)"
        return s
    if isinstance(val, list):
        if not val:
            return ""
        # 스펙행 형태면 WxDxH
        if any(
            isinstance(x, dict)
            and any(k in x for k in ("spec_width", "spec_depth", "spec_height", "w", "d", "h", "width", "depth", "height"))
            for x in val
        ):
            spec = format_spec_rows_display(val)
            if spec:
                return spec
        parts = [format_value_for_display(x) for x in val]
        return ", ".join(p for p in parts if p)
    if isinstance(val, dict):
        if not val:
            return ""
        # 단일 치수 dict
        if any(k in val for k in ("spec_width", "spec_depth", "spec_height", "w", "d", "h", "width", "depth", "height")):
            spec = format_spec_rows_display([val])
            if spec:
                return spec
        parts: List[str] = []
        for key, nested in val.items():
            nested_s = format_value_for_display(nested)
            if not nested_s:
                continue
            label = (
                _ITEM_FIELD_LABELS.get(key)
                or _STRUCT_FIELD_LABELS.get(key)
                or str(key)
            )
            parts.append(f"{label} {nested_s}")
        return ", ".join(parts)
    return _norm_scalar_plain(val)


def humanize_change_display_value(label: Any, path: Any, value: Any) -> str:
    """변경 from/to 표시값 — 모든 경로에서 JSON 금지."""
    if value is None:
        return "(없음)"
    text = str(value)
    if not text.strip():
        return "(없음)" if not text else text
    if text == "(없음)":
        return text
    formatted = format_value_for_display(text)
    # format 후에도 JSON 잔존 시 안전 폴백
    stripped = (formatted or "").lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        return "(구조 변경)"
    return formatted if formatted else text


# ERP 폼 미입력 표시값 — 저장 시 placeholder 가 채워지는 자리.
# '(없음)'·'상담' 에서 첫 값이 들어온 줄은 "수정"이 아니라 최초 입력이라 도면팀이 볼 이유가 없다.
_UNSET_DISPLAY_TOKENS = frozenset({"", "-", "--", "(없음)", "없음", "미정", "상담"})
# items.<n> (필드 접미 없음) = 항목 추가/삭제 줄. 품목 수 변화는 최초 입력이어도 도면팀에 남긴다.
_ITEM_ROOT_PATH_RE = re.compile(r"^items\.\d+$")


#: 같은 치수를 여러 칸에 나눠 담는 키들. ERP 폼이 스펙 문자열을 ``spec`` 과 ``width`` 양쪽에
#: 넣어서 ``항목1 스펙 2400 → 2450*700*2400`` 과 ``항목1 W(가로) 2400 → 2450*700*2400`` 이
#: 나란히 뜬다(2026-08-21 운영 전수: 남은 43줄 중 5줄). 값이 **완전히 같을 때만** 한 줄로
#: 접는다 — 가로만 바뀐 저장(``스펙 …x570x2300`` / ``W 4450``)은 둘 다 봐야 한다.
_DIMENSION_KEYS = (
    "spec", "spec_rows", "spec_width", "spec_depth", "spec_height",
    "width", "depth", "height", "w", "d", "h",
)
_DIMENSION_PATH_RE = re.compile(r"^items\.\d+\.(" + "|".join(_DIMENSION_KEYS) + r")$")


def _dimension_item_key(path: str) -> Optional[str]:
    """치수 계열 경로면 ``items.<idx>`` 를, 아니면 ``None`` 을 낸다(중복 판정 단위)."""
    if not _DIMENSION_PATH_RE.match(path or ""):
        return None
    return path.rsplit(".", 1)[0]


def dedupe_dimension_rows(rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    """같은 품목에서 치수 계열 줄이 **완전히 같은 값**을 말하면 한 줄만 남긴다.

    ``spec`` 이 먼저 오도록 정렬된 목록을 전제한다(살아남는 줄 = ``항목N 스펙``).
    값이 다르면 둘 다 남긴다 — 가로만 바뀐 변경을 감추면 안 된다.

    Args:
        rows: 변경 줄 목록.

    Returns:
        중복이 걷힌 새 목록.
    """
    seen: set = set()
    deduped: List[Dict[str, str]] = []
    for row in rows:
        item_key = _dimension_item_key(str(row.get("path") or ""))
        if item_key is not None:
            fingerprint = (item_key, row.get("from"), row.get("to"))
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
        deduped.append(row)
    return deduped


def drawing_work_started(sd: dict, *, before_index: Optional[int] = None) -> bool:
    """도면 작업이 실제로 시작됐는지 판정한다.

    단계(`workflow.stage`)만 보면 실측 승인 직후의 마무리 저장까지 "도면 이후 변경"이 된다
    (2026-08-20 운영 실측, 주문 4637: 실측 최종 승인 3분 15초 뒤 저장 — 도면 전달 이력 0건).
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


def is_unset_display_value(value: Any) -> bool:
    """표시값이 "값 없음"(빈칸·(없음)·폼 placeholder '상담' 등)인지 판정한다.

    Args:
        value: 사람 표기로 옮긴 뒤의 from/to 값.

    Returns:
        미입력과 같은 뜻이면 ``True``.
    """
    return str(value or "").strip() in _UNSET_DISPLAY_TOKENS


def is_first_fill_change(path: Any, from_value: Any) -> bool:
    """"최초 입력" 줄(빈값·placeholder → 첫 값)인지 판정한다.

    도면팀 피드는 *최초 입력 이후 바뀐 값*만 보여야 한다. 접수 직후 저장 한 번이면
    빈칸·'상담' 이 실제 값으로 전부 채워져 진짜 수정 한 줄이 소음 열몇 줄에 묻힌다
    (2026-08-20 운영 실측: 17줄 중 진짜 수정 2줄).

    Args:
        path: 변경 경로(``items.2`` 같은 항목 추가/삭제 줄은 제외 대상이 아니다).
        from_value: 사람 표기 이전값.

    Returns:
        최초 입력이라 숨겨야 하면 ``True``.
    """
    if _ITEM_ROOT_PATH_RE.match(str(path or "").strip()):
        return False
    return is_unset_display_value(from_value)


def humanize_order_change_changes(
    changes: Optional[Sequence[Any]],
    *,
    keep_item_add_rows: bool = True,
) -> List[Dict[str, str]]:
    """history.changes 표시용 복사본(원본 JSON from/to 를 사람 표기로).

    Args:
        changes: history.changes 원본.
        keep_item_add_rows: ``False`` 면 ``항목N 추가``(빈값→첫 품목) 줄도 최초 입력으로 보고
            걷어낸다. 도면 착수 **전** 저장에 쓴다 — 그 시점 품목 추가는 접수 내용을 채운
            것이지 도면을 틀어지게 한 변경이 아니다. 품목 **삭제**는 from 에 값이 있어
            이 옵션과 무관하게 남는다.
    """
    out: List[Dict[str, str]] = []
    for raw in changes or []:
        if not isinstance(raw, dict):
            continue
        row = {
            "path": str(raw.get("path") or ""),
            "label": str(raw.get("label") or ""),
            "from": humanize_change_display_value(
                raw.get("label"), raw.get("path"), raw.get("from")
            ),
            "to": humanize_change_display_value(
                raw.get("label"), raw.get("path"), raw.get("to")
            ),
        }
        # 읽기 시점 교정 — 이미 쌓인 과거 이력의 최초 입력 줄도 함께 걷어낸다.
        if is_first_fill_change(row["path"], row["from"]):
            continue
        if (
            not keep_item_add_rows
            and _ITEM_ROOT_PATH_RE.match(row["path"])
            and is_unset_display_value(row["from"])
        ):
            continue  # 도면 착수 전 품목 추가 = 접수 내용 채우기
        # 구(舊) 결제 자리표시 줄(`결제/금액 이전→변경됨`)은 정보가 0이다 — 과거 이력에서도 뺀다.
        if row["path"] == "payment" and row["to"] == "변경됨":
            continue
        out.append(row)
    # 같은 치수를 여러 칸에 담아 생긴 중복은 과거 이력에서도 한 줄로 접는다.
    return dedupe_dimension_rows(out)


# forward ref: _ITEM_FIELD_LABELS used above — defined immediately below
_ITEM_FIELD_LABELS: Dict[str, str] = {
    "product_name": "제품명",
    "width": "W(가로)",
    "w": "W(가로)",
    "spec_width": "W(가로)",
    "depth": "D(깊이)",
    "d": "D(깊이)",
    "spec_depth": "D(깊이)",
    "height": "H(높이)",
    "h": "H(높이)",
    "spec_height": "H(높이)",
    "color": "색상",
    "interior": "내부재",
    "internal": "내부재",
    "option": "옵션",
    "options": "옵션",
    "handle": "손잡이",
    "material": "자재",
    "spec": "스펙",
    "note": "항목비고",
    "memo": "항목비고",
    "spec_rows": "스펙행",
}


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


def _party_name(sd: dict, *keys: str) -> str:
    """parties 중첩에서 name 추출. keys 예: ('manager',) 또는 ('customer',)."""
    parties = (sd or {}).get("parties") if isinstance((sd or {}).get("parties"), dict) else {}
    cur: Any = parties
    for key in keys:
        if not isinstance(cur, dict):
            return ""
        cur = cur.get(key)
    if isinstance(cur, dict):
        return _norm_scalar(cur.get("name") or cur.get("phone") or "")
    return _norm_scalar(cur)


def _party_phone(sd: dict, key: str) -> str:
    """parties.<key>.phone."""
    parties = (sd or {}).get("parties") if isinstance((sd or {}).get("parties"), dict) else {}
    node = parties.get(key) if isinstance(parties.get(key), dict) else {}
    return _norm_scalar(node.get("phone"))


def _shipment_workers(sd: dict) -> str:
    """시공 담당자 (shipment.construction_workers 또는 parties)."""
    shipment = (sd or {}).get("shipment") if isinstance((sd or {}).get("shipment"), dict) else {}
    val = shipment.get("construction_workers")
    if isinstance(val, list):
        return ", ".join(_norm_scalar(x) for x in val if _norm_scalar(x))
    if val is not None and _norm_scalar(val):
        return _norm_scalar(val)
    return _party_name(sd, "construction") or _party_name(sd, "construction_workers")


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
    (2026-08-21 운영 실측). 필드별로 적으면 최초 입력 줄은 first-fill 필터가 걷어낸다.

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


def _flags_fingerprint(sd: dict) -> str:
    """flags 전체(특이사항 텍스트 포함) 비교용."""
    flags = (sd or {}).get("flags")
    if not isinstance(flags, dict):
        return ""
    return json.dumps(flags, ensure_ascii=False, sort_keys=True, default=str)


def _notes_object_fingerprint(sd: dict) -> str:
    """notes 객체(연락처/주소/실측 비고) 비교용."""
    notes = (sd or {}).get("notes")
    if isinstance(notes, dict):
        return json.dumps(notes, ensure_ascii=False, sort_keys=True, default=str)
    return _norm_scalar(notes)


# 도면에 영향을 주는 변경 경로. 나머지(결제·시공일·시공담당자·주소표기·플래그·당사자)는
# 타임라인에는 남기되 알림으로는 올리지 않는다 — 2026-09-11 실측에서 90일 변경 61건 중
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
            ("factory2", "라홈시스템 계약"),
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


def _change_parts(
    changes: Sequence[Dict[str, str]],
    *,
    keep_item_add_rows: bool = True,
) -> List[str]:
    """변경 항목별 ``라벨 before→after`` 조각 목록 (요약·전문 공용 조립 SSOT).

    Args:
        changes: history.changes 원본(또는 이미 humanize 된 사본).

    Returns:
        절단·조인 전 조각 문자열 리스트.
    """
    parts: List[str] = []
    for ch in humanize_order_change_changes(changes, keep_item_add_rows=keep_item_add_rows):
        label = ch.get("label") or ch.get("path") or "항목"
        from_v = ch.get("from") or "(없음)"
        to_v = ch.get("to") or "(없음)"
        parts.append(f"{label} {from_v}→{to_v}")
    return parts


def join_changes_text(
    changes: Sequence[Dict[str, str]],
    *,
    keep_item_add_rows: bool = True,
) -> str:
    """절단 없는 변경 전문 (목록 tooltip 등). summarize_changes 와 동일 포맷.

    Args:
        changes: history.changes 원본.

    Returns:
        ``라벨 before→after`` 를 ``  ·  `` 로 이은 전체 문자열 (비면 빈 문자열).
    """
    return " · ".join(_change_parts(changes, keep_item_add_rows=keep_item_add_rows))


def summarize_changes(
    changes: Sequence[Dict[str, str]],
    *,
    max_len: int = NOTE_MAX_LEN,
    keep_item_add_rows: bool = True,
) -> str:
    """타임라인/알림용 한글 요약 (항상 before→after, JSON 금지)."""
    if not changes:
        return ""
    parts = _change_parts(changes, keep_item_add_rows=keep_item_add_rows)
    text = " · ".join(parts)
    if len(text) <= max_len:
        return text
    keep = text[: max_len - 12].rstrip(" ·")
    extra = max(0, len(parts) - 1)
    return f"{keep}… 외 {extra}건" if extra else f"{keep}…"


_TITLE_HEAD = "주문 내용 변경"
#: 변경 경로의 끝 칸 → 폰 글에 적을 낱말(``facts.ALLOWED_FIELD_WORDS`` 안에서만). 여기 없는 칸(자재 · 내부재 · 메모 …)은 뺀다.
_FIELD_WORD_BY_KEY = {
    "width": "치수", "depth": "치수", "height": "치수", "w": "치수", "d": "치수", "h": "치수",
    "spec": "치수", "spec_rows": "치수", "spec_width": "치수", "spec_depth": "치수", "spec_height": "치수",
    "color": "색상",
    "product_name": "품목",
    "option": "옵션", "options": "옵션", "handle": "옵션",
}
_FIELD_WORD_ORDER = ("치수", "색상", "품목", "옵션", "시공일")


def _alert_title(sd: dict) -> str:
    """종 목록 제목 ``주문 내용 변경 — 고객이름``(고객 이름이 없으면 앞머리만)."""
    name = _party_name(sd, "customer")
    return f"{_TITLE_HEAD} — {name}" if name else _TITLE_HEAD


def _changed_field_words(changes: Sequence[Dict[str, str]]) -> List[str]:
    """변경 줄에서 허용 낱말(치수 · 색상 · 품목 · 옵션 · 시공일)만 뽑는다. 매핑 안 되는 줄은 뺀다."""
    found = set()
    for ch in changes or []:
        path = str(ch.get("path") or "") if isinstance(ch, dict) else ""
        if path == "schedule.construction.date":
            found.add("시공일")
        elif path == "spec_rows":
            found.add("치수")
        elif _ITEM_ROOT_PATH_RE.match(path):
            found.add("품목")  # 항목 추가 · 삭제
        else:
            word = _FIELD_WORD_BY_KEY.get(path.rsplit(".", 1)[-1]) if path.startswith("items.") else None
            if word:
                found.add(word)
    return [w for w in _FIELD_WORD_ORDER if w in found]


def _alert_facts(changes: Sequence[Dict[str, str]]) -> Optional[dict]:
    """알림 사실 칸(``order_content_changed`` + ``fields``). 못 적어도 알림은 만든다(None)."""
    try:
        return make_facts("order_content_changed", fields=_changed_field_words(changes) or None)
    except ValueError:
        logger.warning("order change facts failed", exc_info=True)
        return None


def is_order_change_pending(sd: dict) -> bool:
    """목록/상세 배지용 pending 플래그."""
    drawing = (sd or {}).get("drawing") if isinstance((sd or {}).get("drawing"), dict) else {}
    if bool(drawing.get("order_change_pending")):
        return True
    history = list((sd or {}).get("drawing_transfer_history") or [])
    for entry in reversed(history):
        if not isinstance(entry, dict):
            continue
        if entry.get("action") != HISTORY_ACTION:
            continue
        if bool(entry.get("acked")):
            # 확인은 미확인 항목을 한꺼번에 닫는다(ack_drawing_order_change) — 여기서 끝.
            return False
        changes = entry.get("changes")
        if not isinstance(changes, list) or not changes:
            # changes 를 안 담던 옛 항목은 판정 근거가 없다 — 종전대로 pending.
            return True
        if drawing_impacting_changes(changes):
            return True
        # 도면과 무관한 변경(결제·시공일 등)은 배지 근거가 아니다 — 앞 항목을 더 본다.
    return False


def _set_pending_flag(sd: dict, pending: bool) -> None:
    """structured_data.drawing.order_change_pending 설정."""
    drawing = sd.get("drawing")
    if not isinstance(drawing, dict):
        drawing = {}
        sd["drawing"] = drawing
    drawing["order_change_pending"] = bool(pending)


def _merge_change_lists(
    existing: Sequence[Dict[str, str]],
    incoming: Sequence[Dict[str, str]],
) -> List[Dict[str, str]]:
    """path 기준 최신 to로 merge (from은 최초 유지)."""
    by_path: Dict[str, Dict[str, str]] = {}
    for ch in list(existing) + list(incoming):
        if not isinstance(ch, dict):
            continue
        path = str(ch.get("path") or "")
        if not path:
            continue
        prev = by_path.get(path)
        if prev is None:
            by_path[path] = dict(ch)
        else:
            by_path[path] = {
                **prev,
                "to": ch.get("to"),
                "label": ch.get("label") or prev.get("label"),
            }
    return list(by_path.values())


def _find_mergeable_history(
    history: List[Any],
    *,
    actor_user_id: Optional[int],
    now: _dt.datetime,
) -> Optional[int]:
    """60초 debounce merge 대상 history 인덱스. 없으면 None."""
    if not history:
        return None
    idx = len(history) - 1
    last = history[idx]
    if not isinstance(last, dict) or last.get("action") != HISTORY_ACTION:
        return None
    if actor_user_id is not None and last.get("by_user_id") != actor_user_id:
        return None
    last_at = _parse_history_at(last.get("at"))
    if not last_at:
        return None
    if (now - last_at).total_seconds() > DEBOUNCE_SECONDS:
        return None
    return idx


def _find_mergeable_notification(
    db: Session,
    order_id: int,
    *,
    actor_user_id: Optional[int],
    now: _dt.datetime,
) -> Optional[Notification]:
    """동일 order·actor·60초 내 최근 ERP_ORDER_CHANGED 알림."""
    q = (
        db.query(Notification)
        .filter(
            Notification.order_id == order_id,
            Notification.notification_type == NOTIFICATION_TYPE,
        )
        .order_by(Notification.id.desc())
    )
    prev = q.first()
    if prev is None:
        return None
    if actor_user_id is not None and prev.created_by_user_id != actor_user_id:
        return None
    created = prev.created_at
    if created is None:
        return None
    if (now - created).total_seconds() > DEBOUNCE_SECONDS:
        return None
    return prev


def apply_drawing_order_change_alert(
    db: Session,
    order: Order,
    old_sd: dict,
    new_sd: dict,
    *,
    actor_user_id: Optional[int],
    actor_name: str,
    old_notes: Any = None,
    new_notes: Any = None,
    old_is_regional: Any = None,
    new_is_regional: Any = None,
    old_construction_type: Any = None,
    new_construction_type: Any = None,
) -> Tuple[Optional[Notification], bool]:
    """diff·게이트 후 history/pending/Notification 반영.

    ``new_sd`` 를 in-place 수정한다. 호출자가 commit 후
    ``finalize_drawing_order_change_alert`` 를 호출해야 한다.

    Returns:
        (notification_or_None, created_new_bool)
        created_new_bool=False 이면 debounce merge(푸시 재발송 생략 권장).
    """
    if not isinstance(new_sd, dict):
        return None, False

    changes = compute_drawing_relevant_changes(
        old_sd,
        new_sd,
        old_notes=old_notes,
        new_notes=new_notes,
        old_is_regional=old_is_regional,
        new_is_regional=new_is_regional,
        old_construction_type=old_construction_type,
        new_construction_type=new_construction_type,
    )
    if not changes:
        return None, False
    if not should_alert_drawing_team(order, new_sd):
        return None, False

    now = now_utc_naive()
    impacting = drawing_impacting_changes(changes)
    note = summarize_changes(changes)
    # Form PUT may send a stale drawing_transfer_history snapshot — always base on DB old_sd.
    history = list(copy.deepcopy((old_sd or {}).get("drawing_transfer_history") or []))
    merge_idx = _find_mergeable_history(history, actor_user_id=actor_user_id, now=now)

    if merge_idx is not None:
        entry = dict(history[merge_idx])
        merged = _merge_change_lists(entry.get("changes") or [], changes)
        entry["changes"] = merged
        entry["changed_fields"] = [c.get("path") for c in merged if c.get("path")]
        entry["note"] = summarize_changes(merged)
        entry["at"] = _now_str()
        entry["acked"] = False
        entry["by_user_id"] = actor_user_id
        entry["by_user_name"] = actor_name
        history[merge_idx] = entry
        new_sd["drawing_transfer_history"] = history
        # 누적분 기준으로 판정한다 — 앞선 변경에 도면 항목이 있었으면 배지·알림을 유지한다.
        merged_impacting = drawing_impacting_changes(merged)
        if merged_impacting:
            _set_pending_flag(new_sd, True)
        else:
            # 비영향 변경은 기존 배지를 끄지도 켜지도 않는다(앞선 미확인 도면 변경 보호).
            return None, False

        notif = _find_mergeable_notification(
            db, int(order.id), actor_user_id=actor_user_id, now=now
        )
        if notif is not None:
            notif.title = _alert_title(new_sd)
            notif.message = f"주문 #{order.id} — {entry['note']} (변경: {actor_name})"
            notif.facts = _alert_facts(merged)
            return notif, False
        # history만 merge되고 알림 row가 없으면 새로 생성
        note = entry["note"]

    else:
        entry = {
            "action": HISTORY_ACTION,
            "by_user_id": actor_user_id,
            "by_user_name": actor_name,
            "at": _now_str(),
            "note": note,
            "changed_fields": [c.get("path") for c in changes if c.get("path")],
            "changes": list(changes),
            "acked": False,
        }
        history.append(entry)
        new_sd["drawing_transfer_history"] = history
        if impacting:
            _set_pending_flag(new_sd, True)
        else:
            # 도면과 무관한 변경 — 작업실 타임라인에만 남기고 알림·배지는 만들지 않는다.
            # 기존 플래그는 건드리지 않는다(앞선 미확인 도면 변경이 지워지면 안 된다).
            return None, False

    notif = Notification(
        order_id=int(order.id),
        notification_type=NOTIFICATION_TYPE,
        target_team="DRAWING",
        title=_alert_title(new_sd),
        facts=_alert_facts(entry.get("changes") or changes),
        message=f"주문 #{order.id} — {note} (변경: {actor_name})",
        created_by_user_id=actor_user_id,
        created_by_name=actor_name,
    )
    db.add(notif)
    db.flush()
    from foms.services.notifications.recipients import fan_out_new_notification

    fan_out_new_notification(db, notif, actor_user_id=actor_user_id)
    return notif, True


def finalize_drawing_order_change_alert(
    db: Session,
    notification: Optional[Notification],
    *,
    created_new: bool,
) -> None:
    """commit 이후 push enqueue + realtime emit.

    debounce merge(created_new=False)는 OS push만 생략하고, 배지 invalidate +
    realtime은 유지해 인박스가 즉시 갱신되게 한다.
    """
    if notification is None:
        return
    from foms.api.notifications import (
        invalidate_badge_cache_for_user_ids,
        resolve_notification_recipient_user_ids,
    )
    from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users

    if created_new:
        from foms.services.notifications.push_sender import enqueue_push_for_notification

        enqueue_push_for_notification(notification.id, db=db)

    recipient_user_ids = resolve_notification_recipient_user_ids(
        db,
        target_team="DRAWING",
        target_manager_name=None,
        include_admin=True,
    )
    invalidate_badge_cache_for_user_ids(recipient_user_ids)
    emit_erp_notification_to_users(
        recipient_user_ids,
        {
            "notification_id": notification.id,
            "order_id": notification.order_id,
            "notification_type": NOTIFICATION_TYPE,
            "title": notification.title,
            "message": notification.message,
        },
    )


def order_change_ack_needed(sd: object) -> bool:
    """확인(ack)하면 바뀌는 것이 있는가 — pending 플래그가 켜졌거나 미확인 변경 이력이 있다.

    라우트가 행 잠금 뒤 이것으로 먼저 가려, 바꿀 것이 없으면 버전을 올리지 않는다.
    :func:`ack_drawing_order_change` 의 쓰기 조건과 같다.
    """
    if not isinstance(sd, dict):
        return False
    if is_order_change_pending(sd):
        return True
    return any(
        isinstance(entry, dict)
        and entry.get("action") == HISTORY_ACTION
        and not bool(entry.get("acked"))
        for entry in (sd.get("drawing_transfer_history") or [])
    )


def ack_drawing_order_change(
    db: Session,
    order: Order,
    *,
    actor_user_id: Optional[int] = None,
    actor_name: str = "",
) -> bool:
    """목록/상세 '확인' — pending 해제 + history acked.

    Returns:
        True if structured_data mutated.
    """
    sd_raw = order.structured_data
    if not isinstance(sd_raw, dict):
        return False
    sd = copy.deepcopy(sd_raw)
    history = list(sd.get("drawing_transfer_history") or [])
    changed = False
    for idx, entry in enumerate(history):
        if not isinstance(entry, dict):
            continue
        if entry.get("action") != HISTORY_ACTION:
            continue
        if bool(entry.get("acked")):
            continue
        updated = dict(entry)
        updated["acked"] = True
        updated["acked_at"] = _now_str()
        if actor_user_id is not None:
            updated["acked_by_user_id"] = actor_user_id
        if actor_name:
            updated["acked_by_name"] = actor_name
        history[idx] = updated
        changed = True
    if is_order_change_pending(sd) or changed:
        sd["drawing_transfer_history"] = history
        _set_pending_flag(sd, False)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        return True
    return False
