"""날짜 탭 띠 한 줄과 오른쪽 장 하나 — 막대 · 건수 · 글 · 줄 묶음."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.drawing_arrival import arrival_line
from foms.areas.production_base.service.home_day import WEEKDAY_KO, production_home_day
from foms.areas.production_base.service.lang import KO, t
from foms.areas.production_base.service.part_holders import attach_part_holders
from foms.areas.production_base.service.production_home_read_model import (
    PRODUCTION_HOME_PAST_DAYS,
)
from foms.areas.production_base.service.ship_dates import (
    PANE_LATER,
    PANE_NONE,
    PANE_PAST,
    PANE_RECENT,
    SHIP_LOAD,
    STRIP_DAYS,
)
from foms.areas.production_base.service.steps import PRODUCTION_FINISHED_STAGE

#: 날짜 탭 왼쪽 띠에 서는 날 수. 오늘 출고는 이미 나가고 있어 내일부터 센다. 앞의 '지난 7일'과 뒤의 '그 뒤'까지
#: 13줄이고, 띠 칸 높이와 줄 나누기 CSS 가 이 13줄에 맞춰져 있다.
PRODUCTION_HOME_STRIP_DAYS = STRIP_DAYS
_BAR_ORDER = ('f', 'p', 'w', 'x')  # 막대 색 순서: 완료 · 작업 중 · 미정 · 안 온 도면(도면 · 컨펌 기다림)

#: '실측 전' 줄만 있는 날의 막대. 비워 두면 주문이 없는 날처럼 보여서 연한 조각 하나로 채운다.
PRE_SEG = {'k': 'm', 'x': 0, 'w': 100}

#: 알림 줄 행의 ``home_view``. 만들 것 · 기다림 · 제작 완료 어디에도 들지 않고, 건수는 '출고'가 아니라 '별도'로 센다.
NOTICE_VIEW = 'notice'

#: 장 머리와 띠 숫자 아래의 '별도 N'(별도 시공).
SEP_WORD = '별도'

#: '별도 N' 조각 표지. 틀이 청록으로 칠한다(home.css ``.is-sep`` · ``.fph-sep-n``).
SEP_KIND = 'sep'

#: 띠 · 장 머리의 'AS n' 조각. 출고 탭 날짜 단추의 'AS n' 과 같은 수이고, 틀이 보라로 칠한다.
AS_WORD = 'AS'
AS_KIND = 'as'


def _row_bar_kind(row: dict[str, Any]) -> str:
    """줄 순서(:func:`_make_sort_key`)가 쓰는 단계 갈래: 제작 완료 · 만드는 중 · 제작 대기 · 기다림. 막대 색은 :func:`_bar_kind`."""
    view = row.get('home_view')
    if view == 'done' or row.get('home_stage') == PRODUCTION_FINISHED_STAGE or row.get('fac_done'):  # 내 공장 완료도 완료 색
        return 'f'
    if view == 'prod':
        return 'w' if row.get('home_stage') == '제작 대기' else 'p'
    return 'x'


def _bar_kind(row: dict[str, Any]) -> str:
    """막대 조각 색. 줄에 크게 쓴 글과 같은 판정이라, 만드는 중이라도 지금 공정에 담당이 없으면(``stage_none``) 미정이다.

    담당 이름을 달지 않은 줄(표시 줄을 읽지 않은 날)은 단계로만 센다. 띠를 그리는 곳은 :func:`restripe` 로 다시 센다.
    """
    kind = _row_bar_kind(row)
    return 'w' if kind == 'p' and row.get('stage_none') else kind


def _bar_segs(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """막대 조각. SVG 가로 100 기준 좌표(x, w)이고 색 순서는 :data:`_BAR_ORDER`."""
    counts = dict.fromkeys(_BAR_ORDER, 0)
    for row in rows:
        counts[_bar_kind(row)] += 1
    segs: list[dict[str, Any]] = []
    x = 0.0
    for kind in _BAR_ORDER:
        if counts[kind]:
            width = round(100 * counts[kind] / len(rows), 2)
            segs.append({'k': kind, 'x': round(x, 2), 'w': width})
            x += width
    return segs


def restripe(days: dict[str, Any], marks: list[Any], today: datetime.date) -> None:
    """이미 읽은 표시 줄로 모든 날의 줄에 담당 이름을 달고 띠 막대를 다시 센다. 쿼리를 더하지 않는다.

    표시 줄을 화면의 생산 주문 전체로 넓게 읽은 전체 페이지(태블릿 새 흐름 · PC)만 부른다.
    """
    by_order: dict[int, list[Any]] = {}
    for mark in marks:
        by_order.setdefault(int(mark.order_id), []).append(mark)
    for bucket in [*days['strip'], *days['footer']]:
        rows = bucket.get('bar_rows') or []
        attach_part_holders([r for r in rows if 'part_holders' not in r], by_order, today)
        if rows:
            bucket['segs'] = _bar_segs(rows)


def _make_sort_key(row: dict[str, Any]) -> tuple[int, int]:
    """만들 것 줄 순서: 바뀐 것 먼저, 그다음 제작 대기 → 끝난 공정이 적은 것부터 → 검수 완료.

    가장 뒤처진 주문이 장 아래로 밀리지 않게 덜 간 것부터 세운다. 같은 자리는 들어온 행 순서 그대로다.
    PC · 폰 줄과 도면 카드의 주문 순서(``order_pos``)가 이 순서를 함께 쓴다.
    """
    done_steps = sum(1 for s in (row.get('home_steps') or []) if s.get('done'))
    return (0 if row.get('has_changes') else 1, -1 if _row_bar_kind(row) == 'w' else done_steps)


def ship_head_parts(ship: int, load: int, sep: int, lang: str = KO, *, as_n: int = 0) -> list[dict[str, str]]:
    """장 머리 건수 조각 ``[{'w': 글, 'k': '' | 'as' | 'sep'}]``.

    상차 · AS · 별도는 있을 때만 조각이 생기고, 모두 없으면 '출고 9건' 하나다. ``lang`` 은 글 언어.
    """
    tags = [{'w': t(word, lang, n=n), 'k': kind} for word, n, kind in (('상차 {n}', load, ''), ('AS {n}', as_n, AS_KIND), ('별도 {n}', sep, SEP_KIND)) if n]
    return [{'w': t('출고 {n}', lang, n=ship) if tags else t('출고 {n}건', lang, n=ship), 'k': ''}, *tags]


def ship_head_text(ship: int, load: int, sep: int, lang: str = KO, *, as_n: int = 0) -> str:
    """장 머리 건수 글. '출고 11 · 상차 1 · AS 7 · 별도 3', 나머지가 없으면 '출고 9건'(:func:`ship_head_parts` 를 잇는다)."""
    return ' · '.join(part['w'] for part in ship_head_parts(ship, load, sep, lang, as_n=as_n))


def bucket_words(key: str, today: datetime.date, *, past_hidden: int = 0, lang: str = KO) -> dict[str, str]:
    """장 열쇠(:func:`~ship_dates.pane_key`)에서 띠 한 줄과 장 머리 글 ``{label, sub, title, note}`` 를 만든다.

    숫자와 날은 두 말이 같고 낱말만 ``lang`` 을 따른다. 한글 화면과 영어 계정 그림(``lang_date``)이 함께 쓴다.
    """
    recent_from = today - datetime.timedelta(days=PRODUCTION_HOME_PAST_DAYS)
    if key == PANE_RECENT:
        span = f"{_md(recent_from)}~{_md(today)}"
        return {'label': t('지난 7일', lang), 'sub': span, 'title': t('지난 7일 {span}', lang, span=span), 'note': ''}
    if key == PANE_LATER:
        after = today + datetime.timedelta(days=PRODUCTION_HOME_STRIP_DAYS + 1)
        return {'label': t('그 뒤', lang), 'sub': f"{_md(after)}~", 'title': t('{md} 뒤', lang, md=_md(after)), 'note': ''}
    if key == PANE_PAST:
        note = t('더 오래된 {n}건은 안 보여요', lang, n=past_hidden) if past_hidden else ''
        return {'label': t('지난 출고일', lang), 'sub': t('{n}일 넘음', lang, n=PRODUCTION_HOME_PAST_DAYS),
                'title': t('지난 출고일 ({n}일 넘음)', lang, n=PRODUCTION_HOME_PAST_DAYS), 'note': note}
    if key == PANE_NONE:
        return {'label': t('출고일 없음', lang), 'sub': '', 'title': t('출고일 없음', lang), 'note': ''}
    day = datetime.date.fromisoformat(key)
    offset = (day - today).days
    when = t('내일', lang) if offset == 1 else f'D-{offset}'
    return {'label': _md(day), 'sub': f"{t(WEEKDAY_KO[day.weekday()], lang)} · {when}",
            'title': production_home_day(day, today, lang)['label'], 'note': ''}


def _md(day: datetime.date) -> str:
    """날 → 'M/D'(두 말이 같다)."""
    return f"{day.month}/{day.day}"


def _head_counts(rows: list[dict[str, Any]], notice_rows: list[dict[str, Any]], remake_rows: list[dict[str, Any]],
                 as_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """띠와 장 머리의 건수. 출고 화면의 그날 '출고' · '상차' · 'AS' · '별도'와 같은 숫자가 나오게 센다.

    - ``total``: 그날 선 줄 수. 빈 날 판정과 처음 여는 장 고르기에만 쓴다.
    - ``whole``: 띠 줄 뒤 숫자. 알림 줄과 AS 방문은 빼고, 상차는 실제로 만드는 일이라 센다.
    - ``ship``: 출고. 상차와 별도 시공을 빼되 상차이면서 별도인 줄은 한 번만 뺀다.
    - ``sep``: 별도. 알림 줄과 그날 별도 시공으로 판정된 줄이다.
    재시공과 방문이 아닌 AS 줄은 출고 탭이 그날 시공으로 세므로 출고에 더하고, 별도 시공으로 판정된 AS 줄은 별도로 옮긴다.
    """
    as_visit = sum(1 for r in as_rows if r.get('as_visit'))
    extra = len(remake_rows) + len(as_rows) - as_visit
    sep_rows = [r for r in rows if r.get('sep')]
    sep_extra = sum(1 for r in as_rows if r.get('sep_count'))
    load = sum(1 for r in rows if r.get('ship_kind') == SHIP_LOAD)
    ship = len(rows) - load - sum(1 for r in sep_rows if r.get('ship_kind') != SHIP_LOAD) + extra - sep_extra
    sep = len(notice_rows) + len(sep_rows) + sep_extra
    return {
        'total': len(rows) + len(notice_rows) + extra + as_visit, 'load': load, 'sep': sep, 'ship': ship, 'whole': len(rows) + extra,
        'tags': [{'w': word, 'n': n, 'k': kind} for word, n, kind in ((SHIP_LOAD, load, ''), (AS_WORD, as_visit, AS_KIND), (SEP_WORD, sep, SEP_KIND)) if n],
        'ship_head': ship_head_text(ship, load, sep, as_n=as_visit), 'ship_head_parts': ship_head_parts(ship, load, sep, as_n=as_visit),
        'as_visit': as_visit,
    }


def _bar(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """막대 조각과 막대에 든 줄. '실측 전' 줄은 만들 주문이 늦은 것이 아니라서 뺀다. 그 줄뿐인 날은 연한 조각 하나."""
    bar_rows = [r for r in rows if not r.get('home_pre')]
    if bar_rows:
        return {'segs': _bar_segs(bar_rows), 'bar_rows': bar_rows}
    return {'segs': [dict(PRE_SEG)] if rows else [], 'bar_rows': bar_rows}


def _row_groups(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """만들 것 · 남의 공장 · 기다림 · 제작 완료 묶음.

    내 공장 몫을 끝낸 두 공장 주문은 '제작 완료' 묶음에, 남의 공장 장만 있는 줄은 만들 것 끝 작은 머리 아래에 선다.
    """
    make_all = sorted((r for r in rows if r.get('home_view') == 'prod' and not r.get('fac_done')), key=_make_sort_key)
    return {
        'make': len(make_all), 'make_rows': [r for r in make_all if not r.get('fac_elsewhere')],
        'elsewhere_rows': [r for r in make_all if r.get('fac_elsewhere')],
        'wait_rows': [r for r in rows if r.get('home_view') == 'wait'],
        'done_rows': [r for r in rows if r.get('home_view') == 'done' or r.get('fac_done')],
    }


def home_bucket(key: str, words: dict[str, str], rows: list[dict[str, Any]], today: datetime.date,
                visits: dict[str, list[dict[str, Any]]], **flags: Any) -> dict[str, Any]:
    """띠 한 줄 + 오른쪽 한 장.

    Args:
        key: 장 열쇠.
        words: :func:`bucket_words` 의 글.
        rows: 그 장에 선 행(알림 줄 포함).
        today: KST 오늘.
        visits: ``{'remake': 재시공 줄, 'asvisit': AS 줄}``.
        flags: 장마다 다른 값. ``wait_head``(기다림 머리의 마감 글, 하루 장과 출고일 없음 장만) · ``show_day``(여러 날 장은
            칸마다 마감을 쓴다) · ``as_nodate_rows`` · ``as_delivery_rows`` · ``is_weekend`` · ``hidden``.
    """
    notice_rows = [r for r in rows if r.get('home_view') == NOTICE_VIEW]  # 할 일이 아니라서 막대와 도면 글에 넣지 않는다
    rows = [r for r in rows if r.get('home_view') != NOTICE_VIEW]
    remake_rows, as_rows = visits.get('remake') or [], visits.get('asvisit') or []
    bucket = {
        'key': key, **words, **_bar(rows), **_head_counts(rows, notice_rows, remake_rows, as_rows), **_row_groups(rows),
        'notice_rows': notice_rows, 'remake_rows': remake_rows, 'as_rows': as_rows,
        'as_nodate_rows': [],  # 'AS · 날짜 미정' 묶음. 어떤 숫자에도 들지 않는다
        'as_delivery_rows': [],  # 'AS · 영업/택배' 묶음. 출고 표에 없는 주문이라 어떤 숫자에도 들지 않는다
        'is_today': False, 'is_weekend': False, 'show_day': False, 'hidden': 0,
        'arrival': arrival_line(rows, today), 'wait_head': None,
    }
    bucket.update(flags)
    if all(r.get('home_pre') for r in bucket['wait_rows']):  # 기다림이 없거나 도면 마감이 없는 '실측 전' 줄뿐이다
        bucket['wait_head'] = None
    return bucket
