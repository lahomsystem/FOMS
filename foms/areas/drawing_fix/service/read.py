"""도면 고치기 진행 읽기의 규칙."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_base.service.transfer import (
    clean_sheet_id,
    materialize_pending_snapshot,
    order_by_wizard_sheets,
)
from models import Order

_PREVIEW = "__preview__/"


def preview_files(order: Order, sd: dict[str, Any], sheets: list[str], picks: list[str],
                  sheet_picks: list[str]) -> tuple[list, dict]:
    """보낼 것 → 전달 API 가 받을 파일 꼴(대기함에 있는 시트는 그 그림 key, 아직 없는 시트 · 직접 올린 파일은 자리 key)와 고른 자리."""
    pending = {p["sheet_id"]: p for p in materialize_pending_snapshot(order)}
    files = []
    for sid in dict.fromkeys(s for s in (clean_sheet_id(x) for x in sheets) if s):
        entry = pending.get(sid)
        files.append({"key": entry["key"] if entry else f"{_PREVIEW}{sid}", "sheet_id": sid})
    chosen = {}
    for raw in sheet_picks:
        sid, _, pick = raw.partition(":")
        entry = next((f for f in files if f["sheet_id"] == clean_sheet_id(sid)), None)
        if entry and pick.strip():
            chosen[entry["key"]] = pick.strip()
    for i, pick in enumerate(picks):
        if pick:
            key = f"{_PREVIEW}file{i}"
            files.append({"key": key})
            chosen[key] = pick
    return order_by_wizard_sheets(files, sd), chosen
