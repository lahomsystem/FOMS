"""생산팀 첫 화면 탭 "날짜"(안 3) 읽기 모델 — 설계서 §12.3. :mod:`production_home_read_model` 에서 옮겼다(파일 500줄 래칫).

import 는 한 방향(이 모듈 → ``production_home_read_model``)만 — 거꾸로 import 하면 순환이 된다.
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.datetime_kst import get_today_kst
from foms.services.production.cancel_rows import attach_cancel, cancel_on_day
from foms.services.production.drawing_arrival import (
    NO_DATE_WAIT_HEAD,
    arrival_line,
    deadline_fields,
    drawing_deadline,
    wait_head_for_day,
)
from foms.services.production.part_holders import attach_part_holders
from foms.services.production.pc_view import attach_late_rows, attach_pc_rows, pc_due
from foms.services.production.date_panes import apply_group, group_on
from foms.services.production.factory_home import regroup_factory_row
from foms.services.production.lang import KO, t
from foms.services.production.separate_rows import sep_on
from foms.services.production.ship_dates import (
    PANE_LATER, PANE_NONE, PANE_PAST, PANE_RECENT, SHIP_LOAD, STRIP_DAYS, more_slots, pane_key, pane_slots, row_due,
)
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE
from foms.services.production.home_day import _WEEKDAY_KO
from foms.services.production_home_read_model import (
    PRODUCTION_HOME_PAST_DAYS,
    production_home_day,
    production_home_day_plain,
)


#: 날짜 탭 왼쪽 띠에 서는 날 수 — **내일부터**(사장님 2026-11-25 "당일은 이미 시공 중 … 내일 부터"). 앞에 '지난 7일'(오늘까지),
#: 뒤에 '그 뒤' 한 줄씩 붙어 13줄(줄 수는 그대로 — 띠 칸 높이 · 줄 나누기 CSS 가 13줄을 잰다).
PRODUCTION_HOME_STRIP_DAYS = STRIP_DAYS
_BAR_ORDER = ('f', 'p', 'w', 'x')  # 막대 색 순서: 완료 · 작업 중 · 미정 · 안 온 도면(도면·컨펌 기다림)
#: '실측 전' 줄만 있는 날의 막대 — 연한 조각 하나(가로 전부, home.css ``rect.is-m`` = 그 줄 바탕과 같은 막힘 옅은 주황 — 사장님 2026-12-02 답 201
#: "연한 조각 하나를 넣어 주문이 있는 날임을 보이게"). 만들 주문이 섞인 날은 지금 조각 그대로('실측 전' 줄은 조각에서 빠진다 — 답 110).
PRE_SEG = {'k': 'm', 'x': 0, 'w': 100}
#: 알림 줄 행의 ``home_view`` — 만들 것 · 기다림 · 제작 완료 어디에도 안 든다. 숫자는 '출고'가 아니라 따로 '별도 N'(:func:`_home_bucket`).
NOTICE_VIEW = 'notice'
#: 장 머리 · 띠 숫자 아래 '별도 N'(별도 시공 — 설계서 2026-12-03-separate-install-count §9.1, 사장님 답 "별도로 합치기": 옛 '시공 N'을 합쳤다).
SEP_WORD = '별도'
#: '별도 N' 조각 표지 — 틀이 청록으로 칠한다(home.css ``.is-sep`` · ``.fph-sep-n``).
SEP_KIND = 'sep'
#: 띠 · 장 머리 'AS n' 조각(출고 탭 날짜 단추 'AS n' 과 같은 수 — 12-22 시안 ③). ``k`` 'as' 는 틀이 보라로 칠한다.
AS_WORD = 'AS'
AS_KIND = 'as'


def _row_bar_kind(row: dict[str, Any]) -> str:
    """줄 순서(:func:`_make_sort_key`)가 쓰는 단계 갈래 — 제작 완료 · 만드는 중 · 제작 대기 · 기다림. 막대 색은 :func:`_bar_kind`."""
    view = row.get('home_view')
    if view == 'done' or row.get('home_stage') == PRODUCTION_FINISHED_STAGE or row.get('fac_done'):  # 내 공장 완료(2공장, §4-14)도 완료 색
        return 'f'
    if view == 'prod':
        return 'w' if row.get('home_stage') == '제작 대기' else 'p'
    return 'x'


def _bar_kind(row: dict[str, Any]) -> str:
    """막대 조각 색 — 줄 큰 글과 같은 판정(사장님 2026-11-29 답 67 "막대를 줄과 같게 셈"): 만드는 중이라도 지금 공정에 담당이 없으면
    ('재단 미정' — ``stage_none``, :mod:`~foms.services.production.part_holders`) 미정, 담당이 있으면 작업 중. 제작 대기 = 미정 · 완료 ·
    안 온 도면은 그대로. 칸 아래 이름을 안 단 줄(표시 줄을 안 읽은 날)은 단계로만 센다 — 띠를 그리는 곳은 :func:`restripe` 로 다시 센다."""
    kind = _row_bar_kind(row)
    return 'w' if kind == 'p' and row.get('stage_none') else kind


def _bar_segs(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """막대 조각 — SVG 가로 100 기준 좌표(x, w), 색 순서 :data:`_BAR_ORDER`."""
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
    """띠 막대를 줄과 같은 판정으로 다시 센다(답 67) — 이미 읽은 표시 줄(화면 생산 주문 전체, 쿼리 0)로 모든 날 줄에 칸 아래 이름
    (``stage_none``)을 달고 조각을 다시 짓는다. 띠를 그리는 전체 페이지(태블릿 새 흐름 · PC)만 부른다 — 표시 줄을 넓게 읽은 때만."""
    by_order: dict[int, list[Any]] = {}
    for mark in marks:
        by_order.setdefault(int(mark.order_id), []).append(mark)
    for bucket in [*days['strip'], *days['footer']]:
        rows = bucket.get('bar_rows') or []
        attach_part_holders([r for r in rows if 'part_holders' not in r], by_order, today)
        if rows:
            bucket['segs'] = _bar_segs(rows)


def _make_sort_key(row: dict[str, Any]) -> tuple[int, int]:
    """만들 것 줄 순서 — 바뀐 것 먼저, 그다음 덜 간 것부터: 제작 대기(손도 안 댐) → 만드는 중(끝난 공정이 적은 것부터) → 검수 완료.

    UI 평가 G1(사장님 2026-11-28 "줄 순서"): 예전 '많이 간 것부터'는 가장 뒤처진 주문(내일 출고인데 재단 3장 남음 · 제작 대기)을 장
    아래로 보냈다. 같은 자리는 들어온 행 순서 그대로(안정 정렬). PC · 폰 줄과 도면 카드 판 주문 순서(``order_pos``)가 이 순서를 같이 쓴다.
    """
    done_steps = sum(1 for s in (row.get('home_steps') or []) if s.get('done'))
    return (0 if row.get('has_changes') else 1, -1 if _row_bar_kind(row) == 'w' else done_steps)


def ship_head_parts(ship: int, load: int, sep: int, lang: str = KO, *, as_n: int = 0) -> list[dict[str, str]]:
    """장 머리 건수 조각 ``[{'w': 글, 'k': '' | 'sep'}]`` — '출고 11' · '상차 1' · '별도 3'(상차 · 별도가 있을 때만 조각, 둘 다 없으면
    '출고 9건' 하나). '별도' 조각만 ``k`` 'sep' — 틀이 그 조각만 청록으로 칠한다(설계서 §9.1). ``lang`` = 글 언어."""
    tags = [{'w': t(word, lang, n=n), 'k': kind} for word, n, kind in (('상차 {n}', load, ''), ('AS {n}', as_n, AS_KIND), ('별도 {n}', sep, SEP_KIND)) if n]
    return [{'w': t('출고 {n}', lang, n=ship) if tags else t('출고 {n}건', lang, n=ship), 'k': ''}, *tags]


def ship_head_text(ship: int, load: int, sep: int, lang: str = KO, *, as_n: int = 0) -> str:
    """장 머리 건수 글 — '출고 11 · 상차 1 · AS 7 · 별도 3', 상차 · AS 방문 · 별도가 없으면 '출고 9건'(:func:`ship_head_parts` 를 잇는다).
    'AS n' = 출고 탭 날짜 단추 'AS n' 과 같은 AS 방문 줄 수(12-22 시안 ③)."""
    return ' · '.join(part['w'] for part in ship_head_parts(ship, load, sep, lang, as_n=as_n))


def bucket_words(key: str, today: datetime.date, *, past_hidden: int = 0, lang: str = KO) -> dict[str, str]:
    """띠 한 줄 · 장 머리 글 ``{label, sub, title, note}`` — 장 열쇠(:func:`~ship_dates.pane_key`)에서. 숫자 · 날은 두 말이 같고 낱말만
    ``lang``(설계서 2026-12-03 답 256 "12/3 (Thu) 그대로"). 첫 화면이 그릴 때(한글)와 영어 계정 그림(``lang_date``)이 같이 쓴다."""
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
    return {'label': _md(day), 'sub': f"{t(_WEEKDAY_KO[day.weekday()], lang)} · {when}",
            'title': production_home_day(day, today, lang)['label'], 'note': ''}


def _md(day: datetime.date) -> str:
    """날 → 'M/D'(두 말이 같다)."""
    return f"{day.month}/{day.day}"


def _home_bucket(key: str, label: str, sub: str, title: str, rows: list[dict[str, Any]], today: datetime.date,
                 remake_rows: list[dict[str, Any]] | None = None, as_rows: list[dict[str, Any]] | None = None,
                 **flags: Any) -> dict[str, Any]:
    """띠 한 줄 + 오른쪽 한 장. 막대는 SVG 가로 100 기준 좌표(x, w) — 템플릿에 인라인 style 을 쓰지 않으려고.

    ``arrival`` = 도면 글(띠 '도면 5/6 마감 지남' · 장 제목 '도면 5/6 내려옴', 주문이 없으면 None — 설계서
    2026-11-22-production-drawing-arrival-upgrade §5-1 · §5-2). ``wait_head`` = 기다림 묶음 머리의 마감 글(하루 장 · 시공일 없음 장만,
    ``flags`` 로 받는다). 여러 날 장(지난 7일 · 그 뒤 · 지난 시공일)은 머리 대신 칸마다 마감을 쓴다(``show_day``).
    """
    notice_rows = [r for r in rows if r.get('home_view') == NOTICE_VIEW]  # '시공만' 알림 줄 — 할 일이 아니라 막대 · 도면 글 밖
    rows = [r for r in rows if r.get('home_view') != NOTICE_VIEW]
    remake_rows, as_rows = remake_rows or [], as_rows or []
    as_visit = sum(1 for r in as_rows if r.get('as_visit'))  # AS 방문 줄 — 출고 탭처럼 출고가 아니라 'AS n' 으로 센다(12-22 시안 ③)
    extra = len(remake_rows) + len(as_rows) - as_visit  # '재시공' · 'AS' 묶음 줄 — 출고 탭이 그날 시공으로 세는 것(출고 · 띠 전체 · 빈 날 판정에만 든다)
    total = len(rows) + len(notice_rows) + extra + as_visit  # 그 날에 선 줄 수 — 빈 날('없음' · '이 날은 출고가 없어요') 판정 · 처음 여는 장 고르기만
    # "실측 전" 줄(home_pre)은 건수 · 도면 x/n 에는 세되 막대 조각(안 온 도면 = 빨강)에서는 뺀다 — 사장님 2026-12-01 답 110
    # "실측 전 줄은 빨강에서 빼기"(만들 주문이 늦었을 때만 빨강). 기다림 묶음 머리 마감 글도 그 줄뿐이면 안 쓴다(아래).
    # 그 줄뿐인 날은 막대가 비어 주문이 없는 날처럼 보였다 → 연한 조각 하나(PRE_SEG — 사장님 2026-12-02 답 201, 빨강 · 마감 경고 밖 그대로)
    bar_rows = [r for r in rows if not r.get('home_pre')]
    segs = _bar_segs(bar_rows) if bar_rows else ([dict(PRE_SEG)] if rows else [])
    # 2공장(설계서 2026-11-23 §4-13 · §4-14, factory_home 이 단 칸 — 2공장 그림이 꺼지면 칸이 없어 지금 그대로): 내 공장 완료가
    # 살아 있는 섞인 주문은 '제작 완료' 묶음으로, 남의 공장 장만 있는 줄은 만들 것 묶음 끝 작은 머리 아래(elsewhere_rows)로.
    make_all = sorted((r for r in rows if r.get('home_view') == 'prod' and not r.get('fac_done')), key=_make_sort_key)
    make_rows = [r for r in make_all if not r.get('fac_elsewhere')]
    # 장 머리 건수 글 — 상차일에 놓인 지방 주문은 따로 '출고 9 · 상차 1'(사장님 2026-12-01 답 115: '출고' 숫자가 출고 화면 그날 건수와
    # 같아지게). 별도 시공(설계서 2026-12-03-separate-install-count §9.1 — 사장님 답 "별도로 합치기": 옛 '시공 1'을 합쳤다)은 따로 '별도 3'
    # = 알림 줄(지방 시공만 하는 날 + 시작 전 외주 시공 주문) + 그 장의 날에 별도로 판정된 행(협력사 지방 시공 · 시작한 외주 시공 ·
    # 상차일 = 시공일인 지방 주문 — 답 "별도로 세고 둘 다 적기" = '상차 1 · 별도 1'). '출고' = 행 − 상차 − 상차가 아닌 별도 행(두 번 빼지 않게)
    # — 같은 날 출고 화면 '출고' · '별도'와 같다(같은 판정 separate_install.judge). 둘 다 없는 장은 지금처럼 '출고 N건'.
    # 띠 줄 뒤 숫자(whole) = 그날 주문 수에서 알림 줄만 뺀 수 — 상차는 다시 센다(사장님 2026-12-01 "상차는 실제 생산 하는거니깐 카운팅을
    # 같이 해야" · 답 "'상차 1' 글은 남기기"). 외주 알림 줄이 행에서 빠진 만큼 준다(목업 9 / 14 → 9 / 13). 그 아래 작은 글 한 줄(tags) =
    # '상차 1'(숫자 안) '별도 3'(숫자 밖 · 청록) — 같은 날 "글을 줄여 한 줄로"('포함' 꼬리 · 조각 사이 점을 뺐다).
    # 만들 것(상차 주문도 센다 · 알림 줄은 안 든다) · 막대 · 도면 x/n 은 그대로.
    sep_rows = [r for r in rows if r.get('sep')]
    load, sep = sum(1 for r in rows if r.get('ship_kind') == SHIP_LOAD), len(notice_rows) + len(sep_rows)
    ship = len(rows) - load - sum(1 for r in sep_rows if r.get('ship_kind') != SHIP_LOAD)
    # 재시공 · AS 줄은 출고에 더한다(12/22 출고 탭 17 = 생산 15 + 재시공 1 + AS 1). 별도 시공으로 판정된 AS 줄(sep_count)은 출고 대신 별도로 센다.
    sep_extra = sum(1 for r in as_rows if r.get('sep_count'))
    ship, sep = ship + extra - sep_extra, sep + sep_extra
    bucket = {
        'key': key, 'label': label, 'sub': sub, 'title': title, 'total': total, 'segs': segs, 'bar_rows': bar_rows,
        'load': load, 'sep': sep, 'ship': ship, 'whole': len(rows) + extra,
        'tags': [{'w': word, 'n': n, 'k': kind} for word, n, kind in ((SHIP_LOAD, load, ''), (AS_WORD, as_visit, AS_KIND), (SEP_WORD, sep, SEP_KIND)) if n],
        'ship_head': ship_head_text(ship, load, sep, as_n=as_visit), 'ship_head_parts': ship_head_parts(ship, load, sep, as_n=as_visit),
        'as_visit': as_visit,
        'make': len(make_all), 'make_rows': make_rows, 'elsewhere_rows': [r for r in make_all if r.get('fac_elsewhere')],
        'wait_rows': [r for r in rows if r.get('home_view') == 'wait'],
        'done_rows': [r for r in rows if r.get('home_view') == 'done' or r.get('fac_done')], 'notice_rows': notice_rows,
        'remake_rows': remake_rows, 'as_rows': as_rows,
        'as_nodate_rows': [],  # 'AS · 날짜 미정' 묶음 — 날짜 장만 flags 로 받는다. 어떤 숫자에도 안 든다(설계서 2026-12-24 5절)
        'as_delivery_rows': [],  # 'AS · 영업/택배' 묶음(2026-12-28) — 출고 표에 없는 주문이라 어떤 숫자에도 안 든다
        'is_today': False, 'is_weekend': False, 'show_day': False, 'note': '', 'hidden': 0,
        'arrival': arrival_line(rows, today), 'wait_head': None,
    }
    bucket.update(flags)
    if all(r.get('home_pre') for r in bucket['wait_rows']):  # 기다림이 없거나 "실측 전" 줄뿐(도면 마감이 없는 주문, 답 110)
        bucket['wait_head'] = None
    return bucket


def _pane_row(row: dict[str, Any], day: datetime.date | None, today: datetime.date) -> dict[str, Any]:
    """그 장에 설 행 — 장의 날이 행의 판정 날과 같으면 행 그대로, 다르면(시공일이 여럿인 주문의 둘째 장부터) 그 장의 날로
    다시 센 얕은 사본(사장님 2026-11-25 검토 "장마다 그 날"): 판정 날 · 시공일 표 · 도면 마감 · PC 칸(쿼리 0).

    다른 날이 서는 것은 시공일로 놓인 주문뿐이라(상차 · 희망일은 날이 하나) 장의 날이 곧 그 장의 진짜 시공일이다.

    날짜 나눔 행(:mod:`~foms.services.production.date_panes`)은 장의 날이 판정 날과 같아도 사본을 만들어 그 날 묶음을 싣는다 —
    품목 글은 그 날 제품만, 그 날 완료 표시가 살아 있으면 '제작 완료' 칸(설계서 2026-12-17-split-date-production §8-1).
    """
    group = group_on(row, day)
    if group is None and (day is None or day == row_due(row)):
        return row
    copy = dict(row)
    if day is not None and day != row_due(row):
        head = production_home_day(day, today)
        copy.update(ship_due=day, build_day=day, day_label=head['label'], day_sub=head['sub'], day_is_today=head['is_today'])
        copy['sep'] = sep_on(row, day)  # 별도 시공 표(배지 · '별도' 셈)도 그 장의 날로 — 날마다 판정이 다를 수 있다(품목 표시 · 지방 상차)
        if (row.get('ship_mark') or {}).get('sub'):  # 지방 상차 표(상차일 기준)의 시공일 글도 그 장의 시공일로(2026-11-27)
            copy['ship_mark'] = {**row['ship_mark'], 'build_md': production_home_day_plain(day, today)}
        if 'dw_state' in row:  # 기다림 행만 마감 칸이 있다(attach_drawing_arrival)
            copy.update(deadline_fields(drawing_deadline(day), today))
        if 'pc_due' in row:  # PC 응답만 PC 칸이 있다(attach_pc_rows)
            attach_pc_rows([copy], today)
        elif 'pc_late' in row:  # 태블릿 · 폰 늦음 글(attach_late_rows — UI 평가 B1)도 그 장의 날로
            attach_late_rows([copy], today)
    if group is not None:
        apply_group(copy, group)
        regroup_factory_row(copy, group.keys, group.uids)  # 공장 칩 · 공장별 도면 수도 그 날 몫만(2026-12-16 운영 6385)
        if 'pc_due' in row:  # PC 시공일 칸 외 n 도 그 날 묶음으로(판정 날과 같은 장은 위에서 다시 안 센다 — F5)
            attach_pc_rows([copy], today)
    return copy


def _notice_sub(row: dict[str, Any], load: datetime.date, today: datetime.date) -> str:
    """알림 줄 상차 표 꼬리 — 상차일이 지났으면 제작 완료 '함' · 아직이면 '지남', 오늘 · 앞날이면 빈 글(:func:`_notice_row`)."""
    if load >= today:
        return ''
    return '함' if row.get('home_view') == 'done' else '지남'


def _notice_row(row: dict[str, Any], day: datetime.date, today: datetime.date) -> dict[str, Any]:
    """상차일에 놓인 지방 주문의 시공만 하는 날(``build_only_days``) 장에 설 알림 줄 — 사장님 2026-11-29 "생산 30일엔 클릭 안되게
    (시공만 30일 임을 알려주고, 26일 상차 했음을 알려주게)".

    누구 것인지(이름 · 번호 · 품목)와 그 날 시공일 표, 상차 표 ``notice`` = ``{'k': '상차', 'md': '11/26', 'sub': '함' | '지남' | ''}``
    (상차일이 지났으면 제작 완료(``home_view`` 'done' — 늦음 규칙 ``late_rule`` 과 같은 판정)는 '함', 아직 만드는 중 · 기다림 · 실측 전은
    '지남' — 사장님 2026-11-29 답 "만드는 중이면 '지남'", 상차일 장의 '늦음 … 지남'과 같은 말. 오늘 · 앞날이면 날만)만 싣는다 —
    링크 · 공정 · 담당 · 늦음 · 바뀜 칸이 없는 새 행(이미 읽은 행에서, 쿼리 0).
    """
    load = row['ship_days'][0]  # build_only_days 가 있는 행 = 상차일 하나에 놓인 행(ship_dates ① 갈래)
    return _notice_base(row, day, today, {'k': SHIP_LOAD, 'md': f"{load.month}/{load.day}", 'sub': _notice_sub(row, load, today)})


def _out_notice_row(row: dict[str, Any], day: datetime.date, today: datetime.date) -> dict[str, Any]:
    """시작 전 외주 시공 주문(``separate_rows.split_separate`` 가 행에서 뺀 것 · 외주 "실측 전" 줄)의 그 시공일 장 알림 줄 — 설계서
    2026-12-03-separate-install-count §9.2(사장님 답 "협력사 것만 만듭니다" — 외주 시공은 생산 탭에서 알림 줄로만). 지방 알림 줄과 같은 꼴 ·
    같은 묶음('시공만', 답 §12-12 "'시공만' 묶음에 같이")이고, 오른쪽에 상차 표 대신 외주 이름(``notice.who``), 줄에 '외주 시공' 배지."""
    view = sep_on(row, day) or {}
    return _notice_base(row, day, today, {'k': '', 'md': '', 'sub': '', 'who': view.get('who') or ''})


def _notice_base(row: dict[str, Any], day: datetime.date, today: datetime.date, mark: dict[str, Any]) -> dict[str, Any]:
    """알림 줄 행 — 누구 것인지(이름 · 번호 · 품목) · 그 날 시공일 표 · 오른쪽 표(``notice`` — 상차 표 또는 외주 이름) · 종류 배지(``sep`` —
    '지방 상차' · '외주 시공', 그 날 판정 그대로)만. 링크 · 공정 · 담당 · 늦음 · 바뀜 칸이 없는 새 행(이미 읽은 행에서, 쿼리 0)."""
    head = production_home_day(day, today)
    notice: dict[str, Any] = {
        'id': row['id'], 'customer_name': row.get('customer_name'), 'v3_product_label': row.get('v3_product_label') or '품목 없음',
        'home_view': NOTICE_VIEW, 'structured_data': {}, 'ship_days': [day], 'ship_due': day, 'build_day': day, 'ship_mark': None,
        'day_label': head['label'], 'day_sub': head['sub'], 'day_is_today': head['is_today'], 'notice': mark,
        'sep': sep_on(row, day),
    }
    notice['pc_due'] = pc_due(notice, today)  # PC ① 시공일 칸(그 날만 — 외 n · 옛 날 · 늦음 없음)
    return notice


def _place_revisits(revisit_rows: list[dict[str, Any]] | None, by_key: dict[str, list[dict[str, Any]]],
                    today: datetime.date) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """재시공 · AS 줄을 장 열쇠별 ``{'remake': [...], 'asvisit': [...]}`` 로 — 둘 다 그날 장 · 지난 7일 · 그 뒤 장에
    (사장님 2026-12-21 "다 넣는데" · 2026-12-22 시안 ②). 그 장에 같은 주문 줄이 이미 있으면 뺀다(같은 날만 견준다 — 여러 날 장은 날마다 다른 일이다)."""
    visits: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in revisit_rows or []:
        day, view = row['build_day'], row['home_view']
        key = pane_key(day, today)
        if key != day.isoformat() and key not in (PANE_RECENT, PANE_LATER):  # 오늘은 '지난 7일' 장
            continue
        if all(r.get('id') != row['id'] or (r.get('ship_due') or r.get('build_day')) != day for r in by_key.get(key, [])):
            visits.setdefault(key, {'remake': [], 'asvisit': []})[view].append(row)
    return visits


def _place_orders(rows: list[dict[str, Any]], today: datetime.date) -> dict[str, list[tuple[datetime.date, dict[str, Any]]]]:
    """주문 줄을 출고일 장에 놓는다 — 지난 7일 · 그 뒤 장은 출고 탭처럼 시공하는 날마다 한 줄(``again`` = 도면 카드는 한 번만)."""
    placed: dict[str, list[tuple[datetime.date, dict[str, Any]]]] = {}
    for row in rows:
        for key, day in pane_slots(row, today):
            placed.setdefault(key, []).append((day or datetime.date.min, _pane_row(row, day, today)))
        for key, day, again in more_slots(row, today):
            placed.setdefault(key, []).append((day, {**_pane_row(row, day, today), 'again': again}))
    return placed


def _nodate_not_in(nodate: list[dict[str, Any]], day_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """'AS · 날짜 미정' 줄 가운데 그 장에 아직 없는 것 — 이미 선 주문은 두 번 세우지 않는다(AS 묶음과 같은 규칙)."""
    here = {r.get('id') for r in day_rows}
    return [r for r in nodate if r['id'] not in here]


def _place_cancels(cancel_rows: list[dict[str, Any]], today: datetime.date) -> dict[str, list[dict[str, Any]]]:
    """취소 줄 — 취소 전 놓였을 장마다(최근 취소 먼저, 숫자 밖)."""
    gone: dict[str, list[dict[str, Any]]] = {}
    for row in cancel_rows:
        for key, day in pane_slots(row, today):
            gone.setdefault(key, []).append(cancel_on_day(row, day, today))
    return gone


def _split_revisits(revisit_rows: list[dict[str, Any]], by_key: dict[str, list[dict[str, Any]]], today: datetime.date) -> tuple[Any, ...]:
    """재시공 · AS 줄을 놓는 자리로 가른다 — ('날짜 미정' 줄, 장마다 재시공 · AS, 장마다 영업/택배, 날마다 보이는 영업/택배 줄)."""
    nodate = [r for r in revisit_rows if r.get('as_nodate')]  # 날이 없는 줄 — 놓을 날이 없어 날짜 장마다 같은 묶음으로 단다
    delivery = [r for r in revisit_rows if r.get('as_delivery')]
    visits = _place_revisits([r for r in revisit_rows if not r.get('as_nodate') and not r.get('as_delivery')], by_key, today)
    handed = _place_revisits([r for r in delivery if not r['as_every_day']], by_key, today)
    return nodate, visits, handed, [r for r in delivery if r['as_every_day']]


def _delivery_on(key: str, dated: dict[str, dict[str, list[dict[str, Any]]]], every_day: list[dict[str, Any]],
                 here: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """그 장의 'AS · 영업/택배' 줄 — 전달하는 날이 그 장인 줄, 그 뒤에 날마다 보이는 줄. 여러 날 장에는 날마다 보이는 줄을 안 단다."""
    rows = (dated.get(key) or {}).get('asvisit') or []
    return rows if key in (PANE_RECENT, PANE_LATER, PANE_PAST, PANE_NONE) else [*rows, *_nodate_not_in(every_day, here)]


def _chosen_pane(selected: Any, today: datetime.date) -> str:
    """주소 ``day=`` 가 가리키는 장 열쇠. 오늘과 지난 7일은 날마다 선 줄이 없고 '지난 7일' 장에 들어 있다.

    어제 그린 화면에서 누른 '내일' 줄이 오늘이다(날이 바뀐 아침, 2027-01-01). 그 밖의 글자는 그대로 돌려준다.
    """
    key = str(selected or '')
    try:
        day = datetime.date.fromisoformat(key)
    except ValueError:
        return key
    return PANE_RECENT if pane_key(day, today) == PANE_RECENT else key


def production_home_days(
    rows: list[dict[str, Any]], today: datetime.date | None = None, selected: Any = None, *, past_hidden: int = 0,
    focus_order: int | None = None, pre_rows: list[dict[str, Any]] | None = None,
    cancel_rows: list[dict[str, Any]] | None = None, out_rows: list[dict[str, Any]] | None = None,
    revisit_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """탭 "날짜"(안 3, 사용자 11-10 "3안으로"): 왼쪽 2주 띠(출고일마다 막대 + 도면 글 + 만들 것/전체 · 상차 N 포함 · 별도 N) + 오른쪽 고른 날.

    주문은 출고일(:mod:`foms.services.production.ship_dates` — 출고 화면과 같은 날 · 지방 상차 예정일, 사장님 2026-11-25)로 놓는다:
    내일 이후 출고일마다 그 날 줄에(시공일이 여럿이면 남은 날마다, 장마다 그 날로 판정 · 표시 — 지난 7일 · 그 뒤 장은 지난 날까지 날마다, 12-22), 남은 날이 없으면 가장 늦은 지난 날
    (오늘 포함) 하나에. 띠 = 지난 7일(오늘까지, 한 줄) · **내일부터** ``PRODUCTION_HOME_STRIP_DAYS`` 일 · 그 뒤(한 줄) — 오늘
    출고는 이미 나가고 있어 날 줄이 없다(사장님 2026-11-25). 띠 아래 = 지난 출고일(7일 넘음) · 출고일 없음. 오른쪽은 **그날
    출고 주문만**(설계서 2026-11-22-production-drawing-arrival-upgrade §5-2 — 사장님 "당일 것만"): 도면·컨펌 기다림(작은 칸 +
    막힌 까닭 · 담당) → 만들 것(제작 대기~검수 완료·보류, 큰 줄) → 제작 완료(작은 칸). ``selected`` 가 없거나 모르는 값이면 내일
    (내일이 비었으면 일이 있는 가장 가까운 장).

    ``focus_order``(주소 ``order=`` · 옛 ``focus_order=`` — 알림 · 검색 · 주문 목록 바로가기, 설계서 2026-11-21-production-pc-viewer
    §9-10): ``selected`` 가 없거나 모르는 값이면 그 주문이 선 첫 장을 고르고, 그 행에 ``home_focus`` 를 켠다(줄 테두리). 장 고르기는
    사용자가 고른 것과 같이 친다(``auto`` False — [다시 받기]가 그 날을 지킨다). 그 주문이 행에 없으면 지금처럼 고른다.

    ``pre_rows`` = 실측 단계 "실측 전" 줄(:mod:`foms.services.production.pre_measure`, 사장님 2026-11-29 답 61) — 그날 장에만,
    기다림 칸 맨 뒤에 선다. 장 · 띠의 출고 건수 · 도면 x/n 에 같이 센다(출고 화면과 같은 숫자), 만들 것에는 안 센다. 막대 조각 ·
    마감 경고(장 머리 빨강 · 기다림 머리 '마감 … 지났어요')에서는 뺀다(사장님 2026-12-01 답 110 "실측 전 줄은 빨강에서 빼기").

    상차일에 놓인 지방 주문(``ship_dates`` — 상차일이 지났어도)의 다른 시공일 장(그날 장만)에는 '시공만' 알림 줄(:func:`_notice_row`,
    장의 ``notice_rows``) — '출고'가 아니라 따로 '별도 N'으로 센다(사장님 2026-12-01 '시공 N' → 2026-12-03 답 "별도로 합치기"), 만들 것 ·
    막대 · 도면 x/n · 카드에는 안 든다.

    ``out_rows`` = 공정을 시작하기 전인 외주 시공 주문(``separate_rows.split_separate`` 가 행에서 뺀 것, 설계서 2026-12-03-separate-install-count
    §9.2 · 답 §12-10 "시작 전에만 빼기") — 그 시공일 장(그날 장만)에 같은 '시공만' 묶음의 외주 알림 줄(:func:`_out_notice_row`, 답 §12-12).
    외주 시공 주문의 "실측 전" 줄(``pre_rows`` 의 ``sep_out``)도 기다림 칸 대신 같은 알림 줄로 선다(§9.3).

    ``cancel_rows`` = 생산으로 넘어온 뒤 취소된 주문(:mod:`foms.services.production.cancel_rows`, 사장님 2026-12-01 "가.") — 취소 전 놓였을
    장마다(같은 :func:`pane_slots`, 여러 날 장 · 출고일 없음 장 포함) 맨 아래 '취소' 묶음(장의 ``cancel_rows``) + 띠 숫자 아래 '취소 N'.
    어떤 숫자 · 막대 · 처음 여는 장 고르기에도 안 든다.

    ``revisit_rows`` = 출고 탭이 그날 시공으로 세는 '재시공' · 'AS' 줄(:mod:`foms.services.production.revisit_rows`, 12-21) — 그날 장의 두 묶음
    (:func:`_place_revisits`). 날이 없는 'AS · 날짜 미정' 줄(``as_nodate``)은 날짜 장마다 같은 묶음(``as_nodate_rows``)으로 달고 어떤 숫자에도 안 든다.
    영업/택배 줄(``as_delivery``)은 전달하는 날 장에, 날이 없으면 날짜 장마다 ``as_delivery_rows`` 로 달고 역시 숫자 밖이다.
    장 머리 '출고' · 띠 전체 · 빈 날 판정에만 들고, 만들 것 · 막대 · 도면 x/n · 기다림에는 안 든다.
    """
    today = today or get_today_kst()
    focus_row = next((r for r in rows if r.get('id') == focus_order), None) if focus_order is not None else None
    if focus_row is not None:
        focus_row['home_focus'] = True  # 장마다 다시 센 사본도 테두리를 같이 갖게 놓기 전에 켠다
    placed = _place_orders(rows, today)
    pre = [row for row in pre_rows or [] if not row.get('sep_out')]  # 외주 시공 주문의 "실측 전" 줄은 아래 외주 알림 줄로(§9.3)
    for row in pre:
        for key, day in pane_slots(row, today):
            if day is not None and key == day.isoformat():  # 그날 장만(여러 날 장 · 출고일 없음 장에는 안 선다)
                placed.setdefault(key, []).append((day, _pane_row(row, day, today)))
    for row in [*rows, *pre]:  # '시공만' 알림 줄 — 그날 장만(지난 7일 · 그 뒤 장에는 안 선다)
        for day in row.get('build_only_days') or ():
            if pane_key(day, today) == day.isoformat():
                placed.setdefault(day.isoformat(), []).append((day, _notice_row(row, day, today)))
    for row in [*(out_rows or []), *(r for r in pre_rows or [] if r.get('sep_out'))]:  # 외주 알림 줄 — 그 시공일 장(그날 장만)
        for day in row.get('ship_days') or ():
            if pane_key(day, today) == day.isoformat():
                placed.setdefault(day.isoformat(), []).append((day, _out_notice_row(row, day, today)))
    gone = _place_cancels(cancel_rows or [], today)
    # 여러 날 장(지난 7일 · 그 뒤 · 지난 출고일)은 놓은 날 순 — 지난 출고일은 최근 것부터(같은 날은 지금 행 순서)
    by_key = {key: [row for _day, row in sorted(items, key=lambda item: item[0], reverse=key == PANE_PAST)]
              for key, items in placed.items()}

    nodate, visits, handed, every_day = _split_revisits(revisit_rows or [], by_key, today)

    def _bucket(key: str, **flags: Any) -> dict[str, Any]:  # 글(label · sub · title · note)은 bucket_words 한 곳 — 영어 그림이 같은 함수를 쓴다
        words = bucket_words(key, today, past_hidden=past_hidden)
        note = {'note': words['note']} if words['note'] else {}
        mine = visits.get(key) or {}
        return _home_bucket(key, words['label'], words['sub'], words['title'], by_key.get(key, []), today,
                            remake_rows=mine.get('remake'), as_rows=mine.get('asvisit'), **flags, **note,
                            as_delivery_rows=_delivery_on(key, handed, every_day, [*by_key.get(key, []), *(mine.get('asvisit') or [])]))

    strip = [_bucket(PANE_RECENT, show_day=True)]
    for offset in range(1, PRODUCTION_HOME_STRIP_DAYS + 1):
        day = today + datetime.timedelta(days=offset)
        strip.append(_bucket(day.isoformat(), is_weekend=day.weekday() >= 5, wait_head=wait_head_for_day(day, today),
                             as_nodate_rows=_nodate_not_in(nodate, by_key.get(day.isoformat(), []))))
    strip.append(_bucket(PANE_LATER, show_day=True))
    footer = [
        _bucket(PANE_PAST, show_day=True, hidden=past_hidden),
        _bucket(PANE_NONE, wait_head=dict(NO_DATE_WAIT_HEAD)),
    ]
    panes = strip + footer
    for pane in panes:
        attach_cancel(pane, gone.get(pane['key'], []))
    key = _chosen_pane(selected, today)
    auto = not any(p['key'] == key for p in panes)  # True = 사용자가 고른 날이 아니라 자동으로 고른 장(R3)
    focus = focus_order if focus_row is not None else None
    if focus_row is not None and auto:
        key, auto = pane_slots(focus_row, today)[0][0], False
    if auto:
        # 처음 여는 장 = 내일. 내일이 비었으면 일이 있는 가장 가까운 장(내일 뒤 → 그 뒤 → 지난 7일 → 지난 출고일 → 출고일 없음)
        # — 스테이징처럼 앞날 주문이 없어도 첫 화면이 빈 장이 아니다(사용자 11-10 ②).
        nearest = strip[1:] + [strip[0]] + footer
        key = next((b['key'] for b in nearest if b['total']), strip[1]['key'])
    return {'strip': strip, 'footer': footer, 'panes': panes, 'selected': key, 'auto': auto, 'today_key': today.isoformat(),
            'focus': focus}
