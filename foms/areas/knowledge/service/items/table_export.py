"""회사 지식 표 내려받기."""

from __future__ import annotations

import csv
import datetime
import io
from typing import Any, Mapping

from foms.areas.knowledge.service.items.display import (
    BRAND_LABELS,
    CONFIDENCE_LABELS,
    GRADE_LABELS,
    LAYER_LABELS,
    STATUS_LABELS,
    TYPE_DISPLAY,
)

MAX_EXPORT_ROWS = 5000

HEADERS: tuple[str, ...] = ("지식 코드", "이름", "유형", "쓰는 팀", "브랜드", "상태", "신뢰도", "위험 등급", "사용 횟수",
                            "마지막 확인", "확인한 사람", "다음 확인일", "수정 대기", "엇갈림")
_BOM = "﻿"
_CRLF = "\r\n"
_FORMULA_HEADS = ("=", "+", "-", "@", "\t", "\r")


def _cell(value: Any) -> Any:
    """엑셀이 셈으로 읽을 머리 글자면 앞에 ``'`` — 수는 그대로."""
    if isinstance(value, str) and value.startswith(_FORMULA_HEADS):
        return "'" + value
    return value


def _label(table: Mapping[str, str], value: Any) -> str:
    return table.get(value, str(value)) if value else ""


def _row(item: Mapping[str, Any]) -> list[Any]:
    kind = TYPE_DISPLAY.get(item.get("type"), (item.get("type") or "",))[0]
    return [_cell(v) for v in (
        item.get("key") or "", item.get("name") or "", kind, _label(LAYER_LABELS, item.get("layer")),
        _label(BRAND_LABELS, item.get("brand")), _label(STATUS_LABELS, item.get("status")),
        _label(CONFIDENCE_LABELS, item.get("confidence")), _label(GRADE_LABELS, item.get("grade")),
        int(item.get("usage_count") or 0), item.get("checked_at") or "", item.get("checked_by") or "",
        item.get("stale_after") or "", int(item.get("open_changes") or 0), int(item.get("conflicts") or 0))]


def build_csv(rows: list[Mapping[str, Any]]) -> str:
    """목록 줄(:func:`.browse.light_rows` 모양) → CSV 글 전체(BOM 으로 시작 · 줄마다 CRLF)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator=_CRLF)
    writer.writerow(HEADERS)
    for item in rows:
        writer.writerow(_row(item))
    return _BOM + buffer.getvalue()


def export_filename(item_type: Any, today: datetime.date) -> str:
    """ASCII 파일 이름 — ``brain-table-<유형|all>-<YYYYMMDD>.csv``."""
    return f"brain-table-{item_type or 'all'}-{today:%Y%m%d}.csv"
