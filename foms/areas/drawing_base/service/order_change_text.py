"""주문이 바뀌었다는 도면 알림의 규칙."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence

NOTE_MAX_LEN = 200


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
    "factory2": "라홈시스템 계약",  # noqa: FOMS1 — 저장된 옛 알림과 같은 칸 이름이어야 한다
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
#: 나란히 뜬다(운영 전수: 남은 43줄 중 5줄). 값이 **완전히 같을 때만** 한 줄로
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
    (운영 실측: 17줄 중 진짜 수정 2줄).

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
