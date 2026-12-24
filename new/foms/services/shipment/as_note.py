"""출고 표 AS 내용 칸(사장님 2026-12-08) — 처음엔 빈칸, 출고팀이 직접 적거나 AS 탭 기록에서 골라 넣는다.

저장 자리는 ``shipment.as_note = {"text", "cycle_id"}``(``writer.apply_shipment_settings`` 가 쓴다).
글은 적은 그 AS 건(cycle)에서만 보인다 — 같은 주문에 새 AS 건이 열리면 다시 빈칸이다.
이미 든 주문 JSON 만 읽는다(쿼리 0).
"""
from __future__ import annotations

from typing import Any

from foms.services.as_content_safety import as_content_html_to_text
from foms.services.orders.as_cycle_service import LEGACY_BRIDGE_ORIGIN, current_cycle

#: 고르기 목록에 싣는 AS 탭 기록 수(새것부터).
AS_NOTE_CHOICES_MAX = 6

_CHOICE_TYPES = {"reception": "접수", "call": "통화", "material": "자재", "memo": "메모", "plan": "계획"}


def _cycle_ids(sd: dict[str, Any]) -> tuple[Any, ...]:
    cycle = current_cycle(sd) or {}
    cycle_id = cycle.get("cycle_id")
    # 옛 흐름에서 넘어온 건은 넘어오기 전 기록(cycle_id 없음)도 같은 건이다(as_content_text 와 같은 규칙).
    return (cycle_id, None) if cycle.get("origin") == LEGACY_BRIDGE_ORIGIN else (cycle_id,)


def as_note_text(sd: Any) -> str:
    """지금 AS 건에 적어 둔 출고 표 AS 내용. 없거나 다른 건에 적은 글이면 빈 글."""
    if not isinstance(sd, dict):
        return ""
    note = (sd.get("shipment") or {}).get("as_note")
    if not isinstance(note, dict):
        return ""
    text = str(note.get("text") or "").strip()
    if not text:
        return ""
    cycle_id = (current_cycle(sd) or {}).get("cycle_id")
    return text if note.get("cycle_id") == cycle_id else ""


def _drop_contained(items: list[dict[str, str]]) -> list[dict[str, str]]:
    """다른 고르기 글 안에 통째로 들어 있는 글은 뺀다(같은 글이면 새것 하나만 남긴다)."""
    keys = [" ".join(it["text"].split()) for it in items]
    keep = []
    for i, it in enumerate(items):
        covered = any(
            j != i and keys[i] in keys[j] and (len(keys[j]) > len(keys[i]) or j < i)
            for j in range(len(items))
        )
        if not covered:
            keep.append(it)
    return keep


def as_note_choices(sd: Any) -> list[dict[str, str]]:
    """[입력] 창 아래에 보일 AS 탭 기록 — ``[{"label": "12/04 메모", "text": 평문}]`` 새것부터 최대 6개."""
    if not isinstance(sd, dict):
        return []
    entries = (sd.get("shipment") or {}).get("as_log")
    out: list[dict[str, str]] = []
    if isinstance(entries, list):
        ids = _cycle_ids(sd)
        picked = [
            (str(e.get("ts") or ""), idx, e) for idx, e in enumerate(entries)
            if isinstance(e, dict) and e.get("deleted") is not True and e.get("legacy") is not True
            and e.get("type") in _CHOICE_TYPES and e.get("cycle_id") in ids
        ]
        for ts, _idx, e in sorted(picked, key=lambda t: (t[0], t[1]), reverse=True):
            text = as_content_html_to_text(e.get("text"), already_sanitized=True).strip()
            if not text:
                continue
            day = f"{ts[5:7]}/{ts[8:10]}" if len(ts) >= 10 else ""
            out.append({"label": f"{day} {_CHOICE_TYPES[e['type']]}".strip(), "text": text})
        out = _drop_contained(out)[:AS_NOTE_CHOICES_MAX]
    if not out:
        legacy = as_content_html_to_text((sd.get("shipment") or {}).get("as_content")).strip()
        if legacy:
            out.append({"label": "접수", "text": legacy})
    return out


__all__ = ["AS_NOTE_CHOICES_MAX", "as_note_text", "as_note_choices"]
