"""주문의 출고일(상차 · 시공 · 희망일)을 정하고, 그 날이 생산 첫 화면의 어느 날짜 칸에 들어가는지 고른다."""

from __future__ import annotations

import datetime
import re
from typing import Any, Iterable, Optional

from sqlalchemy import and_, not_, or_

from foms.areas.production_base.queries.ship_dates import (
    _build_days,
    _build_on,
    _by_loading,
    _loading_sql,
    window_condition,
)
from foms.areas.production_base.schemas.ship_dates import SHIP_BUILD, SHIP_WISH
from foms.areas.production_base.service.lang import EN, KO, t
from foms.services.datetime_kst import coerce_date
from foms.areas.production_base.schemas.request_dates import all_construction_dates
from foms.services.partners.schedule_request import clean_date, wish_day_request
from models import Order

SHIP_LOAD = '상차'

#: 실측 단계의 코드. 이 단계 주문은 날짜 칸의 '도면 · 컨펌 기다림'에 "실측 전" 줄로만 보인다.
PRE_MEASURE_STAGES: tuple[str, ...] = ('실측', 'MEASURE')

#: 출고일이 이 날 수보다 더 지난 주문은 "지난 출고일" 칸에 모은다.
PAST_DAYS = 7

#: 날짜 띠에 하루씩 보이는 날 수(내일부터). 앞의 '지난 7일', 뒤의 '그 뒤'와 합쳐 13줄이다.
STRIP_DAYS = 11
PANE_RECENT = 'recent'
PANE_LATER = 'later'
PANE_PAST = 'past'
PANE_NONE = 'none'

#: 상차 예정일로 읽는 꼴 ``YYYY-MM-DD``(달 01~12, 날 01~31). SQL(:func:`_loading_sql`)과 같은 규칙이다.
_LOADING_RE = re.compile(r'[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])')


def loading_day(value: Any) -> Optional[datetime.date]:
    """상차 예정일 글을 날짜로 바꾼다. 앞 10자만 보며, '미정' · '11/27' 이나 달력에 없는 날은 None 이다.

    SQL(:func:`_loading_sql`)과 규칙이 같아야 두 쪽이 주문을 같은 묶음에 넣는다. 2월 30일처럼 달력에 없는 날만 다른데,
    SQL 은 꼴만 보기 때문에 상차 예정일로 친다.
    """
    text = str(value or '').strip()[:10]
    if not _LOADING_RE.fullmatch(text):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def on_loading(builds: list[datetime.date], loading: Optional[datetime.date]) -> bool:
    """상차 예정일이 출고일인 지방 주문인지. 시공일이 없거나, 상차 예정일이 가장 이른 시공일보다 늦지 않으면 참이다.

    상차일이 이미 지났어도 참이다. SQL 쪽 :func:`_by_loading` 과 뜻이 같아야 한다. 출고 화면의 별도 시공 판정도
    :func:`loaded_build_days` 로 이 규칙을 함께 써서, 두 화면이 같은 주문을 '지방 상차'로 본다.
    """
    return loading is not None and (not builds or loading <= builds[0])


def ship_dates(sd: Any, *, regional: bool, loading_date: Any, partner_org_id: Any,
               stage_code: Any) -> list[tuple[datetime.date, str]]:
    """주문 하나의 출고일 목록 ``[(날, 종류)]``. 이른 날부터이며, 아래에서 처음 맞는 하나만 쓴다.

    1. 상차 예정일이 출고일인 지방 주문(:func:`on_loading`)은 그 날 하루('상차').
    2. 시공일이 있으면 시공일 전부('시공').
    3. 시공일이 없는 협력사 주문은 희망일 하루('희망일'). 제작을 마친 시공 단계까지만 센다.
    4. 나머지는 빈 목록.

    Args:
        sd: 주문의 ``structured_data``. 읽기만 한다.
        regional: ``Order.is_regional``.
        loading_date: ``Order.shipping_scheduled_date``. 상차 예정일 글('YYYY-MM-DD').
        partner_org_id: ``Order.partner_org_id``. 협력사 주문이면 값이 있다.
        stage_code: ``Order.erp_stage_code``. 희망일을 아직 셀 단계인지 볼 때 쓴다.
    """
    builds = _build_days(sd)
    return _ship_dates(sd, builds, loading_day(loading_date) if regional else None, partner_org_id, stage_code)


def _ship_dates(sd: Any, builds: list[datetime.date], loading: Optional[datetime.date], partner_org_id: Any,
                stage_code: Any) -> list[tuple[datetime.date, str]]:
    """:func:`ship_dates` 의 판정. 이미 읽은 시공일과 상차일을 받는다."""
    if on_loading(builds, loading):
        return [(loading, SHIP_LOAD)]
    if builds:
        return [(day, SHIP_BUILD) for day in builds]
    if partner_org_id is not None:
        request = wish_day_request(sd, str(stage_code or '')) or {}  # 제작을 마친 시공 단계도 희망일로 센다
        wish = clean_date(request.get('date'))
        if wish:
            return [(datetime.date.fromisoformat(wish), SHIP_WISH)]
    return []


def order_ship_dates(order: Any) -> list[tuple[datetime.date, str]]:
    """``Order`` 한 건의 :func:`ship_dates`. 이미 읽은 칸만 써서 DB 를 읽지 않는다."""
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    return ship_dates(sd, regional=bool(getattr(order, 'is_regional', False)),
                      loading_date=getattr(order, 'shipping_scheduled_date', None),
                      partner_org_id=getattr(order, 'partner_org_id', None),
                      stage_code=getattr(order, 'erp_stage_code', None))


def loaded_build_days(sd: Any, *, regional: bool, loading_date: Any) -> list[datetime.date]:
    """상차 예정일이 출고일인 지방 주문의 시공일 전부(이른 날부터). 우리 시공팀이 가지 않는 날이다.

    상차일과 같은 날도 넣는다. 출고 화면은 이 날들을 별도 시공 '지방 상차'로 센다. 나머지 주문과 시공일이 없는 주문은 빈 목록이다.

    Args:
        sd: 주문의 ``structured_data``. 읽기만 한다.
        regional: ``Order.is_regional``.
        loading_date: ``Order.shipping_scheduled_date``. 상차 예정일 글.
    """
    builds = [datetime.date.fromisoformat(day) for day in all_construction_dates(sd)]
    loading = loading_day(loading_date) if regional else None
    return builds if on_loading(builds, loading) else []


def build_only_days(sd: Any, *, regional: bool, loading_date: Any) -> list[datetime.date]:
    """상차 예정일이 출고일인 지방 주문의 시공일 가운데 상차일과 다른 날(이른 날부터).

    물건은 상차일에 이미 나갔고 그 날은 시공만 한다. 생산 첫 화면은 그 날짜 칸에 주문 대신 알림 줄을 보인다.
    """
    loading = loading_day(loading_date) if regional else None
    return [day for day in loaded_build_days(sd, regional=regional, loading_date=loading_date) if day != loading]


def due_day(days: Iterable[datetime.date], today: datetime.date) -> Optional[datetime.date]:
    """도면 마감과 늦음을 따지고 줄을 세울 때 기준으로 삼는 날. :func:`placed_days` 의 첫 날이고, 출고일이 없으면 None 이다.

    내일 이후 가장 가까운 출고일이고, 없으면 오늘까지의 출고일 가운데 가장 늦은 날이다. 오늘 출고는 이미 나가는 중이라 남은 날이
    있으면 그 날을 쓴다.
    """
    placed = placed_days(days, today)
    return placed[0] if placed else None


def build_day(sd: Any, today: datetime.date) -> Optional[datetime.date]:
    """줄의 "시공 11/28" 표에 쓰는 시공일. 여럿이면 :func:`due_day` 와 같은 규칙으로 하나를 고른다."""
    return due_day((datetime.date.fromisoformat(day) for day in all_construction_dates(sd)), today)


def ship_fields(order: Any, today: datetime.date) -> dict[str, Any]:
    """행에 싣는 출고 값. DB 는 읽지 않는다.

    - ``ship_days`` · ``ship_kind``: 출고일 목록과 그 종류.
    - ``ship_due``: 기준 날(:func:`due_day`).
    - ``ship_mark``: 줄에 붙는 표 ``{'k': '상차', 'md': '12/1'}``. 상차 예정일이 적힌 지방 주문과 희망일이 출고일인 협력사 주문에만
      있고 나머지는 None 이다.
    - ``build_day``: "시공 11/28" 표의 시공일.
    - ``build_only_days``: 시공만 하는 날(:func:`build_only_days`).
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    builds = _build_days(sd)  # 아래에서 여러 번 쓰므로 한 번만 읽는다
    # 상차 예정일이 시공일보다 늦어 시공일이 출고일이 된 주문에도 상차 표를 붙인다. 날짜가 어긋난 것을 알 수 있어야 한다
    loading = loading_day(getattr(order, 'shipping_scheduled_date', None)) if getattr(order, 'is_regional', False) else None
    ship = _ship_dates(sd, builds, loading, getattr(order, 'partner_org_id', None), getattr(order, 'erp_stage_code', None))
    days = [day for day, _kind in ship]
    kind = ship[0][1] if ship else ''
    marked = (SHIP_LOAD, loading) if loading is not None else ((SHIP_WISH, days[0]) if kind == SHIP_WISH else None)
    mark = {'k': marked[0], 'md': f"{marked[1].month}/{marked[1].day}"} if marked else None
    only = [day for day in builds if day != loading] if on_loading(builds, loading) else []  # 함수 build_only_days 와 같은 값
    return {'ship_days': days, 'ship_kind': kind, 'ship_due': due_day(days, today), 'ship_mark': mark,
            'build_day': due_day(builds, today), 'build_only_days': only}


def row_ship_days(row: dict[str, Any]) -> list[datetime.date]:
    """행의 출고일 목록. 출고 값을 싣지 않은 행은 ``construction_date`` 하루를 출고일로 본다."""
    if 'ship_days' in row:
        return list(row['ship_days'])
    day = coerce_date(row.get('construction_date'))
    return [day] if day is not None else []


def row_due(row: dict[str, Any]) -> Optional[datetime.date]:
    """행의 기준 날(:func:`due_day`). 출고 값을 싣지 않은 행은 ``construction_date`` 를 쓴다."""
    if 'ship_due' in row:
        return row['ship_due']
    return coerce_date(row.get('construction_date'))


def placed_days(days: Iterable[datetime.date], today: datetime.date) -> list[datetime.date]:
    """주문을 놓을 날짜들. 내일 이후 출고일 전부다.

    하나도 없으면 오늘까지의 출고일 가운데 가장 늦은 하루, 출고일이 없으면 빈 목록이다.
    """
    ordered = sorted(set(days))
    ahead = [day for day in ordered if day > today]
    return ahead if ahead else ordered[-1:]


def pane_key(day: Optional[datetime.date], today: datetime.date) -> str:
    """그 날의 주문이 들어갈 날짜 칸의 key.

    내일부터 :data:`STRIP_DAYS` 일 동안은 ``'YYYY-MM-DD'``, 오늘부터 :data:`PAST_DAYS` 일 전까지는 ``recent``(지난 7일), 그보다 더
    지났으면 ``past``(지난 출고일), 띠보다 뒤면 ``later``(그 뒤), 날이 없으면 ``none`` 이다.
    """
    if day is None:
        return PANE_NONE
    if day < today - datetime.timedelta(days=PAST_DAYS):
        return PANE_PAST
    if day <= today:
        return PANE_RECENT
    if day > today + datetime.timedelta(days=STRIP_DAYS):
        return PANE_LATER
    return day.isoformat()


def pane_slots(row: dict[str, Any], today: datetime.date) -> list[tuple[str, Optional[datetime.date]]]:
    """행이 들어갈 날짜 칸 ``[(칸 key, 날)]``. 같은 칸에는 한 번만 들어가고, 출고일이 없으면 ``none`` 하나다.

    날짜를 나눠 만드는 행(``date_groups`` 가 있는 행)은 날짜 묶음마다 하나씩 들어간다. 줄마다 그 날 제품만 보이므로 같은 칸에
    묶음이 둘이면 두 번 들어간다.
    """
    groups = row.get('date_groups')
    if groups:
        return [(pane_key(day, today), day) for day in (datetime.date.fromisoformat(g.day) for g in groups)]
    slots: list[tuple[str, Optional[datetime.date]]] = []
    for day in placed_days(row_ship_days(row), today):
        key = pane_key(day, today)
        if all(key != k for k, _d in slots):
            slots.append((key, day))
    return slots or [(PANE_NONE, None)]


def more_slots(row: dict[str, Any], today: datetime.date) -> list[tuple[str, datetime.date, bool]]:
    """``[(칸 key, 날, 그 칸에 이미 있는 주문인지)]`` — :func:`pane_slots` 에 없는 나머지 출고일.

    '지난 7일'과 '그 뒤' 칸은 출고 탭과 수가 같도록 시공하는 날마다 한 줄씩 센다. 다른 칸은 더하지 않는다. 날짜를 나눠 만드는 행은
    이미 날마다 들어가 있어 빈 목록이다.
    """
    if row.get('date_groups'):
        return []
    first = pane_slots(row, today)
    seen, out = {key for key, _day in first}, []
    for day in sorted(set(row_ship_days(row))):
        key = pane_key(day, today)
        if key in (PANE_RECENT, PANE_LATER) and (key, day) not in first:
            out.append((key, day, key in seen))
            seen.add(key)
    return out


def on_loading_condition() -> Any:
    """:func:`on_loading` 과 뜻이 같은 SQL 조건. 생산 밖에서 쓰는 공개 이름이다.

    출고 달력이 시공 수를 셀 때 '지방 상차' 주문을 빼는 데 쓴다. 결과가 NULL 이 되지 않아 ``not_()`` 으로 뒤집어도 빠지는 주문이 없다.
    """
    return _by_loading()


def live_condition(cutoff: str) -> Any:
    """첫 화면이 빠짐없이 읽어야 하는 주문. 출고일이 ``cutoff``('YYYY-MM-DD') 이후일 수 있거나 없는 주문이다.

    상차 예정일이 출고일인 지방 주문은 상차 예정일로 본다. 나머지는 주문 칸의 시공일이 비었거나 ``cutoff`` 이후일 때, 또는 일정 표에
    ``cutoff`` 이후 시공일이 있을 때 고른다. 주문 칸에는 시공일이 하루만 있어 그것만 보면 나눠 시공하는 주문을 놓친다.
    결과가 NULL 이 되지 않아 ``not_(live_condition(c))`` 가 정확히 나머지 주문이다.
    """
    flat = Order.erp_construction_date
    by_loading = _by_loading()
    return or_(
        and_(by_loading, _loading_sql()[0] >= cutoff),
        and_(not_(by_loading), or_(flat.is_(None), flat == '', flat >= cutoff, _build_on(cutoff))),
    )


def pre_measure_condition(today: datetime.date) -> Any:
    """내일부터 :data:`STRIP_DAYS` 일 안에 출고할 수 있는 실측 단계 주문. 넉넉히 고르고 정확한 날은 파이썬이 다시 센다."""
    start = today + datetime.timedelta(days=1)
    return and_(Order.erp_stage_code.in_(PRE_MEASURE_STAGES),
                window_condition(start.isoformat(), (today + datetime.timedelta(days=STRIP_DAYS)).isoformat()))


#: 시공일이 아직 없는 협력사 주문의 날짜 앞에 붙는 말. 예: '희망 12/3'.
WISH_HEAD = '희망'

#: ``late_rule._rel_word`` 가 지난 날에 쓰는 글('3일 지남')의 끝말. 이 글은 날짜 뒤에 쉼표로 붙인다.
_PAST_TAIL = '지남'


def wish_text(mark: Any, rel: str = '', lang: str = KO, *, past: bool = False) -> str:
    """희망일이 출고일인 주문의 날짜 글. 예: "희망 12/3". 상차 표이거나 표가 없으면 빈 글이다.

    ``rel`` 은 남은 날을 말하는 글로, 늦음 글에서만 넘긴다. 이때는 "희망 내일 12/3", 지난 날이면 "희망 11/29, 3일 지남"이 된다.
    영어는 "wish date tomorrow 12/3" · "wish date 11/29, 3 days ago" 꼴이고, 지난 날인지를 ``past`` 로 받는다.

    Args:
        mark: :func:`ship_fields` 의 ``ship_mark``.
        rel: '오늘' · '내일' · 'D-3' · '3일 지남'. ``lang`` 에 맞는 말로 받는다.
        lang: 화면 말.
        past: 지난 날인지. 영어일 때만 본다.
    """
    if isinstance(mark, dict) and mark.get('k') == SHIP_WISH and mark.get('md'):
        if lang == EN:
            return t(('희망 {md}, {rel}' if past else '희망 {rel} {md}') if rel else '희망 {md}', lang, md=mark['md'], rel=rel)
        if rel.endswith(_PAST_TAIL):
            return f"{WISH_HEAD} {mark['md']}, {rel}"
        return ' '.join(p for p in (WISH_HEAD, rel, mark['md']) if p)
    return ''


def kind_word(kind: Any) -> str:
    """늦음 글에 쓰는 출고일 종류의 이름('시공' · '상차' · '희망일'). 모르는 값이면 '시공'이다."""
    return kind if kind in (SHIP_BUILD, SHIP_LOAD, SHIP_WISH) else SHIP_BUILD
