"""네이버 정산 자료를 회계 프로그램에 넣을 CSV 로 만든다.

금액은 쉼표 없이 부호와 소수점 아래까지 그대로 싣는다. 회계 프로그램이 다른 꼴은 잘못 읽는다.
"""

from __future__ import annotations

import csv
import datetime
import io
import re
from collections.abc import Iterator, Mapping, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.channel import Span
from foms.areas.settlement.queries.channel_export import (
    BASIS_AWARE,
    FILTER_FIELDS,
    ExportScope,
    effective_basis,
    read_export_rows,
)
from foms.areas.settlement.schemas import NAVER_CHANNEL
from foms.areas.settlement.service.channel.columns import (
    DATE,
    DEFAULT_BASIS,
    ENUM_MAPS,
    INT,
    MONEY,
    TEXT,
    day_text,
    mask_account_no,
)
from foms.areas.settlement.service.channel.export_columns import (
    ACCOUNT,
    ALL_EXPORT_KINDS,
    BOOL,
    CSV_COLUMNS,
    ENUM,
    ENUM_LABEL,
    SHEET_COLUMNS,
)
from foms.areas.settlement.service.channel.strip import MAX_RANGE_DAYS
from foms.services.integrations.naver_commerce.settle_enums import label

__all__ = ["build_export_rows", "export_filename", "iter_csv_lines", "normalize_kind"]

#: 주소에 짧게 적어도 받는 이름.
_KIND_ALIASES = {
    "case": "settle_case",
    "daily": "settle_daily",
    "case_sheet": "settle_case_sheet",
    "sheet": "settle_case_sheet",
}

#: 파일 이름에 적는 종류.
_FILENAME_SLUG = {
    "settle_daily": "daily",
    "settle_case": "case",
    "commission": "commission",
    "vat_daily": "vat_daily",
    "vat_case": "vat_case",
    "settle_case_sheet": "sheet",
}

_COLUMNS = CSV_COLUMNS | SHEET_COLUMNS

#: 이 표시가 파일 맨 앞에 없으면 표 계산 프로그램에서 한글이 깨진다.
_BOM = "\ufeff"


def _plain_text(value: Any) -> str:
    return "" if value is None else str(value)


def _date_text(value: Any) -> str:
    return day_text(value) or ""


def _yes_no(value: Any) -> str:
    """참은 Y, 거짓은 N 이다. 모르는 값은 거짓과 헷갈리지 않게 빈칸으로 둔다."""
    if value is None:
        return ""
    return "Y" if value else "N"


def _money_text(value: Any) -> str:
    """금액을 부호와 소수점 아래까지 그대로 적는다. 숫자로 읽지 못한 값은 받은 글자 그대로 둔다."""
    if value is None or value == "":
        return ""
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return str(value)
    if amount == amount.to_integral_value():
        return str(int(amount))
    return format(amount.normalize(), "f")


_WRITERS = {
    DATE: _date_text,
    MONEY: _money_text,
    TEXT: _plain_text,
    INT: _plain_text,
    BOOL: _yes_no,
    ENUM: _plain_text,
    ACCOUNT: mask_account_no,
}


def _cell(row: Any, column: str, tag: str) -> str:
    """행의 한 칸을 파일에 적을 글자로 바꾼다."""
    value = getattr(row, column)
    if tag == ENUM_LABEL:
        return label(ENUM_MAPS[column], _plain_text(value))
    return _WRITERS[tag](value)


def normalize_kind(kind: Any) -> str:
    """짧게 적은 종류를 제 이름으로 바꾼다. 없는 종류면 화면에 보일 까닭을 담아 ValueError 를 낸다."""
    text = str(kind or "").strip()
    name = _KIND_ALIASES.get(text, text)
    if name not in ALL_EXPORT_KINDS:
        raise ValueError(f"kind 는 {'|'.join(ALL_EXPORT_KINDS)} 중 하나여야 합니다: {kind!r}")
    return name


def _check_span(span: Span) -> None:
    """기간이 거꾸로이거나 너무 길면 ValueError 를 낸다."""
    if span.date_from > span.date_to:
        raise ValueError("조회 시작일이 종료일보다 뒤입니다.")
    if (span.date_to - span.date_from).days + 1 > MAX_RANGE_DAYS:
        raise ValueError(f"내보내기 구간은 최대 {MAX_RANGE_DAYS}일입니다.")


def _check_filters(kind: str, filters: Mapping[str, Any]) -> tuple[str, str]:
    """(유형 코드, 검색어)를 읽는다. 이 종류가 받지 않는 조건이면 ValueError 를 낸다.

    받지 않는 조건을 말없이 버리면 화면에 보이는 것과 다른 파일이 나간다.
    """
    type_code, search = (str(filters.get(name) or "").strip() for name in ("type", "q"))
    type_fields, search_fields = FILTER_FIELDS[kind]
    if type_code and not type_fields:
        raise ValueError(f"{kind} 내보내기는 type 조건을 받지 않습니다.")
    if type_code and not any(type_code in ENUM_MAPS[field] for field in type_fields):
        raise ValueError(f"type 은 {kind} 내보내기가 받는 유형 코드가 아닙니다: {type_code!r}")
    if search and not search_fields:
        raise ValueError(f"{kind} 내보내기는 q 조건을 받지 않습니다.")
    return type_code, search


def build_export_rows(
    db: Session | scoped_session,
    *,
    kind: str,
    date_from: datetime.date,
    date_to: datetime.date,
    channel: str = NAVER_CHANNEL,
    basis: str = DEFAULT_BASIS,
    filters: Mapping[str, Any] | None = None,
) -> Iterator[list[str]]:
    """머리글을 뺀 자료를 한 줄씩 준다.

    Args:
        db: DB 세션.
        kind: 내려받을 종류. 짧은 이름도 받는다.
        date_from: 첫날.
        date_to: 끝날. 이날도 넣는다.
        channel: 판매 채널.
        basis: 기간을 잴 기준일.
        filters: 유형 코드 `type` 과 검색어 `q`.

    Raises:
        ValueError: 받을 수 없는 종류, 기간, 조건일 때. 첫 줄을 내주기 전에 바로 낸다. 파일이
            나가기 시작한 뒤에 멈추면 잘린 파일을 온전한 것으로 알고 쓰게 된다.
    """
    kind, span = normalize_kind(kind), Span(channel, date_from, date_to)
    _check_span(span)
    scope = ExportScope(kind, basis, span, *_check_filters(kind, filters or {}))
    columns = _COLUMNS[kind]
    return (
        [_cell(row, column, tag) for _header, column, tag in columns]
        for row in read_export_rows(db, scope)
    )


def _csv_lines(headers: Sequence[str], rows: Iterator[list[str]]) -> Iterator[str]:
    """머리글 줄과 자료 줄을 차례로 준다."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(headers)
    yield _BOM + buffer.getvalue()
    for cells in rows:
        buffer.seek(0)
        buffer.truncate()
        writer.writerow(cells)
        yield buffer.getvalue()


def iter_csv_lines(db: Session | scoped_session, *, kind: str, **asked: Any) -> Iterator[str]:
    """CSV 를 한 줄씩 준다. 기간과 조건, 거절하는 때는 `build_export_rows` 와 같다."""
    kind = normalize_kind(kind)
    headers = [header for header, _column, _tag in _COLUMNS[kind]]
    return _csv_lines(headers, build_export_rows(db, kind=kind, **asked))


def export_filename(
    kind: str,
    date_from: datetime.date,
    date_to: datetime.date,
    basis: str = DEFAULT_BASIS,
    type_code: str | None = None,
    q: str | None = None,
) -> str:
    """내려받을 파일의 이름을 만든다.

    기준일과 조건을 이름에 적어, 같은 기간을 다르게 받은 파일이 서로 덮어쓰지 않게 한다. 검색어는
    구매자 이름일 수 있어 적지 않고 `_q` 만 붙인다.
    """
    kind = normalize_kind(kind)
    name, axis = f"naver_settle_{_FILENAME_SLUG[kind]}", effective_basis(kind, basis)
    if kind in BASIS_AWARE and axis != DEFAULT_BASIS:
        name += f"_{axis}"
    if code := str(type_code or "").strip().lower():
        name += "_type-" + re.sub(r"[^a-z0-9_]+", "-", code)
    if str(q or "").strip():
        name += "_q"
    return f"{name}_{date_from:%Y%m%d}_{date_to:%Y%m%d}.csv"
