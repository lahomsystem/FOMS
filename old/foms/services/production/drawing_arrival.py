"""도면 내려옴 · 도면 마감 · 막힌 까닭 · 담당 이름 — 설계서 ``docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md`` §4 · §8.

순수 함수만 둔다(쿼리 0 · 요청 문맥 없음). 값은 첫 화면이 **이미 읽은 행**(단계 · 납작 시공일 · ``structured_data`` ·
``manager_name``)에서 만들고, 공휴일은 ``business_calendar`` 의 파일 캐시를 쓴다(DB 안 읽음).

- 내려옴 = 행 보기 ``home_view != 'wait'``(생산 · 시공 단계, 보류 포함). 도면 상태와 상관없다(§4-1).
- 도면 마감 = 기준 출고일 앞 영업일 둘째 날(:data:`DRAWING_DEADLINE_WORKDAYS`, §4-2). 기준 날 = 장 · 띠와 같은 출고일
  (:func:`foms.services.production.ship_dates.row_due` — 사장님 2026-11-25 "출고 일정 = 제작 일정", §4-6 "한 날을 써야").
- 마감 상태 넷(§4-3): 늦음 빨강 · 빠듯(마감 오늘 · 다음 영업일) 주황 · 다 옴 초록 · 여유 남색. 무채색 없음.
- 막힌 까닭 다섯(§4-4)과 담당 이름(§4-5)은 화면 · 작업 시트 · 늦음 표가 같이 쓴다.
"""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, Iterable

from foms.services.common.business_calendar import add_business_days
from foms.services.production.lang import EN, KO, STRIP_SCOPE, inner, t
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.production.ship_dates import row_due

#: 도면이 늦어도 생산에 내려와야 하는 날 = 시공일 앞 영업일 수(사장님 2026-11-22 "늦어도 시공 2영업일 전").
DRAWING_DEADLINE_WORKDAYS = 2

LATE = 'late'
SOON = 'soon'
ALL_IN = 'ok'
CALM = 'calm'
#: 여러 날을 담은 줄은 가장 급한 상태를 쓴다(늦음 > 빠듯 > 여유, §4-3).
_URGENCY = {LATE: 0, SOON: 1, CALM: 2}

#: 막힌 까닭(§4-4) — 열쇠 → 화면 글. ``none`` 은 '담당 없음'(빨강)만.
BLOCKER_LABELS: dict[str, str] = {
    'sales_check': '영업 확인 기다림',
    'final': '최종 도면 기다림',  # 영업이 고객컨펌 완료(CONFIRMED) 뒤 — 도면팀 최종 도면 차례(사장님 12-20)
    'no_owner': '도면 담당 없음',
    'fixing': '도면 수정 중',
    'drawing': '도면 그리는 중',
}
_WEEKDAY_KO = '월화수목금토일'


def parse_day(value: Any) -> datetime.date | None:
    """date · 'YYYY-MM-DD…' 글 → date. 비었거나 못 읽으면 None."""
    if isinstance(value, datetime.date):
        return value
    text = str(value or '').strip()[:10]
    try:
        return datetime.date.fromisoformat(text) if text else None
    except ValueError:
        return None


def _md(day: datetime.date, lang: str = KO) -> str:
    """날 → 'M/D (요일)' — 숫자는 두 말이 같고 요일만 ``lang``(설계서 2026-12-03 답 256)."""
    return f"{day.month}/{day.day} ({t(_WEEKDAY_KO[day.weekday()], lang)})"


def day_md(day: datetime.date) -> str:
    """날 → 'M/D (요일)' — 화면 마감 글과 같은 꼴을 자동 알림 글(§9-4) · 작업 시트 '알림 보냄' 줄이 같이 쓴다. 저장되는 글이라 늘 한글."""
    return _md(day)


def drawing_deadline(day: datetime.date) -> datetime.date:
    """시공일 → 도면 마감(시공일 앞 영업일 둘째 날 — 주말 · 한국 공휴일 뺌). 마감 날은 늘 영업일이다.

    Args:
        day: 기준 시공일(납작 칸).

    Returns:
        마감 날. 예: 11/25 (수) → 11/23 (월), 11/30 (월) → 11/26 (목).
    """
    return add_business_days(day, -DRAWING_DEADLINE_WORKDAYS)


def deadline_state(deadline: datetime.date | None, today: datetime.date, *, all_in: bool) -> str:
    """마감 상태 — ``'late'`` · ``'soon'`` · ``'ok'`` · ``'calm'``(§4-3).

    Args:
        deadline: 마감 날(시공일이 없으면 None — 다 옴 또는 여유만).
        today: KST 오늘(``get_today_kst()`` 또는 주입한 날).
        all_in: 그 줄의 주문이 모두 내려왔나.

    Returns:
        다 옴이면 ``'ok'``. 아니면 마감 < 오늘 = 늦음, 마감 ≤ 다음 영업일 = 빠듯(금요일의 월요일 마감 포함), 그 밖 여유.
    """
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
    """빠듯 마감의 '언제' — 오늘 · 내일 · 그 밖(주말 · 공휴일 너머 다음 영업일)은 요일 이름('월요일'). ``lang`` 영어면 영어 낱말."""
    if deadline == today:
        return t('오늘', lang)
    if deadline == today + datetime.timedelta(days=1):
        return t('내일', lang)
    return t('{wd}요일', lang, wd=t(_WEEKDAY_KO[deadline.weekday()], lang))


def deadline_head(deadline: datetime.date, today: datetime.date, state: str, lang: str = KO) -> str:
    """하루 장 기다림 묶음 머리 · 작업 시트의 마감 글 — '마감 11/23 (월) 지났어요' · '마감 오늘 11/24 (화)' · '마감 11/26 (목)'.
    ``lang`` 영어면 같은 글을 영어로(날짜 화면 영어 계정 — 작업 시트는 아직 한글, 설계서 2026-12-03 §5)."""
    if state == LATE:
        return t('마감 {md} 지났어요', lang, md=_md(deadline, lang))
    near = state == SOON and (deadline - today).days in (0, 1)
    if near:
        return t('마감 {when} {md}', lang, when=inner(soon_word(deadline, today, lang), lang), md=_md(deadline, lang))
    return t('마감 {md}', lang, md=_md(deadline, lang))


def _assignee_names(sd: dict[str, Any]) -> list[str]:
    """도면 담당 이름 — ``drawing_assignees[].name``, 비면 ``shipment.drawing_managers``(같은 쓰기가 함께 남긴다, §4-5)."""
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
    """도면 담당이 있나 — 이름이 있거나 id 가 있다(id 읽기 정본 ``get_assignee_ids`` — 주문 객체 대신 같은 칸만 넘긴다)."""
    if list(names):
        return True
    return bool(get_assignee_ids(SimpleNamespace(structured_data=sd), 'DRAWING_DOMAIN'))


def drawing_blocker(sd: Any) -> dict[str, Any]:
    """안 내려온 주문의 막힌 까닭(§4-4, 위에서 처음 맞는 줄). 단계는 까닭을 바꾸지 않는다.

    Args:
        sd: 주문 ``structured_data``(읽기만).

    Returns:
        ``{'key', 'label', 'none'}`` — ``none`` 은 '담당 없음'(빨강)일 때만 True.
    """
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
    """도면 담당 · 영업 담당 이름(§4-5, 쿼리 0).

    Args:
        sd: 주문 ``structured_data``.
        manager_name: 행 ``manager_name``(빈 값 · '-' 이면 안 쓴다).
        lang: 머리말('도면' · '영업') 언어 — 이름은 늘 적힌 그대로(설계서 2026-12-03 §2-2).

    Returns:
        ``{'drawing': [이름…], 'sales': 이름 또는 '', 'parts': ['도면 장미래', '영업 이하늘'], 'text': '도면 장미래 · 영업 이하늘'}``
        — 둘 이상이면 쉼표. ``parts`` 는 화면이 조각마다 한 덩이로 줄을 넘기게(이름이 '영업 / 이하늘' 로 갈리지 않게) 쓴다.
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
    """기다림 행(``home_view == 'wait'``)에 ``dw_deadline`` · ``dw_deadline_md`` · ``dw_state`` · ``dw_blocker`` · ``dw_people`` 을 단다.

    날짜마다 마감은 한 번만 센다. 내려온 행에는 아무것도 달지 않는다(그 행의 도면 글은 지금 그대로).

    Args:
        rows: ``build_production_home`` 행(기준 출고일 ``ship_due`` · ``structured_data`` · ``manager_name``).
        today: KST 오늘.
    """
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
    """기다림 행의 마감 칸 ``{dw_deadline, dw_deadline_md, dw_state}`` — 첫 화면 행 · 날짜 장마다 다시 센 행이 같이 쓴다.

    Args:
        deadline: 도면 마감(:func:`drawing_deadline`, 출고일이 없으면 None).
        today: KST 오늘.
    """
    return {'dw_deadline': deadline, 'dw_deadline_md': f"{deadline.month}/{deadline.day}" if deadline else '',
            'dw_state': deadline_state(deadline, today, all_in=False)}


def _wait_state(row: dict[str, Any], today: datetime.date) -> tuple[str, datetime.date | None]:
    """기다림 행 하나의 (상태, 마감) — 단 값이 있으면 그것, 없으면(시험 · 단 값을 안 단 행) 그 자리에서 센다."""
    if 'dw_state' in row:
        return row['dw_state'], row.get('dw_deadline')
    day = row_due(row)
    deadline = drawing_deadline(day) if day is not None else None
    return deadline_state(deadline, today, all_in=False), deadline


def arrival_line(rows: list[dict[str, Any]], today: datetime.date, lang: str = KO) -> dict[str, Any] | None:
    """한 줄(띠 한 줄 · 장 · 찾기 묶음)의 도면 글 — 주문이 없으면 None.

    Args:
        rows: 그 줄의 행(제작 완료 포함).
        today: KST 오늘.
        lang: 글 언어(숫자 · 상태 · 색은 두 말이 같다 — 설계서 2026-12-03 §4-3).

    Returns:
        ``{'x', 'n', 'state', 'strip', 'group', 'pane'}`` — ``strip``(왼쪽 띠) = '도면 5/6' · '도면 5/5 다 내려옴'('마감 …' 글 없이
        숫자 + 색만 — 사장님 2026-11-26 "마감 … 글 모두 빼기"), ``group``(찾기 묶음 머리) = '도면 5/6 마감 지남' · '도면 3/7 마감 내일' ·
        '도면 5/5 다 내려옴' · '도면 0/4', ``pane`` = '도면 5/6 내려옴'. 여러 날을 담은 줄은 주문마다 상태를 매겨 가장 급한 것(§4-3).
        실측 단계 "실측 전" 줄(``home_pre``)은 안 내려온 수에는 세되 상태(마감 지남 빨강 · 빠듯)는 안 매긴다 — 기다림이 그 줄뿐이면
        여유(남색, 사장님 2026-12-01 답 110 "실측 전 줄은 빨강에서 빼기" — 만들 주문이 늦었을 때만 빨강).
    """
    total = len(rows)
    if not total:
        return None
    wait_rows = [r for r in rows if r.get('home_view') == 'wait']
    waiting = [_wait_state(r, today) for r in wait_rows if not r.get('home_pre')]
    arrived = total - len(wait_rows)
    if not wait_rows:
        state, suffix = ALL_IN, ' ' + t('다 내려옴', lang)  # 장 제목 '내려옴'과 같은 말(사장님 2026-11-26)
    elif not waiting:
        state, suffix = CALM, ''
    else:
        state = min((s for s, _d in waiting), key=lambda s: _URGENCY.get(s, 2))
        suffix = {LATE: ' ' + t('마감 지남', lang), CALM: ''}.get(state, '')
        if state == SOON:
            nearest = min(d for s, d in waiting if s == SOON and d is not None)
            suffix = ' ' + t('마감 {when}', lang, when=inner(soon_word(nearest, today, lang), lang))
    count = t('도면 {x}/{n}', lang, x=arrived, n=total)
    # 왼쪽 띠 칸은 좁다 — 영어는 그 칸만 줄인 낱말('Dwg 11/14', 사장님 답 264 "숫자는 보이게"). 장 머리 · 찾기 묶음은 줄이지 않은 글
    strip = t(STRIP_SCOPE + '도면 {x}/{n}', lang, x=arrived, n=total) if lang == EN else count
    return {'x': arrived, 'n': total, 'state': state, 'strip': strip + (suffix if state == ALL_IN else ''),
            'group': count + suffix, 'pane': t('도면 {x}/{n} 내려옴', lang, x=arrived, n=total)}


def wait_head_for_day(day: datetime.date, today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """하루 장 기다림 묶음 머리의 마감 글 — ``{'text', 'state'}``(그날 주문은 마감이 같아 머리에 한 번만, §5-2)."""
    deadline = drawing_deadline(day)
    state = deadline_state(deadline, today, all_in=False)
    return {'text': deadline_head(deadline, today, state, lang), 'state': state if state in (LATE, SOON) else ''}


#: 출고일 없음 장 기다림 묶음 머리(§4-6) · 작업 시트 도면 칸 — 사장님 2026-11-25 "모두 '출고'로".
NO_DATE_WAIT_HEAD = {'text': '출고일이 없어 마감이 없어요', 'state': ''}


def sheet_wait_view(sd: Any, construction_date: Any, manager_name: Any, today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """작업 시트 도면 칸의 안 내려온 주문 글(§5-7) — 까닭 · 담당 · 마감. 안 내려온 주문에만 부른다(쿼리 0).

    Args:
        sd: 주문 ``structured_data``.
        construction_date: 기준 출고일(``ship_dates.due_day`` — 첫 화면 장 · 띠와 같은 날, §4-6).
        manager_name: 영업 담당 이름(첫 화면 행 ``manager_name`` 과 같은 규칙).
        today: KST 오늘.

    Returns:
        ``{'blocker', 'people', 'deadline': {'text', 'state'}, 'alert_line'}``. ``alert_line`` 은 여기서는 늘 빈 글 —
        도면 마감 알림(§9-6)이 보냈으면 부르는 쪽(``production_sheet_view._drawing_wait``)이 기록 줄을 읽어 채운다.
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
