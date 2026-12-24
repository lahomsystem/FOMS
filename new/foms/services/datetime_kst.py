"""KST datetime 표시·변환 SSOT (models 등 저수준 모듈에서도 안전하게 import 가능)."""
from __future__ import annotations

import datetime

import pytz

_KST_TZ = pytz.timezone('Asia/Seoul')

__all__ = [
    'format_datetime_kst',
    'get_today_kst',
    'md_hm',
    'now_kst',
    'now_utc_naive',
    'parse_datetime_utc',
    'parse_iso_as_utc',
    'parse_iso_date',
    'to_utc_naive',
]


def get_today_kst() -> datetime.date:
    """한국 시간(KST, Asia/Seoul) 기준 오늘 날짜.

    Railway 등 UTC 서버에서 ``date.today()``는 한국 09:00 이전에 하루 밀린다.
    ERP 대시보드·일정·영업일 계산의 '오늘' SSOT.
    """
    try:
        return datetime.datetime.now(_KST_TZ).date()
    except Exception:
        return datetime.datetime.now(
            datetime.timezone(datetime.timedelta(hours=9))
        ).date()


def now_kst() -> datetime.datetime:
    """현재 시각(KST, timezone-aware). 접수일·접수시간 기본값 SSOT."""
    try:
        return datetime.datetime.now(_KST_TZ)
    except Exception:
        return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))


def now_utc_naive() -> datetime.datetime:
    """현재 시각을 UTC naive datetime으로 반환한다.

    기존 운영 DB의 ``TIMESTAMP WITHOUT TIME ZONE`` 컬럼과 비교할 때 쓰는 기준.
    """
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def parse_datetime_utc(
    value: datetime.datetime | str | None,
    *,
    assume_utc_if_naive: bool = True,
) -> datetime.datetime | None:
    """datetime/ISO 문자열을 UTC timezone-aware datetime으로 정규화한다."""
    if value is None:
        return None

    if isinstance(value, datetime.datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        normalized = text.replace('Z', '+00:00')
        try:
            dt = datetime.datetime.fromisoformat(normalized)
        except ValueError:
            parsed = None
            for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
                try:
                    parsed = datetime.datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
            if parsed is None:
                return None
            dt = parsed

    if dt.tzinfo is None:
        if assume_utc_if_naive:
            dt = pytz.UTC.localize(dt)
        else:
            dt = _KST_TZ.localize(dt)
    return dt.astimezone(pytz.UTC)


def coerce_date(value: object) -> datetime.date | None:
    """date · datetime · 'YYYY-MM-DD…' 글 → date. 비었거나 못 읽으면 None(시각 값은 시간대 변환 없이 날만 뗀다)."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    text = str(value or '').strip()[:10]
    try:
        return datetime.date.fromisoformat(text) if len(text) == 10 else None
    except ValueError:
        return None


def parse_iso_as_utc(raw: object) -> datetime.datetime | None:
    """ISO 시각을 그대로 읽는다(``parse_datetime_utc`` 와 달리 UTC 로 바꾸지 않는다). 시간대가 없는 값은 UTC 로 본다. 못 읽으면 None."""
    try:
        at = datetime.datetime.fromisoformat(str(raw))
    except (TypeError, ValueError):
        return None
    return at if at.tzinfo else at.replace(tzinfo=datetime.timezone.utc)


def parse_iso_date(value: object) -> datetime.date | None:
    """앞 10자를 YYYY-MM-DD 로 관대하게 읽는다. 비었거나 못 읽으면 None."""
    text = str(value or '').strip()
    if not text:
        return None
    try:
        return datetime.date.fromisoformat(text[:10])
    except (ValueError, TypeError):
        return None


def to_utc_naive(
    value: datetime.datetime | str | None,
    *,
    assume_utc_if_naive: bool = True,
) -> datetime.datetime | None:
    """datetime/ISO 문자열을 DB 비교용 UTC naive datetime으로 정규화한다."""
    dt = parse_datetime_utc(value, assume_utc_if_naive=assume_utc_if_naive)
    return dt.replace(tzinfo=None) if dt is not None else None


def format_datetime_kst(
    value: datetime.datetime | str | None,
    fmt: str = '%Y-%m-%d %H:%M:%S',
    *,
    assume_utc_if_naive: bool = True,
) -> str | None:
    """naive/aware datetime을 KST 문자열로 포맷한다.

    Railway 등 운영 DB의 naive timestamp는 UTC로 저장된다고 가정한다.
    timezone-aware 값은 해당 시각을 KST로 변환한다.

    Args:
        value: 포맷할 datetime. None이면 None 반환.
        fmt: ``datetime.strftime`` 포맷. 기본은 ``YYYY-MM-DD HH:MM:SS``.
        assume_utc_if_naive: naive일 때 UTC로 해석할지 여부(기본 True).

    Returns:
        KST 기준 포맷 문자열, 또는 None.
    """
    if value is None:
        return None

    dt = parse_datetime_utc(value, assume_utc_if_naive=assume_utc_if_naive)
    if dt is None:
        return None
    return dt.astimezone(_KST_TZ).strftime(fmt)


def md_hm(raw: object) -> str:
    """UTC 시각 → KST "11/25 16:02"(앞 0 없음). 못 읽으면 빈 글."""
    text = format_datetime_kst(raw, '%m/%d %H:%M') if raw else None
    if not text:
        return ''
    month, rest = text.split('/', 1)
    day, hm = rest.split(' ', 1)
    return f"{int(month)}/{int(day)} {hm}"
