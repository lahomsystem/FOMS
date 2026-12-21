"""출고 탭 — 엑셀 내려받기(사장님 2026-12-21: 옛 출고 엑셀에서 비고 · 금액 · 구분을 뺀 칸).

칸: 일자 · 대리점 · 현장 주소 · 고객 연락처. 줄 순서는 화면 출고 표 그대로(라우트가 넘긴다).
대리점이 빈 주문은 우리 주문이라 '라홈'으로 적는다(알림톡 · 도면과 같은 기본 발주사).
DB 를 모르는 순수 함수다 — 줄(Order)에 라우트가 붙인 화면 값(customer_name · phone · address · orderer_name)만 읽는다.
"""
from __future__ import annotations

from typing import Iterable, Optional, Sequence

from foms.services.erp_template_filters import format_phone_no_prefix
from foms.services.installer_pay.workbook_writer import Cell, Sheet, build_workbook

__all__ = ["DEFAULT_ORDERER", "HEAD", "build_shipment_xlsx", "export_file_names", "day_label"]

DEFAULT_ORDERER = "라홈"
HEAD = ("일자", "대리점", "현장 주소", "고객 연락처")
_WIDTHS = (12, 14, 56, 20)


def day_label(iso_date: Optional[str]) -> str:
    """'2026-12-22' → '12월 22일'(옛 엑셀 꼴). 못 읽으면 받은 그대로."""
    text = str(iso_date or "").strip()
    parts = text.split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return f"{int(parts[1]):02d}월 {int(parts[2]):02d}일"
    return text


def _text(value) -> str:
    return str(value or "").strip()


def _contact(order) -> str:
    name = _text(getattr(order, "customer_name", ""))
    phone_raw = _text(getattr(order, "phone", ""))
    phone = format_phone_no_prefix(phone_raw) if phone_raw else ""
    return "\n".join(p for p in (name, phone) if p)


def _row(order, day: str) -> list:
    orderer = _text(getattr(order, "orderer_name", "")) or DEFAULT_ORDERER
    return [day_label(day), orderer, _text(getattr(order, "address", "")) or "-", Cell(_contact(order), "wrap")]


def build_shipment_xlsx(rows: Iterable, day_of) -> bytes:
    """화면 줄 → .xlsx 바이트. ``day_of(order)`` 가 그 줄의 날짜('YYYY-MM-DD')를 돌려준다. 같은 주문은 한 번만."""
    body: list[Sequence] = [[Cell(h, "head") for h in HEAD]]
    seen: set = set()
    for order in rows:
        oid = getattr(order, "id", None)
        if oid is not None:
            if oid in seen:
                continue
            seen.add(oid)
        body.append(_row(order, day_of(order)))
    return build_workbook([Sheet(name="출고", rows=body, widths=_WIDTHS)])


def export_file_names(date_from: str, date_to: Optional[str] = None) -> tuple[str, str]:
    """(한글 파일 이름, ASCII 파일 이름)."""
    span = date_from if not date_to or date_to == date_from else f"{date_from}~{date_to}"
    return f"출고_{span}.xlsx", f"shipment-{span.replace('~', '_')}.xlsx"
