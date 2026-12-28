"""마감한 수수료를 CSV 로 만든다."""

from __future__ import annotations

import csv
import io
from typing import Any

from foms.areas.commission.service import calc

__all__ = ["DEAL_LABELS", "HEADERS", "build_closing_csv", "export_filename"]

DEAL_LABELS = {
    calc.DEAL_LAHOM: "라홈",  # noqa: FOMS1 — 옛 화면과 엑셀에 나가는 글이다
    calc.DEAL_HAUD: "하우드",
    calc.DEAL_PERSONAL: "개인영업",
    calc.DEAL_MANUAL: "회계팀 지정",
}
KIND_LABELS = {"NORMAL": "정상", "ADJUST": "조정"}
STATUS_LABELS = {"CLOSED": "마감", "PAID": "지급 완료"}
HEADERS = ("시공 달", "고객명 · 품목", "거래구분", "출고가", "시공비", "차감", "요율(%)", "수수료", "구분")
_BOM = "﻿"
_CRLF = "\r\n"
_VALUE_COL = HEADERS.index("수수료")
_FORMULA_HEADS = ("=", "+", "@", "\t", "\r")


def _money(value: Any) -> str:
    try:
        return str(int(value or 0))
    except (TypeError, ValueError):
        return ""


def _percent(bp: Any) -> str:
    """basis point → % 숫자 글자. 400 → "4", 450 → "4.5", 425 → "4.25"."""
    try:
        number = int(bp)
    except (TypeError, ValueError):
        return ""
    return f"{number / 100:.2f}".rstrip("0").rstrip(".")


def _text(value: Any) -> str:
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_HEADS) or (text.startswith("-") and len(text) > 1):
        return "'" + text
    return text


def _day(value: Any) -> str:
    """때 글자에서 날짜만 남긴다. 비었으면 빈 칸."""
    return str(value or "")[:10]


def _summary_row(label: str, value: str) -> list[str]:
    row = [""] * len(HEADERS)
    row[0] = label
    row[_VALUE_COL] = value
    return row


def _line_row(line: dict[str, Any]) -> list[str]:
    return [
        str(line.get("completion_month") or ""),
        _text(line.get("label") or "-"),
        DEAL_LABELS.get(line.get("deal_type"), str(line.get("deal_type") or "")),
        _money(line.get("shipping_price")),
        _money(line.get("install_cost")),
        _money(line.get("deduction_total")),
        _percent(line.get("rate_bp")),
        _money(line.get("commission")),
        KIND_LABELS.get(line.get("kind"), str(line.get("kind") or "")),
    ]


def _tax_rows(closing: dict[str, Any]) -> list[list[str]]:
    tax_type = closing.get("tax_type")
    if tax_type == calc.TAX_WITHHOLD_3_3:
        return [_summary_row("소득세", _money(closing.get("tax_income"))),
                _summary_row("지방소득세", _money(closing.get("tax_local")))]
    if tax_type == calc.TAX_VAT_10:
        return [_summary_row("부가세", _money(closing.get("vat")))]
    return []


def build_closing_csv(closing: dict[str, Any]) -> str:
    """마감 한 건(:func:`closing_payload` 모양, ``lines`` 포함) → CSV 글 전체(BOM 포함, CRLF).

    Args:
        closing: ``{month, status, gross, tax_income, tax_local, vat, net, tax_type, closed_at, paid_at, lines[]}``.

    Returns:
        BOM 으로 시작하고 줄마다 CRLF 로 끝나는 CSV 글.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator=_CRLF)
    writer.writerow(HEADERS)
    for line in closing.get("lines") or []:
        if isinstance(line, dict):
            writer.writerow(_line_row(line))
    writer.writerow([])
    writer.writerow(_summary_row("합계", _money(closing.get("gross"))))
    for row in _tax_rows(closing):
        writer.writerow(row)
    writer.writerow(_summary_row("실지급", _money(closing.get("net"))))
    status = closing.get("status")
    writer.writerow(_summary_row("마감 상태", STATUS_LABELS.get(status, str(status or ""))))
    writer.writerow(_summary_row("마감일", _day(closing.get("closed_at"))))
    if status == "PAID":
        writer.writerow(_summary_row("지급일", _day(closing.get("paid_at"))))
    return _BOM + buffer.getvalue()


def export_filename(user_id: int, month: str) -> str:
    """ASCII 파일 이름 — ``sales-commission-<user_id>-<YYYY-MM>.csv``."""
    return f"sales-commission-{int(user_id)}-{month}.csv"
