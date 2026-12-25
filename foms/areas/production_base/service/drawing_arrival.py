"""도면이 내려와야 하는 마감과 그 상태, 아직 안 내려온 까닭과 담당을 셈해 화면 글로 만든다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, Iterable

from foms.areas.production_base.service.lang import EN, KO, STRIP_SCOPE, inner, t
from foms.areas.production_base.service.ship_dates import row_due
from foms.services.common.business_calendar import add_business_days
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.erp_policy_permissions import get_assignee_ids

#: 도면이 늦어도 생산에 내려와야 하는 날 — 시공일보다 이만큼 앞선 영업일.
DRAWING_DEADLINE_WORKDAYS = 2
LATE = 'late'
SOON = 'soon'
ALL_IN = 'ok'
CALM = 'calm'

#: 여러 날을 담은 줄은 가장 급한 상태를 쓴다(늦음 > 빠듯 > 여유).
_URGENCY = {LATE: 0, SOON: 1, CALM: 2}

#: 막힌 까닭 → 화면 글. ``none``(담당 없음)만 빨강이다.
BLOCKER_LABELS: dict[str, str] = {
    'sales_check': '영업 확인 기다림',
    'final': '최종 도면 기다림',  # 고객 컨펌이 끝나 도면팀이 최종 도면을 낼 차례
    'no_owner': '도면 담당 없음',
    'fixing': '도면 수정 중',
    'drawing': '도면 그리는 중',
}
_WEEKDAY_KO = '월화수목금토일'


def parse_day(value: Any) -> datetime.date | None:
    """date 나 'YYYY-MM-DD…' 글을 date 로. 비었거나 못 읽으면 None."""
    if isinstance(value, datetime.date):
        return value
    text = str(value or '').strip()[:10]
    try:
        return datetime.date.fromisoformat(text) if text else None
    except ValueError:
        return None


def _md(day: datetime.date, lang: str = KO) -> str:
    """날을 'M/D (요일)' 로. 요일만 ``lang`` 을 따른다."""
    return f"{day.month}/{day.day} ({t(_WEEKDAY_KO[day.weekday()], lang)})"


def day_md(day: datetime.date) -> str:
    """날을 'M/D (요일)' 로. 자동 알림 글처럼 저장되는 글에도 쓰므로 늘 한글이다."""
    return _md(day)


def drawing_deadline(day: datetime.date) -> datetime.date:
    """시공일의 도면 마감 — 주말과 공휴일을 뺀 두 영업일 앞. 예: 11/25 (수) → 11/23 (월)."""
    return add_business_days(day, -DRAWING_DEADLINE_WORKDAYS)


def deadline_state(deadline: datetime.date | None, today: datetime.date, *, all_in: bool) -> str:
    """마감 상태. 다 왔으면 ``'ok'``, 마감이 지났으면 ``'late'``, 마감이 다음 영업일 안이면 ``'soon'``, 그 밖은 ``'calm'``."""
    if all_in:
        return ALL_IN
    if deadline is None:
        return CALM
    if deadline < today:
        return LATE
    if deadline <= add_business_days(today, 1):
        return SOON
    return CALM


def soon_word(deadline: datetime.date, today: datetime.date, lang: str = KO) -> str:
    """빠듯한 마감의 '언제' — 오늘 · 내일, 주말이나 공휴일을 건너뛰면 요일 이름."""
    if deadline == today:
        return t('오늘', lang)
    if deadline == today + datetime.timedelta(days=1):
        return t('내일', lang)
    return t('{wd}요일', lang, wd=t(_WEEKDAY_KO[deadline.weekday()], lang))


def deadline_head(deadline: datetime.date, today: datetime.date, state: str, lang: str = KO) -> str:
    """마감 글 — '마감 11/23 (월) 지났어요' · '마감 오늘 11/24 (화)' · '마감 11/26 (목)'."""
    if state == LATE:
        return t('마감 {md} 지났어요', lang, md=_md(deadline, lang))
    near = state == SOON and (deadline - today).days in (0, 1)
    if near:
        return t('마감 {when} {md}', lang, when=inner(soon_word(deadline, today, lang), lang), md=_md(deadline, lang))
    return t('마감 {md}', lang, md=_md(deadline, lang))


def _assignee_names(sd: dict[str, Any]) -> list[str]:
    """도면 담당 이름 — ``drawing_assignees[].name``, 비면 ``shipment.drawing_managers``."""
    names: list[str] = []
    for entry in sd.get('drawing_assignees') or []:
        name = entry.get('name') if isinstance(entry, dict) else entry
        name = str(name or '').strip()
        if name and name not in names:
            names.append(name)
    if names:
        return names
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    managers = shipment.get('drawing_managers')
    for entry in managers if isinstance(managers, list) else []:
        name = entry.get('name') if isinstance(entry, dict) else entry
        name = str(name or '').strip()
        if name and name not in names:
            names.append(name)
    return names


def _has_drawing_owner(sd: dict[str, Any], names: Iterable[str]) -> bool:
    """도면 담당이 있는지. 이름이 없어도 id 가 있으면 있는 것으로 본다."""
    if list(names):
        return True
    return bool(get_assignee_ids(SimpleNamespace(structured_data=sd), 'DRAWING_DOMAIN'))


def drawing_blocker(sd: Any) -> dict[str, Any]:
    """안 내려온 주문이 막힌 까닭 ``{'key', 'label', 'none'}``. 위에서 처음 맞는 줄을 쓰고, ``none`` 은 '담당 없음'일 때만 True."""
    sd = sd if isinstance(sd, dict) else {}
    status = effective_drawing_status(sd, default='')
    if status == 'TRANSFERRED':
        key = 'sales_check'
    elif status in ('CONFIRMED', 'DONE'):
        key = 'final'
    elif not _has_drawing_owner(sd, _assignee_names(sd)):
        key = 'no_owner'
    elif status == 'RETURNED':
        key = 'fixing'
    else:
        key = 'drawing'
    return {'key': key, 'label': BLOCKER_LABELS[key], 'none': key == 'no_owner'}


def drawing_people(sd: Any, manager_name: Any, lang: str = KO) -> dict[str, Any]:
    """도면 담당과 영업 담당 이름 ``{'drawing', 'sales', 'parts', 'text'}``. 머리말만 ``lang`` 을 따르고 이름은 적힌 그대로다.

    ``parts`` 는 화면이 '영업'과 이름 사이에서 줄을 바꾸지 않도록 한 덩이씩 나눈 글이다.
    """
    names = _assignee_names(sd if isinstance(sd, dict) else {})
    sales = str(manager_name or '').strip()
    if sales == '-':
        sales = ''
    parts = []
    if names:
        parts.append(t('도면 {names}', lang, names=', '.join(names)))
    if sales:
        parts.append(t('영업 {name}', lang, name=sales))
    return {'drawing': names, 'sales': sales, 'parts': parts, 'text': ' · '.join(parts)}


def attach_drawing_arrival(rows: list[dict[str, Any]], today: datetime.date) -> None:
    """기다리는 행(``home_view == 'wait'``)에 마감 · 상태 · 막힌 까닭 · 담당(``dw_*``)을 단다. 내려온 행은 그대로 둔다."""
    deadlines: dict[datetime.date, datetime.date] = {}
    for row in rows:
        if row.get('home_view') != 'wait':
            continue
        day = row_due(row)
        deadline = None
        if day is not None:
            if day not in deadlines:
                deadlines[day] = drawing_deadline(day)
            deadline = deadlines[day]
        sd = row.get('structured_data') or {}
        row.update(deadline_fields(deadline, today))
        row['dw_blocker'] = drawing_blocker(sd)
        row['dw_people'] = drawing_people(sd, row.get('manager_name'))


def deadline_fields(deadline: datetime.date | None, today: datetime.date) -> dict[str, Any]:
    """기다리는 행의 마감 칸 ``{dw_deadline, dw_deadline_md, dw_state}``. 첫 화면 행과 날짜별로 다시 센 행이 같이 쓴다."""
    return {'dw_deadline': deadline, 'dw_deadline_md': f"{deadline.month}/{deadline.day}" if deadline else '',
            'dw_state': deadline_state(deadline, today, all_in=False)}


def _wait_state(row: dict[str, Any], today: datetime.date) -> tuple[str, datetime.date | None]:
    """기다리는 행의 (상태, 마감). 이미 단 값이 있으면 그것을 쓰고, 없으면 여기서 센다."""
    if 'dw_state' in row:
        return row['dw_state'], row.get('dw_deadline')
    day = row_due(row)
    deadline = drawing_deadline(day) if day is not None else None
    return deadline_state(deadline, today, all_in=False), deadline


def arrival_line(rows: list[dict[str, Any]], today: datetime.date, lang: str = KO) -> dict[str, Any] | None:
    """여러 주문을 묶은 줄의 도면 글 ``{'x', 'n', 'state', 'strip', 'group', 'pane'}``. 주문이 없으면 None.

    ``strip`` 은 왼쪽 띠('도면 5/6'), ``group`` 은 찾기 묶음 머리('도면 5/6 마감 지남'), ``pane`` 은 날짜 제목('도면 5/6 내려옴')에 쓴다.
    상태는 주문마다 매겨 가장 급한 것을 쓴다. '실측 전' 줄(``home_pre``)은 수에는 넣되 상태는 매기지 않는다 — 아직 도면을
    그릴 차례가 아니라 늦은 것이 아니다.
    """
    total = len(rows)
    if not total:
        return None
    wait_rows = [r for r in rows if r.get('home_view') == 'wait']
    waiting = [_wait_state(r, today) for r in wait_rows if not r.get('home_pre')]
    arrived = total - len(wait_rows)
    if not wait_rows:
        state, suffix = ALL_IN, ' ' + t('다 내려옴', lang)  # 날짜 제목의 '내려옴'과 같은 말
    elif not waiting:
        state, suffix = CALM, ''
    else:
        state = min((s for s, _d in waiting), key=lambda s: _URGENCY.get(s, 2))
        suffix = {LATE: ' ' + t('마감 지남', lang), CALM: ''}.get(state, '')
        if state == SOON:
            nearest = min(d for s, d in waiting if s == SOON and d is not None)
            suffix = ' ' + t('마감 {when}', lang, when=inner(soon_word(nearest, today, lang), lang))
    count = t('도면 {x}/{n}', lang, x=arrived, n=total)
    # 왼쪽 띠 칸은 좁아서 영어는 줄인 낱말('Dwg 11/14')을 쓴다. 다른 자리는 줄이지 않는다
    strip = t(STRIP_SCOPE + '도면 {x}/{n}', lang, x=arrived, n=total) if lang == EN else count
    return {'x': arrived, 'n': total, 'state': state, 'strip': strip + (suffix if state == ALL_IN else ''),
            'group': count + suffix, 'pane': t('도면 {x}/{n} 내려옴', lang, x=arrived, n=total)}


def wait_head_for_day(day: datetime.date, today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """하루 화면에서 기다리는 묶음 머리의 마감 글 ``{'text', 'state'}``. 그날 주문은 마감이 같아 머리에 한 번만 쓴다."""
    deadline = drawing_deadline(day)
    state = deadline_state(deadline, today, all_in=False)
    return {'text': deadline_head(deadline, today, state, lang), 'state': state if state in (LATE, SOON) else ''}


#: 출고일이 없는 묶음 머리와 작업 시트 도면 칸의 글.
NO_DATE_WAIT_HEAD = {'text': '출고일이 없어 마감이 없어요', 'state': ''}


def sheet_wait_view(sd: Any, construction_date: Any, manager_name: Any, today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """작업 시트 도면 칸에 놓을 안 내려온 주문의 까닭 · 담당 · 마감. ``construction_date`` 는 첫 화면과 같은 기준 출고일이다.

    ``alert_line`` 은 여기서는 늘 빈 글이고, 도면 마감 알림을 보냈으면 부르는 쪽이 채운다.
    """
    sd = sd if isinstance(sd, dict) else {}
    day = parse_day(construction_date)
    if day is None:
        head = {**NO_DATE_WAIT_HEAD, 'text': t(NO_DATE_WAIT_HEAD['text'], lang)}
    else:
        deadline = drawing_deadline(day)
        state = deadline_state(deadline, today, all_in=False)
        head = {'text': deadline_head(deadline, today, state, lang), 'state': state if state in (LATE, SOON) else ''}
    return {'blocker': drawing_blocker(sd), 'people': drawing_people(sd, manager_name, lang), 'deadline': head, 'alert_line': ''}
