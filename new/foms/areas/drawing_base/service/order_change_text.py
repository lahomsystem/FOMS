"""주문이 바뀌었다는 도면 알림의 규칙."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence

NOTE_MAX_LEN = 200


def norm_scalar(value: Any) -> str:
    """견주기 좋게 값 하나를 글자로 맞춘다(dict · list 는 ``format_value_for_display`` 가 맡는다)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (dict, list)):
        return format_value_for_display(value)
    return str(value).strip()


def _spec_row_text(row: Any) -> str:
    """스펙행 하나를 ``WxDxH`` 로 적는다. 비어 있는 치수는 건너뛴다."""
    if not isinstance(row, dict):
        return norm_scalar_plain(row)
    sizes = (
        row.get("spec_width") or row.get("w") or row.get("width"),
        row.get("spec_depth") or row.get("d") or row.get("depth"),
        row.get("spec_height") or row.get("h") or row.get("height"),
    )
    return "x".join(text for text in (str(size or "").strip() for size in sizes) if text)


def format_spec_rows_display(val: Any) -> str:
    """스펙행 사람 표기. JSON 금지 — ``WxDxH`` (복수 행은 `` / ``)."""
    raw: Any = val
    if isinstance(val, str):
        text = val.strip()
        if not text.startswith("["):
            return text
        try:
            raw = json.loads(text)
        except (TypeError, ValueError, json.JSONDecodeError):
            return text
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        return norm_scalar_plain(raw)
    return " / ".join(text for text in map(_spec_row_text, raw) if text)


def norm_scalar_plain(value: Any) -> str:
    """값 하나를 글자로 바꾼다. 속으로 더 파고들지 않는다(``format_value_for_display`` 안에서 쓴다)."""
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


_SIZE_KEYS = ("spec_width", "spec_depth", "spec_height", "w", "d", "h", "width", "depth", "height")


def _has_size(value: Any) -> bool:
    """치수 칸이 하나라도 있는 dict 인가."""
    return isinstance(value, dict) and any(key in value for key in _SIZE_KEYS)


def _display_text(text: str) -> str:
    """글자 값 표기. JSON 을 글자로 담은 값은 풀어서 적는다."""
    if text[:1] + text[-1:] not in ("{}", "[]"):
        return text
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError, json.JSONDecodeError):
        return text
    return format_value_for_display(parsed) or "(구조 변경)"


def _display_dict(value: Dict[Any, Any]) -> str:
    """dict 를 ``이름표 값`` 의 나열로 적는다. 빈 값은 뺀다."""
    parts: List[str] = []
    for key, nested in value.items():
        text = format_value_for_display(nested)
        if text:
            label = ITEM_FIELD_LABELS.get(key) or _STRUCT_FIELD_LABELS.get(key) or str(key)
            parts.append(f"{label} {text}")
    return ", ".join(parts)


def format_value_for_display(val: Any) -> str:
    """변경 전후 값을 어떻게 적을지 정하는 한 곳. JSON 이나 dict · list 를 그대로 보여 주지 않는다."""
    if isinstance(val, str):
        return _display_text(val.strip())
    if isinstance(val, list):
        # 스펙행 형태면 WxDxH
        spec = format_spec_rows_display(val) if any(map(_has_size, val)) else ""
        return spec or ", ".join(text for text in map(format_value_for_display, val) if text)
    if isinstance(val, dict):
        # 단일 치수 dict
        spec = format_spec_rows_display([val]) if _has_size(val) else ""
        return spec or _display_dict(val)
    return norm_scalar_plain(val)


def humanize_change_display_value(label: Any, path: Any, value: Any) -> str:
    """변경 전후에 보여 줄 값을 만든다. 어느 길로 오든 JSON 은 보이지 않는다."""
    if value is None:
        return "(없음)"
    text = str(value)
    if not text.strip():
        return "(없음)" if not text else text
    if text == "(없음)":
        return text
    formatted = format_value_for_display(text)
    # 바꾼 뒤에도 JSON 꼴이 남으면 대신 보여 줄 안전한 말을 쓴다.
    stripped = (formatted or "").lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        return "(구조 변경)"
    return formatted if formatted else text


# ERP 폼에서 아직 안 적은 칸에 저장 때 채워 넣는 값이다.
# '(없음)' · '상담' 에서 첫 값이 들어온 줄은 "수정"이 아니라 처음 적은 것이라 도면팀이 볼 까닭이 없다.
_UNSET_DISPLAY_TOKENS = frozenset({"", "-", "--", "(없음)", "없음", "미정", "상담"})

# items.<n> (뒤에 칸 이름이 없음) = 품목을 더하거나 뺀 줄. 품목 수가 바뀌면 처음 적은 것이어도 도면팀에 남긴다.
ITEM_ROOT_PATH_RE = re.compile(r"^items\.\d+$")

#: 같은 치수를 여러 칸에 나눠 담는 칸 이름들. ERP 폼이 스펙 글을 ``spec`` 과 ``width`` 양쪽에
#: 넣어서 ``항목1 스펙 2400 → 2450*700*2400`` 과 ``항목1 W(가로) 2400 → 2450*700*2400`` 이
#: 나란히 뜬다. 값이 **완전히 같을 때만** 한 줄로
#: 접는다. 가로만 바뀐 저장(``스펙 …x570x2300`` / ``W 4450``)은 둘 다 봐야 한다.
_DIMENSION_KEYS = (
    "spec", "spec_rows", "spec_width", "spec_depth", "spec_height",
    "width", "depth", "height", "w", "d", "h",
)
_DIMENSION_PATH_RE = re.compile(r"^items\.\d+\.(" + "|".join(_DIMENSION_KEYS) + r")$")


def _dimension_item_key(path: str) -> Optional[str]:
    """치수에 딸린 경로면 ``items.<idx>`` 를, 아니면 ``None`` 을 돌려준다(겹침을 보는 묶음)."""
    if not _DIMENSION_PATH_RE.match(path or ""):
        return None
    return path.rsplit(".", 1)[0]


def dedupe_dimension_rows(rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    """같은 품목의 치수 줄들이 **완전히 같은 값**이면 한 줄만 남긴다.

    ``spec`` 이 먼저 오게 늘어선 목록이라고 본다(남는 줄은 ``항목N 스펙``).
    값이 다르면 둘 다 남긴다. 가로만 바뀐 것을 감추면 안 된다.

    Args:
        rows: 변경 줄 목록.

    Returns:
        겹친 줄을 걷어 낸 새 목록.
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
    """보여 줄 값이 "값 없음"(빈칸 · (없음) · 폼이 채우는 '상담' 등)인지 가린다.

    Args:
        value: 사람이 읽는 꼴로 바꾼 전이나 후의 값.

    Returns:
        안 적은 것과 같은 뜻이면 ``True``.
    """
    return str(value or "").strip() in _UNSET_DISPLAY_TOKENS


def is_first_fill_change(path: Any, from_value: Any) -> bool:
    """처음 적은 줄(빈값 · '상담' 같은 자리 채움에서 첫 값)인지 가린다.

    도면팀 목록에는 *처음 적은 뒤에 바뀐 값*만 보여야 한다. 접수하고 바로 한 번 저장하면
    빈칸 · '상담' 이 모두 실제 값으로 채워져, 진짜 고친 한 줄이 쓸데없는 열몇 줄에 묻힌다.

    Args:
        path: 변경 경로(``items.2`` 같은 품목을 더하거나 뺀 줄은 여기서 숨기지 않는다).
        from_value: 사람이 읽는 꼴의 이전 값.

    Returns:
        처음 적은 것이라 숨겨야 하면 ``True``.
    """
    if ITEM_ROOT_PATH_RE.match(str(path or "").strip()):
        return False
    return is_unset_display_value(from_value)


def humanize_order_change_changes(
    changes: Optional[Sequence[Any]],
    *,
    keep_item_add_rows: bool = True,
) -> List[Dict[str, str]]:
    """``history.changes`` 를 화면에 보여 줄 사본으로 만든다(전후의 JSON 을 사람이 읽는 꼴로 바꾼다).

    Args:
        changes: ``history.changes`` 원본.
        keep_item_add_rows: ``False`` 면 ``항목N 추가``(빈값에서 첫 품목) 줄도 처음 적은 것으로 보고
            걷어 낸다. 도면을 시작하기 **전** 저장에 쓴다. 그때 품목을 더하는 것은 접수 내용을 채우는
            것이지 도면을 틀어지게 하는 변경이 아니다. 품목을 **뺀** 줄은 이전 값이 있으므로
            이 선택과 상관없이 남는다.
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
        # 읽을 때 바로잡는다. 이미 쌓인 옛 이력의 처음 적은 줄도 함께 걷어 낸다.
        if is_first_fill_change(row["path"], row["from"]):
            continue
        if (
            not keep_item_add_rows
            and ITEM_ROOT_PATH_RE.match(row["path"])
            and is_unset_display_value(row["from"])
        ):
            continue  # 도면 시작 전에 품목을 더한 것은 접수 내용을 채운 것이다
        # 옛 결제 자리 채움 줄(`결제/금액 이전→변경됨`)은 알려 주는 것이 없으므로 옛 이력에서도 뺀다.
        if row["path"] == "payment" and row["to"] == "변경됨":
            continue
        out.append(row)
    # 같은 치수를 여러 칸에 담아 생긴 겹친 줄은 옛 이력에서도 한 줄로 접는다.
    return dedupe_dimension_rows(out)


# ITEM_FIELD_LABELS 는 위에서 먼저 쓰지만 바로 아래에서 정한다
ITEM_FIELD_LABELS: Dict[str, str] = {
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


def party_name(sd: dict, *keys: str) -> str:
    """``parties`` 안에서 이름을 꺼낸다. ``keys`` 예: ``('manager',)`` 나 ``('customer',)``."""
    parties = (sd or {}).get("parties") if isinstance((sd or {}).get("parties"), dict) else {}
    cur: Any = parties
    for key in keys:
        if not isinstance(cur, dict):
            return ""
        cur = cur.get(key)
    if isinstance(cur, dict):
        return norm_scalar(cur.get("name") or cur.get("phone") or "")
    return norm_scalar(cur)


def party_phone(sd: dict, key: str) -> str:
    """``parties.<key>.phone`` 을 꺼낸다."""
    parties = (sd or {}).get("parties") if isinstance((sd or {}).get("parties"), dict) else {}
    node = parties.get(key) if isinstance(parties.get(key), dict) else {}
    return norm_scalar(node.get("phone"))


def shipment_workers(sd: dict) -> str:
    """시공 담당자(``shipment.construction_workers`` 나 ``parties``)를 꺼낸다."""
    shipment = (sd or {}).get("shipment") if isinstance((sd or {}).get("shipment"), dict) else {}
    val = shipment.get("construction_workers")
    if isinstance(val, list):
        return ", ".join(norm_scalar(x) for x in val if norm_scalar(x))
    if val is not None and norm_scalar(val):
        return norm_scalar(val)
    return party_name(sd, "construction") or party_name(sd, "construction_workers")


def flags_fingerprint(sd: dict) -> str:
    """``flags`` 전체(특이사항 글 포함)를 견주기 위한 값."""
    flags = (sd or {}).get("flags")
    if not isinstance(flags, dict):
        return ""
    return json.dumps(flags, ensure_ascii=False, sort_keys=True, default=str)


def notes_object_fingerprint(sd: dict) -> str:
    """``notes`` 묶음(연락처 · 주소 · 실측 비고)을 견주기 위한 값."""
    notes = (sd or {}).get("notes")
    if isinstance(notes, dict):
        return json.dumps(notes, ensure_ascii=False, sort_keys=True, default=str)
    return norm_scalar(notes)


def change_parts(
    changes: Sequence[Dict[str, str]],
    *,
    keep_item_add_rows: bool = True,
) -> List[str]:
    """바뀐 것마다 ``이름표 전→후`` 조각을 만든다(요약과 전문이 함께 쓰는 곳).

    Args:
        changes: ``history.changes`` 원본(이미 읽기 좋게 바꾼 사본도 된다).

    Returns:
        자르거나 잇기 전의 글 조각 목록.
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
    """자르지 않은 변경 전문(목록의 말풍선 도움말 등). ``summarize_changes`` 와 같은 꼴이다.

    Args:
        changes: ``history.changes`` 원본.

    Returns:
        ``이름표 전→후`` 를 ``  ·  `` 로 이은 글 전체(없으면 빈 글자).
    """
    return " · ".join(change_parts(changes, keep_item_add_rows=keep_item_add_rows))


def summarize_changes(
    changes: Sequence[Dict[str, str]],
    *,
    max_len: int = NOTE_MAX_LEN,
    keep_item_add_rows: bool = True,
) -> str:
    """타임라인과 알림에 쓸 한글 요약(늘 전→후로 적고 JSON 은 넣지 않는다)."""
    if not changes:
        return ""
    parts = change_parts(changes, keep_item_add_rows=keep_item_add_rows)
    text = " · ".join(parts)
    if len(text) <= max_len:
        return text
    keep = text[: max_len - 12].rstrip(" ·")
    extra = max(0, len(parts) - 1)
    return f"{keep}… 외 {extra}건" if extra else f"{keep}…"
