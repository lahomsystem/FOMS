"""도면 고치기 진행 읽기의 규칙."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_base.service.transfer import (
    clean_sheet_id,
    materialize_pending_snapshot,
    order_by_wizard_sheets,
    replace_same_sheet_files,
)
from foms.areas.drawing_handoff.service.transfer_plan import NEW_TARGET, is_manual_file
from models import Order

_PREVIEW = "__preview__/"


def _preview_files(order: Order, sd: dict[str, Any], sheets: list[str], picks: list[str]) -> tuple[list, dict]:
    """보낼 것 → 전달 API 가 받을 파일 꼴(대기함에 있는 시트는 그 그림 key, 아직 없는 시트 · 직접 올린 파일은 자리 key)."""
    pending = {p["sheet_id"]: p for p in materialize_pending_snapshot(order)}
    files = []
    for sid in dict.fromkeys(s for s in (clean_sheet_id(x) for x in sheets) if s):
        entry = pending.get(sid)
        files.append({"key": entry["key"] if entry else f"{_PREVIEW}{sid}", "sheet_id": sid})
    chosen = {}
    for i, pick in enumerate(picks):
        if pick:
            key = f"{_PREVIEW}file{i}"
            files.append({"key": key})
            chosen[key] = pick if pick == NEW_TARGET else pick[:500]
    return order_by_wizard_sheets(files, sd), chosen


def _targets_needed(sd: dict[str, Any], old_files: list, new_files: list, hotfix: bool) -> bool:
    """전달 창 '교체 대상 도면 선택'이 이번 전달에 쓰이는지 — 생산 · 시공 단계에서 거짓이면 작업실 창이 그 칸을 숨긴다(2026-12-15 사장님
    "위에서 이미 고르는데 아래 단추는 왜 있냐" — 고르는 곳을 파일마다 고르기 한 곳으로).

    그 단계에서 교체 대상은 같은 시트 자리를 못 찾은 마법사 시트 파일에만 쓰인다(``plan_transfer_files`` — 직접 올린 파일은 파일마다
    고른 도면으로, 같은 시트 새 판은 제 자리로 간다). 그 밖 단계는 지금 그대로(참).
    """
    if not hotfix:
        return True
    sheets_only = [f for f in new_files if not is_manual_file(f)]
    _base, rest, _numbers = replace_same_sheet_files(old_files, sheets_only, sd)
    return bool(rest)
