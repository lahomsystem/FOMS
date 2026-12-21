"""지금 AS 건의 내용 글(평문) — 최신 메모 → 접수 내용 → 옛 ``shipment.as_content`` 순.

출고 화면(``shipment_dashboard_display``)은 메모부터(current_as_content_text), 생산 화면(``production.as_row`` · ``as_sheet`` · ``revisit_rows``)은 접수 내용만(as_reception_text) 쓴다.
가벼운 모듈만 가져온다 — 생산 읽기 모델이 함수 안 불러오기 없이 가져올 수 있게(2026-12-07 출고 표시 모듈에서 옮김).
"""
from __future__ import annotations

from typing import Any

from foms.services.as_content_safety import as_content_html_to_text
from foms.services.orders.as_cycle_service import LEGACY_BRIDGE_ORIGIN, current_cycle
from foms.services.orders.as_log import current_reception_entry, latest_client_log_text


def current_as_content_text(sd: dict[str, Any]) -> str:
    """주문 JSON에서 현재 AS 건의 최신 메모 또는 접수 내용을 일반 텍스트로 반환한다."""
    cycle = current_cycle(sd) or {}
    cycle_id = cycle.get("cycle_id")
    # 레거시 전환은 진행 중인 건을 이어 가므로 전환 전에 쓴 메모도 포함한다.
    cycle_ids = (cycle_id, None) if cycle.get("origin") == LEGACY_BRIDGE_ORIGIN else (cycle_id,)
    memo = latest_client_log_text(sd, log_type="memo", cycle_ids=cycle_ids)
    memo_text = as_content_html_to_text(memo, already_sanitized=True)
    if memo_text:
        return memo_text

    return as_reception_text(sd)


def as_reception_text(sd: dict[str, Any]) -> str:
    """지금 AS 건의 접수 내용(= AS 사유)만 — 메모는 빼고 접수 → 옛 ``shipment.as_content`` 순.

    메모에는 입금 · 금액 같은 사무실 글이 섞여서, 생산 날짜 장의 'AS' 묶음 사유 칸은 이것을 쓴다(2026-12-21).
    """
    reception = current_reception_entry(sd) or {}
    reception_text = as_content_html_to_text(reception.get("text"), already_sanitized=True)
    if reception_text:
        return reception_text
    return as_content_html_to_text((sd.get("shipment") or {}).get("as_content"))
