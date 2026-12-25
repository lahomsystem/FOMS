"""지도 주소에 붙은 값(상태 · 날짜 · 몇 건까지)을 읽어 고른다."""

import datetime
from dataclasses import dataclass

from foms.core.settings import env_text


def _read_int_setting(name, default, minimum):
    """숫자 설정을 읽는다. 비었거나 숫자가 아니면 기본값, 너무 작으면 하한."""
    try:
        value = int(env_text(name) or default)
    except ValueError:
        value = default
    return max(minimum, value)


_MAP_MAX_LIMIT_DEFAULT = 500  # 하루 실측 건수가 많은 날 목록이 잘리지 않을 만큼
_MAP_SCAN_MAX_LIMIT = _read_int_setting('ERP_MAP_SCAN_MAX_LIMIT', 800, 200)


def _resolve_map_limit(raw_limit, default_limit=100):
    max_limit = _read_int_setting('ERP_MAP_MAX_LIMIT', _MAP_MAX_LIMIT_DEFAULT, 50)
    try:
        value = int(raw_limit) if raw_limit is not None else int(default_limit)
    except (TypeError, ValueError):
        value = int(default_limit)
    if value <= 0:
        value = int(default_limit)
    return min(value, max_limit)


def _normalize_map_status_filter(raw_status):
    status = (raw_status or '').strip().upper()
    if not status:
        return ''
    legacy_aliases = {
        'MEASURED': 'MEASURE',
    }
    return legacy_aliases.get(status, status)


def _format_map_date(date_value):
    if date_value is None:
        return None
    if isinstance(date_value, str):
        return date_value
    if hasattr(date_value, 'strftime'):
        return date_value.strftime('%Y-%m-%d')
    return str(date_value)


def _normalize_map_date(value):
    """날짜를 YYYY-MM-DD로 정규화. 빈/잘못된 값은 None."""
    if value is None:
        return None
    s = (value or '').strip()
    if not s:
        return None
    if len(s) >= 10 and s[4] == '-' and s[7] == '-':
        try:
            datetime.datetime.strptime(s[:10], '%Y-%m-%d')
            return s[:10]
        except ValueError:
            pass
    return None


@dataclass(frozen=True)
class MapRequest:
    """지도 주소에 붙은 값 한 벌. 글은 앞뒤 빈칸을 뗀 것이다."""

    date: str | None
    status: str | None
    dashboard: str | None
    manager: str
    search: str
    limit: int
    bucket: str
    avail_days: str
    avail_time: str
    mine: bool

    @property
    def scan_limit(self):
        """거르기 전에 DB 에서 읽을 건수. 날짜를 고르지 않았으면 보일 건수의 세 배까지만 읽는다."""
        if self.date:
            return _MAP_SCAN_MAX_LIMIT
        return min(_MAP_SCAN_MAX_LIMIT, max(self.limit, self.limit * 3))


def read_map_request(args):
    """주소에 붙은 값(request.args)을 읽는다. 검색어는 q 가 없으면 search 를 쓴다."""
    def text(name):
        return (args.get(name) or '').strip()

    dashboard = args.get('dashboard')
    return MapRequest(
        date=_normalize_map_date(args.get('date')),
        status=args.get('status'),
        dashboard=dashboard,
        manager=text('manager'),
        search=(args.get('q') or args.get('search') or '').strip(),
        limit=_resolve_map_limit(
            args.get('limit'),
            default_limit=500 if dashboard in ('measurement', 'as') else 200,
        ),
        bucket=text('bucket'),
        avail_days=text('avail_days'),
        avail_time=text('avail_time'),
        mine=text('mine') == '1',
    )
