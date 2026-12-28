"""지금 시각과 시각 바꾸기. 저장된 값과 화면이 어느 시각을 기준으로 했는지에 맞춰 골라 쓴다."""

from __future__ import annotations

import datetime

from foms.services.datetime_kst import (
    coerce_date,
    format_datetime_kst,
    get_today_kst,
    md_hm,
    now_kst,
    now_utc_naive,
    parse_datetime_utc,
    parse_iso_as_utc,
    to_utc_naive,
)

__all__ = [
    "coerce_date",
    "format_datetime_kst",
    "get_today_kst",
    "md_hm",
    "now_kst",
    "now_utc_naive",
    "parse_datetime_utc",
    "parse_iso_as_utc",
    "server_now",
    "to_utc_naive",
]


def server_now() -> datetime.datetime:
    """서버에 맞춰진 시간대의 지금 시각(시간대 표시 없음).

    운영 서버는 UTC, 개발 PC 는 한국 시각이라 값이 서로 다르다.
    이미 이 시각으로 저장된 자료와 맞춰야 하는 곳에서만 쓴다.
    """
    return datetime.datetime.now()
