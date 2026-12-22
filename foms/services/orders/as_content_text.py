"""지금 AS 건의 내용 글(평문) — 최신 메모 → 접수 내용 → 옛 ``shipment.as_content`` 순.

출고 화면(``shipment_dashboard_display``)은 메모부터(current_as_content_text), 생산 줄(``production.as_row``)은 접수 내용만(as_reception_text), 생산 첫 화면 AS 줄(``revisit_rows``) · 작업 시트(``as_sheet``)는 접수 → 돈 글 뺀 메모(as_factory_text)를 쓴다.
가벼운 모듈만 가져온다 — 생산 읽기 모델이 함수 안 불러오기 없이 가져올 수 있게(2026-12-07 출고 표시 모듈에서 옮김).
"""
from __future__ import annotations

import re
from typing import Any

from foms.services.as_content_safety import as_content_html_to_text
from foms.services.orders.as_cycle_service import LEGACY_BRIDGE_ORIGIN, current_cycle
from foms.services.orders.as_log import current_reception_entry, latest_client_log_text

#: 사무실 돈 글 — 공장 화면 사유에는 안 보인다(사장님 2026-12-22 시안 ① "입금 · 금액 글이 공장에 보이지 않게").
_MONEY_RE = re.compile(r"\d\s*(?:만\s*)?원(?!판|목|형|단|래)|\d\s*만(?!\S)|입금|결제|계좌|환불|비용|금액|송금|이체")
_PIECE_RE = re.compile(r",\s+|\s*(?:(?<!\d)/|/(?!\d)|·)\s*|\.\s+")  # 숫자 사이 '/'(12/18)는 날짜라 나누지 않는다
#: 날짜 글 — 이것만 남은 글은 사유가 아니다(사장님 2026-12-22 "날짜만 남으면 안 보이기"). '800*2000' 같은 치수는 날짜가 아니라 남긴다.
_DATE_RE = re.compile(r"(?<!\d)(?:(?:\d{4}|\d{2})[./-]\s*)?\d{1,2}[./-]\s*\d{1,2}(?!\d)|(?:\d{1,2}\s*월\s*)?\d{1,2}\s*일(?![가-힣])|[월화수목금토일]요일|\(\s*[월화수목금토일]\s*\)")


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


def _without_money(text: str) -> str:
    """돈 글이 든 토막만 뺀 글 — 돈 글이 없는 줄은 그대로 둔다."""
    lines = []
    for line in text.splitlines():
        if _MONEY_RE.search(line):
            line = ", ".join(p for p in _PIECE_RE.split(line) if p.strip() and not _MONEY_RE.search(p))
        if line.strip():
            lines.append(line.strip())
    return "\n".join(lines)


def _date_only(text: str) -> bool:
    """날짜 말고는 아무 글도 없는가(빈 글도 참)."""
    return not re.sub(r"[\s.,:;()\[\]~·/-]", "", _DATE_RE.sub("", text))


def as_factory_text(sd: dict[str, Any]) -> str:
    """공장 화면 AS 사유 — 접수 내용, 비었으면 이 AS 건 메모를 새것부터 보아 돈 글을 뺀 뒤 남는 첫 글(날짜만 남으면 건너뛴다). 없으면 빈 글."""
    reception = as_reception_text(sd)
    if not _date_only(reception):
        return reception
    cycle = current_cycle(sd) or {}
    cycle_ids = (cycle.get("cycle_id"), None) if cycle.get("origin") == LEGACY_BRIDGE_ORIGIN else (cycle.get("cycle_id"),)
    entries = (sd.get("shipment") or {}).get("as_log")
    memos = [(str(e.get("ts") or ""), i, e) for i, e in enumerate(entries if isinstance(entries, list) else [])
             if isinstance(e, dict) and e.get("type") == "memo" and e.get("deleted") is not True and e.get("legacy") is not True
             and e.get("cycle_id") in cycle_ids]
    for _ts, _i, entry in sorted(memos, key=lambda m: m[:2], reverse=True):
        text = _without_money(as_content_html_to_text(entry.get("text"), already_sanitized=True))
        if not _date_only(text):
            return text
    return ""


def as_reception_text(sd: dict[str, Any]) -> str:
    """지금 AS 건의 접수 내용(= AS 사유)만 — 메모는 빼고 접수 → 옛 ``shipment.as_content`` 순.

    메모에는 입금 · 금액 같은 사무실 글이 섞여서, 생산 날짜 장의 'AS' 묶음 사유 칸은 이것을 쓴다(2026-12-21).
    """
    reception = current_reception_entry(sd) or {}
    reception_text = as_content_html_to_text(reception.get("text"), already_sanitized=True)
    if reception_text:
        return reception_text
    return as_content_html_to_text((sd.get("shipment") or {}).get("as_content"))
